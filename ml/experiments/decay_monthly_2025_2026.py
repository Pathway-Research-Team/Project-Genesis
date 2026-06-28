# [live-replication-analyst 2026-06-22] Throwaway: monthly condor expectancy 2025-2026 + VIX-regime decomp.
# Reason: audit recent edge stability & VIP-regime dependence of the SPY+QQQ 0DTE condor.
# Revisit: throwaway, imported by nothing.
import os, sys
import numpy as np, pandas as pd
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import condor_plan as CP

CACHE = os.path.join(HERE, '.cache')

def vix_prior():
    v = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet')).sort_index()
    v.index = [int(pd.Timestamp(d).strftime('%Y%m%d')) for d in v.index]
    keys = list(v.index)
    return {keys[i]: float(v['VIX'].iloc[i-1]) for i in range(1, len(v))}

print("Computing SPY & QQQ condor RoR (cached chains)...")
spy = CP.condor_ror('SPY'); qqq = CP.condor_ror('QQQ')
days = sorted(set(spy) & set(qqq))
port = {d: 0.5*spy[d] + 0.5*qqq[d] for d in days}
vix = vix_prior()

df = pd.DataFrame({'day': days})
df['spy'] = [spy[d] for d in days]
df['qqq'] = [qqq[d] for d in days]
df['port'] = [port[d] for d in days]
df['vix'] = [vix.get(d, np.nan) for d in days]
df['dt'] = pd.to_datetime(df['day'].astype(str))
df['ym'] = df['dt'].dt.strftime('%Y-%m')
df['year'] = df['dt'].dt.year

print(f"\nTotal common condor days (2022-2026): {len(df)}")
print(f"corr(SPY,QQQ daily RoR) = {np.corrcoef(df['spy'],df['qqq'])[0,1]:.3f}")

print("\n=== YEARLY condor expectancy (mean RoR/day, win=RoR>0) ===")
print(f"  {'yr':<6}{'n':>5}{'SPY':>9}{'QQQ':>9}{'PORT':>9}{'win%':>7}{'medVIX':>8}")
for y, sub in df.groupby('year'):
    print(f"  {y:<6}{len(sub):>5}{sub['spy'].mean():>+9.4f}{sub['qqq'].mean():>+9.4f}{sub['port'].mean():>+9.4f}{np.mean(sub['port']>0):>7.0%}{sub['vix'].median():>8.1f}")

print("\n=== MONTHLY condor expectancy 2025-2026 (PORT 50/50) ===")
print(f"  {'month':<9}{'n':>4}{'PORT RoR':>10}{'win%':>7}{'SPY':>9}{'QQQ':>9}{'medVIX':>8}{'minRoR':>9}")
rec = df[df['year']>=2025].sort_values('day')
for ym, sub in rec.groupby('ym'):
    print(f"  {ym:<9}{len(sub):>4}{sub['port'].mean():>+10.4f}{np.mean(sub['port']>0):>7.0%}{sub['spy'].mean():>+9.4f}{sub['qqq'].mean():>+9.4f}{sub['vix'].median():>8.1f}{sub['port'].min():>+9.3f}")

print("\n=== HALF-YEAR (full history, for decay trend) ===")
df['half'] = df['dt'].dt.year.astype(str)+'H'+((df['dt'].dt.month>6).astype(int)+1).astype(str)
print(f"  {'period':<8}{'n':>5}{'PORT RoR':>10}{'win%':>7}{'medVIX':>8}")
hh = df.groupby('half')
for p, sub in hh:
    print(f"  {p:<8}{len(sub):>5}{sub['port'].mean():>+10.4f}{np.mean(sub['port']>0):>7.0%}{sub['vix'].median():>8.1f}")
means = hh['port'].mean().values; idx=np.arange(len(means))
print(f"  trend slope/half = {np.polyfit(idx,means,1)[0]:+.5f}")

print("\n=== VRP DECOMP: edge in rich-VIX (>17) vs calm (<=17), 2025-2026 only ===")
for label, sub in [('2025-2026 ALL', df[df['year']>=2025]),
                   ('2022-2024 ALL', df[df['year']<2025])]:
    rich = sub[sub['vix']>17]; calm = sub[sub['vix']<=17]
    print(f"  {label}: rich(VIX>17) n={len(rich)} RoR={rich['port'].mean():+.4f} win={np.mean(rich['port']>0):.0%}  |  "
          f"calm(VIX<=17) n={len(calm)} RoR={calm['port'].mean():+.4f} win={np.mean(calm['port']>0):.0%}")

print("\n=== VIX-bucketed PORT expectancy (full history) ===")
df['vbkt'] = pd.cut(df['vix'], [0,14,17,20,25,100], labels=['<14','14-17','17-20','20-25','>25'])
print(f"  {'VIX bkt':<9}{'n':>5}{'PORT RoR':>10}{'win%':>7}")
for b, sub in df.groupby('vbkt', observed=True):
    print(f"  {str(b):<9}{len(sub):>5}{sub['port'].mean():>+10.4f}{np.mean(sub['port']>0):>7.0%}")

print("\n=== %DAYS TRADED BY FILTER (VIX>17 prior close) ===")
for label, sub in [('2022',df[df['year']==2022]),('2023',df[df['year']==2023]),('2024',df[df['year']==2024]),
                   ('2025',df[df['year']==2025]),('2026',df[df['year']==2026])]:
    if len(sub)==0: continue
    print(f"  {label}: {np.mean(sub['vix']>17):.0%} of days pass VIX>17  (n={len(sub)})")
