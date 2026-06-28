# [options-economist 2026-06-16] Throwaway PnL/breakeven for SPY oversold-bounce LONG, trade 6/17.
# Reason: bound shares-EV and option-breakeven with REAL SPY mechanics; no live chain available.
# Revisit: replace IV proxy w/ real NBBO chain when acquired.
import math

S = 750.39          # SPY 6/16 close (given, live Polygon)
ATR_h = 3.14        # current hourly ATR14 (given, live) = 0.42% of S
# Bracket off ~750 entry, CONTRACTED ATR:
tp_pct = 0.5*ATR_h/S      # target move
sl_pct = 2.0*ATR_h/S      # stop move
cost = 0.0005             # 5bp round trip (swingLedger.ts:21 LIVE_COST)

print("=== SHARES ===")
print(f"tp move = +{tp_pct*100:.3f}%  (${0.5*ATR_h:.2f})")
print(f"sl move = -{sl_pct*100:.3f}%  (${2.0*ATR_h:.2f})")

# Net EV at the LIVE win-rate decayed to 2026 (74.2%) AND historical SPY (86.9%).
# Gross avg_win/avg_loss from backtest are tp/sl-anchored; but the CONTRACTED ATR shrinks
# BOTH legs proportionally, so use the live bracket pct as the realized magnitudes.
for wr_label, wr in [("hist SPY 86.9%",0.869),("2026 decayed 74.2%",0.742)]:
    gross_ev = wr*tp_pct - (1-wr)*sl_pct
    net_ev   = gross_ev - cost
    print(f"{wr_label}: gross EV/trade = {gross_ev*100:+.4f}%  net (after 5bp) = {net_ev*100:+.4f}%  "
          f"= ${net_ev*S:+.3f}/share")

# Risk unit = the stop in dollars
print(f"\n1 unit of risk (the stop) = ${2.0*ATR_h:.2f}/share = {sl_pct*100:.2f}% of notional")
print(f"hist net +0.146% was the BACKTEST sample (larger ATR); recompute above is LIVE-ATR-conditioned\n")

print("=== OPTIONS: ATM weekly call breakeven ===")
# IV proxy: cross-check VIX. Hourly ATR 0.42% -> rough daily range ~ ATR_h*sqrt(bars/day).
# 6.5 RTH hours/day. daily sigma ~ 0.42% * sqrt(6.5) ~ 1.07% daily -> annualized 1.07%*sqrt(252)=17%
daily_sigma = (ATR_h/S)*math.sqrt(6.5)
ann_vol = daily_sigma*math.sqrt(252)
print(f"ATR-implied annualized realized vol ~ {ann_vol*100:.1f}%  (consistent w/ VIX mid-teens)")

# Black-Scholes ATM call, T in years. Use IV grid around the proxy.
def bs_call(S,K,T,r,sig):
    if T<=0: return max(S-K,0.0)
    d1=(math.log(S/K)+(r+0.5*sig*sig)*T)/(sig*math.sqrt(T)); d2=d1-sig*math.sqrt(T)
    from math import erf
    N=lambda x:0.5*(1+erf(x/math.sqrt(2)))
    return S*N(d1)-K*math.exp(-r*T)*N(d2)

r=0.045; K=750  # ATM-ish
for dte,label in [(2/365,"2DTE (~Thu exp)"),(4/365,"4DTE (~weekly Fri+1)"),(9/365,"~weekly+ (2wk)")]:
    for iv in [0.14,0.18]:
        prem = bs_call(S,K,dte,r,iv)
        # theta over the ~2-session (2 calendar-day) hold:
        prem_after2d = bs_call(S,K,max(dte-2/365,1e-6),r,iv)  # underlying FLAT, 2 days pass
        theta2d = prem - prem_after2d
        # breakeven underlying move at expiry = premium/S
        be = prem/S
        print(f"{label} IV={iv*100:.0f}%: ATM prem=${prem:.2f}  "
              f"breakeven@exp={be*100:+.2f}%  theta(2d,flat)=${theta2d:.2f}={theta2d/prem*100:.0f}% of prem")

print("\n=== OPTIONS: delta-capture of the +$1.57 target (bracket exits on TOUCH, not expiry) ===")
def bs_call_full(S,K,T,r,sig):
    if T<=0: return (max(S-K,0.0), 1.0 if S>K else 0.0)
    d1=(math.log(S/K)+(r+0.5*sig*sig)*T)/(sig*math.sqrt(T)); d2=d1-sig*math.sqrt(T)
    from math import erf
    N=lambda x:0.5*(1+erf(x/math.sqrt(2)))
    return (S*N(d1)-K*math.exp(-r*T)*N(d2), N(d1))
move=1.57   # the +0.5ATR target in $ underlying
spread_est={ "2DTE ATM":0.05, "4DTE ATM":0.05, "2wk ATM":0.06, "2DTE 35d-OTM":0.04 }  # SPY penny-nickel
print("Assume target hit on ~hourly bar 1-2 of a 1-2 session hold; price ~half theta of hold.")
for dte,lbl in [(2/365,"2DTE ATM"),(4/365,"4DTE ATM"),(9/365,"2wk ATM")]:
    iv=0.16
    prem0,delta=bs_call_full(S,750,dte,r,iv)
    # value if underlying +1.57 and ~1 session (1 cal day) elapsed by the touch
    prem1,_=bs_call_full(S+move,750,max(dte-1/365,1e-6),r,iv)
    gross_opt=prem1-prem0
    sp=spread_est.get(lbl,0.05)
    net_opt=gross_opt - sp - 0.02  # spread + ~2c slippage, per share (x100 contract)
    print(f"{lbl} IV16%: delta={delta:.2f} prem=${prem0:.2f} -> on +$1.57&1d theta: dP=${gross_opt:+.2f} "
          f"net of spread+slip ${net_opt:+.2f}/sh (${net_opt*100:+.0f}/contract)  win? {'YES' if net_opt>0 else 'NO'}")
# OTM 35-delta weekly: cheaper premium, more theta-fragile
prem0,delta=bs_call_full(S,756,4/365,r,0.16)
prem1,_=bs_call_full(S+move,756,max(4/365-1/365,1e-6),r,0.16)
net=(prem1-prem0)-0.04-0.02
print(f"4DTE ~32d-OTM(K756) IV16%: delta={delta:.2f} prem=${prem0:.2f} dP=${prem1-prem0:+.2f} "
      f"net ${net:+.2f}/sh (${net*100:+.0f}/ct)  win? {'YES' if net>0 else 'NO'}")
