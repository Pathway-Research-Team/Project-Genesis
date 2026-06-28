"""TRAIN-ONLY selectivity check (allowed by protocol): does ANY tighter gap band lift
net win rate toward 80%? This is a falsification stress test, NOT a fishing expedition for 2026.
We only look at <=2025. If nothing clears ~80% with a real (>=30) population, DEAD is confirmed.
We scan (gap_lo_mult, gap_hi_mult). Reported: net win rate, expectancy, n."""
import os, importlib.util, pandas as pd, numpy as np

spec = importlib.util.spec_from_file_location("ogf", "/Users/caylanwilcox/code/Project-Genesis/ml/experiments/backtest_ogf.py")
ogf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ogf)

FETCH_START, FETCH_END = '2019-01-01', '2025-12-31'
data = {}
for tk in ogf.TICKERS:
    data[tk] = (ogf.fetch_hourly(tk, FETCH_START, FETCH_END), ogf.fetch_daily(tk, FETCH_START, FETCH_END))

def run(lo, hi):
    ogf.GAP_LO_MULT, ogf.GAP_HI_MULT = lo, hi
    t = []
    for tk in ogf.TICKERS:
        h, d = data[tk]
        t += ogf.simulate(tk, h, d, FETCH_START, FETCH_END)
    return pd.DataFrame(t)

print(f"{'lo':>5}{'hi':>6}{'n':>6}{'net_win':>9}{'exp/trade':>11}{'avgWin_ATR':>11}{'avgLoss_ATR':>12}")
best = None
for lo in [0.20, 0.30, 0.40, 0.50, 0.70]:
    for hi in [0.60, 0.80, 1.10, 1.50, 2.50]:
        if hi <= lo:
            continue
        df = run(lo, hi)
        if df.empty:
            continue
        nw = (df['net_ret'] > 0).mean()
        exp = df['net_ret'].mean()
        w = df[df.gross_ret > 0]['gross_ret_atr'].mean()
        l = df[df.gross_ret <= 0]['gross_ret_atr'].mean()
        print(f"{lo:>5.2f}{hi:>6.2f}{len(df):>6}{nw:>9.1%}{exp*100:>+10.3f}%{w:>+11.3f}{l:>+12.3f}")
        if len(df) >= 30 and (best is None or nw > best[2]):
            best = (lo, hi, nw, exp)

print("\nBest net win rate with n>=30:", best)
print("Mission bar: net win rate >= 80% AND positive expectancy. "
      "If best is far below 80%, OGF is DEAD regardless of 2026.")
