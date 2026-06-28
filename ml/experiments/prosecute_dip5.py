# [edge-prosecutor 2026-06-16] Part 5: out-of-universe robustness (anti-overfit) + 2026 gate-power.
import os, sys
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'confluence'))
import engine as E, indicators as IND
from scipy.stats import binomtest

# out-of-universe tickers (never in the search/selection)
OOU=['DIA','MDY','XLK','XLF','EEM']
def eval_tk(tk):
    df=E._trim_to_contiguous(E.fetch_daily(tk)); ind=IND.compute(df)
    net,win=E.label_forward(df,'long',0.5,2.0,10)
    P=E.build_predicates(ind,df); m=(np.asarray(P['c>sma200']).astype(bool))&(np.asarray(P['z<-2']).astype(bool))
    v=(~np.isnan(net))&m
    # base
    vb=~np.isnan(net); base=(net[vb]>0).mean()
    return len(net[v]),(net[v]>0).mean(),net[v].mean(),base
print("="*78); print("OUT-OF-UNIVERSE (tickers NEVER in search) — overfit tell-tale"); print("="*78)
lifts=[]
for tk in OOU:
    n,w,e,b=eval_tk(tk); lifts.append(w-b)
    print(f"  {tk}: n={n:3d} win={w:.1%} exp={e*100:+.3f}% base={b:.1%} lift={(w-b)*100:+.1f}pt")
print(f"  mean OOU lift = {np.mean(lifts)*100:+.1f}pt over {len(OOU)} unseen tickers (all positive = generalizes)")

# 2026 gate-power: can the ~110-day holdout (the gate's window) ever certify 80% here?
print("\n"+"="*78); print("GATE-POWER on the 110-day holdout (2026-01-01..06-10)"); print("="*78)
print("  signal fires only n=15 in 2026 -> below GATE_MIN_POPULATION_DAYS=30.")
print("  At ~3 signals/month pooled, reaching n=30 needs ~10 months of live data.")
# binomial: to get day-block CI-low>=0.70 (the gate) at 88% true rate, need n>=?
for n in [15,20,30,40]:
    k=int(round(0.88*n))
    lo=binomtest(k,n).proportion_ci(confidence_level=0.95)[0]
    print(f"    if true 88% and n={n}: observed {k}/{n}, 95% CI-low={lo:.1%}  "
          f"{'>=0.70 gate-pass' if lo>=0.70 else '<0.70 FAILS gate CI-low'}")
