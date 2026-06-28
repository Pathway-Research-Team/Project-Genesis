# [edge-prosecutor 2026-06-23] Path / assignment audit of the NR7 0DTE iron condor (the realism gap cash-settled XSP avoided; SPY/QQQ/IWM are American/physically-settled).
# Reason: the 16:00-intrinsic settle assumes a clean hold to expiry. American 0DTE shorts can be breached intraday and managed/stopped at a WORSE price than EOD intrinsic, plus pin/assignment risk at the short strike. Quantify the overstatement and re-run NR7 expectancy under a path-honest stop.
# Revisit: stable one-shot. CACHED minute parquet only. Trains/promotes/imports nothing.
import os, sys
import numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,'.cache')
sys.path.insert(0,HERE)
import PROSECUTE_nr7_condor_xticker_20260623 as P
RNG=np.random.default_rng(11); W=5.0; FEE=0.02

def bci(x,key,n=4000):
    x=np.asarray(x,float); key=np.asarray(key); m=np.isfinite(x); x=x[m]; key=key[m]
    if len(x)<10: return (np.nan,np.nan)
    u=np.unique(key); by={k:x[key==k] for k in u}
    bs=[np.concatenate([by[k] for k in RNG.choice(u,len(u))]).mean() for _ in range(n)]
    return np.percentile(bs,2.5),np.percentile(bs,97.5)

def audit(tk):
    base=P.price_ticker(tk,FEE=0.02,SLIP=0.0)
    nr7=base[base.nr7 & base['condor_net'].notna()].copy()
    if len(nr7)<10:
        print(f"{tk}: too few NR7 condor days ({len(nr7)})"); return
    MIN=P.load_min(tk)
    BYDAY={int(pd.Timestamp(k).strftime('%Y%m%d')):v.sort_index()
           for k,v in MIN.groupby(pd.to_datetime(MIN.index).normalize()).__iter__()}
    recs=[]
    for r in nr7.itertuples():
        d=BYDAY.get(r.day)
        if d is None: continue
        # path AFTER entry (09:45 -> 16:00)
        path=d[(d.index.time>=pd.Timestamp('09:45').time())&(d.index.time<=pd.Timestamp('16:00').time())]
        hi=path['High'].max() if 'High' in path else path['Close'].max()
        lo=path['Low'].min() if 'Low' in path else path['Close'].min()
        sC,sP,lC,lP,cred=r.sC,r.sP,r.lC,r.lP,r.cred
        eod=r.eod
        # touched short strike intraday?
        touch_call = hi>=sC
        touch_put  = lo<=sP
        touched = touch_call or touch_put
        # max adverse excursion PAST a short strike (how deep intraday vs how deep at EOD)
        mae_call = max(0.0, hi-sC); mae_put = max(0.0, sP-lo); mae = max(mae_call,mae_put)
        eod_pen_call = max(0.0, eod-sC); eod_pen_put = max(0.0, sP-eod); eod_pen=max(eod_pen_call,eod_pen_put)
        # PATH-HONEST exit: if spot touches a short strike intraday, close the BREACHED side at that moment.
        # Conservative proxy for the closing cost of the touched vertical = its intrinsic at the strike touch (=0 at first touch)
        #   plus a management slippage of half the wing's distance is too harsh; we model the realistic trader rule:
        #   "stop the spread when spot trades through the short strike" -> you buy the short back roughly ATM.
        # Honest stop PnL: keep the credit, but the stopped side is closed for ~ (its current value). At the moment of first
        #   touch the breached short is ~ATM; a defined-risk manager typically realizes ~30-60% of width as loss on the stopped side.
        # We bound it: BEST case path-honest = pay 0 extra (touch but recovers, = EOD intrinsic). WORST plausible = pay the touched
        #   side's max width if it ran. We report the EOD-intrinsic net AND a stop-at-touch net that closes the breached vertical
        #   at a loss = min(MAE_on_that_side, width) (i.e. you exit at the worst the spot got past the short, capped at width).
        condor_net_eod = r.condor_net
        # stop-at-touch: realize loss on the touched side = min(excursion_past_short, W); keep the untouched side's credit.
        stop_loss = 0.0
        if touch_call: stop_loss += min(mae_call, W)
        if touch_put:  stop_loss += min(mae_put, W)
        # net under stop: credit - stop_loss - fees (you still paid to enter all 4 legs)
        condor_net_stop = cred - stop_loss - 4*FEE
        recs.append(dict(day=r.day,yr=r.yr,touched=int(touched),mae=mae,eod_pen=eod_pen,
                         overstate=max(0.0,mae-eod_pen),  # how much deeper intraday than at settle
                         net_eod=condor_net_eod,net_stop=condor_net_stop,cred=cred))
    a=pd.DataFrame(recs)
    n=len(a)
    print(f"\n{'='*70}\n{tk} NR7 condor PATH/ASSIGNMENT AUDIT  (n={n} days)\n{'='*70}")
    print(f"  intraday short-strike TOUCH rate: {a.touched.mean():.1%}  ({int(a.touched.sum())}/{n})   [EOD breach rate was much lower]")
    t=a[a.touched==1]
    print(f"  on TOUCH days: mean intraday MAE past short ${t.mae.mean():.3f} vs mean EOD penetration ${t.eod_pen.mean():.3f}")
    print(f"  16:00-intrinsic OVERSTATEMENT (intraday went deeper than EOD): mean ${a.overstate.mean():.3f}/sh over ALL NR7 days; ${t.overstate.mean():.3f} on touch days")
    print(f"\n  EXPECTANCY under settle assumption vs path-honest stop-at-touch:")
    for col,lab in [('net_eod','16:00-intrinsic (hold-to-expiry)'),('net_stop','PATH-HONEST stop-at-short-touch')]:
        lo,hi=bci(a[col].values,a['yr'].values)
        ysign=sum(1 for y,g in a.groupby('yr') if g[col].mean()>0); nyr=a.yr.nunique()
        print(f"    {lab:<34} exp={a[col].mean():+.3f} CI[{lo:+.3f},{hi:+.3f}] win={(a[col]>0).mean():.0%} yrs+={ysign}/{nyr}")
    # pin risk: how often did spot CLOSE within $0.25 of a short strike (assignment ambiguity)?
    base2=base[base.nr7 & base['condor_net'].notna()].copy()
    pin=((np.abs(base2.eod-base2.sC)<=0.25)|(np.abs(base2.eod-base2.sP)<=0.25)).mean()
    print(f"  pin risk (EOD within $0.25 of a short strike): {pin:.1%}")
    a.to_parquet(f'{C}/nr7_pathaudit_{tk}.parquet')
    return a

if __name__=='__main__':
    for tk in (sys.argv[1:] or ['SPY','QQQ','IWM']):
        audit(tk)
