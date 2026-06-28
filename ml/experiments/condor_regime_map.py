# [calibration-regime-scientist 2026-06-22] Map condor RoR to 09:45-knowable regime, find stand-down signals.
"""Conditions condor return-on-risk (RoR) on each regime feature for SPY+QQQ 2025-2026.
A stand-down signal is VALUABLE only if the skipped bucket's mean RoR is significantly < 0
(or so low it loses to just trading) AND the bucket is big enough to matter -- i.e. it beats
the FORGONE PREMIUM (the mean RoR you give up by skipping). Day-block bootstrap CIs (cluster by date).
"""
import numpy as np, pandas as pd, os
CACHE='ml/experiments/.cache'
df=pd.read_parquet(f'{CACHE}/condor_regime_audit.parquet')
df=df[df['date']>=pd.Timestamp('2025-01-01')].copy()  # 2025-2026 focus
print(f"2025-2026: {len(df)} condor-days, {df['date'].nunique()} unique dates")
print(f"OVERALL: mean RoR {df['ror'].mean():+.4f}  win {np.mean(df['ror']>0):.1%}  "
      f"worst {df['ror'].min():+.2f}  CVaR5 {df['ror'][df['ror']<=df['ror'].quantile(.05)].mean():+.3f}\n")

def block_boot(vals, dates, reps=2000, seed=1):
    rng=np.random.default_rng(seed)
    d=pd.DataFrame({'v':vals,'d':pd.to_datetime(dates)})
    groups=[g['v'].values for _,g in d.groupby('d')]
    n=len(groups); out=np.empty(reps)
    for i in range(reps):
        idx=rng.integers(0,n,n)
        out[i]=np.concatenate([groups[j] for j in idx]).mean()
    return np.percentile(out,2.5),np.percentile(out,97.5)

def bucket(name, mask):
    sub=df[mask]; rest=df[~mask]
    if len(sub)<15:
        print(f"  {name:38s} n={len(sub):3d}  (thin)"); return
    lo,hi=block_boot(sub['ror'].values, sub['date'].values)
    # forgone premium = mean RoR of the bucket you'd skip; stand-down adds value only if skipping
    # raises overall mean. delta = (mean of rest) - (overall mean) per traded day, scaled.
    overall=df['ror'].mean()
    flag=''
    if hi<0: flag='  <== SIGNIF NEGATIVE (stand-down candidate)'
    elif sub['ror'].mean()<rest['ror'].mean()-0.05 and lo<0.02: flag='  <- weak bucket'
    print(f"  {name:38s} n={len(sub):3d} win={np.mean(sub['ror']>0):4.0%} "
          f"RoR={sub['ror'].mean():+.4f} CI[{lo:+.3f},{hi:+.3f}] worst={sub['ror'].min():+.2f}{flag}")

print("="*100)
print("VIX LEVEL (prior close)  -- selling into fear is the edge; do calm days underperform?")
print("="*100)
for lo,hi,lab in [(0,15,'VIX<15 calm'),(15,17,'VIX 15-17'),(17,20,'VIX 17-20'),(20,25,'VIX 20-25'),(25,99,'VIX>25 crisis')]:
    bucket(f'{lab}', (df['VIX_prev']>=lo)&(df['VIX_prev']<hi))

print("\n"+"="*100); print("VIX TERM STRUCTURE (slope_9d_30d; >1 = backwardation = front-month fear)")
print("="*100)
bucket('backwardation (slope9d30d>1.0)', df['slope9d30d_prev']>1.0)
bucket('steep backwardation (>1.05)', df['slope9d30d_prev']>1.05)
bucket('contango (slope<0.95)', df['slope9d30d_prev']<0.95)

print("\n"+"="*100); print("GEX SIGN (prior-day dealer gamma)")
print("="*100)
bucket('positive GEX (calm/mean-revert)', df['gex_sign']>0)
bucket('negative GEX (trend/unstable)', df['gex_sign']<0)

print("\n"+"="*100); print("DAY-OF-WEEK")
print("="*100)
for d,lab in [(0,'Monday'),(1,'Tuesday'),(2,'Wednesday'),(3,'Thursday'),(4,'Friday')]:
    bucket(lab, df['dow']==d)

print("\n"+"="*100); print("CALENDAR: OPEX / quad-witch")
print("="*100)
bucket('OPEX day', df['is_opex']==1)
bucket('quad-witch', df['is_qw']==1)
bucket('non-OPEX', df['is_opex']==0)

print("\n"+"="*100); print("DAY-AFTER-BIG-MOVE (prior |ret|) and GAP at 09:45")
print("="*100)
bucket('post >1.0% move', df['prior_absret']>0.010)
bucket('post >1.5% move', df['prior_absret']>0.015)
bucket('post >2.0% move', df['prior_absret']>0.020)
bucket('big GAP at open >0.5%', df['gap'].abs()>0.005)
bucket('big GAP at open >0.8%', df['gap'].abs()>0.008)
bucket('big GAP DOWN >0.5%', df['gap']<-0.005)

print("\n"+"="*100); print("PRICED EXPECTED MOVE (09:45 ATM straddle %) -- is a RICH em a warning or a paycheck?")
print("="*100)
for lo,hi,lab in [(0,.004,'em<0.4% (cheap/calm)'),(.004,.006,'em 0.4-0.6%'),(.006,.009,'em 0.6-0.9%'),(.009,9,'em>0.9% (rich/feared)')]:
    bucket(lab, (df['em_pct']>=lo)&(df['em_pct']<hi))
