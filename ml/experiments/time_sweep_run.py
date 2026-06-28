# [ml-engineer 2026-06-20] Walk-forward evaluator for the leakage-safe decision-time sweep.
# Reason: answer the user's question -- is there ANY decision time T where the model is BOTH confident AND the
#         T->exit CAPTURABLE move is real & profitable, net cost, surviving walk-forward + day-block CI?
#         Every feature & the entry are pinned at T (time_sweep_lib's contract); target/exit strictly after T.
# Revisit: stable (research harness; writes only to .cache; nothing to ml/v6_models/).
"""
time_sweep_run.py <decision_HHMM> <exit>  [--no-cache]

  decision_HHMM : e.g. 1000, 1030, 1100, 1130, 1200, 1400  (wall-clock ET decision/entry time T)
  exit          : close | +90m | +30m | +60m

Per ticker, per test year Y in 2021..2026:
  train a HistGradientBoostingClassifier on all days with year < Y, predict prob for year Y (true walk-forward).
high-conf = prob >= 0.75 or <= 0.25.
Reports pooled (across tickers) AND per-ticker:
  high-conf n, CAPTURABLE-direction accuracy (pred_dir vs target), DOLLAR expectancy
  = mean over high-conf of pred_dir*(exit-entry)/entry - 2bp, with day-block bootstrap CI95,
  overall (all-day) accuracy, and the always-long-same-window benchmark expectancy.
Writes ml/experiments/.cache/timesweep_<decision>_<exit>.json.
"""
import os
import sys
import json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import time_sweep_lib as L  # noqa: E402

from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402

CORE = L.CORE
COST = L.COST  # 2bp round trip
EH, EL = 0.75, 0.25
RNG = np.random.default_rng(20260620)


def _block_boot_ci(vals, days, reps=2000):
    """Day-block bootstrap of the mean (resample DAYS with replacement, keep each day's trades together)."""
    vals = np.asarray(vals, dtype=float)
    days = np.asarray(days)
    if len(vals) < 3:
        return (np.nan, np.nan)
    uniq = np.unique(days)
    by_day = {d: vals[days == d] for d in uniq}
    means = np.empty(reps)
    n_days = len(uniq)
    for r in range(reps):
        pick = uniq[RNG.integers(0, n_days, n_days)]
        cat = np.concatenate([by_day[d] for d in pick])
        means[r] = cat.mean()
    return (float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5)))


def _fit_predict(train_X, train_y, test_X):
    clf = HistGradientBoostingClassifier(
        max_iter=300, learning_rate=0.05, max_depth=4, l2_regularization=1.0,
        min_samples_leaf=30, random_state=0)
    clf.fit(train_X, train_y)
    if hasattr(clf, 'classes_') and len(clf.classes_) == 2:
        return clf.predict_proba(test_X)[:, 1]
    # degenerate single-class train fold
    only = clf.classes_[0]
    return np.full(len(test_X), float(only))


