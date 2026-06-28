# [edge-prosecutor 2026-06-17] Refuting controls for intraday cross-sectional relative-value / dispersion mean-reversion
# Reason: pre-registered prosecution of the 16th-candidate (RV) before the inventor's favorable numbers
# Revisit: stable (throwaway; nothing here trains/serves/imports)
import pandas as pd, numpy as np
from scipy import stats

CACHE='ml/experiments/.cache/'
RTH_START=pd.Timestamp('09:30').time(); RTH_END=pd.Timestamp('15:55').time()  # leave 5m to exit before close

def load_rth_5m(f):
    df=pd.read_parquet(CACHE+f)
    t=df.index
    df=df[(t.time>=RTH_START)&(t.time<=pd.Timestamp('16:00').time())]
    # resample to 5m on the close, RTH only, per day
    o=df['Open'].resample('5min').first(); h=df['High'].resample('5min').max()
    l=df['Low'].resample('5min').min(); c=df['Close'].resample('5min').last()
    v=df['Volume'].resample('5min').sum()
    bars=pd.DataFrame({'Open':o,'High':h,'Low':l,'Close':c,'Volume':v}).dropna()
    bt=bars.index
    bars=bars[(bt.time>=RTH_START)&(bt.time<=RTH_END)]
    bars['day']=bars.index.normalize()
    return bars

print('loading 5m RTH bars...')
spy=load_rth_5m('min_SPY_2025-01-01_2026-06-10.parquet')
qqq=load_rth_5m('min_QQQ_2019-06-01_2026-06-10.parquet')
iwm=load_rth_5m('min_IWM_2019-06-01_2026-06-10.parquet')
print('5m bars SPY',len(spy),'QQQ',len(qqq),'IWM',len(iwm))

def build_pair(a,b,name):
    # align on common 5m timestamps
    idx=a.index.intersection(b.index)
    A=a.loc[idx]; B=b.loc[idx]
    df=pd.DataFrame(index=idx)
    df['day']=A['day']
    df['ca']=A['Close']; df['cb']=B['Close']
    # intraday returns since session open (relative move within the day)
    df['ra']=A.groupby('day')['Close'].transform(lambda x: x/x.iloc[0]-1)
    df['rb']=B.groupby('day')['Close'].transform(lambda x: x/x.iloc[0]-1)
    # next-bar (5m) log/simple returns for execution (signal at t, enter at t close, exit t+1 close)
    df['fa']=A.groupby('day')['Close'].transform(lambda x: x.shift(-1)/x-1)
    df['fb']=B.groupby('day')['Close'].transform(lambda x: x.shift(-1)/x-1)
    # 1-bar-lagged execution (signal at t, ENTER at t+1 close, exit t+2 close) -> microstructure control
    df['fa_lag']=A.groupby('day')['Close'].transform(lambda x: x.shift(-2)/x.shift(-1)-1)
    df['fb_lag']=B.groupby('day')['Close'].transform(lambda x: x.shift(-2)/x.shift(-1)-1)
    df.name=name
    return df.dropna(subset=['ra','rb'])

pairs={'QQQ-IWM':build_pair(qqq,iwm,'QQQ-IWM'),
       'SPY-QQQ':build_pair(spy,qqq,'SPY-QQQ'),
       'SPY-IWM':build_pair(spy,iwm,'SPY-IWM')}
for k,v in pairs.items(): print('pair',k,'5m obs',len(v),'days',v['day'].nunique(),'span',v['day'].min().date(),v['day'].max().date())

def day_block_bootstrap(per_trade, days, n_iter=1000, seed=7):
    # cluster trades by day, resample days with replacement
    df=pd.DataFrame({'r':per_trade,'day':days})
    g=df.groupby('day')['r'].agg(['sum','count'])
    daylist=g.index.values; rng=np.random.default_rng(seed)
    means=[]
    for _ in range(n_iter):
        samp=rng.choice(len(daylist),size=len(daylist),replace=True)
        tot=g['sum'].values[samp].sum(); cnt=g['count'].values[samp].sum()
        means.append(tot/cnt if cnt>0 else np.nan)
    means=np.array(means)
    return np.nanpercentile(means,2.5), np.nanpercentile(means,97.5)

# === RV SIGNAL: regress rb on ra (beta-implied), residual = dispersion; fade extreme residual ===
COST_BP=10.0/1e4  # 10bp round-trip for the PAIR (2-leg), per the hard constraint

