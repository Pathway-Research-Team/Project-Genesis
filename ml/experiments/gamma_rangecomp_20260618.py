"""[calibration-regime-scientist 2026-06-18] Is the gamma RANGE-COMPRESSION mechanism stable year-by-year,
and does it survive as a VOL signal (the real edge candidate: pos-gamma -> sell premium / expect small range)?

Two checks the pinning script implied but didn't isolate:
  A) Year-by-year monotonicity of realized range across gamma terciles (artifact check).
  B) A pos-gamma 'expect a SMALL day' predictor: does prior-day GEX rank predict next-day realized range
     OOS (Spearman, 2022-2024 fit -> 2025-2026 confirm)? This is what an options-economist would SELL.
SPY only. No-lookahead (day t uses GEX of t-1).
"""
import os, sys
import numpy as np, pandas as pd
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import intraday_engine as IE
import orb_5m_20260617 as O

CACHE = os.path.join(HERE, '.cache')


def load():
    g = pd.read_parquet(os.path.join(CACHE, 'gex_history_SPY.parquet'))
    g.index = pd.to_datetime(g.index.astype(int).astype(str), format='%Y%m%d')
    g = g.sort_index()
    rows = []
    df5 = O.to_5m_rth(IE._load_minute('SPY'))
    dm = {}
    for k, d in O.day_groups(df5):
        if len(d) < 20: continue
        o = d['Open'].values[0]; hi = d['High'].values.max(); lo = d['Low'].values.min()
        dm[pd.Timestamp(k).date()] = (hi - lo) / o
    gd = list(g.index); gx = g['gex'].values
    for i in range(1, len(gd)):
        day = gd[i].date()
        if day in dm:
            rows.append(dict(date=day, year=gd[i].year, prev_gex=gx[i-1], rng=dm[day]))
    return pd.DataFrame(rows)


def main():
    df = load()
    print(f"n={len(df)}  {df['date'].min()}..{df['date'].max()}\n")
    print("=== A) realized range (%) by gamma tercile, PER YEAR (monotone T1>T2>T3 = stable mechanism) ===")
    print(f"    {'year':<6}{'T1neg':>9}{'T2mid':>9}{'T3pos':>9}   monotone?")
    for y in sorted(df['year'].unique()):
        s = df[df['year'] == y]
        if len(s) < 30: 
            print(f"    {y:<6}  (n={len(s)} thin)"); continue
        q1, q2 = np.percentile(s['prev_gex'], [33, 67])
        t1 = s[s['prev_gex'] <= q1]['rng'].mean()
        t2 = s[(s['prev_gex'] > q1) & (s['prev_gex'] <= q2)]['rng'].mean()
        t3 = s[s['prev_gex'] > q2]['rng'].mean()
        mono = 'YES' if (t1 > t2 > t3) else ('partial' if t1 > t3 else 'NO')
        print(f"    {y:<6}{t1*100:>8.3f}{t2*100:>9.3f}{t3*100:>9.3f}   {mono}")

    print("\n=== B) prior-day GEX rank -> next-day range: Spearman IS(2022-24) then OOS(2025-26) ===")
    IS = df[df['year'] <= 2024]; OOS = df[df['year'] >= 2025]
    for lab, s in [('IS 2022-2024', IS), ('OOS 2025-2026', OOS)]:
        rho, p = stats.spearmanr(s['prev_gex'], s['rng'])
        # negative rho = higher gamma -> smaller range (the pinning prediction)
        print(f"    {lab:<14} n={len(s):3d}  Spearman(prev_gex, next_range)={rho:+.3f}  p={p:.2e}  "
              f"{'(higher gamma -> smaller range CONFIRMED)' if rho < 0 and p < 0.05 else ''}")

    print("\n=== C) range ratio: top-gamma-decile day vs bottom-gamma-decile day (effect size) ===")
    for lab, s in [('FULL', df), ('OOS 2025-26', OOS)]:
        d1, d9 = np.percentile(s['prev_gex'], [10, 90])
        botrng = s[s['prev_gex'] <= d1]['rng'].mean()   # most negative gamma
        toprng = s[s['prev_gex'] >= d9]['rng'].mean()    # most positive gamma
        print(f"    {lab:<12} most-neg-gamma range={botrng*100:.3f}%  most-pos-gamma range={toprng*100:.3f}%  "
              f"ratio={botrng/toprng:.2f}x")


if __name__ == '__main__':
    main()
