# [edge-prosecutor 2026-06-23] AUDIT of 2026-06-17 oversold-snapback-vwap KILL. Throwaway. Reads cached minute parquet directly.
import os, glob
import numpy as np, pandas as pd
CACHE='/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache'
COST=5e-4
def load_min(tk):
    parts=[]
    if tk=='SPY':
        for f in sorted(glob.glob(os.path.join(CACHE,'min_SPY_2*-01-01_2*-12-31.parquet'))):
            parts.append(pd.read_parquet(f))
        for f in sorted(glob.glob(os.path.join(CACHE,'min_SPY_2025-01-01_2026-06-10.parquet'))):
            parts.append(pd.read_parquet(f))
    else:
        parts.append(pd.read_parquet(os.path.join(CACHE,f'min_{tk}_2019-06-01_2026-06-10.parquet')))
    df=pd.concat(parts).sort_index()
    df=df[~df.index.duplicated(keep='first')]
    ren={c:c.capitalize() for c in df.columns if c.lower() in ('open','high','low','close','volume')}
    df=df.rename(columns=ren)
    return df[['Open','High','Low','Close','Volume']]
def to_rth(mdf,minutes):
    rth=mdf[(mdf.index.time>=pd.Timestamp('09:30').time())&(mdf.index.time<pd.Timestamp('16:00').time())]
    agg=rth.resample(f'{minutes}min').agg({'Open':'first','High':'max','Low':'min','Close':'last','Volume':'sum'}).dropna()
    return agg[(agg.index.time>=pd.Timestamp('09:30').time())&(agg.index.time<pd.Timestamp('16:00').time())]
def atr_series(df,n=14):
    h=df['High'].values;l=df['Low'].values;c=df['Close'].values
    pc=np.concatenate([[c[0]],c[:-1]])
    tr=np.maximum(h-l,np.maximum(np.abs(h-pc),np.abs(l-pc)))
    return pd.Series(tr).ewm(alpha=1.0/n,adjust=False).mean().values
def day_groups(df):
    keys=pd.to_datetime(df.index).normalize()
    for k,idx in df.groupby(keys).groups.items():
        yield k,df.loc[idx].sort_index()
def run(tk,D=1.0,S=2.0,warmup=3):
    bars=to_rth(load_min(tk),5); atr=atr_series(bars)
    idxpos={ts:i for i,ts in enumerate(bars.index)}
    br=[];eod=[];tgt=[];days=[]
    for k,d in day_groups(bars):
        if len(d)<warmup+3: continue
        vwap=(np.cumsum(((d['High']+d['Low']+d['Close'])/3).values*d['Volume'].values)/np.maximum(np.cumsum(d['Volume'].values),1e-9))
        O=d['Open'].values;H=d['High'].values;L=d['Low'].values;C=d['Close'].values
        tt=d.index.time;gpos=np.array([idxpos[ts] for ts in d.index]);a=atr[gpos];eodp=C[-1]
        sig=None
        for i in range(warmup,len(d)-1):
            if a[i]<=0 or np.isnan(vwap[i]): continue
            if (vwap[i]-C[i])/a[i]>=D and C[i]<vwap[i]: sig=i;break
        if sig is None or sig+1>=len(d) or tt[sig]>pd.Timestamp('15:30').time(): continue
        E=O[sig+1];ae=a[sig]
        if E<=0: continue
        target=E+D*ae;stop=E-S*ae;exitp=eodp
        for j in range(sig+1,len(d)):
            if L[j]<=stop: exitp=min(O[j],stop) if O[j]<stop else stop;break
            if H[j]>=target: exitp=max(O[j],target) if O[j]>target else target;break
        br.append((exitp-E)/E-COST);eod.append((eodp-E)/E-COST)
        tgt.append(D*ae/E);days.append(np.datetime64(pd.Timestamp(k),'D').astype('int64'))
    return map(np.array,(br,eod,tgt,days))
allbr=[];alleod=[];alltgt=[];alldays=[]
for ti,tk in enumerate(['SPY','QQQ','IWM']):
    br,eod,tgt,days=run(tk)
    print(f"{tk} 5m D1.0/S2.0: n={len(br)} BRKT exp/t={br.mean()*100:+.4f}% win={(br>0).mean():.1%} | EOD exp/t={eod.mean()*100:+.4f}% win={(eod>0).mean():.1%} | medTgt={np.median(tgt)*100:.3f}%")
    allbr+=list(br);alleod+=list(eod);alltgt+=list(tgt);alldays+=list(days+ti*10**7)
allbr=np.array(allbr);alleod=np.array(alleod);alltgt=np.array(alltgt);alldays=np.array(alldays)
print(f"\nPOOLED n={len(allbr)}")
print(f"  BRACKET exp/t={allbr.mean()*100:+.4f}% win={(allbr>0).mean():.1%}")
print(f"  EOD     exp/t={alleod.mean()*100:+.4f}% win={(alleod>0).mean():.1%}")
print(f"  GROSS underlying move (bracket+cost) exp/t={(allbr+COST).mean()*100:+.4f}%  <-- sign option leverage multiplies")
print(f"  median target = {np.median(alltgt)*100:.3f}% of price (the small move an option would lever)")
diff=allbr-alleod
uniq=np.unique(alldays);by={x:diff[alldays==x] for x in uniq}
rng=np.random.default_rng(20260623)
boot=np.array([np.concatenate([by[x] for x in rng.choice(uniq,len(uniq),True)]).mean() for _ in range(1000)])
print(f"  paired bracket-EOD diff={diff.mean()*100:+.4f}% CI95[{np.percentile(boot,2.5)*100:+.4f}%,{np.percentile(boot,97.5)*100:+.4f}%]")
for elast,opt_rt in [(167,0.0099),(100,0.0099)]:
    und=allbr+COST
    opt=und*elast-opt_rt
    print(f"  OPTION proxy elast{elast}x rt0.99%: exp/t(% premium)={opt.mean()*100:+.2f}% win={(opt>0).mean():.1%}")
