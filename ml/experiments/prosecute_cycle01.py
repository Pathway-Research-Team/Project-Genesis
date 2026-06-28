# [edge-prosecutor 2026-06-16] Falsification controls for the Cycle-01 dollar edge
# Reason: run the 3 mandatory M2-killing controls + power + error-correlation on SOURCED directional/move data
# Revisit: re-run the DOLLAR layer once a real options chain lands (proxy IV is unsourced; not prosecuted here)
#
# HONESTY: the dollar PnL upstream is PROXY-IV (unsourced). I prosecute the layers that ARE sourced:
#   directional sign-accuracy + the realized |move| distribution (calib_movesize_cycle01.json, holdout 2026-01-01..06-10).
#   All controls mirror the gate: extreme >=0.75/<=0.25, day-clustered, bootstrap 1000 iters seed 42, CI95-low.
import json, numpy as np

J='/Users/caylanwilcox/code/Project-Genesis/ml/experiments/artifacts/calib_movesize_cycle01.json'
d=json.load(open(J))
SEED=42; ITERS=1000; HI=0.75; LO=0.25
rng_master=np.random.default_rng(SEED)

def boot_ci(correct, iters=ITERS, seed=SEED):
    if len(correct)==0: return (None,None)
    rng=np.random.default_rng(seed)
    idx=rng.integers(0,len(correct),size=(iters,len(correct)))
    accs=correct[idx].mean(axis=1)
    return tuple(np.percentile(accs,[2.5,97.5]))

def bucket(t,s):
    r=d[t][s]
    days=np.array([x['day'] for x in r])
    probs=np.array([x['prob'] for x in r]); labels=np.array([x['label'] for x in r])
    moves=np.array([x['abs_move'] for x in r])
    return days,probs,labels,moves

UNITS=[(t,s) for t in ['SPY','QQQ','IWM'] for s in ['early','late']]

print("="*92)
print("(A) POWER ANALYSIS — can ~110-day holdout distinguish 80% from 70% in a 30-day bucket?")
print("="*92)
# one-sided test of H0: p=0.70 vs observed; min n for 80% to be sig > 70% at alpha=.05 power=.8
# normal approx: n >= (z_a*sqrt(p0 q0)+z_b*sqrt(p1 q1))^2/(p1-p0)^2
from math import sqrt
za,zb=1.645,0.84
def min_n(p0,p1):
    return ((za*sqrt(p0*(1-p0))+zb*sqrt(p1*(1-p1)))**2)/((p1-p0)**2)
print(f"  distinguish 80% from 70%: need n>={min_n(.70,.80):.0f} extreme days (one-sided a=.05 power=.8)")
print(f"  distinguish 85% from 70%: need n>={min_n(.70,.85):.0f}")
print(f"  distinguish 80% from 75%: need n>={min_n(.75,.80):.0f}")
print("  => a 30-day bucket CANNOT separate 80% from 70%; even ~100-day late buckets are marginal for 80 vs 70.")
print("  => DOLLAR win-rate (noisier than sign) needs MORE n than directional; power is the binding constraint.")

print("\n"+"="*92)
print("(B) DIRECTIONAL BASELINE per unit (sourced) — mirrors the gate")
print("="*92)
base={}
print(f"{'unit':11} {'pop':4} {'acc':6} {'CI95low':7} {'CI95high':8}")
for t,s in UNITS:
    days,probs,labels,moves=bucket(t,s)
    em=(probs>=HI)|(probs<=LO)
    pr=(probs[em]>=0.5).astype(int); la=labels[em]
    corr=(pr==la).astype(int)
    acc=corr.mean(); lo,hi=boot_ci(corr)
    base[(t,s)]=dict(pop=int(em.sum()),acc=acc,ci_low=lo,ci_high=hi,em=em,corr=corr,days=days,probs=probs,labels=labels,moves=moves)
    print(f"{t}-{s:6} {int(em.sum()):4d} {acc:6.3f} {lo:7.3f} {hi:8.3f}")

print("\n"+"="*92)
print("(C) CONTROL 1 — PLAIN HIGHER-CUTOFF (no plumbing). Does raising 0.75 do what calibration claims?")
print("    M2 died because a dumb cutoff matched/beat it. Dollar edge must beat this too.")
print("="*92)
print(f"{'unit':11}  cutoff-> {'0.75':>13} {'0.80':>13} {'0.85':>13} {'0.90':>13}")
for t,s in UNITS:
    b=base[(t,s)]; probs=b['probs']; labels=b['labels']
    cells=[]
    for c in [0.75,0.80,0.85,0.90]:
        em=(probs>=c)|(probs<=(1-c))
        if em.sum()==0: cells.append("  --/0  "); continue
        pr=(probs[em]>=0.5).astype(int); la=labels[em]; corr=(pr==la).astype(int)
        cells.append(f"{corr.mean():.3f}/{int(em.sum()):3d}")
    print(f"{t}-{s:6}          {cells[0]:>13} {cells[1]:>13} {cells[2]:>13} {cells[3]:>13}")
