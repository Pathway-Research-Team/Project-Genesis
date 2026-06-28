# [options-economist 2026-06-18] THROWAWAY scalp-economics probe (today 0DTE GO/NO-GO); not imported by serving/training/ledger.
# Reason: judge dollars-vs-cost of a hypothetical correct-direction 0DTE scalp on expiration day.
# Revisit: stable (single-day decision artifact).
"""[options-economist 2026-06-18] THROWAWAY — EMPIRICAL decay-vs-move race on TODAY's real 0DTE paths.
Honesty fix over scalp_economics_today: do NOT use a toy linear theta. Instead measure, from the actual
intraday premium series, how much premium an ATM 0DTE option LOSES per minute when the underlying does NOT move
in your favor (pure decay), vs how much it GAINS per favorable %move (effective delta). Then compute the
break-even directional move and compare to the realized + implied move. Read-only; nothing imported.
"""
import sys, datetime as dt
import numpy as np, pandas as pd
sys.path.insert(0,'ml/experiments/confluence')
import theta_client as TC
c=TC.client(); today=dt.date(2026,6,18)

def ser(K,right,t0='09:31:00',t1='12:00:00'):
    q=c.option_history_quote('SPY',expiration=today,interval='1m',date=today,strike=str(K),right=right,
                             start_time=t0,end_time=t1)
    q=q[(q['bid']>0)&(q['ask']>0)].copy()
    q['mid']=(q['bid']+q['ask'])/2
    tcol='timestamp' if 'timestamp' in q.columns else q.columns[0]
    q['t']=pd.to_datetime(q[tcol])
    return q.reset_index(drop=True)

# Reconstruct a spot series from a fixed strike's call-put parity each minute (K=745) for the whole window so far
K=745
cc=ser(K,'C'); pp=ser(K,'P')
m=pd.merge(cc[['t','mid','bid','ask']], pp[['t','mid','bid','ask']], on='t', suffixes=('_c','_p'))
m['spot']=K+m['mid_c']-m['mid_p']
m=m.sort_values('t').reset_index(drop=True)
print(f"window: {m['t'].iloc[0]} -> {m['t'].iloc[-1]}  n={len(m)} min")
print(f"spot path: open~{m['spot'].iloc[0]:.2f}  now~{m['spot'].iloc[-1]:.2f}  range {m['spot'].min():.2f}-{m['spot'].max():.2f}")

# Effective behaviour: regress dCALLmid on dSPOT and dt (minutes) to separate delta from decay.
m['dC']=m['mid_c'].diff(); m['dS']=m['spot'].diff(); m['dt']=1.0
d=m.dropna()
import numpy.linalg as la
X=np.column_stack([d['dS'].values, np.ones(len(d))])  # dC ~ delta*dS + theta_per_min
beta,*_=la.lstsq(X,d['dC'].values,rcond=None)
delta_eff, theta_min = beta
print(f"\nEmpirical ATM CALL: effective delta = {delta_eff:.3f} per $1 spot;  decay = {theta_min:+.4f} $/min (intercept)")
# Use the CURRENT ask & spread for the live entry economics
ent=m.iloc[-1]
cask=ent['ask_c']; cbid=ent['bid_c']; spot=ent['spot']
spread=cask-cbid
print(f"live ATM call ask {cask:.2f} bid {cbid:.2f} spread ${spread:.2f} ({spread/((cask+cbid)/2)*100:.2f}%)")

for hold in [15,30,60]:
    decay_cost = -theta_min*hold        # premium lost to pure time over the hold (if theta_min<0)
    # break-even favorable $move: delta_eff*move = spread + decay_cost
    need_dollar = (spread + max(decay_cost,0))/delta_eff
    need_pct = need_dollar/spot*100
    print(f"  Hold {hold:>2}min: decay ${max(decay_cost,0):.2f} + spread ${spread:.2f} => need +${need_dollar:.2f} favorable = {need_pct:+.3f}% underlying move (empirical delta)")

# expected move benchmarks
straddle = ent['mid_c']+ent['mid_p']
print(f"\nLive ATM straddle mid {straddle:.2f} => mkt-implied REMAINING-session move +/-{straddle/spot*100:.3f}%")
for hold in [15,30,60]:
    # scale full-session straddle move by sqrt(time)
    hrs_left=16.0-(m['t'].iloc[-1].hour+m['t'].iloc[-1].minute/60.0)
    em = (straddle/spot*100)*np.sqrt((hold/60.0)/hrs_left)
    print(f"  expected 1-sigma move over {hold}min (sqrt-scaled from straddle) = +/-{em:.3f}%")
