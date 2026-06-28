# [options-economist 2026-06-23] Candidate #2 v2 — properly-sized event structures (strikes at the implied move).
# Reason: v1 used a $5 ATM iron-fly whose wings sit INSIDE the ~1.1% implied move => 40% breach, structurally loss.
#         Re-test: (a) short straddle held to settle (the pure vol-crush bet), (b) iron-condor with shorts at the
#         implied-move distance + wings beyond it (the defined-risk crush seller's actual trade).
# Revisit: stable one-shot.
import os, sys, glob, datetime as dt
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,'.cache')
RNG=np.random.default_rng(7); FEE=0.01
FOMC=["2022-01-26","2022-03-16","2022-05-04","2022-06-15","2022-07-27","2022-09-21","2022-11-02","2022-12-14",
      "2023-02-01","2023-03-22","2023-05-03","2023-06-14","2023-07-26","2023-09-20","2023-11-01","2023-12-13",
      "2024-01-31","2024-03-20","2024-05-01","2024-06-12","2024-07-31","2024-09-18","2024-11-07","2024-12-18",
      "2025-01-29","2025-03-19","2025-05-07","2025-06-18","2025-07-30","2025-09-17","2025-10-29","2025-12-10",
      "2026-01-28","2026-03-18","2026-04-29"]
def ymd(d): return int(d.strftime('%Y%m%d'))
def tod(i): s=str(i); return dt.date(int(s[:4]),int(s[4:6]),int(s[6:8]))
CD=sorted(int(os.path.basename(f).split('_')[2].split('.')[0]) for f in glob.glob(f'{C}/optchain_SPY_*.parquet'))
def prev(ei): p=[d for d in CD if d<ei]; return p[-1] if p else None
def load(d): f=f'{C}/optchain_SPY_{d}.parquet'; return pd.read_parquet(f) if os.path.exists(f) else None
def settle(e):
    ch=load(e); return float(ch['underlying_price'].median()) if ch is not None and len(ch) else None
def pick(df,strike,right,side):  # side 'bid'/'ask'
    r=df[(df.strike==strike)&(df.right==right)]
    return float(r[side].iloc[0]) if len(r) else None

straddle_rows=[]; condor_rows=[]
for ev in FOMC:
    ei=ymd(dt.date.fromisoformat(ev)); en=prev(ei)
    if en is None: continue
    ch=load(en)
    if ch is None or len(ch)==0: continue
    spot=float(ch['underlying_price'].median())
    exps=sorted(ch.exp.unique()); cover=[e for e in exps if e>=ei]
    if not cover: continue
    exp=cover[0]; dte=(tod(exp)-tod(en)).days
    if dte>5: continue
    sub=ch[ch.exp==exp]; calls=sub[sub.right=='C']; puts=sub[sub.right=='P']
    common=sorted(set(calls.strike)&set(puts.strike))
    if not common: continue
    K=min(common,key=lambda k:abs(k-spot))
    cb=pick(sub,K,'C','bid'); ca=pick(sub,K,'C','ask'); pb=pick(sub,K,'P','bid'); pa=pick(sub,K,'P','ask')
    if None in (cb,ca,pb,pa) or min(cb,pb)<=0: continue
    straddle=(cb+ca)/2+(pb+pa)/2
    impl=straddle  # $ implied move ~ ATM straddle
    S=settle(exp)
    if S is None: continue
    # (a) SHORT STRADDLE held to settle: collect at bid, settle intrinsic (buy back = |S-K|)
    s_credit=cb+pb  # conservative: sell both @ bid
    s_owed=abs(S-K)
    s_net=s_credit - s_owed - 2*FEE
    straddle_rows.append(dict(ev=ev,yr=int(ev[:4]),net=s_net,credit=s_credit,impl=impl,move=abs(S-spot)))
    # (b) IRON CONDOR: shorts ~ 1.0x implied move OTM, wings $5 beyond. Defined risk.
    up=K+impl; dn=K-impl
    csk=[k for k in calls.strike if k>=up]; psk=[k for k in puts.strike if k<=dn]
    if not csk or not psk: continue
    sC=min(csk); sP=max(psk)
    cwk=[k for k in calls.strike if k>=sC+5]; pwk=[k for k in puts.strike if k<=sP-5]
    if not cwk or not pwk: continue
    lC=min(cwk); lP=max(pwk); Wc=lC-sC; Wp=sP-lP
    sCb=pick(sub,sC,'C','bid'); lCa=pick(sub,lC,'C','ask'); sPb=pick(sub,sP,'P','bid'); lPa=pick(sub,lP,'P','ask')
    if None in (sCb,lCa,sPb,lPa): continue
    c_credit=(sCb-lCa)+(sPb-lPa)
    if c_credit<=0: continue
    c_owed=min(max(0,S-sC)-max(0,S-lC),Wc)+min(max(0,sP-S)-max(0,lP-S),Wp)  # CORRECT, no per-leg clip
    c_net=c_credit-c_owed-4*FEE
    condor_rows.append(dict(ev=ev,yr=int(ev[:4]),net=c_net,credit=c_credit,risk=max(Wc,Wp)-c_credit,
                            short_dist_pct=100*impl/spot,move=abs(S-spot),breach=1 if (S>sC or S<sP) else 0))

def bci(x,key,n=4000):
    u=np.unique(key); by={k:x[key==k] for k in u}
    bs=[np.concatenate([by[k] for k in RNG.choice(u,len(u))]).mean() for _ in range(n)]
    return np.percentile(bs,2.5),np.percentile(bs,97.5)

sd=pd.DataFrame(straddle_rows); cd=pd.DataFrame(condor_rows)
print("=== (a) SHORT STRADDLE held to post-FOMC settle (the pure crush bet) ===")
lo,hi=bci(sd.net.values,sd.yr.values)
print(f"  n{len(sd)} net {sd.net.mean():+.3f}/sh CI[{lo:+.3f},{hi:+.3f}] win {(sd.net>0).mean():.0%} median {np.median(sd.net):+.3f} worst {sd.net.min():+.2f}")
print(f"  mean credit {sd.credit.mean():.2f} (=naked risk, UNDEFINED); drop-top-3 {np.sort(sd.net.values)[:-3].mean():+.3f}")
for y in sorted(sd.yr.unique()):
    s=sd[sd.yr==y]; print(f"    {y}: {s.net.mean():+.3f} win {(s.net>0).mean():.0%} n{len(s)}")
print("\n=== (b) IRON CONDOR shorts@~1x implied move, $5 wings, held to settle (CORRECT payoff) ===")
if len(cd):
    lo,hi=bci(cd.net.values,cd.yr.values)
    print(f"  n{len(cd)} net {cd.net.mean():+.3f}/sh CI[{lo:+.3f},{hi:+.3f}] win {(cd.net>0).mean():.0%} median {np.median(cd.net):+.3f} worst {cd.net.min():+.2f}")
    print(f"  mean credit {cd.credit.mean():.3f} short-dist {cd.short_dist_pct.mean():.2f}% breach {cd.breach.mean():.0%} drop-top-3 {np.sort(cd.net.values)[:-3].mean():+.3f}")
    for y in sorted(cd.yr.unique()):
        s=cd[cd.yr==y]; print(f"    {y}: {s.net.mean():+.3f} win {(s.net>0).mean():.0%} breach {s.breach.mean():.0%} n{len(s)}")
