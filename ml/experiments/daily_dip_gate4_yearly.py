# [ml-engineer 2026-06-20] GATE 4 — year-by-year stability for DAILY dip-in-uptrend.
# Reason: is the ~+0.8%/trade entry edge SPREAD across years or carried by 1-2 (2008/2020-style rebounds)?
#         Reuses the FROZEN harness signal/entry/exit (compute_signal_frame/all_signal_trades/per_year_mean)
#         verbatim — no redefinition. PASS = positive in a MAJORITY of years AND survives dropping the best year.
# Revisit: stable; honest config z<-2 SMA200 hold10 D1_open open @2bp (same as the frozen primary).
"""
GATE 4 — year-by-year stability.

For each of SPY/QQQ/IWM, using the SAME signal/entry/exit as the frozen harness:
  - per-year mean per-trade NET return (D+1-open entry, 10-day open exit, 2bp round-trip)
  - count of positive vs negative years, and the share of total dollar P&L carried by the single best year
  - DROP-THE-BEST-YEAR: recompute the pooled mean per-trade with the single best YEAR removed
  - also report dropping the best single TRADE (sanity on outlier dependence)

PASS (per ticker): positive in a MAJORITY of years AND pooled mean stays > 0 after dropping the best year.
Overall verdict aggregates across the three tickers.

This file ONLY reads the frozen lib; it does not change any signal/entry/exit math.
"""
import os, sys, json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import daily_dip_lib as L

# Frozen honest primary config (identical to daily_dip_run.py headline)
Z_THRESH = -2.0
SMA_WINDOW = 200
HOLD_DAYS = 10
ENTRY = 'D1_open'
EXIT = 'open'
COST = 2e-4  # 2bp round-trip primary; sensitivity to 1/5bp checked separately
TICKERS = ['SPY', 'QQQ', 'IWM']


def fmt_pct(x):
    return f"{x*100:+.3f}%" if x == x else "nan"


def gate_one(ticker, cost=COST):
    sf = L.compute_signal_frame(L.load_daily(ticker), z_thresh=Z_THRESH, sma_window=SMA_WINDOW)
    span = (str(pd.Timestamp(sf.index[0]).date()), str(pd.Timestamp(sf.index[-1]).date()))
    trades = L.all_signal_trades(sf, HOLD_DAYS, ENTRY, EXIT, cost)
    if trades is None:
        return None

    rets = trades['ret_net']
    years = pd.to_datetime(trades['entry_date']).year.values
    n = len(rets)
    pooled_mean = float(np.mean(rets))

    # per-year table (reuse frozen per_year_mean for the means; add per-year sum for P&L share)
    py = L.per_year_mean(trades)
    df = pd.DataFrame({'y': years, 'r': rets})
    per_year_sum = df.groupby('y')['r'].sum()  # additive P&L proxy (equal-weight per-trade)

    pos_years = [y for y, v in py.items() if v['mean_ret'] > 0]
    neg_years = [y for y, v in py.items() if v['mean_ret'] <= 0]
    n_years = len(py)
    frac_pos_years = len(pos_years) / n_years if n_years else float('nan')

    # --- DROP THE BEST YEAR (by per-year MEAN) -> recompute pooled mean over remaining years' trades
    best_year_by_mean = max(py, key=lambda y: py[y]['mean_ret'])
    mask_drop_best_year = years != best_year_by_mean
    pooled_mean_drop_best_year = float(np.mean(rets[mask_drop_best_year])) if mask_drop_best_year.any() else float('nan')

    # --- DROP THE BEST YEAR (by total P&L contribution) -> recompute too
    best_year_by_pnl = int(per_year_sum.idxmax())
    mask_drop_best_pnl_year = years != best_year_by_pnl
    pooled_mean_drop_best_pnl_year = float(np.mean(rets[mask_drop_best_pnl_year]))

    # --- P&L concentration: share of total summed per-trade P&L from the single best year
    total_pnl = float(per_year_sum.sum())
    best_year_pnl_share = float(per_year_sum.max() / total_pnl) if total_pnl != 0 else float('nan')

    # --- DROP THE BEST SINGLE TRADE (outlier sanity)
    pooled_mean_drop_best_trade = float(np.mean(np.sort(rets)[:-1])) if n > 1 else float('nan')

    # PASS conditions
    cond_majority_positive = frac_pos_years > 0.5
    cond_survives_drop_best_year = pooled_mean_drop_best_year > 0
    passed = bool(cond_majority_positive and cond_survives_drop_best_year)

    return {
        'ticker': ticker, 'span': span, 'n_trades': n,
        'pooled_mean_ret': pooled_mean,
        'n_years': n_years, 'n_positive_years': len(pos_years), 'n_negative_years': len(neg_years),
        'frac_positive_years': frac_pos_years,
        'positive_years': sorted(pos_years), 'negative_years': sorted(neg_years),
        'best_year_by_mean': int(best_year_by_mean),
        'best_year_mean_ret': py[best_year_by_mean]['mean_ret'],
        'pooled_mean_drop_best_year': pooled_mean_drop_best_year,
        'best_year_by_pnl': best_year_by_pnl,
        'best_year_pnl_share': best_year_pnl_share,
        'pooled_mean_drop_best_pnl_year': pooled_mean_drop_best_pnl_year,
        'pooled_mean_drop_best_trade': pooled_mean_drop_best_trade,
        'cond_majority_positive': cond_majority_positive,
        'cond_survives_drop_best_year': cond_survives_drop_best_year,
        'pass': passed,
        'per_year': {int(y): {'mean_ret': py[y]['mean_ret'], 'n': py[y]['n'],
                              'sum_pnl': float(per_year_sum.get(y, 0.0))} for y in py},
    }


