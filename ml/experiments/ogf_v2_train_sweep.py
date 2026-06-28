"""OGF-v2 TRAIN-ONLY selectivity sweep (extreme bucket). Never touches 2026.

Question: does a more selective sub-band of gaps clear the >=80% NET win-rate mission on TRAIN (<=2025)?
Sweeps only the falsification-allowed params: gap_lo in [0.30,0.50], gap_hi in [0.80,1.50],
buffer in {0.05,0.10,0.15,0.20}, stop in {0.50,0.55,0.60}. Reports pooled net win + N + stop-rate +
expectancy per config. If a config clears 80% with adequate N, it is a CANDIDATE to freeze and test on
2026 ONCE (separate run) — this script does NOT run 2026.
"""
import os, importlib.util, itertools
import pandas as pd, numpy as np

ROOT = '/Users/caylanwilcox/code/Project-Genesis/ml/experiments'
spec = importlib.util.spec_from_file_location("ogf2", f"{ROOT}/backtest_ogf_v2.py")
ogf2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(ogf2)

TICKERS = ['SPY', 'QQQ', 'IWM']
FETCH_START, TRAIN_END = '2019-06-01', '2025-12-31'

print("Loading minute+daily (cache) ...")
data = {}
for tk in TICKERS:
    m = ogf2.fetch_minute(tk, FETCH_START, '2026-06-10')   # same cache key as full backtest
    d = ogf2.fetch_daily(tk, FETCH_START, '2026-06-10')
    data[tk] = (m, d)
    print(f"  {tk}: {len(m)} min  {len(d)} daily")

GAP_LOS = [0.30, 0.40, 0.50]
GAP_HIS = [0.80, 0.90, 1.00, 1.10, 1.30, 1.50]
BUFFERS = [0.10]   # default; primary lever is the band (focused sweep)
STOPS   = [0.55]   # default

results = []
for glo, ghi, buf, stp in itertools.product(GAP_LOS, GAP_HIS, BUFFERS, STOPS):
    if glo >= ghi:
        continue
    ogf2.GAP_LO_MULT = glo; ogf2.GAP_HI_MULT = ghi
    ogf2.BUFFER_FRAC = buf; ogf2.STOP_ATR = stp
    print(f"  [config] glo={glo} ghi={ghi} buf={buf} stop={stp} ...", flush=True)
    pooled = []
    for tk in TICKERS:
        m, d = data[tk]
        pooled += ogf2.simulate(tk, m, d, FETCH_START, TRAIN_END)
    if not pooled:
        continue
    df = pd.DataFrame(pooled)
    n = len(df)
    net_win = (df['net_ret'] > 0).mean()
    exp = df['net_ret'].mean()
    stop_rate = (df['exit_reason'] == 'stop').mean()
    pf_num = df[df['net_ret'] > 0]['net_ret'].sum()
    pf_den = -df[df['net_ret'] <= 0]['net_ret'].sum()
    pf = pf_num / pf_den if pf_den > 0 else float('inf')
    results.append({'glo': glo, 'ghi': ghi, 'buf': buf, 'stp': stp, 'n': n,
                    'net_win': net_win, 'exp_pct': exp * 100, 'pf': pf, 'stop_rate': stop_rate})

R = pd.DataFrame(results)
print(f"\nSwept {len(R)} configs (train 2019-2025, pooled SPY+QQQ+IWM).")

print("\n=== TOP 15 by NET WIN RATE (n>=120 for statistical meaning) ===")
top = R[R['n'] >= 120].sort_values('net_win', ascending=False).head(15)
for _, r in top.iterrows():
    flag = '  <<< CLEARS 80%' if r['net_win'] >= 0.80 else ''
    print(f"  glo={r['glo']:.2f} ghi={r['ghi']:.2f} buf={r['buf']:.2f} stop={r['stp']:.2f} | "
          f"n={int(r['n']):4d}  net_win={r['net_win']:.1%}  exp={r['exp_pct']:+.3f}%  "
          f"pf={r['pf']:.2f}  stop_rate={r['stop_rate']:.1%}{flag}")

best = R[R['n'] >= 120].sort_values('net_win', ascending=False).iloc[0]
print(f"\n>>> BEST train net win (n>=120): {best['net_win']:.1%} at "
      f"glo={best['glo']:.2f} ghi={best['ghi']:.2f} buf={best['buf']:.2f} stop={best['stp']:.2f} "
      f"(n={int(best['n'])}, exp={best['exp_pct']:+.3f}%/trade)")
if best['net_win'] >= 0.80:
    print(">>> A sub-band CLEARS 80% on TRAIN. Candidate to freeze + test 2026 ONCE.")
else:
    print(f">>> NO allowed sub-band clears 80% on train (max {best['net_win']:.1%}). "
          f"Gap-fade structurally caps below the 80% mission bar.")

# also show the most selective high-N configs regardless of win for context
print("\n=== highest-expectancy configs (n>=150) ===")
for _, r in R[R['n'] >= 150].sort_values('exp_pct', ascending=False).head(8).iterrows():
    print(f"  glo={r['glo']:.2f} ghi={r['ghi']:.2f} buf={r['buf']:.2f} stop={r['stp']:.2f} | "
          f"n={int(r['n']):4d}  net_win={r['net_win']:.1%}  exp={r['exp_pct']:+.3f}%  pf={r['pf']:.2f}")
