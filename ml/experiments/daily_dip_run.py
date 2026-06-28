# [ml-engineer 2026-06-20] DAILY dip-in-uptrend backtest RUNNER (one config -> JSON + stdout).
# Reason: honest per-config dollar verdict (expectancy table + single-position equity vs B&H +
#         random-uptrend-day null). Win-rate is reported but the JUDGE is risk-adjusted dollars vs B&H.
# Revisit: stable; CLI args (ticker z sma hold entry exit). Reads offline cache from daily_dip_lib.
"""
Usage:
    ml/venv/bin/python ml/experiments/daily_dip_run.py <ticker> <z_thresh> <sma_window> <hold_days> <entry> <exit>
Example (honest primary):
    ml/venv/bin/python ml/experiments/daily_dip_run.py SPY -2 200 10 D1_open open

entry in {D1_open (honest), D_close (optimistic comparison)}
exit  in {open (honest), close}

Writes JSON to ml/experiments/.cache/dipdaily_<ticker>_<z>_<sma>_<hold>_<entry>_<exit>.json
"""
import os, sys, json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import daily_dip_lib as L

COSTS = {'1bp': 1e-4, '2bp': 2e-4, '5bp': 5e-4}
PRIMARY_COST = COSTS['2bp']   # backtest cost for the headline; sensitivity reported at 1/2/5bp


def fmt_pct(x):
    return f"{x*100:+.3f}%" if x == x else "nan"


