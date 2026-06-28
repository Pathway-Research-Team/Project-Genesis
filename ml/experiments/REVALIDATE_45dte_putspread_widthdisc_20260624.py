"""[options-economist 2026-06-24] RE-VALIDATION of PW4 45-DTE 20-delta put spread.
Re-run SPX(SPXW) FROM CACHE with the architect's two pre-registered gates:
  GATE 1 (width discipline): record realized width sK-lK; report edge with NO width cap vs CAPPED to nominal $75.
  GATE 2 (overlapping-hold honesty): ~6 spreads open at once -> build a concurrent-exposure equity curve,
          report portfolio max-DD and CVaR(5%) in DOLLARS, not naive per-trade worst.
Settle formula = corrected: owed = max(0,sK-Se) - max(0,lK-Se) (longer_dte_crash.py:60).
Day-block CI clustered by EXPIRY (each Friday = one cluster). Pure cache read; no network; no Theta key.
Reason: the only honest unlock for a CI-includes-zero, tail-sampled lead is width-discipline + concurrent-DD truth.
Revisit: stable as a re-validation harness; forward resolution is the actual unlock, not more in-sample slicing.
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(HERE, '.cache')
RNG = np.random.default_rng(7); FEE = 0.40; WIDTH = 75.0; TGT_DELTA = 0.20

def dparse(x): s=str(x); return dt.date(int(s[:4]),int(s[4:6]),int(s[6:8]))

def settle_spot(exp):
    fp = os.path.join(CACHE, f'spxw_eod_{int(exp.strftime("%Y%m%d"))}.parquet')
    if not os.path.exists(fp): return None
    v = pd.read_parquet(fp); return float(v['s'].iloc[0]) if len(v) else None

def build(width_cap_tol=None):
    vix = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet'))
    cal = sorted(int(pd.Timestamp(d).strftime('%Y%m%d')) for d in vix.index)
    fridays = []; d = dt.date(2018,1,5)
    while d <= dt.date(2026,6,30):
        if d.weekday()==4: fridays.append(d)
        d += dt.timedelta(days=1)
    rows=[]
    for exp in fridays:
        expi=int(exp.strftime('%Y%m%d'))
        target=exp-dt.timedelta(days=45)
        cand=[x for x in cal if x<expi and abs((dparse(x)-target).days)<=4]
        if not cand: continue
        entry=min(cand,key=lambda x:abs((dparse(x)-target).days))
        fp=os.path.join(CACHE,f'spxw_entry_{expi}.parquet')
        if not os.path.exists(fp): continue
        g=pd.read_parquet(fp)
        if g.empty: continue
        g=g.drop_duplicates('strike',keep='last').copy(); g['ad']=g['delta'].abs()
        g=g[(g['ad']>0.02)&(g['ad']<0.5)&(g['bid']>0.20)]
        if len(g)<3: continue
        short=g.iloc[(g['ad']-TGT_DELTA).abs().argmin()]
        sK=float(short['strike']); below=g[g['strike']<=sK-WIDTH]
        if below.empty: continue
        lr=below.iloc[-1]; lK=float(lr['strike'])
        credit=float(short['bid'])-float(lr['ask']); w=sK-lK
        if credit<=0 or credit>=w or w<=0: continue
        # GATE 1: width discipline — reject realized width beyond nominal+tolerance
        if width_cap_tol is not None and w > WIDTH*(1+width_cap_tol): continue
        Se=settle_spot(exp)
        if Se is None: continue
        owed=max(0,sK-Se)-max(0,lK-Se)
        net=credit-owed-FEE
        rows.append(dict(entry=entry,exp=expi,yr=int(str(expi)[:4]),net=net,npw=net/w,
                         risk=w-credit,credit=credit,w=w))
    return pd.DataFrame(rows)

def dayblock_ci(df):
    x=df['npw'].values; days=df['exp'].values; uniq=np.unique(days)
    by={d:x[days==d] for d in uniq}
    bs=[np.concatenate([by[d] for d in RNG.choice(uniq,len(uniq))]).mean() for _ in range(2000)]
    return np.percentile(bs,2.5), np.percentile(bs,97.5), x.mean()

def concurrent_book(df):
    """Overlapping-hold: each spread is open [entry, exp]. Build daily MTM-at-expiry-only book
    (we only have entry credit + expiry settle, so realize net at exp; capital-at-risk = sum of open risk).
    Report peak concurrent count, peak capital-at-risk, equity curve on realized P&L by exp date,
    portfolio max-DD and CVaR(5%) of per-expiry realized P&L."""
    df=df.sort_values('exp').copy()
    # concurrency: count spreads whose [entry,exp] window covers each entry date
    ent=df['entry'].apply(dparse).values; ex=df['exp'].apply(dparse).values
    peak=0
    for e in ent:
        live=sum((ent<=e)&(ex>=e)); peak=max(peak,live)
    # capital at risk peak (dollars): risk*100 summed over concurrently-open
    peak_car=0.0
    for e in ent:
        mask=(ent<=e)&(ex>=e); car=(df['risk'].values[mask]*100).sum(); peak_car=max(peak_car,car)
    # realized equity curve by expiry date (P&L lands at exp)
    by_exp=df.groupby('exp')['net'].sum()*100
    eq=by_exp.cumsum()
    dd=(eq-eq.cummax()).min()
    # CVaR(5%) of per-expiry realized dollars
    pe=by_exp.values; k=max(1,int(np.ceil(0.05*len(pe)))); cvar=np.sort(pe)[:k].mean()
    return peak,peak_car,dd,cvar,by_exp.min()

print("="*78)
for tag,tol in [("NO width cap",None),("WIDTH-CAPPED <=1.13x nominal",0.13)]:
    df=build(tol)
    if len(df)<20: print(f"\n[{tag}] thin n={len(df)}"); continue
    lo,hi,mean=dayblock_ci(df)
    peak,car,dd,cvar,worst=concurrent_book(df)
    sig = "SIG (>0)" if lo>0 else "NOT SIG (CI spans 0)"
    print(f"\n[{tag}]  n={len(df)}  median realized width=${df.w.median():.0f}  max width=${df.w.max():.0f}")
    print(f"  net/$ width {mean:+.4f}  CI[{lo:+.4f},{hi:+.4f}]  {sig}  win {(df.net>0).mean():.0%}")
    print(f"  OVERLAPPING-HOLD: peak concurrent={peak} spreads  peak capital-at-risk=${car:,.0f}")
    print(f"  portfolio realized max-DD=${dd:,.0f}  CVaR(5% of expiries)=${cvar:,.0f}  worst single-expiry=${worst:,.0f}")
    print(f"  by year:")
    for y in sorted(df.yr.unique()):
        s=df[df.yr==y]; print(f"    {y} n={len(s):>3} net/contract=${s.net.mean()*100:>+6.0f} win {(s.net>0).mean():>4.0%} worst=${s.net.min()*100:>+7.0f}")
print("="*78)
