# [ml-engineer 2026-06-19] Walk-forward V6 intraday runner — DELIVERABLE 1 (durability) +
# DELIVERABLE 2 (opening-range A/B). VALIDATION ONLY — no promotion, no serving/live writes.
# Reason: train the de-leaked 29-feature EARLY-head ensemble on all data strictly before each
#   test year Y in {2021..2025}, test on Y; report EARLY high-conf (prob>=0.75/<=0.25) Target A
#   accuracy with day-clustered CI95 + population, per ticker, baseline vs +opening-range.
# Revisit: throwaway; delete after ARCHITECT_LOG entry.

import sys, os, json, time
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.dirname(__file__))

import numpy as np
import pandas as pd
from sklearn.preprocessing import RobustScaler
from sklearn.metrics import accuracy_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, ExtraTreesClassifier
from xgboost import XGBClassifier

import wf_v6_lib_20260619 as L
import wf_v6_samples_20260619 as S

TICKERS = ['SPY', 'QQQ', 'IWM']
TEST_YEARS = [2021, 2022, 2023, 2024, 2025]
TRAIN_START = '2005-01-01'   # Polygon hourly/daily availability floor (verified: <2005 = 0 bars)
HICONF_HI = 0.75
HICONF_LO = 0.25
RNG = np.random.default_rng(42)


# --- ensemble: EXACT mirror of train_time_split.py:_new_ensemble_members / train_ensemble ---
def _members():
    return {
        'xgb': XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.02, subsample=0.8, random_state=42, verbosity=0),
        'rf': RandomForestClassifier(n_estimators=250, max_depth=6, min_samples_leaf=10, random_state=42, n_jobs=-1),
        'gb': GradientBoostingClassifier(n_estimators=200, max_depth=4, learning_rate=0.03, random_state=42),
        'et': ExtraTreesClassifier(n_estimators=200, max_depth=6, min_samples_leaf=10, random_state=42, n_jobs=-1),
    }


def _oof_weights(X, y):
    names = list(_members().keys())
    equal = {n: 1.0 / len(names) for n in names}
    classes = np.unique(y)
    if len(classes) < 2:
        return equal
    min_class = int(np.min(np.bincount(np.asarray(y).astype(int))))
    if min_class < 5:
        return equal
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    acc = {}
    for n in names:
        try:
            oof = cross_val_predict(_members()[n], X, y, cv=skf, n_jobs=-1)
            acc[n] = accuracy_score(y, oof)
        except Exception:
            return equal
    total = sum(acc.values())
    if total <= 0 or (max(acc.values()) - min(acc.values())) < 1e-9:
        return equal
    return {n: acc[n] / total for n in names}


def train_predict(X_train, y_train, X_test):
    weights = _oof_weights(X_train, y_train)
    models = _members()
    for m in models.values():
        m.fit(X_train, y_train)
    proba = np.zeros(len(X_test))
    for n, m in models.items():
        proba += m.predict_proba(X_test)[:, 1] * weights[n]
    return proba, weights


# --- day-clustered bootstrap CI for accuracy over high-conf rows ---
def day_cluster_ci(correct, days, n_boot=2000):
    correct = np.asarray(correct, dtype=float)
    days = np.asarray(days)
    if len(correct) == 0:
        return (float('nan'), float('nan'))
    uniq = np.unique(days)
    by_day = {d: correct[days == d] for d in uniq}
    accs = []
    for _ in range(n_boot):
        samp = RNG.choice(uniq, size=len(uniq), replace=True)
        vals = np.concatenate([by_day[d] for d in samp])
        accs.append(vals.mean())
    lo, hi = np.percentile(accs, [2.5, 97.5])
    return (float(lo), float(hi))


def eval_highconf(proba, y, days):
    pred = (proba > 0.5).astype(int)
    hc = (proba >= HICONF_HI) | (proba <= HICONF_LO)
    n_hc = int(hc.sum())
    res = {
        'n_total': int(len(y)),
        'overall_acc': float(accuracy_score(y, pred)) if len(y) else float('nan'),
        'n_highconf': n_hc,
        'highconf_days': int(len(np.unique(days[hc]))) if n_hc else 0,
    }
    if n_hc:
        correct = (pred[hc] == np.asarray(y)[hc]).astype(float)
        res['highconf_acc'] = float(correct.mean())
        lo, hi = day_cluster_ci(correct, np.asarray(days)[hc])
        res['ci_lo'], res['ci_hi'] = lo, hi
        # directional balance among high-conf fires
        res['hc_long'] = int((proba[hc] >= HICONF_HI).sum())
        res['hc_short'] = int((proba[hc] <= HICONF_LO).sum())
        # base rate of the label in high-conf rows (class balance)
        res['hc_label_pos'] = float(np.asarray(y)[hc].mean())
    else:
        res.update({'highconf_acc': float('nan'), 'ci_lo': float('nan'), 'ci_hi': float('nan'),
                    'hc_long': 0, 'hc_short': 0, 'hc_label_pos': float('nan')})
    return res