def run_rv(df, z_thresh=2.0, lag=False, name='', cost=COST_BP):
    # rolling intraday beta is overkill; use realized beta of returns-since-open within each day cumulatively is leaky.
    # Use a STATIC full-sample beta of rb~ra (best-case for the edge; if it fails here it fails everywhere).
    beta=np.polyfit(df['ra'],df['rb'],1)[0]
    resid=df['rb']-beta*df['ra']  # b richer(+)/cheaper(-) than beta-implied
    # standardize residual within day (dispersion z); use expanding within-day std to avoid look-ahead? 
    # full-sample std = best case again. residual z:
    rstd=resid.std()
    z=resid/rstd
    sig=pd.Series(0,index=df.index)
    sig[z>z_thresh]=-1   # b too rich vs a -> SHORT b, LONG a (fade: expect b to fall rel a)
    sig[z<-z_thresh]=+1  # b too cheap -> LONG b, SHORT a
    mask=sig!=0
    if mask.sum()==0: return None
    fa,fb=('fa_lag','fb_lag') if lag else ('fa','fb')
    # spread trade pnl: position +1 => long b / short a ; -1 => short b / long a
    pnl=sig*(df[fb]-df[fa])  # gross per-trade spread return
    pnl=pnl[mask]; days=df['day'][mask]
    net=pnl-cost
    n=len(net)
    exp_gross=pnl.mean(); exp_net=net.mean()
    t=stats.ttest_1samp(net.dropna(),0) if n>1 else (np.nan,np.nan)
    lo,hi=day_block_bootstrap(net.values,days.values) if n>5 else (np.nan,np.nan)
    win=(net>0).mean()
    return dict(name=name,beta=round(beta,3),z=z_thresh,lag=lag,n=n,days=days.nunique(),
                gross_bp=exp_gross*1e4,net_bp=exp_net*1e4,win=win,
                ci_lo_bp=lo*1e4 if lo==lo else np.nan,ci_hi_bp=hi*1e4 if hi==hi else np.nan,
                tp=t[1] if isinstance(t,tuple) else t.pvalue)

print('\n================ CONTROL 1+3: RV gross & NET (10bp 2-leg), immediate vs 1-bar-lag execution ================')
rows=[]
for nm,df in pairs.items():
    for z in [1.5,2.0,2.5]:
        for lag in [False,True]:
            r=run_rv(df,z,lag,nm)
            if r: rows.append(r)
res=pd.DataFrame(rows)
pd.set_option('display.width',200,'display.max_columns',30)
print(res.to_string(index=False,float_format=lambda x:f'{x:.3f}'))
res.to_csv('ml/experiments/.cache/rv_prosecution_grid.csv',index=False)

# ============================================================================
# Give the edge its STRONGEST case: hold the spread to reversion (N bars) and to EOD.
# A 1-bar hold understates mean-reversion. Build multi-bar forward spread returns.
# ============================================================================
def fwd_spread(df, hold_bars):
    # forward simple return of each leg over `hold_bars` 5m bars, within same day
    out=df.copy()
    for col,leg in [('Fa','ca'),('Fb','cb')]:
        out[col]=out.groupby('day')[leg].transform(lambda x: x.shift(-hold_bars)/x-1)
    return out

def run_rv_hold(df, z_thresh, hold_bars, lag=False, name='', cost=COST_BP):
    beta=np.polyfit(df['ra'],df['rb'],1)[0]
    resid=df['rb']-beta*df['ra']; z=resid/resid.std()
    sig=pd.Series(0,index=df.index)
    sig[z>z_thresh]=-1; sig[z<-z_thresh]=+1
    d2=fwd_spread(df,hold_bars+(1 if lag else 0))
    if lag:
        d0=fwd_spread(df,1)  # skip first bar for entry, then hold
        # entry at t+1, exit at t+1+hold: forward from t+1
        fa=df.groupby('day')['ca'].transform(lambda x:(x.shift(-1-hold_bars)/x.shift(-1)-1))
        fb=df.groupby('day')['cb'].transform(lambda x:(x.shift(-1-hold_bars)/x.shift(-1)-1))
    else:
        fa=d2['Fa']; fb=d2['Fb']
    mask=(sig!=0)
    pnl=(sig*(fb-fa))[mask]; days=df['day'][mask]
    net=(pnl-cost).dropna(); days=days.loc[net.index]
    if len(net)<6: return None
    lo,hi=day_block_bootstrap(net.values,days.values)
    return dict(name=name,z=z_thresh,hold=hold_bars,lag=lag,n=len(net),days=days.nunique(),
                gross_bp=pnl.mean()*1e4,net_bp=net.mean()*1e4,win=(net>0).mean(),
                ci_lo_bp=lo*1e4,ci_hi_bp=hi*1e4,tp=stats.ttest_1samp(net,0).pvalue)

print('\n================ Give edge best case: HOLD spread to reversion (z=2.0) ================')
rows=[]
for nm,df in pairs.items():
    for hb in [1,3,6,12]:  # 5,15,30,60 min holds
        r=run_rv_hold(df,2.0,hb,False,nm)
        if r: rows.append(r)
hres=pd.DataFrame(rows)
print(hres.to_string(index=False,float_format=lambda x:f'{x:.3f}'))

print('\n================ GROSS-ONLY (cost=0): is there ANY reversion signal at all? ================')
rows=[]
for nm,df in pairs.items():
    for hb in [1,3,6,12]:
        r=run_rv_hold(df,2.0,hb,False,nm,cost=0.0)
        if r: rows.append(dict(name=r['name'],hold=r['hold'],n=r['n'],gross_bp=r['gross_bp'],win=r['win'],ci_lo_bp=r['ci_lo_bp'],ci_hi_bp=r['ci_hi_bp'],tp=r['tp']))
