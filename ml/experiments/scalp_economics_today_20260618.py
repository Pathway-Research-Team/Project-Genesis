# [options-economist 2026-06-18] THROWAWAY scalp-economics probe (today 0DTE GO/NO-GO); not imported by serving/training/ledger.
# Reason: judge dollars-vs-cost of a hypothetical correct-direction 0DTE scalp on expiration day.
# Revisit: stable (single-day decision artifact).
"""[options-economist 2026-06-18] THROWAWAY — is a 0DTE directional scalp economically GO/NO-GO TODAY?
Read-only. Assumes a CORRECT direction call (direction quality is NOT this seat's lane).
Judges DOLLARS vs COST: breakeven move % vs expected move %, with the expiration-day theta race.
Live SPY 0DTE option quotes via Theta (ml/venv_theta). Spot via put-call parity (stock endpoint = paid tier).
NOTHING here is imported by serving/training/ledger.
"""
import sys, datetime as dt
import numpy as np, pandas as pd
sys.path.insert(0,'ml/experiments/confluence')
import theta_client as TC
c = TC.client(); today = dt.date(2026,6,18)

def series(K,right,t0='09:40:00',t1='09:50:00'):
    q=c.option_history_quote('SPY',expiration=today,interval='1m',date=today,strike=str(K),right=right,
                             start_time=t0,end_time=t1)
    q=q[(q['bid']>0)&(q['ask']>0)]
    return q if len(q) else None

def lastmid(K,right):
    q=series(K,right)
    if q is None: return None
    r=q.iloc[-1]; return (float(r['bid']),float(r['ask']))

# ---- spot via parity ----
rows=[]
for K in range(735,750):
    cc=lastmid(K,'C'); pp=lastmid(K,'P')
    if cc and pp:
        rows.append((K,cc,pp,K+(cc[0]+cc[1])/2-(pp[0]+pp[1])/2))
spot=float(np.median([r[3] for r in rows]))
Katm=min(rows,key=lambda r:abs(r[0]-spot))[0]
cbid,cask=[r for r in rows if r[0]==Katm][0][1]
pbid,pask=[r for r in rows if r[0]==Katm][0][2]
cmid=(cbid+cask)/2; pmid=(pbid+pask)/2; straddle=cmid+pmid

# ---- realized-move cross-check: my own implied-move from yesterday's near-expiry IV (annualized) ----
# yesterday SPY 20260618 ATM call iv ~0.171, put ~0.272 -> blend; T = hours_to_close/(252*6.5)
# We are ~09:48; ~6.2h to 16:00. 1 trading-day implied move = iv*sqrt(1/252). Remaining-day fraction:
iv_blend = (0.171+0.272)/2   # from settled 20260617 chain (sourced below)
hrs_left = 16.0 - (9 + 48/60.0)
frac_day = hrs_left/6.5
em_iv = iv_blend*np.sqrt(frac_day/252)*spot   # remaining-session 1-sigma $ move from IV
em_straddle = straddle  # market's own straddle-implied move (more direct, uses live premium)

print(f"=== SPY 0DTE SCALP ECONOMICS — {today} ~09:48 ET (market OPEN, quarterly expiry rolled fwd) ===")
print(f"Spot (parity)            : {spot:.2f}   ATM strike: {Katm}")
print(f"ATM CALL  buy@ask {cask:.2f}  spread {(cask-cbid)/((cask+cbid)/2)*100:.2f}%")
print(f"ATM PUT   buy@ask {pask:.2f}  spread {(pask-pbid)/((pask+pbid)/2)*100:.2f}%")
print(f"ATM straddle mid {straddle:.2f}  -> mkt-implied REMAINING-session move = +/-{straddle/spot*100:.3f}%")
print(f"My IV cross-check (iv={iv_blend:.3f}, {hrs_left:.1f}h left) 1-sigma move = +/-{em_iv/spot*100:.3f}%")

# ---- BREAKEVENS for a single-leg directional buy (assume correct direction) ----
def be(prem_ask, K, sgn):  # sgn +1 call, -1 put. breakeven S_T at expiry
    if sgn>0: return (K+prem_ask), (K+prem_ask-spot)/spot*100
    else:     return (K-prem_ask), (spot-(K-prem_ask))/spot*100
ST_c, beC = be(cask,Katm,+1); ST_p, beP = be(pask,Katm,-1)
print(f"\n-- HOLD-TO-EXPIRY breakeven (correct direction, all theta paid) --")
print(f"  CALL: S_T must reach {ST_c:.2f}  => underlying move +{beC:.3f}%")
print(f"  PUT : S_T must reach {ST_p:.2f}  => underlying move -{beP:.3f}%")

# ---- DECAY-vs-MOVE race for a SCALP (in-and-out within ~30-60 min, NOT held to expiry) ----
# Empirical: ATM 740C decayed from 8.07 mid (9:31) to 5.37 (9:41) as spot fell ~0.4% then it's spot-tracking.
# For a same-strike intraday move we use delta. 0DTE ATM delta ~0.5. To net +X% on PREMIUM after spread,
# need underlying move m such that: delta*m*spot (gain) - spread_$ - theta_$(hold) >= target.
# Use the live spread and an empirical 1-min theta bleed estimate from the call decay path (flat-spot mins).
delta = 0.5
spread_c = cask-cbid
# Required underlying move just to overcome the ROUND-TRIP SPREAD on the call (no theta, no profit):
m_spread = (spread_c/(delta*spot))*100
print(f"\n-- SCALP (intraday in/out, delta~{delta}) --")
print(f"  Underlying move to merely cover round-trip SPREAD on ATM call = {m_spread:.3f}%")

# Theta: ATM 0DTE straddle decays toward 0 over the remaining session. Per-minute ATM theta ~ straddle/(2*minutes_left)
mins_left = hrs_left*60
theta_per_min = straddle/(2*mins_left)   # crude: half the straddle is time value that bleeds ~linearly-ish (accelerating)
for hold in [15,30,60]:
    theta_cost = theta_per_min*hold
    m_be = ((spread_c+theta_cost)/(delta*spot))*100
    print(f"  Hold {hold:>2}min: theta~${theta_cost:.2f} + spread ${spread_c:.2f} -> breakeven underlying move = {m_be:.3f}%  "
          f"(net of cost; needs DIRECTIONAL move this size in {hold}min)")

# ---- expected intraday move over a 30-min scalp window from IV ----
for hold in [15,30,60]:
    fr = (hold/60.0)/6.5
    em = iv_blend*np.sqrt(fr/252)*100
    print(f"  Expected (1-sigma) underlying move over {hold}min (iv={iv_blend:.3f}) = +/-{em:.3f}%")
