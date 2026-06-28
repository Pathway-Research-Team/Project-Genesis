# [options-economist 2026-06-24] Throwaway: audit PW1 trade economics for hidden inflation.
# Reason: my recon reproduces pathway +0.22/sh; architect got +0.027. Find the ~8x source via trade-level audit.
import os, sys, glob, re
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
CACHE=os.path.join(HERE,'.cache'); FEE=0.02; WIDTH=5.0; SHORT_PCT=0.003; ENTRY='09:45'

def load_min(tk):
    p=f"{CACHE}/min_{tk}_2019-06-01_2026-06-10.parquet"
    if os.path.exists(p): m=pd.read_parquet(p)
    else:
        m=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{CACHE}/min_{tk}_20??-01-01_20??-12-31.parquet"))]).sort_index()
        m=m[~m.index.duplicated(keep='first')]
    return m[(m.index.time>=pd.Timestamp('09:30').time())&(m.index.time<=pd.Timestamp('16:00').time())]

def bd(m):
    return {int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index() for k,v in m.groupby(pd.to_datetime(m.index).normalize())}

tk='QQQ'
m=load_min(tk); BD=bd(m)
probs=pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{CACHE}/wf_preds_early_*_honest.parquet"))],ignore_index=True)
probs['day']=pd.to_datetime(probs['day']).dt.strftime('%Y%m%d').astype(int)
pmap={int(r.day):float(r.prob) for r in probs[probs.ticker==tk].itertuples()}
chain_days=sorted(int(re.search(rf'opt0dte_{tk}_(\d{{8}})\.parquet',f).group(1)) for f in glob.glob(f"{CACHE}/opt0dte_{tk}_*.parquet"))

rows=[]
for day in chain_days:
    if day not in BD or day not in pmap: continue
    md=BD[day]; sub=md[md.index.time<=pd.Timestamp(ENTRY).time()]
    if not len(sub): continue
    spot0=float(sub['Close'].iloc[-1]); eod=float(md['Close'].iloc[-1])
    if not (spot0>0 and eod>0): continue
    ch=pd.read_parquet(f"{CACHE}/opt0dte_{tk}_{day}.parquet")
    if ch.empty: continue
    strikes=np.sort(ch['strike'].values); tgt=spot0*(1-SHORT_PCT)
    cand=strikes[strikes<=tgt]
    if not len(cand): continue
    short_K=cand[-1]; longs=strikes[strikes<=short_K-WIDTH]
    if not len(longs): continue
    long_K=longs[-1]
    sb=float(ch.loc[ch['strike']==short_K,'bid'].iloc[0]); la=float(ch.loc[ch['strike']==long_K,'ask'].iloc[0])
    credit=sb-la; w=short_K-long_K
    if credit<=0 or credit>=w: continue
    owed=max(short_K-eod,0)-max(long_K-eod,0)
    net=credit-owed-FEE
    rows.append(dict(day=day,spot0=spot0,eod=eod,move_pct=(eod-spot0)/spot0*100,short_K=short_K,long_K=long_K,
                     dist_otm_pct=(spot0-short_K)/spot0*100,credit=credit,owed=owed,net=net,prob=pmap[day],
                     breach=(eod<short_K),maxloss=(eod<=long_K)))
df=pd.DataFrame(rows)
print(f"{tk}: n={len(df)}")
print(f"  credit:  mean={df.credit.mean():.3f}  median={df.credit.median():.3f}  min={df.credit.min():.3f} max={df.credit.max():.3f}")
print(f"  short strike OTM dist %: mean={df.dist_otm_pct.mean():.3f}  (target 0.30%)  min={df.dist_otm_pct.min():.3f} max={df.dist_otm_pct.max():.3f}")
print(f"  owed:    mean={df.owed.mean():.3f}  >0 days={int((df.owed>0).sum())}  =width(maxloss) days={int(df.maxloss.sum())}")
print(f"  breach rate (eod<short_K): {df.breach.mean():.3f}   maxloss rate (eod<=long_K): {df.maxloss.mean():.3f}")
print(f"  net: mean={df.net.mean():+.4f}  sum={df.net.sum():+.1f}  worst={df.net.min():+.3f}  best={df.net.max():+.3f}")
print(f"  NET CHECK net=credit-owed-fee identity holds: {np.allclose(df.net, df.credit-df.owed-FEE)}")
# Gated
g=df[df.prob>=0.65]
print(f"\n  GATE 0.65: n={len(g)} mean net={g.net.mean():+.4f}  breach={g.breach.mean():.3f}  maxloss days={int(g.maxloss.sum())}")
# Show the credit vs owed economics: avg credit kept vs avg loss on breach
print(f"  on WIN days (eod>=short_K): mean net={df[~df.breach].net.mean():+.3f}  n={int((~df.breach).sum())}")
print(f"  on BREACH days: mean net={df[df.breach].net.mean():+.3f}  n={int(df.breach.sum())}  mean owed={df[df.breach].owed.mean():.3f}")
# sanity: is short strike sometimes ABOVE spot (negative OTM dist = ITM short)?
print(f"  ITM-at-entry short strikes (dist_otm<0): {int((df.dist_otm_pct<0).sum())}")
# credit as % of width
cw=(df.credit/WIDTH).mean()
print(f"  credit/width: mean={cw:.3f}  -> a ${WIDTH:.0f} spread collecting ~{df.credit.mean():.2f} credit")
# show 8 worst days
print("\n  8 worst days (the tail that should dominate a seller):")
print(df.nsmallest(8,'net')[['day','move_pct','dist_otm_pct','credit','owed','net','prob']].to_string(index=False))
df.to_parquet(f"{CACHE}/pw1_audit_{tk}.parquet")