print("  READ: if raising the cutoff lifts acc toward the dollar target at acceptable pop, the 'edge'")
print("        is just selectivity, not a real dollar mechanism (M2 lesson). This is the dominance bar.")

print("\n"+"="*92)
print("(D) CONTROL 2 — REGIME-BLIND RANDOM-DROP NULL. Drop k random extreme days; does the surviving")
print("    set's acc land inside the proposed selective set's band? If yes, selection added nothing.")
print("="*92)
# Calibration claims it GROWS population. The honest null: take the 0.75 extreme set, randomly drop down to
# the size of the higher-conviction (0.85) set; compare acc distribution to the 0.85-cutoff acc.
print(f"{'unit':11} {'cut0.85 acc/n':14} {'rand-drop-to-n mean[2.5,97.5]':32} {'0.85 inside null band?':22}")
for t,s in UNITS:
    b=base[(t,s)]; probs=b['probs']; labels=b['labels']
    em75=(probs>=0.75)|(probs<=0.25)
    em85=(probs>=0.85)|(probs<=0.15)
    if em85.sum()<5 or em75.sum()<=em85.sum():
        print(f"{t}-{s:6} insufficient separation"); continue
    pr=(probs[em75]>=0.5).astype(int); la=labels[em75]; corr75=(pr==la).astype(int)
    pr8=(probs[em85]>=0.5).astype(int); la8=labels[em85]; acc85=(pr8==la8).mean(); n85=int(em85.sum())
    rng=np.random.default_rng(SEED)
    nulls=[]
    for _ in range(2000):
        sel=rng.choice(len(corr75),size=n85,replace=False)
        nulls.append(corr75[sel].mean())
    lo,hi=np.percentile(nulls,[2.5,97.5])
    inside = lo<=acc85<=hi
    print(f"{t}-{s:6} {acc85:.3f}/{n85:<8d} {np.mean(nulls):.3f} [{lo:.3f},{hi:.3f}]        {'YES (no edge)' if inside else 'NO'}")

print("\n"+"="*92)
print("(E) CONTROL 3 — SPY-AUTOCORRELATION DOMINANCE. Does a dumb same-as-yesterday / drift rule")
print("    reproduce the directional hit-rate the dollar edge rides on?")
print("="*92)
# baseline naive predictors on the extreme days: (1) always-UP (base rate), (2) yesterday's sign persists.
for t,s in UNITS:
    b=base[(t,s)]; probs=b['probs']; labels=b['labels']; days=b['days']; moves=b['moves']
    em=(probs>=HI)|(probs<=LO)
    la=labels[em]
    base_rate=max(la.mean(),1-la.mean())  # majority-class accuracy
    # yesterday-sign persistence: need signed move of prior day. reconstruct signed move from move_pct sign.
    signed=np.sign(np.array([x['move_pct'] for x in d[t][s]]))
    # predict today's label (up=1) = (prior signed >0). align on extreme days
    idx_em=np.where(em)[0]
    persist_correct=[]
    for i in idx_em:
        if i==0: continue
        pred_up = 1 if signed[i-1]>0 else 0
        persist_correct.append(1 if pred_up==labels[i] else 0)
    pc=np.mean(persist_correct) if persist_correct else float('nan')
    model_acc=b['acc']
    print(f"{t}-{s:6}  model_acc={model_acc:.3f}  majority-class={base_rate:.3f}  yday-persist={pc:.3f}  edge_over_dumb={model_acc-max(base_rate,pc):+.3f}")
print("  READ: if model_acc only marginally beats majority/persistence, the 'dollar edge' is mostly")
print("        autocorrelation/drift already free to anyone — not a fundable model edge.")

print("\n"+"="*92)
print("(F) CROSS-ASSET / CROSS-BUCKET ERROR CORRELATION — are the 6 buckets one stacked bet?")
print("    Gate scores each bucket independently; portfolio fires them together. Correlated ERRORS")
print("    mean the real independent-sample count << sum of bucket pops -> CIs are too tight.")
print("="*92)
# Build per-day error vector (1=wrong) for each unit on its extreme days, aligned by date; corr of errors.
err_by_unit={}
for t,s in UNITS:
    b=base[(t,s)]; probs=b['probs']; labels=b['labels']; days=b['days']
    em=(probs>=HI)|(probs<=LO)
    pr=(probs>=0.5).astype(int)
    wrong = (pr!=labels).astype(float)
    m={}
    for i,day in enumerate(days):
        if em[i]: m[day]=wrong[i]
    err_by_unit[(t,s)]=m
