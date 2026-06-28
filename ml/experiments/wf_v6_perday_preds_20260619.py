# [ml-engineer 2026-06-19] STEP 1 of the OPTIONS walk-forward: dump PER-DAY high-confidence
# predictions for BOTH heads, each test year 2021-2026, from walk-forward V6 models (train < Y).
# Reason: the existing wf runner (wf_v6_run_20260619.py) only keeps aggregates and emits one row
#   PER HOUR. The options layer needs ONE decision per day per head: EARLY = 10:00 decision
#   (bars through the 09:00 hourly bar; target close>open = Target A), LATE = 14:00 decision
#   (bars through the 13:00 bar, price_11am known; target close>11am = Target B). Writes
#   .cache/wf_preds_{early,late}_{year}.parquet [ticker, day, prob, pred_dir, label, highconf].
#   Same 29-feature de-leaked ensemble + RobustScaler(fit-on-train) + OOF weights as the runner.
# Revisit: throwaway validation; delete after the OPTIONS walk-forward verdict is logged.
# VALIDATION ONLY — no promotion, no serving/live writes, ml/v6_models/ untouched.

import sys, os, time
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

TICKERS = ['SPY', 'QQQ', 'IWM']
TEST_YEARS = [2021, 2022, 2023, 2024, 2025, 2026]
TRAIN_START = '2005-01-01'
DATA_END = '2026-06-10'      # last cached minute day; 2026 partial OOS
HICONF_HI, HICONF_LO = 0.75, 0.25
CACHE = os.path.join(os.path.dirname(__file__), '.cache')

# ===========================================================================
# DECISION-BAR CONVENTION + A LEAKAGE FINDING (ml-engineer 2026-06-19)
# ---------------------------------------------------------------------------
# Left-labeled hourly bars: the bar labeled HH:00 covers HH:00-HH:59, so its CLOSE
# is the HH:59 price. An option ENTERED at 10:00 ask may only use bars CLOSED by 09:59,
# i.e. the 09:00 hourly bar (hour<=9). Likewise a 14:00 entry may only use bars closed
# by 13:59 (hour<=13).
#
# AUDIT: the published 2026 deleaked preds (v6_preds_{early,late}_deleaked.parquet) were
# generated using hour<=10 (EARLY) and hour<=14 (LATE) — the bar whose CLOSE is ~59 min
# AFTER the option entry. That is a ~59-minute LOOKAHEAD (train/serve skew = leakage).
# It INFLATES the published +59%/trade, 82% trailing-stop, 97% A&B numbers.
#
# We emit BOTH conventions:
#   HONEST  : EARLY hour<=9, LATE hour<=13  (decision strictly before the option entry)
#   AS2026  : EARLY hour<=10, LATE hour<=14 (reproduces the published, LEAKY numbers)
# The OPTIONS walk-forward runs on HONEST; AS2026 is reported only to size the leak.
# ===========================================================================
DECISION_HOURS = {
    'honest': {'early': 9, 'late': 13},
    'as2026': {'early': 10, 'late': 14},
}


# --- ensemble: EXACT mirror of the wf runner / train_time_split.py ---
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
    if len(np.unique(y)) < 2:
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
    return proba


def build_perday_samples(ticker, daily_df, hourly_df, start_date, end_date, conv):
    """ONE early row + ONE late row per trading day, at the head's decision bar.

    conv = 'honest' (EARLY hour<=9 / LATE hour<=13) or 'as2026' (hour<=10 / hour<=14).
    EARLY target = (today_close > today_open)  [Target A]
    LATE  target = (today_close > price_11am)  [Target B], price_11am supplied (hour>=11).
    """
    eh = DECISION_HOURS[conv]['early']
    lh = DECISION_HOURS[conv]['late']
    start = pd.to_datetime(start_date).date()
    end = pd.to_datetime(end_date).date()
    early, late = [], []
    trading_days = sorted(set(hourly_df.index.date))
    daily_dates = list(daily_df.index)
    daily_idx_map = {d: i for i, d in enumerate(daily_dates)}

    for day in trading_days:
        if day < start or day > end:
            continue
        if day not in daily_idx_map:
            continue
        day_idx = daily_idx_map[day]
        if day_idx < 10:
            continue

        today = daily_df.loc[day]
        prev_day = daily_df.iloc[day_idx - 1]
        prev_prev_day = daily_df.iloc[day_idx - 2]
        today_open = today['Open']
        today_close = today['Close']
        target_bullish = 1 if today_close > today_open else 0
        price_11am = L.get_price_at_hour(hourly_df, day, 11)
        target_above_11am = 1 if (price_11am and today_close > price_11am) else 0

        day_start = pd.Timestamp(day).tz_localize('America/New_York').replace(hour=9, minute=0)
        day_end = pd.Timestamp(day).tz_localize('America/New_York').replace(hour=16, minute=30)
        day_bars = hourly_df[(hourly_df.index >= day_start) & (hourly_df.index <= day_end)]
        if len(day_bars) < 2:
            continue

        # EARLY decision bar: last bar with hour <= eh (price_11am NOT used for early)
        eb = day_bars[[ts.hour <= eh for ts in day_bars.index]]
        if len(eb) >= 1:
            feats = L.create_features(eb, today_open, prev_day, prev_prev_day, daily_df, day_idx, None)
            feats['target_bullish'] = target_bullish
            feats['target_above_11am'] = target_above_11am
            feats['date'] = day
            early.append(feats)

        # LATE decision bar: last bar with hour <= lh, price_11am known (>=11)
        lb = day_bars[[ts.hour <= lh for ts in day_bars.index]]
        if len(lb) >= 2 and price_11am is not None:
            feats = L.create_features(lb, today_open, prev_day, prev_prev_day, daily_df, day_idx, price_11am)
            feats['target_bullish'] = target_bullish
            feats['target_above_11am'] = target_above_11am
            feats['date'] = day
            late.append(feats)

    return pd.DataFrame(early), pd.DataFrame(late)


