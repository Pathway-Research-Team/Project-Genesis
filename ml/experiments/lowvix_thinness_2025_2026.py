# [live-replication-analyst 2026-06-22] Throwaway: how thin does condor edge get in low-VIX stretches; fill-haircut sensitivity.
import os,sys
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import condor_plan as CP, premium_sell_0dte as PS, iron_condor as IC
CACHE=os.path.join(HERE,'.cache'); OTM=CP.OTM; W=CP.W; FEE=PS.FEE

def vix_prior():
    v=pd.read_parquet(os.path.join(CACHE,'vix_termstructure.parquet')).sort_index()
    v.index=[int(pd.Timestamp(d).strftime('%Y%m%d')) for d in v.index]; k=list(v.index)
    return {k[i]:float(v['VIX'].iloc[i-1]) for i in range(1,len(v))}

def condor_rows(ticker, haircut=0.0):
    """haircut = extra $/sh given up per leg vs the mid->bid/ask cross already in the model (slippage stress)."""
    PS.TICKER=ticker; mins=PS.spy_minute()
    byday={int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index()
           for k,v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    out={}
    for day in [d for d in PS.odte_days('2025-01-01','2026-06-10') if d in byday]:
        spot=PS.spot_at(byday[day],PS.ENTRY); eod=float(byday[day]['Close'].iloc[-1])
        pch=PS.chain_0945(day); cch=IC.call_chain(ticker,day)
        if pch.empty or cch.empty or not(spot>0): continue
        pk=np.sort(pch['strike'].values); ck=np.sort(cch['strike'].values)
        pb=pk[pk<=spot*(1-OTM)]; ca=ck[ck>=spot*(1+OTM)]
        if len(pb)==0 or len(ca)==0: continue
        sP=pb[-1]; lP=pk[pk<=sP-W]; sC=ca[0]; lC=ck[ck>=sC+W]
        if len(lP)==0 or len(lC)==0: continue
        lP=lP[-1]; lC=lC[0]
        cp=IC.spread(pch,sP,lP); cc=IC.spread(cch,sC,lC)
        if cp is None or cc is None or cp<=0 or cc<=0: continue
        total=cp+cc - 4*haircut    # 4 legs slipped
        risk=W-total
        if risk<=0: continue
        po=np.clip(sP-eod,0,W)-np.clip(lP-eod,0,W); co=np.clip(eod-sC,0,W)-np.clip(eod-lC,0,W)
        net=total-po-co-2*FEE
        out[day]=net/risk
    return out

vix=vix_prior()
spy=condor_rows('SPY'); qqq=condor_rows('QQQ')
days=sorted(set(spy)&set(qqq))
port={d:0.5*spy[d]+0.5*qqq[d] for d in days}

print("=== LOW-VIX STRETCH thinness (2025-2026), PORT RoR/day by prior-VIX bucket ===")
df=pd.DataFrame({'d':days}); df['port']=[port[d] for d in days]; df['vix']=[vix.get(d,np.nan) for d in days]
df['bkt']=pd.cut(df['vix'],[0,13,15,17,20,100],labels=['<13','13-15','15-17','17-20','>20'])
print(f"  {'bkt':<7}{'n':>5}{'RoR':>9}{'win%':>7}{'p5RoR':>9}")
for b,sub in df.groupby('bkt',observed=True):
    print(f"  {str(b):<7}{len(sub):>5}{sub['port'].mean():>+9.4f}{np.mean(sub['port']>0):>7.0%}{np.percentile(sub['port'],5):>+9.3f}")

print("\n=== Identify the THINNEST low-VIX month in 2025-2026 (sustained calm) ===")
df['dt']=pd.to_datetime(df['d'].astype(str)); df['ym']=df['dt'].dt.strftime('%Y-%m')
calm=df[df['vix']<=15]
print(f"  calm-only (prior VIX<=15) days: n={len(calm)} RoR={calm['port'].mean():+.4f} win={np.mean(calm['port']>0):.0%}")
g=df.groupby('ym')
thin=sorted([(ym,sub['port'].mean(),sub['vix'].median()) for ym,sub in g], key=lambda x:x[1])[:4]
for ym,r,mv in thin: print(f"    thinnest months: {ym} RoR={r:+.4f} medVIX={mv:.1f}")

print("\n=== FILL-HAIRCUT sensitivity (slippage beyond the bid/ask cross already modeled) ===")
print(f"  {'haircut/leg':>12}{'PORT RoR':>11}{'win%':>7}")
for hc in [0.0,0.02,0.05,0.10]:
    s=condor_rows('SPY',hc); q=condor_rows('QQQ',hc); dd=sorted(set(s)&set(q))
    p=np.array([0.5*s[d]+0.5*q[d] for d in dd])
    print(f"  {hc:>11.2f} {p.mean():>+10.4f}{np.mean(p>0):>7.0%}")