# pairwise error correlation on shared extreme days
names=[f"{t}-{s}" for t,s in UNITS]
print("  Pairwise WRONG-day correlation (phi) on co-extreme days (n shared):")
for i in range(len(UNITS)):
    for j in range(i+1,len(UNITS)):
        a=err_by_unit[UNITS[i]]; bb=err_by_unit[UNITS[j]]
        shared=[k for k in a if k in bb]
        if len(shared)<10: continue
        x=np.array([a[k] for k in shared]); y=np.array([bb[k] for k in shared])
        if x.std()==0 or y.std()==0:
            corr=float('nan')
        else:
            corr=np.corrcoef(x,y)[0,1]
        co_wrong=int(((x==1)&(y==1)).sum())
        print(f"    {names[i]:10} x {names[j]:10}  n_shared={len(shared):3d}  err_corr={corr:+.3f}  both_wrong_days={co_wrong}")
# count days where 2+ of the LATE buckets are simultaneously wrong (shared-shock)
late=[('SPY','late'),('QQQ','late'),('IWM','late')]
alldays=set()
for u in late: alldays|=set(err_by_unit[u].keys())
multi_wrong=0; total_cluster=0
for day in alldays:
    vals=[err_by_unit[u].get(day) for u in late]
    fired=[v for v in vals if v is not None]
    if len(fired)>=2:
        total_cluster+=1
        if sum(fired)>=2: multi_wrong+=1
print(f"  LATE-bucket shared-shock: {multi_wrong} days with >=2 late buckets BOTH wrong, of {total_cluster} multi-fire days")

print("\n"+"="*92)
print("(G) REGIME SUB-WINDOW FRAGILITY — split holdout into halves; does acc hold or is it a sub-period artifact?")
print("="*92)
print(f"{'unit':11} {'H1 acc/n (Jan-Mar)':20} {'H2 acc/n (Apr-Jun)':20} {'delta':8}")
for t,s in UNITS:
    b=base[(t,s)]; probs=b['probs']; labels=b['labels']; days=b['days']
    em=(probs>=HI)|(probs<=LO)
    pr=(probs>=0.5).astype(int); corr=(pr==labels).astype(int)
    h1=[corr[i] for i in range(len(days)) if em[i] and days[i]<'2026-03-21']
    h2=[corr[i] for i in range(len(days)) if em[i] and days[i]>='2026-03-21']
    a1=np.mean(h1) if h1 else float('nan'); a2=np.mean(h2) if h2 else float('nan')
    print(f"{t}-{s:6} {a1:.3f}/{len(h1):<14d} {a2:.3f}/{len(h2):<14d} {a2-a1:+.3f}")

print("\n"+"="*92)
print("(H) DIRECTIONAL->DOLLAR DEFLATION — re-score 'win' as |move| clearing a breakeven B (sourced moves).")
print("    Does ANY bucket still clear 0.80 when small-but-correct calls count as LOSSES? (proxy-free B sweep)")
print("="*92)
print(f"{'unit':11} dir_acc  $win@B=0.15% / 0.25% / 0.35% / 0.45%  (B=breakeven underlying move)")
for t,s in UNITS:
    r=d[t][s]
    probs=np.array([x['prob'] for x in r]); labels=np.array([x['label'] for x in r])
    moves=np.array([x['abs_move'] for x in r])
    em=(probs>=HI)|(probs<=LO)
    pr=(probs[em]>=0.5).astype(int); la=labels[em]; mv=moves[em]
    correct=(pr==la)
    diracc=correct.mean()
    cells=[]
    for B in [0.0015,0.0025,0.0035,0.0045]:
        # dollar-win = correct AND move clears B (small-but-right = scratch/loss after premium)
        win=(correct & (mv>=B))
        cells.append(f"{win.mean():.3f}")
    print(f"{t}-{s:6} {diracc:.3f}    {cells[0]} / {cells[1]} / {cells[2]} / {cells[3]}")
print("  READ: as B rises (real premium), dollar-win collapses below 0.80 fast. This is the magnitude-blind")
print("        gap quantified WITHOUT any unsourced IV: even a tiny 0.25% breakeven knocks most buckets out.")
