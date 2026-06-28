# [options-economist 2026-06-23] Slippage + tail stress on the NR7-contraction short-vol cells that passed the base gate.
# Reason: the 6/22 condor was RETRACTED by per-leg slippage ($0.05/leg) + ~40% assignment. Apply the SAME wedge here
#         before calling NR7 short-straddle / iron-condor a LEAD. Also enumerate the loss tail (naked straddle risk).
# Revisit: stable; numbers are the kill-or-keep evidence for the NR7 short-vol cell.
import os, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,'.cache')
RNG=np.random.default_rng(11)
df=pd.read_parquet(f'{C}/nondirectional_volcapture_SPY.parquet')
nr7=df[df.nr7].copy()
print(f"NR7 contraction days: {len(nr7)}  ({nr7.day.min()}..{nr7.day.max()})\n")

def bci(x,key,n=4000):
    x=np.asarray(x,float); key=np.asarray(key); m=np.isfinite(x); x=x[m]; key=key[m]
    if len(x)<10: return (np.nan,np.nan)
    u=np.unique(key); by={k:x[key==k] for k in u}
    bs=[np.concatenate([by[k] for k in RNG.choice(u,len(u))]).mean() for _ in range(n)]
    return np.percentile(bs,2.5),np.percentile(bs,97.5)

# SLIPPAGE: extra $/leg beyond the conservative cross-spread fill already booked.
# short straddle = 2 legs; iron condor = 4 legs. Assignment risk: short straddle ALWAYS finishes 1 leg ITM (call or put)
# unless eod==K exactly => ~100% assignment on the short straddle; condor assigned only when breached (then ALSO the wing).
print("=== SLIPPAGE STRESS (extra $/leg on top of cross-spread fills already in base) ===")
print(f"{'slip/leg':>9} | {'SHORT-straddle exp':>20} {'CI':>22} | {'CONDOR exp':>12} {'CI':>22}")
for slip in [0.00,0.02,0.05,0.10]:
    ss=nr7.short_net.values-2*slip
    cn=nr7.condor_net.values-4*slip
    sl,sh=bci(ss,nr7.yr.values); cl,ch=bci(cn,nr7.yr.values)
    print(f"{slip:>9.2f} | {np.nanmean(ss):>+20.3f} [{sl:>+7.3f},{sh:>+7.3f}] | {np.nanmean(cn):>+12.3f} [{cl:>+7.3f},{ch:>+7.3f}]")

print("\n=== ASSIGNMENT-ADJUSTED (short straddle: 1 leg ITM ~always => +1 assignment fee ~$0.05/sh equiv on 100sh; condor: only on breach) ===")
# model assignment as an extra fixed $/sh on the ITM-finishing structure
ASSIGN=0.05
ss_a=nr7.short_net.values-2*0.05-ASSIGN   # 0.05/leg slip + 1 assignment event
cn_a=nr7.condor_net.values-4*0.05-nr7.breach.fillna(0).values*ASSIGN  # condor: slip + assignment only if breached
sl,sh=bci(ss_a,nr7.yr.values); cl,ch=bci(cn_a,nr7.yr.values)
print(f"  SHORT straddle (5c/leg slip + assignment): exp {np.nanmean(ss_a):+.3f} CI[{sl:+.3f},{sh:+.3f}] win {np.mean(ss_a>0):.0%}")
print(f"  IRON CONDOR    (5c/leg slip + breach-assign): exp {np.nanmean(cn_a):+.3f} CI[{cl:+.3f},{ch:+.3f}] win {np.mean(cn_a>0):.0%}")

print("\n=== LOSS TAIL (the rare big-move day that eats the small credits) ===")
for col,lab in [('short_net','SHORT straddle (NAKED — undefined risk)'),('condor_net','IRON CONDOR (defined risk)')]:
    v=nr7[col].dropna().values
    print(f"  {lab}: worst {v.min():+.2f}  5%ile {np.percentile(v,5):+.2f}  median {np.median(v):+.2f}  mean credit-kept-days {np.mean(v>0):.0%}")
    worst=nr7.sort_values(col).head(3)
    for _,r in worst.iterrows():
        print(f"     {r.day} move {r.move_pct:.2f}% straddle-implied {r.straddle_pct:.2f}%  short_net {r.short_net:+.2f}  condor_net {r.condor_net:+.2f}")

# breakeven: what realized-move% kills each structure?
print("\n=== EXPECTANCY DECOMPOSITION (NR7, 5c/leg slip, no assignment) ===")
ss=nr7.short_net.values-0.10; cn=nr7.condor_net.values-0.20
for nm,v in [('SHORT straddle',ss),('IRON CONDOR',cn)]:
    v=v[np.isfinite(v)]; w=v[v>0]; l=v[v<0]
    pw=len(w)/len(v); aw=w.mean() if len(w) else 0; al=l.mean() if len(l) else 0
    print(f"  {nm:<16} P(win)={pw:.0%} avgWin={aw:+.3f} avgLoss={al:+.3f} expectancy={pw*aw+(1-pw)*al:+.3f}/sh")
