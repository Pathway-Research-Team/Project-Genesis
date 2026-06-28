# [options-economist 2026-06-24] Throwaway: does the +0.22 vs +0.027 fork come from the ENTRY SPOT PROXY?
# Compare strike-selection anchored on (a) 09:45 minute close [my run] vs (b) daily OPEN [pw3 engine proxy].
import os, sys, glob, re
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
import research_program as RP
CACHE=os.path.join(HERE,'.cache'); FEE=0.02; WIDTH=5.0; SHORT_PCT=0.003; ENTRY='09:45'

def load_min(tk):
    p=f"{CACHE}/min_{tk}_2019-06-01_2026-06-10.parquet"
    if os.path.exists(p): m=pd.read_parquet(p)
    else:
        m=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{CACHE}/min_{tk}_20??-01-01_20??-12-31.parquet"))]).sort_index()
        m=m[~m.index.duplicated(keep='first')]
    return m[(m.index.time>=pd.Timestamp('09:30').time())&(m.index.time<=pd.Timestamp('16:00').time())]

def bd(m): return {int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index() for k,v in m.groupby(pd.to_datetime(m.index).normalize())}

def run(tk, spot_mode):
    m=load_min(tk); BD=bd(m)
    probs=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{CACHE}/wf_preds_early_*_honest.parquet"))],ignore_index=True)
    probs['day']=pd.to_datetime(probs['day']).dt.strftime('%Y%m%d').astype(int)
    pmap={int(r.day):float(r.prob) for r in probs[probs.ticker==tk].itertuples()}
    cdays=sorted(int(re.search(rf'opt0dte_{tk}_(\d{{8}})\.parquet',f).group(1)) for f in glob.glob(f"{CACHE}/opt0dte_{tk}_*.parquet"))
    rows=[]
    for day in cdays:
        if day not in BD or day not in pmap: continue
        md=BD[day]
        op=float(md['Open'].iloc[0])  # 09:30 open
        sub=md[md.index.time<=pd.Timestamp(ENTRY).time()]; 
        if not len(sub): continue
        s945=float(sub['Close'].iloc[-1]); eod=float(md['Close'].iloc[-1])
        spot0 = op if spot_mode=='open' else s945
        if not (spot0>0 and eod>0): continue
        ch=pd.read_parquet(f"{CACHE}/opt0dte_{tk}_{day}.parquet")
        if ch.empty: continue
        strikes=np.sort(ch['strike'].values); tgt=spot0*(1-SHORT_PCT); cand=strikes[strikes<=tgt]
        if not len(cand): continue
        sK=cand[-1]; longs=strikes[strikes<=sK-WIDTH]
        if not len(longs): continue
        lK=longs[-1]
        sb=float(ch.loc[ch['strike']==sK,'bid'].iloc[0]); la=float(ch.loc[ch['strike']==lK,'ask'].iloc[0])
        credit=sb-la; w=sK-lK
        if credit<=0 or credit>=w: continue
        owed=max(sK-eod,0)-max(lK-eod,0); net=credit-owed-FEE
        rows.append(dict(day=day,net=net,prob=pmap[day],win=(eod>=sK)))
    return pd.DataFrame(rows)

for tk in ['QQQ','IWM']:
    print(f"\n=== {tk} ===")
    for mode in ['945','open']:
        df=run(tk,mode)
        for gate in [0.50,0.65]:
            g=df[df.prob>=gate]; net=g['net'].values
            boot=RP.block_boot_mean(net,g['day'].values,reps=2000)
            lo,hi=np.percentile(boot,2.5),np.percentile(boot,97.5)
            print(f"  spot={mode:5s} gate>={gate:.2f}: n={len(g):4d} exp={net.mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] win={g['win'].mean():.0%}")
