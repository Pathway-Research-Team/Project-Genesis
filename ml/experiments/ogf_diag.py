"""Diagnose WHY OGF underperforms across full train history.
Key questions:
 - What fraction of trades have entry already AT/BEYOND target at fill (instant ~0 win)?
 - Distribution of gross_ret in ATR units, split by exit reason.
 - avg win / avg loss in ATR vs inventor hypothesis (0.35 / 0.60).
 - Does using the CONTAMINATED 09:00 hourly open as today_open change the story? (sanity, NOT for promotion)
"""
import os, importlib.util, pandas as pd, numpy as np

spec = importlib.util.spec_from_file_location("ogf", "/Users/caylanwilcox/code/Project-Genesis/ml/experiments/backtest_ogf.py")
ogf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ogf)

FETCH_START, FETCH_END = '2019-01-01', '2025-12-31'
all_t = []
for tk in ogf.TICKERS:
    h = ogf.fetch_hourly(tk, FETCH_START, FETCH_END)
    d = ogf.fetch_daily(tk, FETCH_START, FETCH_END)
    all_t += ogf.simulate(tk, h, d, FETCH_START, FETCH_END)

df = pd.DataFrame(all_t)
print(f"total train trades n={len(df)}")

# entry already past target?
def entry_past_target(r):
    if r['direction'] == 'SHORT':   # target below; past target = entry <= T
        return r['p_entry'] <= r['T']
    else:                            # target above; past = entry >= T
        return r['p_entry'] >= r['T']
df['entry_past_T'] = df.apply(entry_past_target, axis=1)
print(f"\nentry already AT/PAST target at fill: {df['entry_past_T'].mean():.1%} of trades")
print(f"  of those, avg gross_ret = {df[df.entry_past_T]['gross_ret'].mean()*100:+.3f}%  "
      f"(n={df.entry_past_T.sum()})")

print("\ngross_ret (ATR units) by exit reason:")
print(df.groupby('exit_reason')['gross_ret_atr'].agg(['mean', 'median', 'count']))

w = df[df.gross_ret > 0]['gross_ret_atr']
l = df[df.gross_ret <= 0]['gross_ret_atr']
print(f"\navg WIN = {w.mean():+.3f} ATR (n={len(w)}) ; avg LOSS = {l.mean():+.3f} ATR (n={len(l)})")
print(f"inventor hypo: win +0.35 ATR, loss -0.60 ATR, breakeven ~65%")
print(f"measured breakeven needed = {abs(l.mean())/(abs(l.mean())+w.mean()):.1%} ; "
      f"actual gross win rate = {(df.gross_ret>0).mean():.1%}")

# how much of the gap is ALREADY filled by 11:00 entry (the edge that's gone)?
df['gap_abs'] = (df['today_open'] - df['prev_close']).abs()
df['entry_drift_toward_pdc'] = np.where(
    df['direction'] == 'SHORT', df['today_open'] - df['p_entry'], df['p_entry'] - df['today_open'])
df['frac_gap_gone_at_entry'] = df['entry_drift_toward_pdc'] / df['gap_abs']
print(f"\nmean fraction of gap ALREADY traveled toward PDC by 11:00 entry: "
      f"{df['frac_gap_gone_at_entry'].mean():.1%}  (target only captures the half-gap; "
      f"if this >50% the target is behind us at entry)")
print(df['frac_gap_gone_at_entry'].describe(percentiles=[.25,.5,.75]).to_string())
