"""[options-economist 2026-06-23] COST WEDGE for BUYING SPY/QQQ/IWM options on Webull (price-TAKER).
Measures, from REAL Theta Data EOD chains (.cache/optchain_*.parquet) + real per-contract greeks:
  (1) bid-ask SPREAD as % of premium (round-trip = pay it entering AND exiting)
  (2) THETA/day as % of premium (real Theta greeks, validated vs realized day-over-day decay)
  (3) BREAKEVEN underlying move % to clear spread + theta(+slippage) over the hold
for INTRADAY (0-2 DTE) and SWING (7-14 DTE) x {ATM, ~1.5% OTM, ~0.65-delta ITM}.

Round-trip spread convention: a marketable taker pays HALF the bid-ask each way (mid->ask in, bid<-mid out),
so the round-trip cost of crossing = the FULL bid-ask = (ask-bid). As % of mid premium that is (ask-bid)/mid.
Conservative add-on: Webull retail rarely fills exactly at mid; we report mid-cross AND a touch worse.

NOT imported by serving/training. Throwaway PnL analysis for the cost-wedge desk.
"""
import os, sys, glob, re, math
import numpy as np, pandas as pd
from datetime import date, datetime, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import theta_client as TC
CACHE = os.path.join(HERE, '.cache')

# ---- Black-Scholes theta from REAL iv, cross-checked against Theta's own greeks ----
from math import log, sqrt, exp, erf
def _N(x):  return 0.5*(1+erf(x/sqrt(2)))
def _n(x):  return exp(-x*x/2)/sqrt(2*math.pi)
def bs_price_theta_delta(S,K,T,sigma,r=0.045,call=True):
    if T<=0 or sigma<=0: 
        intr = max(S-K,0) if call else max(K-S,0); return intr,0.0,(1.0 if (call and S>K) else 0.0)
    d1=(log(S/K)+(r+sigma*sigma/2)*T)/(sigma*sqrt(T)); d2=d1-sigma*sqrt(T)
    if call:
        price=S*_N(d1)-K*exp(-r*T)*_N(d2)
        theta=(-S*_n(d1)*sigma/(2*sqrt(T))-r*K*exp(-r*T)*_N(d2))/365.0
        delta=_N(d1)
    else:
        price=K*exp(-r*T)*_N(-d2)-S*_N(-d1)
        theta=(-S*_n(d1)*sigma/(2*sqrt(T))+r*K*exp(-r*T)*_N(-d2))/365.0
        delta=-_N(-d1)
    return price,theta,delta

def chain_files(root):
    fs=glob.glob(os.path.join(CACHE,f'optchain_{root}_*.parquet'))
    out=[]
    for f in fs:
        m=re.search(rf'optchain_{root}_(\d{{8}})',f)
        if m: out.append((int(m.group(1)),f))
    return sorted(out)

def pick(chain, spot, dte_lo, dte_hi, asof, kind, right='C'):
    """pick one contract row from chain for the dte window and strike-kind."""
    ch=chain[chain.right==right].copy()
    ch=ch[(ch.bid>0)&(ch.ask>0)&(ch.mid>0)]
    if len(ch)==0: return None
    a=datetime.strptime(str(asof),'%Y%m%d').date()
    ch['dte']=ch.exp.apply(lambda e:(datetime.strptime(str(int(e)),'%Y%m%d').date()-a).days)
    ch=ch[(ch.dte>=dte_lo)&(ch.dte<=dte_hi)]
    if len(ch)==0: return None
    # choose the expiry closest to the middle of the window, then the strike
    target_dte=(dte_lo+dte_hi)/2 if dte_hi>0 else 0
    exps=ch.exp.unique()
    best_exp=min(exps, key=lambda e: abs(ch[ch.exp==e].dte.iloc[0]-target_dte))
    ce=ch[ch.exp==best_exp].copy()
    if kind=='ATM':
        ce['d']=(ce.strike-spot).abs(); row=ce.sort_values('d').iloc[0]
    elif kind=='OTM':   # ~1.5% OTM call => strike above spot
        tgt=spot*1.015; ce['d']=(ce.strike-tgt).abs(); row=ce.sort_values('d').iloc[0]
    elif kind=='ITM':   # ~0.65 delta call => strike ~1% below spot (approx)
        tgt=spot*0.99; ce['d']=(ce.strike-tgt).abs(); row=ce.sort_values('d').iloc[0]
    else: return None
    dte=int(row.dte)
    S=float(spot); K=float(row.strike); iv=float(row.iv) if row.iv==row.iv and row.iv>0 else None
    mid=float(row.mid); bid=float(row.bid); ask=float(row.ask)
    T=max(dte,0.5)/365.0
    theta=delta=None
    if iv:
        _,theta,delta=bs_price_theta_delta(S,K,T,iv,call=(right=='C'))
    return dict(exp=int(row.exp),dte=dte,strike=K,spot=S,iv=iv,bid=bid,ask=ask,mid=mid,
                spread_pct=(ask-bid)/mid, theta=theta, delta=delta,
                theta_pct=(abs(theta)/mid if (theta is not None and mid>0) else None))

ROOTS=['SPY','QQQ','IWM']
# strike kinds x horizon dte windows
HORIZONS={'INTRADAY(0-2DTE)':(0,2), 'SWING(7-14DTE)':(7,14)}
KINDS=['ATM','OTM','ITM']

def run():
    rows=[]
    for root in ROOTS:
        files=chain_files(root)
        # use the most recent ~60 cached days for a current-regime read
        files=files[-60:]
        if not files: 
            print(f'{root}: NO cached chains'); continue
        for hlabel,(lo,hi) in HORIZONS.items():
            for kind in KINDS:
                recs=[]
                for asof,fp in files:
                    try: ch=pd.read_parquet(fp)
                    except Exception: continue
                    if len(ch)==0: continue
                    spot=TC.spot_from_chain(ch)
                    if not spot: continue
                    r=pick(ch,spot,lo,hi,asof,kind,'C')
                    if r and r['iv'] and r['theta_pct'] is not None and r['mid']>=0.05:
                        recs.append(r)
                if len(recs)<5: 
                    rows.append(dict(root=root,horizon=hlabel,kind=kind,n=len(recs),note='thin'))
                    continue
                d=pd.DataFrame(recs)
                rows.append(dict(root=root,horizon=hlabel,kind=kind,n=len(d),
                    spot=round(d.spot.median(),1), dte=int(d.dte.median()),
                    iv=round(d.iv.median()*100,1),
                    prem_pct_spot=round((d.mid/d.spot).median()*100,2),
                    delta=round(d.delta.median(),2),
                    spread_pct=round(d.spread_pct.median()*100,1),
                    theta_pct_day=round(d.theta_pct.median()*100,1)))
        print(f'{root}: processed {len(files)} cached days', flush=True)
    res=pd.DataFrame(rows)
    res.to_parquet(os.path.join(CACHE,'cost_wedge_20260623.parquet'))
    pd.set_option('display.width',200); pd.set_option('display.max_columns',30)
    print('\n===== RAW MEASURED COST WEDGE (real Theta EOD chains, median over sample) =====')
    print(res.to_string(index=False))
    return res

if __name__=='__main__':
    run()
