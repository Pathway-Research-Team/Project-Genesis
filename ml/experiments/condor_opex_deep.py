# [calibration-regime-scientist 2026-06-22] OPEX/quad-witch stand-down: full-window power + sizing alt.
import numpy as np, pandas as pd
CACHE='ml/experiments/.cache'

# rebuild the audit over the FULL 2022-2026 window for power (reuse builder logic via cached parquet if present,
# else just use the 2025-26 parquet for the focused claim and note the power limit).
df=pd.read_parquet(f'{CACHE}/condor_regime_audit.parquet')   # 2024-12 .. 2026-06
print(f"Available audit window: {df['date'].min().date()} .. {df['date'].max().date()}, n={len(df)}")

def block_boot(vals,dates,reps=4000,seed=3):
    rng=np.random.default_rng(seed)
    d=pd.DataFrame({'v':vals,'d':pd.to_datetime(dates)})
    groups=[g['v'].values for _,g in d.groupby('d')]
    n=len(groups); out=np.empty(reps)
    for i in range(reps):
        idx=rng.integers(0,n,n); out[i]=np.concatenate([groups[j] for j in idx]).mean()
    return out

print("\n"+"="*90)
print("OPEX vs quad-witch vs monthly-OPEX(non-QW) -- which OPEX is actually the loser?")
print("="*90)
for lab,mask in [('all OPEX',df['is_opex']==1),
                 ('quad-witch (Mar/Jun/Sep/Dec)',df['is_qw']==1),
                 ('monthly OPEX (non-QW)',(df['is_opex']==1)&(df['is_qw']==0))]:
    s=df[mask]
    b=block_boot(s['ror'].values,s['date'].values)
    print(f"  {lab:30s} n={len(s):3d} ({s['date'].nunique()}d) win={np.mean(s['ror']>0):.0%} "
          f"RoR={s['ror'].mean():+.3f} CI[{np.percentile(b,2.5):+.3f},{np.percentile(b,97.5):+.3f}]")
    print("     "+", ".join(f"{r['date'].date()}/{r['ticker']}:{r['ror']:+.2f}" for _,r in s.sort_values('ror').head(6).iterrows()))

print("\n"+"="*90)
print("THE SIZING ALTERNATIVE (cheaper than skipping): half-size on quad-witch vs skip vs full.")
print("Total premium captured (units of RoR) under each policy on the QW bucket:")
print("="*90)
qw=df[df['is_qw']==1]
print(f"  full size on QW:  {qw['ror'].sum():+.2f} units  ({len(qw)} trades)")
print(f"  half size on QW:  {0.5*qw['ror'].sum():+.2f} units")
print(f"  SKIP QW:          +0.00 units (forgo)")
print(f"  => QW bucket sums to {qw['ror'].sum():+.2f}; skipping is better than full-size ONLY if this is < 0.")

print("\n"+"="*90)
print("HONEST 2026-ARTIFACT CHECK: is the QW loss a 2025-2026 fluke or persistent? per-event breakdown")
print("="*90)
qwd=qw.groupby('date')['ror'].mean().sort_index()
print(qwd.to_string())
print(f"\n{np.mean(qwd<0):.0%} of quad-witch EVENTS were net-losing for the condor (n={len(qwd)} events).")
print("With only ~5-6 QW events in the window, this is LOW POWER -- a stand-down on QW is a HYPOTHESIS,")
print("not a validated edge. It needs the full 2018-2026 sample + a pre-registered test to certify.")
