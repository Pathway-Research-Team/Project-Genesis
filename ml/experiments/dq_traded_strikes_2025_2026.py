# [live-replication-analyst 2026-06-22] Throwaway: cleanliness at the ACTUAL traded condor strikes (not deep-OTM noise).
import os, sys
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import premium_sell_0dte as PS, iron_condor as IC, condor_plan as CP
CACHE=os.path.join(HERE,'.cache')
OTM=CP.OTM; W=CP.W

def vix_prior():
    v=pd.read_parquet(os.path.join(CACHE,'vix_termstructure.parquet')).sort_index()
    v.index=[int(pd.Timestamp(d).strftime('%Y%m%d')) for d in v.index]; k=list(v.index)
    return {k[i]:float(v['VIX'].iloc[i-1]) for i in range(1,len(v))}

issues={'short_put_zerobid':0,'short_call_zerobid':0,'long_ask_zero':0,'credit_locked0':0,
        'put_relspread_gt30':0,'call_relspread_gt30':0,'credit_ge_width':0,'tiny_credit':0}
nd=0; vix=vix_prior(); creds=[]
for tk in ['SPY','QQQ']:
    PS.TICKER=tk
    mins=PS.spy_minute()
    byday={int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index()
           for k,v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    for day in [d for d in PS.odte_days('2025-01-01','2026-06-10') if d in byday]:
        spot=PS.spot_at(byday[day],PS.ENTRY)
        pch=PS.chain_0945(day); cch=IC.call_chain(tk,day)
        if pch.empty or cch.empty or not(spot>0): continue
        pk=np.sort(pch['strike'].values); ck=np.sort(cch['strike'].values)
        pb=pk[pk<=spot*(1-OTM)]; ca=ck[ck>=spot*(1+OTM)]
        if len(pb)==0 or len(ca)==0: continue
        sP=pb[-1]; lP=pk[pk<=sP-W]; sC=ca[0]; lC=ck[ck>=sC+W]
        if len(lP)==0 or len(lC)==0: continue
        lP=lP[-1]; lC=lC[0]; nd+=1
        spb=float(pch.loc[pch['strike']==sP,'bid'].iloc[0]); spa=float(pch.loc[pch['strike']==sP,'ask'].iloc[0])
        lpa=float(pch.loc[pch['strike']==lP,'ask'].iloc[0])
        scb=float(cch.loc[cch['strike']==sC,'bid'].iloc[0]); sca=float(cch.loc[cch['strike']==sC,'ask'].iloc[0])
        lca=float(cch.loc[cch['strike']==lC,'ask'].iloc[0])
        if spb==0: issues['short_put_zerobid']+=1
        if scb==0: issues['short_call_zerobid']+=1
        if lpa==0 or lca==0: issues['long_ask_zero']+=1
        pmid=(spa+spb)/2; cmid=(sca+scb)/2
        if pmid>0 and (spa-spb)/pmid>0.3: issues['put_relspread_gt30']+=1
        if cmid>0 and (sca-scb)/cmid>0.3: issues['call_relspread_gt30']+=1
        cp=spb-lpa; cc=scb-lca; total=cp+cc
        if cp<=0 or cc<=0: issues['credit_locked0']+=1
        if total>=2*W: issues['credit_ge_width']+=1
        if 0<total<0.05: issues['tiny_credit']+=1
        creds.append(total)
creds=np.array(creds)
print(f"Audited {nd} traded condor legs (SPY+QQQ, 2025-01 .. 2026-06-10)")
for k,v in issues.items():
    print(f"  {k:<24} {v:>5}  ({v/max(nd,1)*100:.1f}%)")
print(f"\n  total condor credit $/sh: p5={np.percentile(creds,5):.2f} p50={np.percentile(creds,50):.2f} "
      f"p95={np.percentile(creds,95):.2f} (width per side ${W:.0f}, max risk per side ${W:.0f})")