def main():
    results = {}
    print("=" * 104)
    print(f"GATE 4 — YEAR-BY-YEAR STABILITY   dip-in-uptrend  z<{Z_THRESH} SMA{SMA_WINDOW} "
          f"hold{HOLD_DAYS}d entry={ENTRY} exit={EXIT} cost={COST*1e4:.0f}bp")
    print("=" * 104)
    for tk in TICKERS:
        r = gate_one(tk)
        results[tk] = r
        print(f"\n### {tk}  ({r['span'][0]}..{r['span'][1]})  n_trades={r['n_trades']}  "
              f"pooled mean/trade={fmt_pct(r['pooled_mean_ret'])}")
        print(f"    {'year':>6} {'mean/trade':>12} {'n':>4} {'sum P&L':>12}")
        for y in sorted(r['per_year']):
            v = r['per_year'][y]
            flag = '' if v['mean_ret'] > 0 else '  <-- neg'
            print(f"    {y:>6} {fmt_pct(v['mean_ret']):>12} {v['n']:>4} {fmt_pct(v['sum_pnl']):>12}{flag}")
        print(f"    positive years: {r['n_positive_years']}/{r['n_years']} "
              f"({r['frac_positive_years']:.0%})  -> majority-positive: {r['cond_majority_positive']}")
        print(f"    best year by MEAN = {r['best_year_by_mean']} ({fmt_pct(r['best_year_mean_ret'])}); "
              f"pooled mean DROPPING it = {fmt_pct(r['pooled_mean_drop_best_year'])} "
              f"-> survives: {r['cond_survives_drop_best_year']}")
        print(f"    best year by P&L  = {r['best_year_by_pnl']} (carries "
              f"{r['best_year_pnl_share']:.0%} of total P&L); pooled mean dropping it = "
              f"{fmt_pct(r['pooled_mean_drop_best_pnl_year'])}")
        print(f"    pooled mean dropping single best TRADE = {fmt_pct(r['pooled_mean_drop_best_trade'])}")
        print(f"    ==> GATE 4 {tk}: {'PASS' if r['pass'] else 'FAIL'}")

    n_pass = sum(1 for r in results.values() if r['pass'])
    overall = 'PASS' if n_pass == len(TICKERS) else ('FAIL' if n_pass == 0 else 'MIXED')
    print("\n" + "=" * 104)
    print(f"GATE 4 OVERALL: {overall}  ({n_pass}/{len(TICKERS)} tickers pass)")
    print("=" * 104)

    fn = os.path.join(L.CACHE, "dipdaily_GATE4_yearly.json")
    with open(fn, 'w') as f:
        json.dump({'config': {'z_thresh': Z_THRESH, 'sma_window': SMA_WINDOW, 'hold_days': HOLD_DAYS,
                              'entry': ENTRY, 'exit': EXIT, 'cost_bp': COST * 1e4},
                   'tickers': results, 'overall': overall, 'n_pass': n_pass},
                  f, indent=2, default=float)
    print(f"wrote {fn}")
    return results, overall


if __name__ == '__main__':
    main()
