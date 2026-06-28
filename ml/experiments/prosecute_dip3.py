# [edge-prosecutor 2026-06-16] Part 3: multiple-testing deflation + purged/embargoed walk-forward.
import os, sys, itertools
import numpy as np
import pandas as pd
from scipy.stats import binomtest, norm
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'confluence'))
import engine as E

COMBO=['c>sma200','z<-2']
data=E.load_all()
rng=np.random.default_rng(11)

def arrays(tp=0.5,sl=2.0,H=10):
    nets,wins,dates,tks=[],[],[],[]
    for tk in E.TICKERS:
        df,ind=data[tk]
        net,win=E.label_forward(df,'long',tp,sl,H)
        v=~np.isnan(net);dt=pd.to_datetime(df.index)
        P=E.build_predicates(ind,df);m=np.ones(len(df),bool)
        for cc in COMBO:m&=np.asarray(P[cc]).astype(bool)
        sel=v&m
        nets.append(net[sel]);wins.append((net[sel]>0).astype(float));dates.append(dt[sel]);tks.append(np.array([tk]*sel.sum()))
    return np.concatenate(nets),np.concatenate(wins),np.concatenate([d.values for d in dates]),np.concatenate(tks)

snet,swin,sdate,stk=arrays(); sdt=pd.to_datetime(sdate)

# ============ ATTACK 2: MULTIPLE-TESTING DEFLATION ============
print("="*78); print("ATTACK 2: MULTIPLE-TESTING / SELECTION-BIAS DEFLATION"); print("="*78)
# Count the search space actually run: run_search has 12 bracket CONFIGS; predicates ~ build_predicates count
df0,ind0=data['SPY']; P0=E.build_predicates(ind0,df0); npred=len(P0)
# keep filter prunes by firing>=80 but upper bound on combos searched:
L1=npred; L2=npred*(npred-1)//2; n_brackets_search=12; n_brackets_wf=8
print(f"  predicates={npred}  L1={L1} L2={L2}  ~L3(beam) >> L2")
approx_combos=(L1+L2)*n_brackets_search
print(f"  approx combos x brackets searched (L1+L2 only) ~ {approx_combos:,} (L3 beam adds thousands more)")

# False-survivor count under null: a combo 'survives' if all 4 folds >=78% win AND test>=80%.
# Under the bracket null (base win 79.8%), P(a single random combo passes the 4-fold >=78% gate)?
# Simulate: draw combos of the same firing freq from the null win distribution.
# Use the bracket base outcomes pooled as the null population.
base_wins=[]
for tk in E.TICKERS:
    df,ind=data[tk]; net,win=E.label_forward(df,'long',0.5,2.0,10); v=~np.isnan(net)
    base_wins.append((net[v]>0).astype(float))
base=np.concatenate(base_wins); base_p=base.mean()
print(f"  bracket base win rate (null) = {base_p:.3f}")
# P(a random size-150 train sample AND 4 folds each >=78%): approximate fold n from real folds
fold_ns=[160,85,57,60]  # from artifact
def p_pass_one(reps=20000):
    cnt=0
    for _ in range(reps):
        ok=True
        for fn in fold_ns:
            w=rng.binomial(fn,base_p)/fn
            if w<0.78: ok=False;break
        if ok: cnt+=1
    return cnt/reps
p1=p_pass_one()
print(f"  P(one null combo passes all 4 folds >=78%) = {p1:.4f}")
exp_false=p1*approx_combos
print(f"  EXPECTED false survivors under null across search = {exp_false:,.0f}")
print(f"  -> the search WILL manufacture many 'all-fold>=78%' survivors by chance alone.")

# Deflate the headline: is 88.3% beyond what the LUCKIEST of N draws would show?
# max of N binomial(427, 0.798) win rates:
N_eff_tests=max(int(exp_false),1)  # # of effectively-independent passing combos ~ family size
maxwins=[]
for _ in range(5000):
    draws=rng.binomial(427,base_p,size=max(int(approx_combos/50),100))/427  # thin to indep-ish
    maxwins.append(draws.max())
maxwins=np.array(maxwins)
print(f"  under null, expected MAX win-rate among ~{int(approx_combos/50)} quasi-indep combos = "
      f"{maxwins.mean():.1%}  (p99={np.percentile(maxwins,99):.1%})")
print(f"  signal 88.3% vs null-max {maxwins.mean():.1%}: signal {'EXCEEDS' if 0.883>maxwins.mean() else 'WITHIN'} the selection-luck ceiling")
# Bonferroni on the lift z
se=np.sqrt(base_p*(1-base_p)/427); z_lift=(0.883-base_p)/se
from scipy.stats import norm as N2
p_raw=1-N2.cdf(z_lift)
p_bonf=min(1, p_raw*approx_combos)
print(f"  lift z={z_lift:.2f}  raw p={p_raw:.2e}  Bonferroni(xcombos) p={p_bonf:.4f}  "
      f"-> {'SURVIVES' if p_bonf<0.05 else 'DIES'} family-wise correction")

# ============ ATTACK 4: PURGED + EMBARGOED WALK-FORWARD ============
print("\n"+"="*78); print("ATTACK 4: PURGED+EMBARGOED WALK-FORWARD (purge>=H=10d, embargo 5d)"); print("="*78)
# Anchored expanding WF: train on [start, cut-embargo], purge horizon, test forward block.
# Here the signal has no fitted params, so 'walk-forward' = out-of-sample stability with a purge gap
# removing trades whose label window straddles a fold boundary.
order=np.argsort(sdt.values); snet_o=snet[order]; swin_o=swin[order]; sdt_o=sdt.values[order]
folds=[('2011-2016','2011-01-01','2016-12-31'),('2017-2020','2017-01-01','2020-12-31'),
       ('2021-2023','2021-01-01','2023-12-31'),('2024-2025','2024-01-01','2025-12-31'),
       ('2026-OOS','2026-01-01','2026-06-10')]
purge=pd.Timedelta(days=21)  # 10 trading days ~ 14-21 cal days; use 21 to be safe
print("  Each fold drops trades whose 10-day label window crosses into the next fold (purge):")
for lab,a,b in folds:
    a=pd.Timestamp(a);b=pd.Timestamp(b)
    m=(pd.to_datetime(sdt_o)>=a)&(pd.to_datetime(sdt_o)<=b-purge)  # embargo last 21d of fold
    if m.sum()==0: print(f"    {lab}: n=0"); continue
    w=swin_o[m].mean(); e=snet_o[m].mean()
    lo=binomtest(int(swin_o[m].sum()),int(m.sum())).proportion_ci()[0]
    print(f"    {lab:10s} purged n={m.sum():3d} win={w:.1%} (95%lo={lo:.1%}) exp={e*100:+.3f}%")
# does the edge survive a purge that removes overlapping cross-boundary trades? compare to unpurged
m_all=np.ones(len(snet_o),bool)
print(f"  unpurged pooled: win={swin_o.mean():.1%} exp={snet_o.mean()*100:+.3f}%")

# ============ DEFLATED expectancy view ============
print("\n"+"="*78); print("FRAMING CHECK: win-rate vs expectancy honesty"); print("="*78)
print(f"  win-rate lift over bracket base: +{(0.883-base_p)*100:.1f} pts (headline)")
print(f"  expectancy lift: signal +{snet.mean()*100:.3f}% vs base +{0.071:.3f}% (from null) "
      f"= +{(snet.mean()-0.00071)*100:.3f}%/trade")
print(f"  the EDGE in dollar terms is ~+0.28%/trade above doing the SAME bracket on random days.")
