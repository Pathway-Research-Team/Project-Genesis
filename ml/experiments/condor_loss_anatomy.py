# [calibration-regime-scientist 2026-06-22] Anatomy of condor losing days + OPEX stand-down value test.
import numpy as np, pandas as pd
CACHE='ml/experiments/.cache'
df=pd.read_parquet(f'{CACHE}/condor_regime_audit.parquet')
df=df[df['date']>=pd.Timestamp('2025-01-01')].copy()
df['move_vs_em']=df['intraday_move']/df['em_pct']

print("="*100)
print("THE LOSING DAYS: what do condor losses (RoR<0) look like? (intraday move that breached a side)")
print("="*100)
L=df[df['ror']<-0.3].sort_values('ror')  # material losers
print(f"{len(L)} material losers (RoR<-0.3) out of {len(df)} days ({len(L)/len(df):.0%})")
print(L[['date','ticker','ror','intraday_move','VIX_prev','slope9d30d_prev','prior_absret','gap','em_pct','is_opex','dow']].head(25).to_string())

print("\nLoss days: how big was the realized intraday move vs the priced em?")
print("All days:   median move/em =",round(df['move_vs_em'].median(),2),
      " mean =",round(df['move_vs_em'].mean(),2))
print("Loss days:  median move/em =",round(L['move_vs_em'].median(),2),
      " mean =",round(L['move_vs_em'].mean(),2))
print("=> losers are days where realized move EXCEEDED what the straddle priced. "
      "Q: is that excess predictable at 09:45?")

print("\n"+"="*100)
print("OPEX STAND-DOWN: honest value test (the only sub-zero cell)")
print("="*100)
def block_boot(vals,dates,reps=3000,seed=2):
    rng=np.random.default_rng(seed)
    d=pd.DataFrame({'v':vals,'d':pd.to_datetime(dates)})
    groups=[g['v'].values for _,g in d.groupby('d')]
    n=len(groups); out=np.empty(reps)
    for i in range(reps):
        idx=rng.integers(0,n,n); out[i]=np.concatenate([groups[j] for j in idx]).mean()
    return out
opex=df[df['is_opex']==1]; non=df[df['is_opex']==0]
print(f"OPEX days (n={len(opex)}, {opex['date'].nunique()} dates): RoR {opex['ror'].mean():+.4f} win {np.mean(opex['ror']>0):.0%}")
print(f"  detail:"); print(opex[['date','ticker','ror','intraday_move','em_pct','is_qw']].to_string())
# value of skipping OPEX = does mean of non-OPEX beat mean of all, by how much, is the bucket worth skipping?
allm=df['ror'].mean()
boot_opex=block_boot(opex['ror'].values,opex['date'].values)
print(f"\nOPEX RoR 95% CI: [{np.percentile(boot_opex,2.5):+.3f},{np.percentile(boot_opex,97.5):+.3f}]  (straddles 0 => NOT a reliable loser)")
# fraction of total premium you forgo by skipping OPEX
print(f"OPEX = {len(opex)}/{len(df)} = {len(opex)/len(df):.1%} of trade-days; skipping forgoes a +mean-most-years bucket.")

print("\n"+"="*100)
print("VVIX / vol-of-vol: does a HIGH VVIX (priced fear of vol) flag the genuine blow-up?")
print("="*100)
for lo,hi,lab in [(0,90,'VVIX<90'),(90,100,'VVIX 90-100'),(100,110,'VVIX 100-110'),(110,999,'VVIX>110')]:
    s=df[(df['VVIX_prev']>=lo)&(df['VVIX_prev']<hi)]
    if len(s)<15: print(f"  {lab:16s} n={len(s)} thin"); continue
    b=block_boot(s['ror'].values,s['date'].values)
    print(f"  {lab:16s} n={len(s):3d} win={np.mean(s['ror']>0):4.0%} RoR={s['ror'].mean():+.4f} "
          f"CI[{np.percentile(b,2.5):+.3f},{np.percentile(b,97.5):+.3f}]")

print("\n"+"="*100)
print("COMBO: is there ANY 2-way regime cell that is reliably negative? (the real stand-down search)")
print("="*100)
combos={
 'OPEX & em>0.7%': (df['is_opex']==1)&(df['em_pct']>0.007),
 'calm VIX<15 & contango': (df['VIX_prev']<15)&(df['slope9d30d_prev']<0.95),
 'post>2% & gap same-dir': (df['prior_absret']>0.02)&(np.sign(df['gap'])==np.sign(df['prior_ret'])),
 'Friday & OPEX': (df['dow']==4)&(df['is_opex']==1),
 'high VVIX>105 & posGEX': (df['VVIX_prev']>105)&(df['gex_sign']>0),
 'em<0.4% & Mon (cheapest)': (df['em_pct']<0.004)&(df['dow']==0),
}
for lab,mask in combos.items():
    s=df[mask]
    if len(s)<12: print(f"  {lab:32s} n={len(s)} thin"); continue
    b=block_boot(s['ror'].values,s['date'].values)
    flag='  <== NEG CI' if np.percentile(b,97.5)<0 else ''
    print(f"  {lab:32s} n={len(s):3d} win={np.mean(s['ror']>0):4.0%} RoR={s['ror'].mean():+.4f} "
          f"CI[{np.percentile(b,2.5):+.3f},{np.percentile(b,97.5):+.3f}]{flag}")
