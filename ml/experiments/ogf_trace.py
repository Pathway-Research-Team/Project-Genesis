"""Trace a handful of OGF trades to audit the exit/return accounting.
Prints, per trade: direction, entry, T, S, exit reason, exit price, gross_ret.
A 'target' exit MUST be a positive gross return; a 'stop' MUST be negative. Verify."""
import os, importlib.util, pandas as pd

spec = importlib.util.spec_from_file_location("ogf", "/Users/caylanwilcox/code/Project-Genesis/ml/experiments/backtest_ogf.py")
ogf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ogf)

h = ogf.fetch_hourly('SPY', '2024-01-01', '2024-04-30')
d = ogf.fetch_daily('SPY', '2023-12-01', '2024-04-30')
trades = ogf.simulate('SPY', h, d, '2024-01-01', '2024-03-31')
df = pd.DataFrame(trades)
print(f"n={len(df)}")

# audit: does exit_reason align with gross sign?
df['win'] = df['gross_ret'] > 0
print("\nexit_reason vs win-rate within reason:")
print(df.groupby('exit_reason')['win'].agg(['mean', 'count']))
print("\nexit_reason vs avg gross_ret (in ATR units):")
print(df.groupby('exit_reason')['gross_ret_atr'].agg(['mean', 'count']))

print("\nFirst 12 trades:")
cols = ['date', 'direction', 'gap_pct', 'atr_pct', 'p_entry', 'today_open', 'T', 'S',
        'exit_reason', 'exit_hour', 'exit_price', 'gross_ret']
with pd.option_context('display.width', 200, 'display.max_columns', 30):
    print(df[cols].head(12).to_string(index=False))

# Specifically: target-exit trades that are NET LOSERS (the contradiction)
print("\nTARGET-exit trades that are GROSS LOSERS (should be ~none if logic is right):")
bad = df[(df['exit_reason'] == 'target') & (df['gross_ret'] <= 0)]
print(f"  count={len(bad)} of {len(df[df.exit_reason=='target'])} target exits")
with pd.option_context('display.width', 200):
    print(bad[cols].head(10).to_string(index=False))

# The real question: avg win size vs avg loss size in ATR
w = df[df.gross_ret > 0]['gross_ret_atr'].mean()
l = df[df.gross_ret <= 0]['gross_ret_atr'].mean()
print(f"\navg WIN size = {w:+.3f} ATR ; avg LOSS size = {l:+.3f} ATR  (inventor hypo: +0.35 / -0.60)")
print(f"win_rate(gross) = {(df.gross_ret>0).mean():.1%}  breakeven needed ~ {abs(l)/(abs(l)+abs(w)):.1%}")
