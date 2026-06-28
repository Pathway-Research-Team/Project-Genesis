# [options-economist 2026-06-24] Throwaway: measure the REAL 0DTE put-spread bid-ask wedge + fill realism.
# Reason: COST-WEDGE is this seat's lane. Quantify spread width, mid-vs-conservative-fill gap, and whether
#         the conservative credit (short@bid/long@ask) survives a realistic mid-minus-haircut fill.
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

for tk in ['QQQ','IWM','SPY']:
    m=load_min(tk); BD=bd(m)
    probs=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{CACHE}/wf_preds_early_*_honest.parquet"))],ignore_index=True)
    probs['day']=pd.to_datetime(probs['day']).dt.strftime('%Y%m%d').astype(int)
    pmap={int(r.day):float(r.prob) for r in probs[probs.ticker==tk].itertuples()}
    cdays=sorted(int(re.search(rf'opt0dte_{tk}_(\d{{8}})\.parquet',f).group(1)) for f in glob.glob(f"{CACHE}/opt0dte_{tk}_*.parquet"))
    R=[]
    for day in cdays:
        if day not in BD or day not in pmap: continue
        md=BD[day]; sub=md[md.index.time<=pd.Timestamp(ENTRY).time()]
        if not len(sub): continue
        spot0=float(sub['Close'].iloc[-1]); eod=float(md['Close'].iloc[-1])
        if not(spot0>0 and eod>0): continue
        ch=pd.read_parquet(f"{CACHE}/opt0dte_{tk}_{day}.parquet")
        if ch.empty: continue
        strikes=np.sort(ch['strike'].values); cand=strikes[strikes<=spot0*(1-SHORT_PCT)]
        if not len(cand): continue
        sK=cand[-1]; longs=strikes[strikes<=sK-WIDTH]
        if not len(longs): continue
        lK=longs[-1]
        srow=ch.loc[ch['strike']==sK].iloc[0]; lrow=ch.loc[ch['strike']==lK].iloc[0]
        sb,sa=float(srow['bid']),float(srow['ask']); lb,la=float(lrow['bid']),float(lrow['ask'])
        if sa<=0 or sb<=0: continue
        smid=(sb+sa)/2; lmid=(lb+la)/2
        cred_cons=sb-la            # conservative: sell@bid, buy@ask
        cred_mid =smid-lmid        # mid-to-mid (optimistic)
        s_spr=sa-sb; l_spr=la-lb   # per-leg quoted spread
        if cred_cons<=0 or cred_cons>=WIDTH: continue
        owed=max(sK-eod,0)-max(lK-eod,0)
        R.append(dict(day=day,prob=pmap[day],spot0=spot0,
                      cred_cons=cred_cons,cred_mid=cred_mid,s_spr=s_spr,l_spr=l_spr,
                      short_px=smid,short_spr_pct=(s_spr/smid if smid>0 else np.nan),
                      net_cons=cred_cons-owed-FEE, net_mid=cred_mid-owed-FEE,
                      net_midhaircut=(cred_mid-0.5*(s_spr+l_spr)*0.5)-owed-FEE))  # mid minus 25% of total spread
    df=pd.DataFrame(R)
    g=df[df.prob>=0.65]
    print(f"\n=== {tk}  n_all={len(df)} n_gate0.65={len(g)} ===")
    print(f"  per-leg quoted spread $: short mean={df.s_spr.mean():.3f} median={df.s_spr.median():.3f} | long mean={df.l_spr.mean():.3f}")
    print(f"  short-leg spread as % of its mid: median={df.short_spr_pct.median():.1%}  (0DTE OTM puts are wide)")
    print(f"  credit  conservative(bid/ask) mean={df.cred_cons.mean():.3f} | mid-to-mid mean={df.cred_mid.mean():.3f}  -> spread cost on the credit = {df.cred_mid.mean()-df.cred_cons.mean():.3f}/sh")
    if len(g)>=30:
        for col,lab in [('net_cons','CONSERVATIVE bid/ask'),('net_midhaircut','MID minus 25%-spread haircut'),('net_mid','MID (optimistic ceiling)')]:
            boot=RP.block_boot_mean(g[col].values,g['day'].values,reps=2000)
            lo,hi=np.percentile(boot,2.5),np.percentile(boot,97.5)
            print(f"  gate0.65 {lab:30}: exp={g[col].mean():+.4f} CI[{lo:+.4f},{hi:+.4f}]")
