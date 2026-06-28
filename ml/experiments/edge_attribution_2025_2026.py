# [live-replication-analyst 2026-06-22] Throwaway: what fraction of 2025-2026 edge is the high-VIX tail vs persistent VRP.
import os,sys
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import condor_plan as CP, premium_sell_0dte as PS, iron_condor as IC
CACHE=os.path.join(HERE,'.cache'); OTM=CP.OTM; W=CP.W
def vix_prior():
    v=pd.read_parquet(os.path.join(CACHE,'vix_termstructure.parquet')).sort_index()
    v.index=[int(pd.Timestamp(d).strftime('%Y%m%d')) for d in v.index]; k=list(v.index)
    return {k[i]:float(v['VIX'].iloc[i-1]) for i in range(1,len(v))}
def rors(t):
    PS.TICKER=t; mins=PS.spy_minute()
    byday={int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index() for k,v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    o={}
    for day in [d for d in PS.odte_days('2025-01-01','2026-06-10') if d in byday]:
        spot=PS.spot_at(byday[day],PS.ENTRY); eod=float(byday[day]['Close'].iloc[-1])
        pch=PS.chain_0945(day); cch=IC.call_chain(t,day)
        if pch.empty or cch.empty or not(spot>0): continue
        pk=np.sort(pch['strike'].values); ck=np.sort(cch['strike'].values)
        pb=pk[pk<=spot*(1-OTM)]; ca=ck[ck>=spot*(1+OTM)]
        if len(pb)==0 or len(ca)==0: continue
        sP=pb[-1]; lP=pk[pk<=sP-W]; sC=ca[0]; lC=ck[ck>=sC+W]
        if len(lP)==0 or len(lC)==0: continue
        lP=lP[-1]; lC=lC[0]; cp=IC.spread(pch,sP,lP); cc=IC.spread(cch,sC,lC)
        if cp is None or cc is None or cp<=0 or cc<=0: continue
        total=cp+cc; risk=W-total
        if risk<=0: continue
        po=np.clip(sP-eod,0,W)-np.clip(lP-eod,0,W); co=np.clip(eod-sC,0,W)-np.clip(eod-lC,0,W)
        o[day]=(total-po-co-2*PS.FEE)/risk
    return o
spy=rors('SPY'); qqq=rors('QQQ'); vix=vix_prior()
days=sorted(set(spy)&set(qqq))
df=pd.DataFrame({'d':days}); df['port']=[0.5*spy[d]+0.5*qqq[d] for d in days]; df['vix']=[vix.get(d,np.nan) for d in days]
tot=df['port'].sum(); n=len(df)
print(f"2025-2026: n={n} days, total RoR-units={tot:.1f}, mean={df['port'].mean():+.4f}")
print("\n=== Edge attribution: contribution to total by prior-VIX regime ===")
for lo,hi,lab in [(0,17,'calm  VIX<=17'),(17,20,'mid   17-20'),(20,200,'high  VIX>20')]:
    sub=df[(df['vix']>lo)&(df['vix']<=hi)] if lo>0 else df[df['vix']<=hi]
    share=sub['port'].sum()/tot*100
    print(f"  {lab:<14} n={len(sub):>3} ({len(sub)/n*100:.0f}% days)  RoR={sub['port'].mean():+.4f}  contributes {share:.0f}% of total edge")
print("\n=== Persistent VRP test: edge with the VIX>20 tail REMOVED (calm+mid only) ===")
notail=df[df['vix']<=20]
print(f"  VIX<=20 only: n={len(notail)} ({len(notail)/n*100:.0f}% days) RoR={notail['port'].mean():+.4f} win={np.mean(notail['port']>0):.0%}")
print(f"  => {'PERSISTENT VRP survives the tail removal' if notail['port'].mean()>0.03 else 'edge collapses without the tail'}")
