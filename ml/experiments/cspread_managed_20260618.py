"""[options-economist 2026-06-18] Does INTRADAY-MANAGING the 0DTE put credit spread (take profit /
time-stop / hard-stop BEFORE expiry settlement) escape the breach tail that killed hold-to-expiry,
and do MID fills flip it? This is the user's Q1 structure: a defined-risk short vertical that is LESS
exposed to theta-tail than hold-to-expiry by exiting early.

Enter @09:35 a $5-wide put credit spread `off` OTM. Then walk the minute path of BOTH legs:
  spread_value(t) = short_mid(t) - long_mid(t)   (cost to close, marked at mid)
  open P&L(t) = entry_credit - spread_value(t)*100   (we sold the spread, want it to decay)
Exit rule: first of
  - TAKE PROFIT at PT_frac of entry credit captured (close the spread cheaply)
  - HARD STOP at SL_mult x entry credit lost
  - TIME STOP at 15:45 (avoid pin/settlement tail)
Fills modeled BOTH ways:
  TAKER : enter sell short@bid/buy long@ask; exit buy short@ask/sell long@bid (cross both, both ways)
  MID   : enter & exit at mid (limit orders earning the spread on average)
Reports win%, avgWin, avgLoss, EXP per fill model, per offset & PT/SL. Reuses cached oqP_*.parquet.
NOT for serving/training.
"""
import os, glob, re
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
WIDTH = 5
OFFSETS = [0.004, 0.006]
PT = 0.50      # take 50% of the credit
SL = 2.0       # stop at 2x credit lost
TIME_STOP = '15:45'

def legpaths(day, strike):
    fp = os.path.join(CACHE, f"oqP_{day}_{strike}.parquet")
    if not os.path.exists(fp): return None
    q = pd.read_parquet(fp)
    if 'min' not in q.columns: return None
    q = q.dropna(subset=['min'])
    q = q[(q['bid']>0)&(q['ask']>0)]
    return q[['min','bid','ask']].drop_duplicates('min').set_index('min')

def sim(day, spot, off, fill):
    Ks = int(round(spot*(1-off))); Kl = Ks - WIDTH
    s = legpaths(day, Ks); l = legpaths(day, Kl)
    if s is None or l is None: return None
    mins = [m for m in s.index if m in l.index and m >= '09:35']
    if len(mins) < 30: return None
    m0 = mins[0]
    sb,sa = s.loc[m0,'bid'], s.loc[m0,'ask']; lb,la = l.loc[m0,'bid'], l.loc[m0,'ask']
    if fill=='TAKER': credit = (sb - la)
    else:            credit = ((sb+sa)/2 - (lb+la)/2)
    if credit <= 0: return None
    credit_d = credit*100
    for m in mins[1:]:
        sbid,sask = s.loc[m,'bid'], s.loc[m,'ask']; lbid,lask = l.loc[m,'bid'], l.loc[m,'ask']
        if fill=='TAKER': close_cost = (sask - lbid)      # buy back short@ask, sell long@bid
        else:            close_cost = ((sbid+sask)/2 - (lbid+lask)/2)
        pnl = (credit - close_cost)*100
        if pnl >= PT*credit_d:           return pnl, 'PT'
        if pnl <= -SL*credit_d:          return pnl, 'SL'
        if m >= TIME_STOP:               return pnl, 'TIME'
    return (credit - close_cost)*100, 'EOD'

def main():
    tab = pd.read_parquet(os.path.join(CACHE,'cspread_days.parquet'))
    print(f"MANAGED 0DTE put credit spread: PT={int(PT*100)}% credit, SL={SL}x, time-stop {TIME_STOP}\n", flush=True)
    print(f"{'fill':>5} {'offset':>7} {'n':>3} {'win%':>5} {'avgWin$':>8} {'avgLoss$':>9} {'EXP$':>7}  exits")
    print('-'*72)
    for fill in ['TAKER','MID']:
        for off in OFFSETS:
            res=[]; exits={}
            for _,r in tab.iterrows():
                o = sim(r['day'], r['spot'], off, fill)
                if o is None: continue
                pnl,why = o; res.append(pnl); exits[why]=exits.get(why,0)+1
            if len(res)<8:
                print(f"{fill:>5} {off*100:6.1f}% n={len(res)} (thin)"); continue
            x=np.array(res); win=(x>0).mean()*100
            aw=x[x>0].mean() if (x>0).any() else 0; al=x[x<0].mean() if (x<0).any() else 0
            print(f"{fill:>5} {off*100:6.1f}% {len(x):3d} {win:4.0f}% {aw:+8.0f} {al:+9.0f} {x.mean():+7.0f}  {exits}")
    print("\nREAD: if MANAGED+MID flips EXP positive, the user's limit-order managed vertical is the live candidate.")
    print(" if still negative, managing out of the tail does NOT create an edge — the spread/decay are the wall.")

if __name__ == '__main__':
    main()

# [options-economist 2026-06-18] throwaway PnL analysis for small-move-capture structure desk
# Reason: decompose credit-spread loss (fill vs tail) + shares-vs-option small-move dollar/cost; NOT imported by serving/training
# Revisit: re-run when >100-day option-quote sample exists to estimate the breach tail honestly
