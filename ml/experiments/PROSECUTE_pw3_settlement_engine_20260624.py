# [edge-prosecutor 2026-06-24] PW3 prosecution: verify the corrected single-source settlement reproduces
# the signed corrected condor numbers from RAW cached chains, offline, with day-block CIs.
# Reason: GREENLIGHT requires the module reproduce SPY~0 / QQQ marginal AND flip the buggy per-leg-clip
#         conclusion. This recomputes both formulas from the SAME cached chains => isolates the formula.
# Revisit: stable (disposable; trains/promotes nothing; reads only local .cache parquet).
import os, sys, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(HERE,'.cache')
WIDTH=5.0; FEE=0.02; OTM=0.003

def daily(ticker):
    df=pd.read_parquet(os.path.join(CACHE,f'daily_{ticker}_2018_2026.parquet'))
    df.index=pd.to_datetime(df.index)
    d={}
    for ts,row in df.iterrows():
        d[int(ts.strftime('%Y%m%d'))]=(float(row['Open']),float(row['Close']))
    return d

def chain(ticker,right,day):
    tag='P' if right=='P' else 'C'
    # puts cached as opt0dte_{T}_{day}; calls as opt0dteC_{T}_{day}
    fp=os.path.join(CACHE, (f'opt0dte_{ticker}_{day}.parquet' if right=='P' else f'opt0dteC_{ticker}_{day}.parquet'))
    if not os.path.exists(fp): return None
    df=pd.read_parquet(fp)
    if df is None or len(df)==0 or 'strike' not in df.columns: return None
    return df

def sprd(ch,sK,lK):
    sb=ch.loc[ch['strike']==sK,'bid']; la=ch.loc[ch['strike']==lK,'ask']
    if sb.empty or la.empty: return None
    v=float(sb.iloc[0])-float(la.iloc[0])
    return v

def block_ci(vals,days,iters=2000,seed=7):
    # day-block (cluster) bootstrap by trading day; resample whole days w/ replacement
    rng=np.random.default_rng(seed)
    days=np.asarray(days); vals=np.asarray(vals)
    uniq=np.unique(days)
    means=np.empty(iters)
    for i in range(iters):
        pick=rng.choice(uniq,size=len(uniq),replace=True)
        means[i]=np.concatenate([vals[days==d] for d in pick]).mean()
    return np.percentile(means,2.5), np.percentile(means,97.5)

def run(ticker):
    dl=daily(ticker)
    # day list = days with BOTH put and call cached
    puts=set(int(os.path.basename(f).split('_')[-1].split('.')[0]) for f in glob.glob(os.path.join(CACHE,f'opt0dte_{ticker}_*.parquet')))
    calls=set(int(os.path.basename(f).split('_')[-1].split('.')[0]) for f in glob.glob(os.path.join(CACHE,f'opt0dteC_{ticker}_*.parquet')))
    days=sorted(d for d in (puts&calls) if d in dl)
    buggy=[]; correct=[]; dd=[]
    for day in days:
        o,eod=dl[day]; spot=o  # entry spot proxy = open (09:45 spot not in daily cache; OTM band relative)
        pch=chain(ticker,'P',day); cch=chain(ticker,'C',day)
        if pch is None or cch is None or pch.empty or cch.empty: continue
        pk=np.sort(pch['strike'].values); ck=np.sort(cch['strike'].values)
        pb=pk[pk<=spot*(1-OTM)]; ca=ck[ck>=spot*(1+OTM)]
        if len(pb)==0 or len(ca)==0: continue
        sP=pb[-1]; lPa=pk[pk<=sP-WIDTH]; sC=ca[0]; lCa=ck[ck>=sC+WIDTH]
        if len(lPa)==0 or len(lCa)==0: continue
        lP=lPa[-1]; lC=lCa[0]
        cp=sprd(pch,sP,lP); cc=sprd(cch,sC,lC)
        if cp is None or cc is None or cp<=0 or cc<=0: continue
        total=cp+cc
        # BUGGY: per-leg clip at W
        po_b=np.clip(sP-eod,0,WIDTH)-np.clip(lP-eod,0,WIDTH)
        co_b=np.clip(eod-sC,0,WIDTH)-np.clip(eod-lC,0,WIDTH)
        net_b=total-po_b-co_b-2*FEE
        # CORRECT: per-spread intrinsic capped once at W
        po_c=min(max(sP-eod,0.0)-max(lP-eod,0.0), WIDTH)
        co_c=min(max(eod-sC,0.0)-max(eod-lC,0.0), WIDTH)
        net_c=total-po_c-co_c-2*FEE
        buggy.append(net_b); correct.append(net_c); dd.append(day)
    if len(correct)<30:
        print(f"{ticker}: thin n={len(correct)}"); return
    b=np.array(buggy); c=np.array(correct); dd=np.array(dd)
    lo,hi=block_ci(c,dd)
    print(f"{ticker} CONDOR  n={len(c)}")
    print(f"  BUGGY   exp {b.mean():+.4f}/sh  win {(b>0).mean():.0%}  total {b.sum():+.1f}")
    print(f"  CORRECT exp {c.mean():+.4f}/sh  win {(c>0).mean():.0%}  total {c.sum():+.1f}  day-block CI[{lo:+.4f},{hi:+.4f}]  {'SIG>0' if lo>0 else 'CI INCLUDES 0'}")
    print(f"  inflation: buggy/correct total = {b.sum()/c.sum():.2f}x  fired-on-tail days |move|>2%: {int(((abs(np.array([dl[d][1]/dl[d][0]-1 for d in dd]))>0.02)).sum())}")

for t in ['SPY','QQQ','IWM']:
    run(t)