print(pd.DataFrame(rows).to_string(index=False,float_format=lambda x:f'{x:.3f}'))

# ============================================================================
# CONTROL 2: SPY-AUTOCORRELATION / single-ticker mean-reversion null.
# Does a DUMB single-ticker intraday mean-reversion (fade ticker B's own z-score,
# no cross-asset, no second leg, ONE leg cost 5bp) reproduce / dominate the RV gross?
# If single-leg reversion >= the pair reversion, the cross-asset plumbing adds nothing.
# ============================================================================
def run_single_leg(df, leg='cb', rleg='rb', z_thresh=2.0, hold_bars=6, cost=5.0/1e4, name=''):
    z=(df[rleg]-df[rleg].mean())/df[rleg].std()
    sig=pd.Series(0,index=df.index); sig[z>z_thresh]=-1; sig[z<-z_thresh]=+1
    f=df.groupby('day')[leg].transform(lambda x: x.shift(-hold_bars)/x-1)
    mask=sig!=0; pnl=(sig*f)[mask]; days=df['day'][mask]
    net=(pnl-cost).dropna(); days=days.loc[net.index]
    if len(net)<6: return None
    lo,hi=day_block_bootstrap(net.values,days.values)
    return dict(name=name,n=len(net),gross_bp=pnl.mean()*1e4,net_bp=net.mean()*1e4,
                win=(net>0).mean(),ci_lo_bp=lo*1e4,ci_hi_bp=hi*1e4,tp=stats.ttest_1samp(net,0).pvalue)

print('\n================ CONTROL 2: single-ticker mean-reversion null (1 leg, 5bp), hold=6 (30min) ================')
rows=[]
for nm,df in pairs.items():
    b=nm.split('-')[1]
    r=run_single_leg(df,'cb','rb',2.0,6,name=f'{nm} [{b} alone]')
    if r: rows.append(r)
print(pd.DataFrame(rows).to_string(index=False,float_format=lambda x:f'{x:.3f}'))

# ============================================================================
# CONTROL 1 (microstructure): does the tiny GROSS reversion vanish at coarser bars?
# Bid-ask bounce / 1-min noise lives at fine resolution. Re-run QQQ-IWM gross at 15m & 30m
# (resample 5m->15m/30m by taking every 3rd/6th bar) and with a 1-bar entry lag.
# If gross collapses when we (a) coarsen and (b) lag, it was microstructure, not signal.
# ============================================================================
def coarsen(df, k):
    # keep every k-th 5m bar within each day; recompute ra/rb since-open and k-bar forward
    out=df.groupby('day',group_keys=False).apply(lambda g: g.iloc[::k]).copy()
    out['ra']=out.groupby('day')['ca'].transform(lambda x:x/x.iloc[0]-1)
    out['rb']=out.groupby('day')['cb'].transform(lambda x:x/x.iloc[0]-1)
    return out

print('\n================ CONTROL 1: QQQ-IWM GROSS reversion vs bar size & entry lag (cost=0) ================')
rows=[]
df=pairs['QQQ-IWM']
for k,label in [(1,'5m'),(3,'15m'),(6,'30m')]:
    dc=coarsen(df,k) if k>1 else df
    for lag in [False,True]:
        r=run_rv_hold(dc,2.0,1,lag,f'QQQ-IWM {label}',cost=0.0)  # hold 1 coarse bar
        if r: rows.append(dict(bar=label,lag=lag,n=r['n'],gross_bp=r['gross_bp'],win=r['win'],ci_lo_bp=r['ci_lo_bp'],ci_hi_bp=r['ci_hi_bp'],tp=r['tp']))
print(pd.DataFrame(rows).to_string(index=False,float_format=lambda x:f'{x:.3f}'))

# ============================================================================
# CONTROL 4 / regime-fragility: QQQ-IWM (best pair) NET edge by YEAR (drop-best-year robustness)
# ============================================================================
print('\n================ Regime fragility: QQQ-IWM NET by year (z=2, hold=6, 10bp) ================')
df=pairs['QQQ-IWM']
beta=np.polyfit(df['ra'],df['rb'],1)[0]; z=(df['rb']-beta*df['ra']); z=z/z.std()
sig=pd.Series(0,index=df.index); sig[z>2.0]=-1; sig[z<-2.0]=+1
fa=df.groupby('day')['ca'].transform(lambda x:x.shift(-6)/x-1)
fb=df.groupby('day')['cb'].transform(lambda x:x.shift(-6)/x-1)
mask=sig!=0; pnl=(sig*(fb-fa))[mask]; net=(pnl-COST_BP); yr=df.index[mask].year
g=pd.DataFrame({'net_bp':net.values*1e4,'gross_bp':pnl.values*1e4,'yr':yr})
print(g.groupby('yr').agg(n=('net_bp','size'),gross_bp=('gross_bp','mean'),net_bp=('net_bp','mean')).to_string(float_format=lambda x:f'{x:.3f}'))
