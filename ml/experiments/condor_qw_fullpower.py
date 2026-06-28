# [calibration-regime-scientist 2026-06-22] Quad-witch stand-down: full 2022-2026 power + breach direction.
import numpy as np, pandas as pd
CACHE='ml/experiments/.cache'
df=pd.read_parquet(f'{CACHE}/condor_regime_audit_full.parquet')
print(f"FULL window {df['date'].min().date()}..{df['date'].max().date()} n={len(df)} ({df['date'].nunique()} dates)\n")

def block_boot(vals,dates,reps=5000,seed=4):
    rng=np.random.default_rng(seed)
    d=pd.DataFrame({'v':vals,'d':pd.to_datetime(dates)})
    groups=[g['v'].values for _,g in d.groupby('d')]; n=len(groups); out=np.empty(reps)
    for i in range(reps):
        idx=rng.integers(0,n,n); out[i]=np.concatenate([groups[j] for j in idx]).mean()
    return out

base=df['ror'].mean()
print(f"BASELINE (all): RoR {base:+.4f}, win {np.mean(df['ror']>0):.0%}\n")
print("="*92)
print("QUAD-WITCH vs MONTHLY-OPEX vs NON-OPEX -- full power")
print("="*92)
for lab,mask in [('quad-witch',df['is_qw']==1),('monthly OPEX (non-QW)',(df['is_opex']==1)&(df['is_qw']==0)),
                 ('non-OPEX',df['is_opex']==0)]:
    s=df[mask]; b=block_boot(s['ror'].values,s['date'].values)
    print(f"  {lab:22s} n={len(s):3d} ({s['date'].nunique()}d) win={np.mean(s['ror']>0):.0%} "
          f"RoR={s['ror'].mean():+.4f} CI[{np.percentile(b,2.5):+.3f},{np.percentile(b,97.5):+.3f}] "
          f"worst={s['ror'].min():+.2f}")

print("\nQUAD-WITCH per-event (mean across SPY+QQQ):")
qw=df[df['is_qw']==1]; qwd=qw.groupby('date')['ror'].mean()
print(qwd.to_string()); print(f"  {np.mean(qwd<0):.0%} of {len(qwd)} QW events net-losing")

print("\n"+"="*92)
print("STAND-DOWN VALUE vs M2-style random-drop control (full window)")
print("="*92)
def eval_rule(name,skip_mask):
    kept=df[~skip_mask]; k=int(skip_mask.sum()); new=kept['ror'].mean(); delta=new-base
    rng=np.random.default_rng(11); reps=3000; vals=df['ror'].values; n=len(vals); nulls=np.empty(reps)
    for i in range(reps):
        idx=rng.choice(n,n-k,replace=False); nulls[i]=vals[idx].mean()-base
    p=np.mean(nulls>=delta)
    print(f"  {name:24s} skip {k:3d}d (skip-RoR {df[skip_mask]['ror'].mean():+.3f}) Δ{delta:+.4f} "
          f"p(random>=Δ)={p:.3f} {'BEATS random' if p<0.05 else 'NOT better than random'}")
eval_rule('skip quad-witch',df['is_qw']==1)
eval_rule('skip ALL OPEX',df['is_opex']==1)

print("\n"+"="*92)
print("BREACH DIRECTION on quad-witch (which side blows up? tells the mechanism)")
print("="*92)
print(f"  QW put-breach rate (close < short put): {qw['breach_put'].mean():.0%}")
print(f"  QW call-breach rate (close > short call): {qw['breach_call'].mean():.0%}")
print(f"  non-OPEX put-breach: {df[df.is_opex==0]['breach_put'].mean():.0%}  call-breach: {df[df.is_opex==0]['breach_call'].mean():.0%}")
print(f"  QW mean intraday move {qw['intraday_move'].mean():.3%} vs non-OPEX {df[df.is_opex==0]['intraday_move'].mean():.3%}")
print(f"  QW mean priced em      {qw['em_pct'].mean():.3%} vs non-OPEX {df[df.is_opex==0]['em_pct'].mean():.3%}")
print("  => if QW realized move >> em, the market UNDER-prices the witching-day move = a real, un-priced tell.")
