# [calibration-regime-scientist 2026-06-22] Falsify candidate stand-down rules vs M2-style controls.
# Controls: (A) regime-blind random-drop of equal count (does the rule beat dropping random days?)
#           (B) the cheap baseline = just trade everything (foregone-premium bar).
import numpy as np, pandas as pd
CACHE='ml/experiments/.cache'
df=pd.read_parquet(f'{CACHE}/condor_regime_audit.parquet')
df=df[df['date']>=pd.Timestamp('2025-01-01')].copy().reset_index(drop=True)
base=df['ror'].mean()
print(f"BASELINE (trade everything): mean RoR {base:+.4f}, n={len(df)}, win {np.mean(df['ror']>0):.0%}\n")

def eval_rule(name, skip_mask):
    kept=df[~skip_mask]; skipped=df[skip_mask]
    if skip_mask.sum()==0:
        print(f"  {name}: skips 0 days"); return
    new_mean=kept['ror'].mean()
    # value of the rule = improvement in mean RoR per TRADED day from removing the skipped bucket
    delta=new_mean-base
    # CONTROL A: random-drop the same number of days, 2000x -> null distribution of delta
    rng=np.random.default_rng(7); k=int(skip_mask.sum()); reps=2000; nulls=np.empty(reps)
    vals=df['ror'].values; n=len(vals)
    for i in range(reps):
        idx=rng.choice(n,n-k,replace=False); nulls[i]=vals[idx].mean()-base
    p_random=np.mean(nulls>=delta)  # prob a random drop does at least as well
    skip_mean=skipped['ror'].mean()
    print(f"  {name:34s} skip {k:3d}d (skip-RoR {skip_mean:+.3f}) -> kept-RoR {new_mean:+.4f} "
          f"(Δ{delta:+.4f})  p(random-drop>=Δ)={p_random:.3f}  {'BEATS random' if p_random<0.05 else 'no better than random'}")

print("CANDIDATE STAND-DOWN RULES (must beat BOTH controls to be real):")
eval_rule('skip OPEX days', df['is_opex']==1)
eval_rule('skip quad-witch only', df['is_qw']==1)
eval_rule('skip VIX<15 (calm/thin premium)', df['VIX_prev']<15)
eval_rule('skip em<0.4% (cheapest premium)', df['em_pct']<0.004)
eval_rule('skip post >2% move', df['prior_absret']>0.020)
eval_rule('skip Friday', df['dow']==4)
eval_rule('skip VVIX>110', df['VVIX_prev']>110)
eval_rule('skip high-VVIX>105 & posGEX', (df['VVIX_prev']>105)&(df['gex_sign']>0))

print("\nNOTE: a NEGATIVE Δ means the skipped bucket was PROFITABLE -> the rule HURTS (you skipped paychecks).")
print("A rule is a real stand-down ONLY if Δ>0 AND p(random)<0.05 AND it's not just 'skip the calm cheap days'.")

print("\n"+"="*100)
print("CONTROL B test for the calm/cheap leads (the only +Δ candidates): is dropping calm days better")
print("than the cheaper baseline of just SIZING DOWN on calm days (keep the small premium)?")
print("="*100)
# total dollars: trading calm days adds small + premium. Skipping forgoes it. Quantify $ left on table.
for lab,mask in [('VIX<15',df['VIX_prev']<15),('em<0.4%',df['em_pct']<0.004)]:
    s=df[mask]
    print(f"  skip {lab}: forgoes {len(s)} days x mean RoR {s['ror'].mean():+.3f} = {len(s)*s['ror'].mean():+.1f} "
          f"units of premium ({s['ror'].mean()>0 and 'POSITIVE -> skipping leaves money on the table' or 'negative'})")
