"""[options-economist 2026-06-24] PW4 GATE-1 width-discipline sweep.
The 'net per $ WIDTH' metric is width-normalized, so a sane question: pick the long leg by a TARGET width
band (proper spread construction) and see if a tradeable, edge-positive band exists. Two constructions:
  A) NEAREST-to-nominal long leg (proper): pick lK closest to sK-WIDTH within +/-tol, reject if none.
  B) report realized-width buckets of construction A to see where npw>0 with CI>0.
Pure cache. Reason: confirm whether width-discipline preserves the edge or kills it (architect KILL gate).
Revisit: stable.
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
RNG=np.random.default_rng(7); FEE=0.40; TGT_DELTA=0.20
def dparse(x): s=str(x); return dt.date(int(s[:4]),int(s[4:6]),int(s[6:8]))
def settle_spot(exp):
    fp=os.path.join(CACHE,f'spxw_eod_{int(exp.strftime("%Y%m%d"))}.parquet')
    if not os.path.exists(fp): return None
    v=pd.read_parquet(fp); return float(v['s'].iloc[0]) if len(v) else None
def fridays():
    out=[]; d=dt.date(2018,1,5)
    while d<=dt.date(2026,6,30):
        if d.weekday()==4: out.append(d)
        d+=dt.timedelta(days=1)
    return out
vix=pd.read_parquet(os.path.join(CACHE,'vix_termstructure.parquet'))
cal=sorted(int(pd.Timestamp(d).strftime('%Y%m%d')) for d in vix.index)

def build(target_width, tol):
    rows=[]
    for exp in fridays():
        expi=int(exp.strftime('%Y%m%d')); target=exp-dt.timedelta(days=45)
        cand=[x for x in cal if x<expi and abs((dparse(x)-target).days)<=4]
        if not cand: continue
        entry=min(cand,key=lambda x:abs((dparse(x)-target).days))
        fp=os.path.join(CACHE,f'spxw_entry_{expi}.parquet')
        if not os.path.exists(fp): continue
        g=pd.read_parquet(fp)
        if g.empty: continue
        g=g.drop_duplicates('strike',keep='last').copy(); g['ad']=g['delta'].abs()
        g=g[(g['ad']>0.02)&(g['ad']<0.5)&(g['bid']>0.20)].sort_values('strike')
        if len(g)<3: continue
        short=g.iloc[(g['ad']-TGT_DELTA).abs().argmin()]
        sK=float(short['strike'])
        # PROPER: pick long strike closest to sK-target_width, accept only within tolerance
        below=g[g['strike']<sK].copy()
        if below.empty: continue
        below['wdiff']=(((sK-below['strike'])-target_width).abs())
        lr=below.loc[below['wdiff'].idxmin()]; lK=float(lr['strike']); w=sK-lK
        if abs(w-target_width)>tol: continue   # width discipline: must be near target
        credit=float(short['bid'])-float(lr['ask'])
        if credit<=0 or credit>=w or w<=0: continue
        Se=settle_spot(exp)
        if Se is None: continue
        owed=max(0,sK-Se)-max(0,lK-Se); net=credit-owed-FEE
        rows.append(dict(exp=expi,yr=int(str(expi)[:4]),net=net,npw=net/w,risk=w-credit,credit=credit,w=w))
    return pd.DataFrame(rows)

def ci(df):
    x=df['npw'].values; days=df['exp'].values; uniq=np.unique(days)
    by={d:x[days==d] for d in uniq}
    bs=[np.concatenate([by[d] for d in RNG.choice(uniq,len(uniq))]).mean() for _ in range(2000)]
    return np.percentile(bs,2.5),np.percentile(bs,97.5),x.mean()

print("PROPER WIDTH-DISCIPLINED SPX 45-DTE put spreads (long leg picked NEAR target width):\n")
print(f"{'target_w':>9}{'tol':>5}{'n':>5}{'net/$w':>9}{'CI_low':>9}{'CI_high':>9}{'win':>6}{'sig':>10}")
for tw,tol in [(25,10),(50,12),(75,15),(100,20),(150,25),(200,40)]:
    df=build(tw,tol)
    if len(df)<20:
        print(f"{tw:>9}{tol:>5}{len(df):>5}   thin"); continue
    lo,hi,m=ci(df)
    print(f"{tw:>9}{tol:>5}{len(df):>5}{m:>+9.4f}{lo:>+9.4f}{hi:>+9.4f}{(df.net>0).mean():>6.0%}{('SIG>0' if lo>0 else 'spans0'):>10}")
