"""[options-economist 2026-06-24] PW4 GATE-2: honest concurrent-hold return/DD on the PROPER $75-width book.
Build a margin/buying-power-aware equity curve: at each entry, capital committed = sum of open (risk*100).
Size to a fixed BP budget so the worst concurrent capital-at-risk = the account. Report:
  account-relative max-DD %, CVaR%, and CAGR -- the metrics that must be PUBLISHED (not 90% win).
Compare to a defensive cash/bond benchmark proxy: 'do nothing' = 0% DD, ~0%; the spread must beat risk-adjusted.
Pure cache. Reason: a 90%-win/-tail structure's published metric is DD+CVaR, not win-rate (architect missed-move).
Revisit: stable.
"""
import os, datetime as dt, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
FEE=0.40; TGT_DELTA=0.20; TARGET_W=75.0; TOL=15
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
    short=g.iloc[(g['ad']-TGT_DELTA).abs().argmin()]; sK=float(short['strike'])
    below=g[g['strike']<sK].copy()
    if below.empty: continue
    below['wd']=(((sK-below['strike'])-TARGET_W).abs()); lr=below.loc[below['wd'].idxmin()]
    lK=float(lr['strike']); w=sK-lK
    if abs(w-TARGET_W)>TOL: continue
    credit=float(short['bid'])-float(lr['ask'])
    if credit<=0 or credit>=w or w<=0: continue
    Se=settle_spot(exp)
    if Se is None: continue
    owed=max(0,sK-Se)-max(0,lK-Se); net=credit-owed-FEE
    rows.append(dict(entry=entry,exp=expi,yr=int(str(expi)[:4]),net=net,risk=(w-credit)))
df=pd.DataFrame(rows).sort_values('exp')
ent=df['entry'].apply(dparse).values; ex=df['exp'].apply(dparse).values
# peak capital-at-risk across the book (1 contract each)
peak_car=0.0
for e in ent:
    m=(ent<=e)&(ex>=e); peak_car=max(peak_car,(df['risk'].values[m]*100).sum())
ACCT=peak_car  # size so worst concurrent commitment = full account (max leverage, no margin call)
by_exp=(df.groupby('exp')['net'].sum()*100)
eq=ACCT+by_exp.cumsum()
total_pnl=by_exp.sum()
yrs=(dparse(df['exp'].max())-dparse(df['exp'].min())).days/365.25
cagr=((eq.iloc[-1]/ACCT)**(1/yrs)-1)
maxdd_dollar=(eq-eq.cummax()).min(); maxdd_pct=((eq-eq.cummax())/eq.cummax()).min()
pe=by_exp.values; k=max(1,int(np.ceil(0.05*len(pe)))); cvar=np.sort(pe)[:k].mean()
print(f"PROPER $75-width SPX 45-DTE book, 1 contract/expiry, full-BP sizing (acct=${ACCT:,.0f}):")
print(f"  n={len(df)}  span={yrs:.1f}yr  total P&L=${total_pnl:,.0f}  CAGR={cagr:+.1%}")
print(f"  account-relative MAX DRAWDOWN = {maxdd_pct:+.1%}  (${maxdd_dollar:,.0f})")
print(f"  CVaR(5% worst expiries) = ${cvar:,.0f}  = {cvar/ACCT:+.1%} of account")
print(f"  Calmar (CAGR/|maxDD%|) = {cagr/abs(maxdd_pct):.2f}")
print(f"  worst year P&L: ", {int(y):int(df[df.yr==y]['net'].sum()*100) for y in sorted(df.yr.unique())})
