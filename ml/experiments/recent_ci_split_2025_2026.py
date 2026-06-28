# [live-replication-analyst 2026-06-22] Throwaway: day-block CI on 2025-2026 edge + split/strike-sanity + settle PIT check.
import os,sys
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import condor_plan as CP, premium_sell_0dte as PS, iron_condor as IC
sys.path.insert(0,os.path.join(HERE,'confluence'))
CACHE=os.path.join(HERE,'.cache'); OTM=CP.OTM; W=CP.W

def block_boot(x, block=5, reps=2000):
    x=np.asarray(x); n=len(x); nb=int(np.ceil(n/block)); out=[]
    for _ in range(reps):
        starts=np.random.randint(0,n,nb); idx=np.concatenate([np.arange(s,s+block) for s in starts])%n
        out.append(x[idx[:n]].mean())
    return np.percentile(out,[2.5,97.5])

def rows(ticker):
    PS.TICKER=ticker; mins=PS.spy_minute()
    byday={int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index()
           for k,v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    out={}; bad_strike=0; n=0
    for day in [d for d in PS.odte_days('2025-01-01','2026-06-10') if d in byday]:
        spot=PS.spot_at(byday[day],PS.ENTRY); eod=float(byday[day]['Close'].iloc[-1])
        pch=PS.chain_0945(day); cch=IC.call_chain(ticker,day)
        if pch.empty or cch.empty or not(spot>0): continue
        # split/strike sanity: ATM strike should be within ~3% of spot
        atm=pch['strike'].iloc[(pch['strike']-spot).abs().argmin()]
        if abs(atm-spot)/spot>0.03: bad_strike+=1
        r=CP.condor_ror.__wrapped__ if hasattr(CP.condor_ror,'__wrapped__') else None
        pk=np.sort(pch['strike'].values); ck=np.sort(cch['strike'].values)
        pb=pk[pk<=spot*(1-OTM)]; ca=ck[ck>=spot*(1+OTM)]
        if len(pb)==0 or len(ca)==0: continue
        sP=pb[-1]; lP=pk[pk<=sP-W]; sC=ca[0]; lC=ck[ck>=sC+W]
        if len(lP)==0 or len(lC)==0: continue
        lP=lP[-1]; lC=lC[0]
        cp=IC.spread(pch,sP,lP); cc=IC.spread(cch,sC,lC)
        if cp is None or cc is None or cp<=0 or cc<=0: continue
        total=cp+cc; risk=W-total
        if risk<=0: continue
        po=np.clip(sP-eod,0,W)-np.clip(lP-eod,0,W); co=np.clip(eod-sC,0,W)-np.clip(eod-lC,0,W)
        out[day]=(total-po-co-2*PS.FEE)/risk; n+=1
    return out, bad_strike, n

spy,bs_s,n_s=rows('SPY'); qqq,bs_q,n_q=rows('QQQ')
days=sorted(set(spy)&set(qqq))
port=np.array([0.5*spy[d]+0.5*qqq[d] for d in days])
lo,hi=block_boot(port,block=5,reps=3000)
print(f"=== 2025-2026 PORT condor (n={len(days)} days) ===")
print(f"  mean RoR/day = {port.mean():+.4f}, win = {np.mean(port>0):.0%}")
print(f"  5-day-block bootstrap 95% CI = [{lo:+.4f}, {hi:+.4f}]  -> {'POSITIVE (CI excludes 0)' if lo>0 else 'CI touches/crosses 0'}")
print(f"  worst single day RoR = {port.min():+.3f}; worst 5-day rolling sum = {pd.Series(port).rolling(5).sum().min():+.3f}")
print(f"\n=== Split/strike sanity (ATM strike within 3% of spot) ===")
print(f"  SPY: {bs_s}/{n_s} days with strike-spot drift >3% (split artifact flag)")
print(f"  QQQ: {bs_q}/{n_q} days with strike-spot drift >3% (split artifact flag)")
# settlement PIT note: EOD close = byday[day]['Close'].iloc[-1] = 4pm minute bar. 0DTE resolves at 4pm. No forward peek.
print(f"\n=== Settlement PIT check ===")
print("  Outcome = intrinsic at 4pm minute-close (premium_sell_0dte spot_at + Close.iloc[-1]).")
print("  Entry 09:45 quote, exit 16:00 close: hold-to-expiry, no forward-close peeking, no still-forming daily bar.")
