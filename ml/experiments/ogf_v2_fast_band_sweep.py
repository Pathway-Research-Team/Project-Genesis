"""OGF-v2 FAST train-only band sweep (extreme bucket). Never touches 2026.

Insight: the gap band (gap_lo,gap_hi) is PURE SELECTION — it does not change the exit simulation. So run
simulate() ONCE with the loosest band (0.30..1.50, default buffer/stop), then post-filter the resulting
trades in pandas for every (gap_lo,gap_hi) sub-band. One simulate pass instead of 18.

Question answered: does any allowed selective sub-band clear the >=80% NET win mission on TRAIN (<=2025)?
"""
import importlib.util, itertools
import pandas as pd, numpy as np

ROOT = '/Users/caylanwilcox/code/Project-Genesis/ml/experiments'
spec = importlib.util.spec_from_file_location("ogf2", f"{ROOT}/backtest_ogf_v2.py")
ogf2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(ogf2)

TICKERS = ['SPY', 'QQQ', 'IWM']
FETCH_START, TRAIN_END = '2019-06-01', '2025-12-31'

# loosest band, default buffer+stop
ogf2.GAP_LO_MULT = 0.30; ogf2.GAP_HI_MULT = 1.50
ogf2.BUFFER_FRAC = 0.10; ogf2.STOP_ATR = 0.55

print("Loading (cache) + ONE loose simulate pass per ticker (train) ...", flush=True)
allt = []
for tk in TICKERS:
    m = ogf2.fetch_minute(tk, FETCH_START, '2026-06-10')
    d = ogf2.fetch_daily(tk, FETCH_START, '2026-06-10')
    t = ogf2.simulate(tk, m, d, FETCH_START, TRAIN_END)
    allt += t
    print(f"  {tk}: {len(t)} trades (loose band)", flush=True)

df = pd.DataFrame(allt)
df['ratio'] = df['gap_pct'].abs() / df['atr_pct']   # |gap|/atr_pct (unitless), the band coordinate
print(f"\nTotal loose-band trades (train): {len(df)}  ratio range {df['ratio'].min():.2f}..{df['ratio'].max():.2f}")


def stats(sub):
    n = len(sub)
    if n == 0:
        return None
    nw = (sub['net_ret'] > 0).mean()
    exp = sub['net_ret'].mean()
    sr = (sub['exit_reason'] == 'stop').mean()
    pf_n = sub[sub['net_ret'] > 0]['net_ret'].sum()
    pf_d = -sub[sub['net_ret'] <= 0]['net_ret'].sum()
    pf = pf_n / pf_d if pf_d > 0 else float('inf')
    return n, nw, exp * 100, pf, sr


GAP_LOS = [0.30, 0.40, 0.50, 0.60, 0.70]
GAP_HIS = [0.80, 0.90, 1.00, 1.10, 1.30, 1.50]
rows = []
for glo, ghi in itertools.product(GAP_LOS, GAP_HIS):
    if glo >= ghi:
        continue
    sub = df[(df['ratio'] >= glo) & (df['ratio'] <= ghi)]
    s = stats(sub)
    if s:
        rows.append((glo, ghi) + s)

R = pd.DataFrame(rows, columns=['glo', 'ghi', 'n', 'net_win', 'exp_pct', 'pf', 'stop_rate'])

print("\n=== ALL sub-bands by NET WIN RATE (train pooled, buf=0.10 stop=0.55) ===")
for _, r in R.sort_values('net_win', ascending=False).iterrows():
    thin = ' THIN' if r['n'] < 120 else ''
    flag = '  <<< >=80%' if r['net_win'] >= 0.80 else ''
    print(f"  band {r['glo']:.2f}-{r['ghi']:.2f} | n={int(r['n']):4d}  net_win={r['net_win']:.1%}  "
          f"exp={r['exp_pct']:+.3f}%  pf={r['pf']:.2f}  stop={r['stop_rate']:.1%}{thin}{flag}")

clear = R[(R['net_win'] >= 0.80) & (R['n'] >= 120)]
print("\n" + "=" * 70)
if len(clear):
    print(f">>> {len(clear)} sub-band(s) clear 80% with n>=120 on TRAIN — candidate(s) to freeze + test 2026 ONCE:")
    for _, r in clear.iterrows():
        print(f"    band {r['glo']:.2f}-{r['ghi']:.2f}  net_win={r['net_win']:.1%}  n={int(r['n'])}")
else:
    best = R[R['n'] >= 120].sort_values('net_win', ascending=False).iloc[0]
    print(f">>> NO allowed sub-band clears 80% on TRAIN with adequate N.")
    print(f"    Best (n>=120): band {best['glo']:.2f}-{best['ghi']:.2f}  net_win={best['net_win']:.1%}  "
          f"n={int(best['n'])}  exp={best['exp_pct']:+.3f}%")
    print(f"    => gap-fade structurally caps below the 80% mission bar; selectivity does not rescue it.")