def run():
    t0 = time.time()
    # Pre-load all data once per ticker (train window through last test year end).
    DATA_END = '2025-12-31'
    daily = {}; hourly = {}; minute = {}
    for t in TICKERS:
        print(f"[load] {t} daily/hourly/minute ...", flush=True)
        daily[t] = L.get_daily(t, TRAIN_START, DATA_END)
        hourly[t] = L.get_hourly(t, TRAIN_START, DATA_END)
        minute[t] = L.load_minute(t, '2019-06-01', DATA_END)
        print(f"   {t}: daily={len(daily[t])} hourly={len(hourly[t])} minute={len(minute[t])}", flush=True)

    results = {'baseline': {}, 'with_or': {}}

    for variant, with_or in [('baseline', False), ('with_or', True)]:
        print(f"\n{'#'*70}\n# VARIANT: {variant} (with_or={with_or})\n{'#'*70}", flush=True)
        for Y in TEST_YEARS:
            tr_end = f'{Y-1}-12-31'
            te_start = f'{Y}-01-01'; te_end = f'{Y}-12-31'
            for t in TICKERS:
                tag = f'{variant} {t} Y={Y}'
                print(f"[build] {tag} ...", flush=True)
                # Build EARLY samples for train and test windows.
                tr_early, _ = S.build_samples(t, daily[t], hourly[t], minute[t],
                                              TRAIN_START, tr_end, with_or=with_or)
                te_early, _ = S.build_samples(t, daily[t], hourly[t], minute[t],
                                              te_start, te_end, with_or=with_or)
                if len(tr_early) == 0 or len(te_early) == 0:
                    print(f"   SKIP {tag}: empty (tr={len(tr_early)} te={len(te_early)})", flush=True)
                    continue

                # PURGE: Target A (close>open) is a SAME-DAY label, resolved at that day's
                # close. Features for day D use only bars within D (strictly before close).
                # The only boundary risk is the train/test seam; drop the final train day so
                # no train row shares a calendar day with anything at/after te_start. (Same-day
                # label => 1-day purge is sufficient; no multi-day window here.)
                last_tr_day = tr_early['date'].max()
                tr_early = tr_early[tr_early['date'] < last_tr_day]

                feat_cols = [c for c in tr_early.columns
                             if c not in ['target_bullish', 'target_above_11am', 'date']]
                Xtr = tr_early[feat_cols].replace([np.inf, -np.inf], 0).fillna(0).values
                ytr = tr_early['target_bullish'].values
                Xte = te_early[feat_cols].replace([np.inf, -np.inf], 0).fillna(0).values
                yte = te_early['target_bullish'].values
                days_te = te_early['date'].values

                scaler = RobustScaler()
                Xtr_s = scaler.fit_transform(Xtr)   # fit on TRAIN only
                Xte_s = scaler.transform(Xte)        # transform test

                proba, weights = train_predict(Xtr_s, ytr, Xte_s)
                ev = eval_highconf(proba, yte, days_te)
                ev['n_train'] = int(len(ytr))
                ev['n_features'] = len(feat_cols)
                results[variant].setdefault(str(Y), {})[t] = ev
                print(f"   {tag}: HC acc={ev['highconf_acc'] if not np.isnan(ev['highconf_acc']) else float('nan'):.4f} "
                      f"n_hc={ev['n_highconf']} ({ev['highconf_days']}d) "
                      f"overall={ev['overall_acc']:.4f} ntrain={ev['n_train']} "
                      f"L/S={ev['hc_long']}/{ev['hc_short']} "
                      f"[{time.time()-t0:.0f}s]", flush=True)

    out = os.path.join(os.path.dirname(__file__), 'wf_v6_results_20260619.json')
    with open(out, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    print(f"\nSaved -> {out}  (elapsed {time.time()-t0:.0f}s)", flush=True)
    return results


if __name__ == '__main__':
    run()
