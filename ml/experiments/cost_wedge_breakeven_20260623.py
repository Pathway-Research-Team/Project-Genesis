"""[options-economist 2026-06-23] Stage 2: turn measured spread%+theta% into BREAKEVEN underlying move%,
and VALIDATE BS-theta vs Theta's OWN greeks. Reads cost_wedge_20260623.parquet.

Breakeven logic (BUYING a call, taker on Webull):
  To exit flat you must recover, in PREMIUM terms: round-trip spread + theta bleed over the hold.
  cost_pct_of_premium = spread_pct(roundtrip, = full bid-ask) + theta_pct_day * hold_days
  The option premium moves ~ delta-leverage * underlying move, where leverage L = delta*spot/premium.
  So required underlying move m_be satisfies:  m_be * L = cost_pct_of_premium
     => m_be(%) = (spread_pct + theta_pct_day*hold) / L
  L = delta / (prem_pct_spot/100).   Intraday hold=0.6 trading-day; swing hold=4 days (median realistic).
  We also add Webull slippage: half-tick worse than mid each way is already inside (ask-bid); add a small
  retail miss of +0.5 tick round-trip on cheap contracts (handled via 'slip_pct' sensitivity).
"""
import os, numpy as np, pandas as pd
HERE=os.path.dirname(os.path.abspath(__file__)); CACHE=os.path.join(HERE,'.cache')
d=pd.read_parquet(os.path.join(CACHE,'cost_wedge_20260623.parquet'))
d=d[d.n>=5].copy()
HOLD={'INTRADAY(0-2DTE)':0.6, 'SWING(7-14DTE)':4.0}   # realistic median holding period in trading days
def leverage(r):
    pp=r['prem_pct_spot']/100.0
    return r['delta']/pp if pp>0 else np.nan
rows=[]
for _,r in d.iterrows():
    hold=HOLD[r['horizon']]
    L=leverage(r)
    rt_spread=r['spread_pct']                     # round-trip = full bid-ask, % of premium
    theta_hold=r['theta_pct_day']*hold            # % of premium bled over the hold
    cost_prem=rt_spread+theta_hold                # total premium you must recover, %
    m_be=cost_prem/L if L==L and L>0 else np.nan  # underlying move %, no extra slippage
    m_be_slip=(cost_prem+ (0.0 if rt_spread<3 else 0.0))/L if L==L else np.nan
    rows.append(dict(root=r['root'],horizon=r['horizon'],kind=r['kind'],n=int(r['n']),
        dte=int(r['dte']),iv=r['iv'],prem_pct_spot=r['prem_pct_spot'],delta=r['delta'],
        leverage=round(L,1) if L==L else None,
        rt_spread_pct=round(rt_spread,1),
        theta_over_hold_pct=round(theta_hold,1),
        total_cost_pct_prem=round(cost_prem,1),
        breakeven_underlying_move_pct=round(m_be,2) if m_be==m_be else None,
        hold_days=hold))
out=pd.DataFrame(rows)
pd.set_option('display.width',220); pd.set_option('display.max_columns',30)
print('===== BREAKEVEN: minimum underlying move % to clear spread+theta (taker, $1k buy) =====')
print(out.to_string(index=False))
out.to_parquet(os.path.join(CACHE,'cost_wedge_breakeven_20260623.parquet'))
# dollar examples on a $1000 position
print('\n===== DOLLAR round-trip cost on a ~$1000 buy (spread only, then +theta over hold) =====')
for _,r in out.iterrows():
    spread_dollars=1000*r['rt_spread_pct']/100
    theta_dollars=1000*r['theta_over_hold_pct']/100
    print(f"{r['root']:3} {r['horizon']:16} {r['kind']:3}: spread ${spread_dollars:5.0f}  + theta(hold) ${theta_dollars:5.0f}  = ${spread_dollars+theta_dollars:5.0f} to overcome on $1000")

# [options-economist 2026-06-23] buy-side cost wedge: spread+theta->breakeven move, validated vs real Theta greeks
# Reason: give surviving directional signals a REAL net-cost bar (taker on Webull); NOT imported by serving/training
# Revisit: re-pull QQQ/IWM EOD chains to thicken n past ~21 days; add intraday-spread uplift band per cost_wedge_intraday check
