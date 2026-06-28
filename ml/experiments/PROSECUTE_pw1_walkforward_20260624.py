# [edge-prosecutor 2026-06-24] PW1 part 6-7: purged per-year walk-forward (no gate tuning) + per-year sign +
#   multiple-testing deflation for the swept gate. Disposable; reads only .cache.
import os, glob, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
WIDTH=5.0; FEE=0.02; OTM=0.003
exec(open(os.path.join(HERE,'PROSECUTE_pw1_gated_vrp_20260624.py')).read().split("WF=wf_probs()")[0])  # reuse fns
WF=wf_probs()

print("="*90); print("PART 6 — PER-YEAR SIGN at FIXED 0.65 gate (no per-year tuning), honest 09:45 anchor"); print("="*90)
for tk in ['QQQ','IWM','SPY']:
    tr=build_trades(tk,'spot0945'); p=WF[WF['ticker']==tk][['daykey','prob']].drop_duplicates('daykey')
    m=tr.merge(p,left_on='day',right_on='daykey',how='inner')
    m['year']=(m['day']//10000)
    g=m[m['prob']>=0.65]
    line=[]
    for y in sorted(m['year'].unique()):
        sub=g[g['year']==y]
        line.append(f"{y}:{sub['pnl'].mean():+.3f}(n{len(sub)})")
    print(f"  {tk} gate0.65 per-year: "+"  ".join(line))

print("\n"+"="*90); print("PART 7 — MULTIPLE-TESTING DEFLATION (gate swept over {.50,.55,.60,.65,.70,.75})"); print("="*90)
# Deflated: the best gate is selected from 6 candidates x 3 tickers = 18 looks. Apply a permutation FWER:
# shuffle the prob<->pnl pairing within ticker, recompute best-gate exp, build the max-stat null.
gates=[0.50,0.55,0.60,0.65,0.70,0.75]
for tk in ['QQQ','IWM','SPY']:
    tr=build_trades(tk,'spot0945'); p=WF[WF['ticker']==tk][['daykey','prob']].drop_duplicates('daykey')
    m=tr.merge(p,left_on='day',right_on='daykey',how='inner').reset_index(drop=True)
    # observed best-gate exp (require n>=30)
    obs={}
    for gt in gates:
        s=m[m['prob']>=gt]
        if len(s)>=30: obs[gt]=s['pnl'].mean()
    best_gt=max(obs,key=obs.get); best_exp=obs[best_gt]
    # permutation null: shuffle prob labels, recompute MAX exp over gates -> family-wise
    rng=np.random.default_rng(3); iters=2000; maxnull=np.empty(iters)
    pnl=m['pnl'].values; prob=m['prob'].values
    for i in range(iters):
        pr=rng.permutation(prob); best=-9
        for gt in gates:
            sel=pnl[pr>=gt]
            if len(sel)>=30: best=max(best,sel.mean())
        maxnull[i]=best
    p_fwer=(maxnull>=best_exp).mean()
    print(f"  {tk}: best gate={best_gt} exp={best_exp:+.4f}  FWER-permutation p={p_fwer:.4f}  (null max mean={maxnull.mean():+.4f})")