def fit_year(head, target_col, tr_df, te_df, purge_days):
    """Train on tr_df, predict te_df; returns per-day DataFrame [day, prob, pred_dir, label, highconf]."""
    feat_cols = [c for c in tr_df.columns
                 if c not in ['target_bullish', 'target_above_11am', 'date']]
    # PURGE the train/test seam. Target A = same-day => 1-day purge suffices, but we purge the
    # final `purge_days` train days defensively (Target B also same-day-resolved).
    last_days = sorted(tr_df['date'].unique())[-purge_days:] if purge_days else []
    tr_df = tr_df[~tr_df['date'].isin(last_days)]

    Xtr = tr_df[feat_cols].replace([np.inf, -np.inf], 0).fillna(0).values
    ytr = tr_df[target_col].values
    Xte = te_df[feat_cols].replace([np.inf, -np.inf], 0).fillna(0).values
    yte = te_df[target_col].values

    scaler = RobustScaler()
    Xtr_s = scaler.fit_transform(Xtr)
    Xte_s = scaler.transform(Xte)
    proba = train_predict(Xtr_s, ytr, Xte_s)

    out = pd.DataFrame({
        'day': [pd.Timestamp(d).strftime('%Y-%m-%d') for d in te_df['date'].values],
        'prob': proba,
        'pred_dir': np.where(proba >= 0.5, 1, -1),
        'label': yte.astype(int),
        'highconf': (proba >= HICONF_HI) | (proba <= HICONF_LO),
    })
    return out, ytr


def run():
    t0 = time.time()
    daily, hourly = {}, {}
    for t in TICKERS:
        print(f"[load] {t} ...", flush=True)
        daily[t] = L.get_daily(t, TRAIN_START, DATA_END)
        hourly[t] = L.get_hourly(t, TRAIN_START, DATA_END)
        print(f"   {t}: daily={len(daily[t])} hourly={len(hourly[t])}", flush=True)

    for conv in ['honest', 'as2026']:
        print(f"\n{'='*70}\nCONVENTION = {conv}  (EARLY hour<={DECISION_HOURS[conv]['early']}, "
              f"LATE hour<={DECISION_HOURS[conv]['late']})\n{'='*70}", flush=True)
        allsamp = {}
        for t in TICKERS:
            e, l = build_perday_samples(t, daily[t], hourly[t], TRAIN_START, DATA_END, conv)
            allsamp[t] = {'early': e, 'late': l}
            print(f"[samples:{conv}] {t}: early={len(e)} late={len(l)} "
                  f"({e['date'].min()}..{e['date'].max()})", flush=True)

        for Y in TEST_YEARS:
            for head, target_col in [('early', 'target_bullish'), ('late', 'target_above_11am')]:
                fp = os.path.join(CACHE, f'wf_preds_{head}_{Y}_{conv}.parquet')
                if os.path.exists(fp):
                    print(f"   SKIP (cached) {conv} {head} Y={Y} -> {fp}", flush=True)
                    continue
                frames = []
                for t in TICKERS:
                    df = allsamp[t][head]
                    tr = df[df['date'] < pd.Timestamp(f'{Y}-01-01').date()].copy()
                    te = df[(df['date'] >= pd.Timestamp(f'{Y}-01-01').date()) &
                            (df['date'] <= pd.Timestamp(f'{Y}-12-31').date())].copy()
                    if len(tr) == 0 or len(te) == 0:
                        print(f"   SKIP {head} {t} Y={Y} (tr={len(tr)} te={len(te)})", flush=True)
                        continue
                    preds, ytr = fit_year(head, target_col, tr, te, purge_days=1)
                    preds.insert(0, 'ticker', t)
                    hc = preds['highconf']
                    hcacc = (preds.loc[hc, 'pred_dir'].map({1: 1, -1: 0}) == preds.loc[hc, 'label']).mean() if hc.any() else float('nan')
                    frames.append(preds)
                    print(f"   {conv} {head} {t} Y={Y}: n={len(te)} hc={int(hc.sum())} "
                          f"hc_dir_acc={hcacc:.3f} ntrain={len(ytr)} [{time.time()-t0:.0f}s]", flush=True)
                if frames:
                    out = pd.concat(frames, ignore_index=True)
                    fp = os.path.join(CACHE, f'wf_preds_{head}_{Y}_{conv}.parquet')
                    out.to_parquet(fp)
                    print(f"   -> wrote {fp} ({len(out)} rows, {int(out['highconf'].sum())} highconf)", flush=True)

    print(f"\nDONE in {time.time()-t0:.0f}s", flush=True)


if __name__ == '__main__':
    run()