def run(decision, exit, use_cache=True):
    exits = (exit,)
    per_ticker_pred = {}   # ticker -> DataFrame with prob, pred_dir, tgt, ret, day, year
    per_ticker_hc_n = {}
    bench_pool = []        # always-long net returns over the same window (all days, all tickers)
    bench_days = []

    for tk in CORE:
        df = L.build_matrix(tk, decision, exits=exits, use_cache=use_cache)
        if df.empty:
            per_ticker_pred[tk] = df
            per_ticker_hc_n[tk] = 0
            continue
        tgt_col = f'tgt_{exit}'
        ret_col = f'ret_{exit}'
        df = df.dropna(subset=L.FEATURE_COLS + [tgt_col, ret_col]).reset_index(drop=True)
        rows = []
        for Y in range(2021, 2027):
            tr = df[df['year'] < Y]
            te = df[df['year'] == Y]
            if len(tr) < 150 or len(te) == 0:
                continue
            if tr[tgt_col].nunique() < 2:
                continue
            prob = _fit_predict(tr[L.FEATURE_COLS].values, tr[tgt_col].values, te[L.FEATURE_COLS].values)
            sub = te[['day', 'year', tgt_col, ret_col]].copy()
            sub['prob'] = prob
            sub['pred_dir'] = np.where(prob >= 0.5, 1, -1)
            rows.append(sub)
        if not rows:
            per_ticker_pred[tk] = pd.DataFrame()
            per_ticker_hc_n[tk] = 0
            continue
        pred = pd.concat(rows, ignore_index=True)
        pred = pred.rename(columns={tgt_col: 'tgt', ret_col: 'ret'})
        pred['ticker'] = tk
        pred['highconf'] = (pred['prob'] >= EH) | (pred['prob'] <= EL)
        # dollar pnl per high-conf trade: take pred_dir, realize signed return, net cost
        pred['signed_ret'] = pred['pred_dir'] * pred['ret'] - COST
        per_ticker_pred[tk] = pred
        per_ticker_hc_n[tk] = int(pred['highconf'].sum())
        # benchmark: always-long the same T->exit window, every day, net cost
        bench_pool.extend((df[ret_col].values - COST).tolist())
        bench_days.extend(df['day'].astype('int64').values.tolist())

    # pooled
    allp = [p for p in per_ticker_pred.values() if isinstance(p, pd.DataFrame) and not p.empty]
    pooled = {}
    per_year = []
    if allp:
        P = pd.concat(allp, ignore_index=True)
        hc = P[P['highconf']]
        overall_acc = float(((P['pred_dir'] > 0) == (P['tgt'] > 0)).mean()) if len(P) else float('nan')
        if len(hc) >= 1:
            dir_acc = float(((hc['pred_dir'] > 0) == (hc['tgt'] > 0)).mean())
            dollar = float(hc['signed_ret'].mean())
            days_int = hc['day'].astype('int64').values
            lo, hi = _block_boot_ci(hc['signed_ret'].values, days_int)
        else:
            dir_acc = float('nan'); dollar = float('nan'); lo = float('nan'); hi = float('nan')
        bench_alwayslong = float(np.mean(bench_pool)) if bench_pool else float('nan')
        # high-conf direction split (long vs short) -- "cost of being wrong / one-sided"
        n_long = int((hc['pred_dir'] > 0).sum())
        n_short = int((hc['pred_dir'] < 0).sum())
        pooled = dict(
            highconf_n=int(len(hc)),
            dir_acc=dir_acc,
            dollar_exp_pct=dollar * 100 if not np.isnan(dollar) else None,
            ci_low=lo * 100 if not np.isnan(lo) else None,
            ci_high=hi * 100 if not np.isnan(hi) else None,
            bench_alwayslong_pct=bench_alwayslong * 100 if not np.isnan(bench_alwayslong) else None,
            overall_all_day_acc=overall_acc,
            hc_long_n=n_long, hc_short_n=n_short,
            total_test_days=int(len(P)),
        )
        for Y in range(2021, 2027):
            hy = hc[hc['year'] == Y]
            if len(hy) == 0:
                per_year.append(dict(year=Y, highconf_n=0, dir_acc=None, dollar_exp_pct=None))
                continue
            da = float(((hy['pred_dir'] > 0) == (hy['tgt'] > 0)).mean())
            de = float(hy['signed_ret'].mean())
            per_year.append(dict(year=Y, highconf_n=int(len(hy)), dir_acc=da, dollar_exp_pct=de * 100))
    else:
        pooled = dict(highconf_n=0, dir_acc=None, dollar_exp_pct=None, ci_low=None, ci_high=None,
                      bench_alwayslong_pct=None, overall_all_day_acc=None, hc_long_n=0, hc_short_n=0,
                      total_test_days=0)

    out = dict(
        decision=str(decision), exit=str(exit),
        pooled=pooled, per_year=per_year,
        per_ticker_highconf_n=per_ticker_hc_n,
    )
    decision_s = str(L._T(decision)).replace(':', '')[:4]
    out_p = os.path.join(L.CACHE, f'timesweep_{decision_s}_{exit}.json')
    with open(out_p, 'w') as f:
        json.dump(out, f, indent=2)
    return out, out_p


def _print(out):
    p = out['pooled']
    print(f"\n=== DECISION T={out['decision']}  EXIT={out['exit']} ===")
    print(f"pooled high-conf n={p['highconf_n']}  (of {p['total_test_days']} test-days)  "
          f"long/short={p['hc_long_n']}/{p['hc_short_n']}")
    def fmt(x): return 'n/a' if x is None else f"{x:+.3f}%"
    da = p['dir_acc']
    print(f"  CAPTURABLE dir-acc (high-conf): {('n/a' if da is None else f'{da*100:.1f}%')}")
    print(f"  DOLLAR exp/trade (net 2bp):     {fmt(p['dollar_exp_pct'])}  CI95 [{fmt(p['ci_low'])}, {fmt(p['ci_high'])}]")
    print(f"  always-long same-window bench:  {fmt(p['bench_alwayslong_pct'])}")
    oa = p['overall_all_day_acc']
    print(f"  overall all-day acc (context):  {('n/a' if oa is None else f'{oa*100:.1f}%')}")
    print(f"  per-ticker high-conf n: {out['per_ticker_highconf_n']}")
    print("  per-year [year: hc_n  dir_acc  dollar_exp]:")
    for y in out['per_year']:
        da = '   n/a' if y['dir_acc'] is None else f"{y['dir_acc']*100:5.1f}%"
        de = '   n/a' if y['dollar_exp_pct'] is None else f"{y['dollar_exp_pct']:+.3f}%"
        print(f"    {y['year']}: n={y['highconf_n']:>4}  {da}  {de}")


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print("usage: time_sweep_run.py <decision_HHMM> <exit:close|+90m|+30m|+60m> [--no-cache]")
        sys.exit(1)
    decision = sys.argv[1]
    exit = sys.argv[2]
    use_cache = '--no-cache' not in sys.argv
    out, out_p = run(decision, exit, use_cache=use_cache)
    _print(out)
    print(f"\nwrote {out_p}")
