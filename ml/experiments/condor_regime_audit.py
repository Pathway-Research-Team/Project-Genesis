# [calibration-regime-scientist 2026-06-22] Regime audit of SPY+QQQ 0DTE iron condor, 2025-2026.
# Reason: map win/loss days to 09:45-knowable regime; find a stand-down signal that beats foregone premium.
# Revisit: stable (throwaway research script).
"""
Builds per-day condor return-on-risk (RoR) for SPY+QQQ in 2025-2026 from CACHED chains (no API),
joined to 09:45-KNOWABLE regime features only:
  - PRIOR-day VIX, VIX9D, VIX3M, VVIX, term-structure slopes  (point-in-time: yesterday's close)
  - PRIOR-day GEX sign/value (dealer gamma)                    (point-in-time: yesterday's settle)
  - day-of-week, OPEX/quad-witch (calendar, known in advance)
  - PRIOR-day realized |return| (post-big-move flag)           (point-in-time: yesterday's close)
  - 09:45 OPEN GAP vs prior close                              (point-in-time: knowable at 09:45)
  - 09:45 ATM straddle = market's priced expected move         (point-in-time: knowable at 09:45)
All settled at 4pm intrinsic exactly as condor_plan.condor_ror. Fence = FIXED 0.30% OTM, $5 wide.
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
import iron_condor as IC

CACHE = os.path.join(HERE, '.cache')

def cached_odte_days(ticker, start, end):
    import glob, re
    s0=int(start.replace('-','')); e0=int(end.replace('-',''))
    days=set()
    for fp in glob.glob(os.path.join(CACHE, f'opt0dte_{ticker}_*.parquet')):
        m=re.search(rf'opt0dte_{ticker}_(\d{{8}}).parquet', fp)
        if m:
            d=int(m.group(1))
            if s0<=d<=e0: days.add(d)
    return sorted(days)

W = PS.WIDTH; FEE = PS.FEE; OTM = 0.003

def atm_straddle(pch, cch, spot):
    pk = pch['strike'].values; ck = cch['strike'].values
    pa = pk[np.argmin(np.abs(pk - spot))]; ca = ck[np.argmin(np.abs(ck - spot))]
    pr = pch.loc[pch['strike'] == pa]; cr = cch.loc[cch['strike'] == ca]
    if pr.empty or cr.empty: return np.nan
    pm = (float(pr['bid'].iloc[0]) + float(pr['ask'].iloc[0]))/2
    cm = (float(cr['bid'].iloc[0]) + float(cr['ask'].iloc[0]))/2
    return pm + cm

def condor_day(ticker, byday, day):
    spot = PS.spot_at(byday[day], PS.ENTRY); eod = float(byday[day]['Close'].iloc[-1])
    open_px = float(byday[day]['Open'].iloc[0]) if 'Open' in byday[day] else float(byday[day]['Close'].iloc[0])
    pch = PS.chain_0945(day); cch = IC.call_chain(ticker, day)
    if pch.empty or cch.empty or not (spot > 0): return None
    pk = np.sort(pch['strike'].values); ck = np.sort(cch['strike'].values)
    pb = pk[pk <= spot*(1-OTM)]; ca = ck[ck >= spot*(1+OTM)]
    if len(pb)==0 or len(ca)==0: return None
    sP=pb[-1]; lP=pk[pk<=sP-W]; sC=ca[0]; lC=ck[ck>=sC+W]
    if len(lP)==0 or len(lC)==0: return None
    lP=lP[-1]; lC=lC[0]
    cp=IC.spread(pch,sP,lP); cc=IC.spread(cch,sC,lC)
    if cp is None or cc is None or cp<=0 or cc<=0: return None
    total=cp+cc; risk=W-total
    if risk<=0: return None
    po=np.clip(sP-eod,0,W)-np.clip(lP-eod,0,W)
    co=np.clip(eod-sC,0,W)-np.clip(eod-lC,0,W)
    net=total-po-co-2*FEE
    em=atm_straddle(pch,cch,spot)
    return dict(ror=net/risk, net=net, spot=spot, eod=eod, open=open_px,
                em=em, breach_put=(eod<sP), breach_call=(eod>sC),
                intraday_move=abs(eod/spot-1.0))

def build(ticker):
    PS.TICKER=ticker
    mins=PS.spy_minute()
    byday={int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
           for k,v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    days=[d for d in cached_odte_days(ticker,'2022-01-01','2026-06-10') if d in byday]
    rows=[]
    for day in days:
        r=condor_day(ticker,byday,day)
        if r is None: continue
        r['day']=day; r['ticker']=ticker
        rows.append(r)
    return pd.DataFrame(rows)

def main():
    print("Building condor RoR for SPY+QQQ (cached chains)...", flush=True)
    spy=build('SPY'); qqq=build('QQQ')
    df=pd.concat([spy,qqq],ignore_index=True)
    df['date']=pd.to_datetime(df['day'].astype(str),format='%Y%m%d')
    # ---- join 09:45-knowable regime features (all PRIOR-day or 09:45) ----
    vix=pd.read_parquet(f'{CACHE}/vix_termstructure.parquet').sort_index()
    vix_prev=vix.shift(1)  # PRIOR-day close = knowable at next 09:45
    # daily bars for prior-day realized move
    def prior_move(tk):
        d=pd.read_parquet(f'{CACHE}/daily_{tk}_2018_2026.parquet').copy()
        d.index=pd.to_datetime([pd.Timestamp(x) for x in d.index])
        d=d.sort_index()
        d['ret']=d['Close']/d['Close'].shift(1)-1
        return d['ret'].shift(1)  # PRIOR-day return, knowable at today's 09:45
    pm={tk:prior_move(tk) for tk in ['SPY','QQQ']}
    # gex prior-day
    gex={}
    for tk in ['SPY','QQQ']:
        g=pd.read_parquet(f'{CACHE}/gex_history_{tk}.parquet').sort_index()
        gi=pd.Series(g['gex'].values,index=pd.to_datetime(g.index.astype(str),format='%Y%m%d'))
        gex[tk]=gi.shift(1)  # prior-day settle GEX -> known today 09:45
    opex=pd.read_parquet(f'{CACHE}/opex_dates.parquet')
    opex['date']=pd.to_datetime(opex['date'])
    opex_set=set(opex.loc[opex['opex'],'date'].dt.normalize())
    qw_set=set(opex.loc[opex['quad_witch'],'date'].dt.normalize())

    def feat(row):
        d=row['date'].normalize(); tk=row['ticker']
        # nearest prior trading day in vix (asof)
        vp=vix_prev.reindex(vix_prev.index.union([d])).ffill().loc[d] if d in vix_prev.index or True else None
        try:
            vrow=vix.loc[:d].iloc[-2]  # row strictly before today = prior close
        except Exception:
            vrow=None
        pmv=pm[tk].reindex(pm[tk].index.union([d])).sort_index().ffill().get(d,np.nan)
        gv=gex[tk].reindex(gex[tk].index.union([d])).sort_index().ffill().get(d,np.nan)
        return pd.Series(dict(
            VIX_prev=(vrow['VIX'] if vrow is not None else np.nan),
            VIX9D_prev=(vrow['VIX9D'] if vrow is not None else np.nan),
            slope9d30d_prev=(vrow['slope_9d_30d'] if vrow is not None else np.nan),
            VVIX_prev=(vrow['VVIX'] if vrow is not None else np.nan),
            backwardation=(1 if (vrow is not None and vrow['slope_9d_30d']>1.0) else 0),
            prior_ret=pmv, prior_absret=abs(pmv) if pd.notna(pmv) else np.nan,
            gex_prev=gv, gex_sign=(1 if (pd.notna(gv) and gv>0) else (-1 if pd.notna(gv) else 0)),
            dow=d.dayofweek, is_opex=(1 if d in opex_set else 0), is_qw=(1 if d in qw_set else 0),
        ))
    F=df.apply(feat,axis=1)
    out=pd.concat([df,F],axis=1)
    out['gap']=out['open']/ (out['spot']/ (out['open']/out['open']))  # placeholder, recompute below
    # gap = open vs prior close: need prior close from daily bars
    daily={tk:pd.read_parquet(f'{CACHE}/daily_{tk}_2018_2026.parquet') for tk in ['SPY','QQQ']}
    for tk in daily:
        dd=daily[tk].copy(); dd.index=pd.to_datetime([pd.Timestamp(x) for x in dd.index]); daily[tk]=dd.sort_index()
    def gapf(row):
        tk=row['ticker']; d=row['date'].normalize()
        dd=daily[tk]
        prior=dd.loc[:d]
        if len(prior)<2: return np.nan
        pc=float(prior['Close'].iloc[-2])
        return row['open']/pc-1.0
    out['gap']=out.apply(gapf,axis=1)
    out['em_pct']=out['em']/out['spot']
    out.to_parquet(f'{CACHE}/condor_regime_audit_full.parquet')
    print(f"Built {len(out)} condor-days ({(out.ticker=='SPY').sum()} SPY / {(out.ticker=='QQQ').sum()} QQQ)")
    print("date range:",out['date'].min().date(),"->",out['date'].max().date())
    print("cols:",list(out.columns))
    print(out[['date','ticker','ror','VIX_prev','slope9d30d_prev','gex_sign','prior_absret','gap','em_pct','dow','is_opex']].tail(6).to_string())
    # quick missingness
    print("\nmissingness:",{c:int(out[c].isna().sum()) for c in ['VIX_prev','slope9d30d_prev','gex_prev','prior_absret','gap','em_pct']})

if __name__=='__main__':
    main()
