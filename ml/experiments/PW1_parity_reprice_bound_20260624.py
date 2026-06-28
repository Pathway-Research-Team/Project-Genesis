# [options-economist 2026-06-24] Throwaway: bound the 09:45->10:00 PARITY LEAK on the gated put-spread credit.
# Reason: V6 decides ~10:00 but cached chain is 09:45. I cannot pull a true 10:00 chain (new acquisition),
#         but I CAN bound the credit drift: re-select the strike at the 10:00 spot (same 09:45 chain quotes),
#         which captures the dominant effect (strike re-pin as spot moves) and re-run the gated edge.
#         This is a CONSERVATIVE proxy: it ignores theta/IV change 09:45->10:00 but captures the spot move.
import os, sys, glob, re
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import research_program as RP
CACHE=os.path.join(HERE,'.cache'); FEE=0.02; WIDTH=5.0; SHORT_PCT=0.003

def load_min(tk):
    p=f"{CACHE}/min_{tk}_2019-06-01_2026-06-10.parquet"
    if os.path.exists(p): m=pd.read_parquet(p)
    else:
        m=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{CACHE}/min_{tk}_20??-01-01_20??-12-31.parquet"))]).sort_index()
        m=m[~m.index.duplicated(keep='first')]
    return m[(m.index.time>=pd.Timestamp('09:30').time())&(m.index.time<=pd.Timestamp('16:00').time())]
def bd(m): return {int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index() for k,v in m.groupby(pd.to_datetime(m.index).normalize())}
def spot_at(md,hhmm):
    sub=md[md.index.time<=pd.Timestamp(hhmm).time()]; return float(sub['Close'].iloc[-1]) if len(sub) else np.nan

for tk in ['QQQ','SPY','IWM']:
    m=load_min(tk); BD=bd(m)
    probs=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{CACHE}/wf_preds_early_*_honest.parquet"))],ignore_index=True)
    probs['day']=pd.to_datetime(probs['day']).dt.strftime('%Y%m%d').astype(int)
    pmap={int(r.day):float(r.prob) for r in probs[probs.ticker==tk].itertuples()}
    cdays=sorted(int(re.search(rf'opt0dte_{tk}_(\d{{8}})\.parquet',f).group(1)) for f in glob.glob(f"{CACHE}/opt0dte_{tk}_*.parquet"))
    drifts=[]; R45=[]; R10=[]
    for day in cdays:
        if day not in BD or day not in pmap: continue
        md=BD[day]; s945=spot_at(md,'09:45'); s1000=spot_at(md,'10:00'); eod=float(md['Close'].iloc[-1])
        if not(s945>0 and s1000>0 and eod>0): continue
        drifts.append((s1000-s945)/s945*100)
        ch=pd.read_parquet(f"{CACHE}/opt0dte_{tk}_{day}.parquet")
        if ch.empty: continue
        strikes=np.sort(ch['strike'].values)
        for spot0,store in [(s945,R45),(s1000,R10)]:
            cand=strikes[strikes<=spot0*(1-SHORT_PCT)]
            if not len(cand): continue
            sK=cand[-1]; longs=strikes[strikes<=sK-WIDTH]
            if not len(longs): continue
            lK=longs[-1]
            sb=float(ch.loc[ch['strike']==sK,'bid'].iloc[0]); la=float(ch.loc[ch['strike']==lK,'ask'].iloc[0])
            credit=sb-la
            if credit<=0 or credit>=WIDTH: continue
            owed=max(sK-eod,0)-max(lK-eod,0); store.append(dict(day=day,net=credit-owed-FEE,prob=pmap[day]))
    dr=np.array(drifts)
    print(f"\n=== {tk} 09:45->10:00 underlying drift: mean={dr.mean():+.4f}% median={np.median(dr):+.4f}% p5={np.percentile(dr,5):+.3f}% p95={np.percentile(dr,95):+.3f}% ===")
    for lab,store in [('strike-pinned @09:45',R45),('strike-pinned @10:00 (parity proxy)',R10)]:
        df=pd.DataFrame(store); g=df[df.prob>=0.65]
        if len(g)>=30:
            boot=RP.block_boot_mean(g['net'].values,g['day'].values,reps=2000)
            lo,hi=np.percentile(boot,2.5),np.percentile(boot,97.5)
            print(f"  gate0.65 {lab:34}: n={len(g):4d} exp={g['net'].mean():+.4f} CI[{lo:+.4f},{hi:+.4f}]")
