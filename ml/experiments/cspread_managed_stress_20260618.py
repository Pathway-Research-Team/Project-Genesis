"""[options-economist 2026-06-18] STRESS the managed-vertical flip: is +$18 EXP real or bracket illusion?
Diagnostic 1: sweep the hard-stop multiple (1x..no-stop). If EXP collapses as the stop widens, the +EXP
  is the 2x CAP hiding the true breach loss (= bracket illusion, the desk's known trap).
Diagnostic 2: print the realized loss on the SL/breach days under NO intraday stop (ride to settlement)
  to size the true tail the 2x cap is truncating.
Diagnostic 3: slippage stress — add 1 tick ($0.01/leg = $2/spread round-trip) of adverse fill.
Same managed put credit spread, MID fills, 0.4% OTM, 25 days. Reuses cached oqP_*.parquet.
"""
import os
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
WIDTH=5; OFF=0.004; PT=0.50; TIME_STOP='15:45'

def legpaths(day,strike):
    fp=os.path.join(CACHE,f"oqP_{day}_{strike}.parquet")
    if not os.path.exists(fp): return None
    q=pd.read_parquet(fp)
    if 'min' not in q.columns: return None
    q=q.dropna(subset=['min']); q=q[(q['bid']>0)&(q['ask']>0)]
    return q[['min','bid','ask']].drop_duplicates('min').set_index('min')

def sim(day,spot,close,SL,slip_d=0.0):
    Ks=int(round(spot*(1-OFF))); Kl=Ks-WIDTH
    s=legpaths(day,Ks); l=legpaths(day,Kl)
    if s is None or l is None: return None
    mins=[m for m in s.index if m in l.index and m>='09:35']
    if len(mins)<30: return None
    m0=mins[0]
    credit=((s.loc[m0,'bid']+s.loc[m0,'ask'])/2-(l.loc[m0,'bid']+l.loc[m0,'ask'])/2)
    if credit<=0: return None
    cd=credit*100
    for m in mins[1:]:
        cc=((s.loc[m,'bid']+s.loc[m,'ask'])/2-(l.loc[m,'bid']+l.loc[m,'ask'])/2)
        pnl=(credit-cc)*100 - slip_d
        if pnl>=PT*cd: return pnl,'PT'
        if SL is not None and pnl<=-SL*cd: return pnl,'SL'
        if m>=TIME_STOP: return pnl,'TIME'
    # no stop -> settle intrinsic
    owed=max(Ks-close,0)-max(Kl-close,0)
    return (credit-owed)*100 - slip_d,'SETTLE'

def run(SL,slip_d=0.0):
    tab=pd.read_parquet(os.path.join(CACHE,'cspread_days.parquet'))
    res=[]; breaches=[]
    for _,r in tab.iterrows():
        o=sim(r['day'],r['spot'],r['close'],SL,slip_d)
        if o is None: continue
        pnl,why=o; res.append(pnl)
        if why in('SL','SETTLE') and pnl<0: breaches.append(pnl)
    x=np.array(res)
    return x, breaches

print("STRESS managed 0DTE put credit spread (0.4% OTM, MID fills, PT 50%)\n")
print(f"{'hard-stop':>12} {'n':>3} {'win%':>5} {'avgLoss$':>9} {'worstLoss$':>10} {'EXP$':>7}")
print('-'*52)
for SL in [1.0, 2.0, 3.0, 5.0, None]:
    x,_=run(SL)
    al=x[x<0].mean() if (x<0).any() else 0; worst=x.min()
    lbl=f"{SL}x" if SL is not None else "NONE(settle)"
    print(f"{lbl:>12} {len(x):3d} {(x>0).mean()*100:4.0f}% {al:+9.0f} {worst:+10.0f} {x.mean():+7.0f}")

print("\nSlippage stress (2x stop, MID + 1 tick adverse = $2/spread):")
x0,_=run(2.0,0.0); x1,_=run(2.0,2.0)
print(f"  MID            EXP={x0.mean():+.0f}$  win={(x0>0).mean()*100:.0f}%")
print(f"  MID+1tick slip EXP={x1.mean():+.0f}$  win={(x1>0).mean()*100:.0f}%")

xN,br=run(None)
print(f"\nTrue breach tail (NO stop, ride to settlement): {len(br)} loss days, "
      f"losses={[f'{b:+.0f}' for b in sorted(br)]}")
print("READ: if EXP falls toward/through 0 as the stop widens, +EXP is the 2x CAP truncating the breach")
print("tail on a 25-day quiet sample (bracket illusion). 3 breach days cannot estimate the real tail.")

# [options-economist 2026-06-18] throwaway PnL analysis for small-move-capture structure desk
# Reason: decompose credit-spread loss (fill vs tail) + shares-vs-option small-move dollar/cost; NOT imported by serving/training
# Revisit: re-run when >100-day option-quote sample exists to estimate the breach tail honestly
