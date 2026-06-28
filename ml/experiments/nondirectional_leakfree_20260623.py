# [options-economist 2026-06-23] LEAK-FREE re-test: contraction signal must be known at 09:45 entry.
# Reason: the base test's NR7 used TODAY's High-Low (the 7-day-min range) — NOT known at the open. That is a
#         forward-peek (select days that turned out quiet). Legal point-in-time signal = PRIOR-day NR7/inside-bar,
#         plus an open-only signal (gap + prior VIX). Re-price the short-vol cells on the leak-free signal.
# Revisit: this is the decisive leakage gate for the NR7 short-vol LEAD.
import os, glob, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,'.cache')
RNG=np.random.default_rng(11)
df=pd.read_parquet(f'{C}/nondirectional_volcapture_SPY.parquet')  # already has long/short/condor net per day

# rebuild PRIOR-day contraction flags (point-in-time legal at 09:45)
def load_min():
    fs=sorted(glob.glob(f'{C}/min_SPY_*.parquet'))
    use=[f for f in fs if any(y in os.path.basename(f) for y in ['2020-01-01_2020','2021-01-01_2021','2022-01-01_2022','2023-01-01_2023','2024-01-01_2024','2025-01-01_2025-12','2026-01-01_2026-06-10'])]
    m=pd.concat([pd.read_parquet(f) for f in use]).sort_index(); m=m[~m.index.duplicated(keep='first')]
    return m[(m.index.time>=pd.Timestamp('09:30').time())&(m.index.time<=pd.Timestamp('16:00').time())]
MIN=load_min()
daily=MIN.resample('1D').agg(O=('Open','first'),H=('High','max'),L=('Low','min'),Cl=('Close','last')).dropna()
daily['rng']=daily.H-daily.L
daily['nr7t']=daily.rng==daily.rng.rolling(7).min()
daily['ibt']=(daily.H<daily.H.shift(1))&(daily.L>daily.L.shift(1))
daily['di']=daily.index.map(lambda d:int(pd.Timestamp(d).strftime('%Y%m%d')))
daily['nr7_prior']=daily.nr7t.shift(1)   # yesterday was NR7  -> legal today
daily['ib_prior']=daily.ibt.shift(1)
daily['gap_pct']=100*(daily.O/daily.Cl.shift(1)-1).abs()  # today's open gap vs prior close (known at open)
PRIOR={r.di:dict(nr7p=bool(r.nr7_prior) if pd.notna(r.nr7_prior) else False,
                 ibp=bool(r.ib_prior) if pd.notna(r.ib_prior) else False,
                 gap=float(r.gap_pct) if pd.notna(r.gap_pct) else np.nan) for r in daily.itertuples()}
df['nr7p']=df.day.map(lambda d:PRIOR.get(d,{}).get('nr7p',False))
df['ibp']=df.day.map(lambda d:PRIOR.get(d,{}).get('ibp',False))
df['gap']=df.day.map(lambda d:PRIOR.get(d,{}).get('gap',np.nan))

def bci(x,key,n=4000):
    x=np.asarray(x,float); key=np.asarray(key); m=np.isfinite(x); x=x[m]; key=key[m]
    if len(x)<10: return (np.nan,np.nan)
    u=np.unique(key); by={k:x[key==k] for k in u}
    bs=[np.concatenate([by[k] for k in RNG.choice(u,len(u))]).mean() for _ in range(n)]
    return np.percentile(bs,2.5),np.percentile(bs,97.5)
def null_p(sub,allv,n=2000):
    sub=np.asarray(sub,float); sub=sub[np.isfinite(sub)]; allv=np.asarray(allv,float); allv=allv[np.isfinite(allv)]
    k=len(sub); obs=sub.mean()
    draws=np.array([allv[RNG.choice(len(allv),k,replace=False)].mean() for _ in range(n)])
    return float((draws>=obs).mean())
def rep(name,sub,col,slip):
    net=sub[col].values.astype(float); 
    legs=2 if 'short' in col else (4 if 'condor' in col else 2)
    net=net-legs*slip; net=net[np.isfinite(net)]
    if len(net)<20: print(f"  {name:<26} n={len(net):>4} (thin)"); return
    win=np.mean(net>0); lo,hi=bci(net,sub['yr'].values[np.isfinite(sub[col].values.astype(float))])
    yrs=sub.groupby('yr')[col].mean(); ysign=int((yrs>0).sum())
    p=null_p(net,(df[col].values-legs*slip))
    flag=' <==POS-CI' if (np.isfinite(lo) and lo>0) else ''
    print(f"  {name:<26} n={len(net):>4} win={win:>4.0%} exp={net.mean():>+6.3f} CI[{lo:>+6.3f},{hi:>+6.3f}] yrs+={ysign}/{len(yrs)} null_p={p:.3f}{flag}")

print(f"LEAK-FREE entry signals (known at 09:45). slip applied = $0.05/leg (the wedge that killed the 6/22 condor)\n")
SLIP=0.05
for col,lab in [('short_net','SHORT straddle (naked)'),('condor_net','IRON CONDOR (defined)')]:
    print(f"=== {lab}  [slip 5c/leg] ===")
    rep('ALL days',df,col,SLIP)
    rep('PRIOR-day NR7 (LEGAL)',df[df.nr7p],col,SLIP)
    rep('PRIOR-day inside-bar (LEGAL)',df[df.ibp],col,SLIP)
    rep('LEAKY NR7-today (ref)',df[df.nr7],col,SLIP)
    rep('small gap <0.15% (LEGAL)',df[df.gap<0.15],col,SLIP)
    rep('calm VIX<14 (LEGAL)',df[df.vix<14],col,SLIP)
    print()
print("CONTRAST: if PRIOR-day NR7 collapses to ~ALL-days while LEAKY NR7-today stays huge => the edge was the forward-peek.")