def run(ticker, z_thresh, sma_window, hold_days, entry, exit_kind, cost=PRIMARY_COST):
    sf = L.compute_signal_frame(L.load_daily(ticker), z_thresh=z_thresh, sma_window=sma_window)
    n_bars = len(sf)
    span = (str(pd.Timestamp(sf.index[0]).date()), str(pd.Timestamp(sf.index[-1]).date()))

    # ---- (a) all-signals per-trade table at primary cost ----
    trades = L.all_signal_trades(sf, hold_days, entry, exit_kind, cost)
    if trades is None:
        rets = np.array([])
    else:
        rets = trades['ret_net']
    n_trades = len(rets)
    mean_ret = float(np.mean(rets)) if n_trades else float('nan')
    median_ret = float(np.median(rets)) if n_trades else float('nan')
    win_pct = float(np.mean(rets > 0)) if n_trades else float('nan')

    # cost sensitivity on the same signal positions
    cost_sens = {}
    if trades is not None:
        sig_pos = np.where(sf['signal'].values)[0]
        for lbl, c in COSTS.items():
            tt = L.trade_returns_at(sf, sig_pos, hold_days, entry, exit_kind, c)
            r = tt['ret_net']
            cost_sens[lbl] = {'mean_ret': float(np.mean(r)), 'win_pct': float(np.mean(r > 0)), 'n': len(r)}

    per_year = L.per_year_mean(trades)

    # ---- (b) single-position equity curve vs always-invested B&H ----
    strat_eq, taken, exposed = L.single_position_curve(sf, hold_days, entry, exit_kind, cost)
    bh_eq = L.buy_hold_curve(sf, cost=cost)   # one-time entry cost on B&H for fairness
    strat_m = L.curve_metrics(strat_eq, exposed_mask=exposed)
    bh_m = L.curve_metrics(bh_eq, exposed_mask=None)

    # ---- random-uptrend-day null (same hold/count/mechanics, per-year matched) ----
    sig_pos = np.where(sf['signal'].values)[0]
    null = L.random_uptrend_null(sf, sig_pos, hold_days, entry, exit_kind, cost)

    # ---- assemble ----
    out = {
        'config': {'ticker': ticker, 'z_thresh': z_thresh, 'sma_window': sma_window,
                   'hold_days': hold_days, 'entry': entry, 'exit': exit_kind,
                   'primary_cost_bp': cost * 1e4},
        'data': {'n_bars': n_bars, 'span': span, 'source': 'Polygon adjusted=true daily aggregates (contiguity-trimmed)'},
        'per_trade_table': {
            'n_trades': n_trades, 'mean_ret_net': mean_ret, 'median_ret_net': median_ret,
            'win_pct': win_pct, 'overlaps_allowed': True,
        },
        'cost_sensitivity': cost_sens,
        'per_year_mean_ret': per_year,
        'single_position_strategy': {**strat_m, 'n_taken_trades': len(taken)},
        'buy_and_hold': bh_m,
        'strategy_vs_bh': {
            'cagr_diff': strat_m['cagr'] - bh_m['cagr'],
            'sharpe_diff': strat_m['sharpe'] - bh_m['sharpe'],
            'maxdd_better_by': abs(bh_m['max_drawdown']) - abs(strat_m['max_drawdown']),
            'rpde_ratio': (strat_m['return_per_day_exposed'] / bh_m['return_per_day_exposed'])
            if bh_m['return_per_day_exposed'] else float('nan'),
        },
        'random_uptrend_null': null,
    }

    # ---- stdout ----
    print("=" * 100)
    print(f"DAILY DIP-IN-UPTREND  {ticker}  z<{z_thresh}  SMA{sma_window}  hold{hold_days}d  "
          f"entry={entry} exit={exit_kind}  cost={cost*1e4:.0f}bp")
    print("=" * 100)
    print(f"  data: {n_bars} bars {span[0]}..{span[1]}  (adjusted=true, contiguity-trimmed)")
    L.leakage_selfcheck(sf, hold_days, entry, exit_kind, cost)
    print("\n  [a] PER-TRADE TABLE (overlaps allowed):")
    print(f"      n_trades={n_trades}  mean_net={fmt_pct(mean_ret)}  median_net={fmt_pct(median_ret)}  win={win_pct:.1%}")
    print("      cost sensitivity:")
    for lbl in ['1bp', '2bp', '5bp']:
        cs = cost_sens.get(lbl, {})
        print(f"        {lbl}: mean={fmt_pct(cs.get('mean_ret',float('nan')))}  win={cs.get('win_pct',float('nan')):.1%}")
    print("\n  [b] EQUITY CURVE  (single-position strategy, cash when flat)  vs  always-invested B&H:")
    print(f"      {'metric':<24}{'STRATEGY':>16}{'BUY&HOLD':>16}")
    print(f"      {'CAGR':<24}{strat_m['cagr']*100:>15.2f}%{bh_m['cagr']*100:>15.2f}%")
    print(f"      {'Sharpe (ann)':<24}{strat_m['sharpe']:>16.2f}{bh_m['sharpe']:>16.2f}")
    print(f"      {'max drawdown':<24}{strat_m['max_drawdown']*100:>15.1f}%{bh_m['max_drawdown']*100:>15.1f}%")
    print(f"      {'total return':<24}{strat_m['total_return']*100:>15.0f}%{bh_m['total_return']*100:>15.0f}%")
    print(f"      {'time in market':<24}{strat_m['time_in_market_pct']*100:>15.1f}%{100.0:>15.1f}%")
    print(f"      {'ret/day exposed':<24}{strat_m['return_per_day_exposed']*1e4:>14.2f}bp{bh_m['return_per_day_exposed']*1e4:>14.2f}bp")
    print(f"      n_taken (non-overlapping)={len(taken)}")
    print("\n  [c] RANDOM-UPTREND-DAY NULL (same hold/count, per-year matched; isolates dip TIMING from drift):")
    print(f"      observed dip: n={null['obs_n']}  mean={fmt_pct(null['obs_mean_ret'])}  win={null['obs_win_pct']:.1%}")
    print(f"      null mean-ret: mean={fmt_pct(null['null_mean_ret_mean'])}  p97.5={fmt_pct(null['null_mean_ret_p97_5'])}  "
          f"p(mean>=obs)={null['p_mean_ge_obs']:.4f}")
    print(f"      null win:      mean={null['null_win_mean']:.1%}  p97.5={null['null_win_p97_5']:.1%}  "
          f"p(win>=obs)={null['p_win_ge_obs']:.4f}")
    timing = (null['p_mean_ge_obs'] < 0.05 or null['p_win_ge_obs'] < 0.05)
    print(f"      => dip-timing {'BEATS random uptrend day (p<0.05)' if timing else 'NOT distinguishable from random uptrend day'}")
    print("=" * 100)

    zlabel = str(z_thresh).replace('-', 'm').replace('.', 'p')
    fn = os.path.join(L.CACHE, f"dipdaily_{ticker}_{zlabel}_{sma_window}_{hold_days}_{entry}_{exit_kind}.json")
    with open(fn, 'w') as f:
        json.dump(out, f, indent=2, default=float)
    print(f"  wrote {fn}")
    return out


if __name__ == '__main__':
    if len(sys.argv) != 7:
        print(__doc__); sys.exit(1)
    tk = sys.argv[1].upper()
    z = float(sys.argv[2])
    sma = int(sys.argv[3])
    hold = int(sys.argv[4])
    entry = sys.argv[5]
    exit_kind = sys.argv[6]
    run(tk, z, sma, hold, entry, exit_kind)
