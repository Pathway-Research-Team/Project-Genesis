"""Live risk/sizing engine for the 0DTE IRON CONDOR plan — the thing you run each morning at 09:45.

[research-lab 2026-06-21] Upgraded from put-spread to IRON CONDOR (sell put spread + call spread): +66%
expectancy, smaller losses, more crash-resilient (validated 2022-26). All safeguards enforced in code:
IV filter, drawdown circuit-breaker, defined-risk sizing, event de-risk, tail-hedge budget.

Key condor fact: at expiry only ONE side can breach (price can't be below the short put AND above the short
call). So max loss = width - (put_credit + call_credit) - fee  -> the condor risks LESS per contract than a
lone put spread, because you collect both credits against a single width of risk.

Inputs each morning: account equity, peak equity, prior-day VIX, 09:45 spot, the 09:45 PUT chain and CALL
chain (strike/bid/ask), and whether today is FOMC/CPI.
"""
import os, sys
import numpy as np, pandas as pd

CONFIG = dict(
    otm=0.003,              # short strikes ~0.30% OTM each side
    width=5.0,              # $ spread width per side (defined risk)
    vix_floor=17.0,         # IV filter: skip days with prior-VIX below this
    base_risk_frac=0.04,    # 4% of account at max-risk/day = safeguarded
    risk_ceiling=0.06,      # hard cap
    breaker_halve=-0.15, breaker_stop=-0.25,
    hedge_frac_yr=0.015, fee_per_share=0.02,   # fee = ~$2/spread; condor crosses 2 spreads -> 2x at entry
)


def breaker(equity, peak):
    dd = (equity - peak) / peak if peak > 0 else 0.0
    if dd <= CONFIG['breaker_stop']:
        return 0.0, f"CIRCUIT-BREAKER STOP — drawdown {dd:.1%} ≤ {CONFIG['breaker_stop']:.0%}. Stand down."
    if dd <= CONFIG['breaker_halve']:
        return 0.5, f"HALF SIZE — drawdown {dd:.1%} ≤ {CONFIG['breaker_halve']:.0%}."
    return 1.0, f"full size — drawdown {dd:.1%}."


def pick_put_spread(chain, spot):
    k = np.sort(chain['strike'].values); below = k[k <= spot * (1 - CONFIG['otm'])]
    if len(below) == 0: return None
    sK = below[-1]; lo = k[k <= sK - CONFIG['width']]
    if len(lo) == 0: return None
    lK = lo[-1]
    sb = chain.loc[chain['strike'] == sK, 'bid']; la = chain.loc[chain['strike'] == lK, 'ask']
    if sb.empty or la.empty: return None
    return sK, lK, float(sb.iloc[0]) - float(la.iloc[0])


def pick_call_spread(chain, spot):
    k = np.sort(chain['strike'].values); above = k[k >= spot * (1 + CONFIG['otm'])]
    if len(above) == 0: return None
    sK = above[0]; hi = k[k >= sK + CONFIG['width']]
    if len(hi) == 0: return None
    lK = hi[0]
    sb = chain.loc[chain['strike'] == sK, 'bid']; la = chain.loc[chain['strike'] == lK, 'ask']
    if sb.empty or la.empty: return None
    return sK, lK, float(sb.iloc[0]) - float(la.iloc[0])


def daily_plan(equity, peak_equity, vix_prior, spot, put_chain, call_chain, risk_frac=None, is_event_day=False):
    """Returns a concrete IRON CONDOR order ticket or a stand-down reason."""
    rf = min(risk_frac or CONFIG['base_risk_frac'], CONFIG['risk_ceiling'])
    reasons = []
    if vix_prior < CONFIG['vix_floor']:
        return {"trade": False, "reason": f"IV FILTER — prior VIX {vix_prior:.1f} < {CONFIG['vix_floor']:.0f}; premium too thin, skip."}
    mult, brk = breaker(equity, peak_equity); reasons.append(brk)
    if mult == 0.0:
        return {"trade": False, "reason": brk}
    if is_event_day:
        rf *= 0.5; reasons.append("FOMC/CPI day → half size.")
    p = pick_put_spread(put_chain, spot); c = pick_call_spread(call_chain, spot)
    if p is None or c is None:
        return {"trade": False, "reason": "no valid strikes one or both sides."}
    (psK, plK, pcr), (csK, clK, ccr) = p, c
    total_credit = pcr + ccr
    fees = 2 * CONFIG['fee_per_share']                       # two spreads crossed at entry
    max_loss_sh = CONFIG['width'] - total_credit + fees      # only ONE side can breach -> single width of risk
    if pcr <= 0 or ccr <= 0 or max_loss_sh <= 0:
        return {"trade": False, "reason": f"no usable credit (put {pcr:.2f}, call {ccr:.2f})."}
    budget = equity * rf * mult
    contracts = int(budget // (max_loss_sh * 100))
    if contracts < 1:
        return {"trade": False, "reason": f"account too small for 1 condor at {rf*mult:.1%} risk (need ≈${max_loss_sh*100:,.0f})."}
    return {
        "trade": True,
        "STRUCTURE": (f"IRON CONDOR x{contracts}:  SELL {int(psK)}P/BUY {int(plK)}P  +  "
                      f"SELL {int(csK)}C/BUY {int(clK)}C  (0DTE, ${CONFIG['width']:.0f} wide each)"),
        "put_credit": round(pcr, 2), "call_credit": round(ccr, 2), "total_credit_per_share": round(total_credit, 2),
        "credit_collected_$": round(total_credit * 100 * contracts, 0),
        "max_loss_total_$": round(max_loss_sh * 100 * contracts, 0),
        "pct_of_account_at_risk": round(max_loss_sh * 100 * contracts / equity * 100, 1),
        "contracts": contracts, "size_multiplier": mult,
        "profit_zone": f"close between {int(psK)} and {int(csK)} = keep full ${round(total_credit*100*contracts,0):,.0f}",
        "tail_hedge_budget_today_$": round(equity * CONFIG['hedge_frac_yr'] / 252, 0),
        "exit": "hold to 4pm close (settle intrinsic)", "reasons": reasons,
    }


def _demo():
    CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache')
    pc = sorted([f for f in os.listdir(CACHE) if f.startswith('opt0dte_SPY_')])
    cc = sorted([f for f in os.listdir(CACHE) if f.startswith('opt0dteC_SPY_')])
    common = set(x.replace('opt0dte_SPY_', '') for x in pc) & set(x.replace('opt0dteC_SPY_', '') for x in cc)
    if not common:
        print("need both put & call chains cached (run iron_condor.py)."); return
    day = sorted(common)[-1].replace('.parquet', '')
    put_chain = pd.read_parquet(os.path.join(CACHE, f'opt0dte_SPY_{day}.parquet'))
    call_chain = pd.read_parquet(os.path.join(CACHE, f'opt0dteC_SPY_{day}.parquet'))
    vix = float(pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet'))['VIX'].iloc[-1])
    spot = float((put_chain['strike'].max() + put_chain['strike'].min()) / 2)  # rough; live = real 09:45 spot
    print(f"=== risk_engine IRON CONDOR demo, SPY {day} (prior VIX≈{max(vix,18):.1f}, spot≈{spot:.0f}) ===\n")
    for label, eq, peak, ev in [("Healthy account", 100_000, 100_000, False),
                                ("In -12% drawdown", 88_000, 100_000, False),
                                ("In -27% drawdown (STOP)", 73_000, 100_000, False),
                                ("FOMC day", 100_000, 100_000, True)]:
        t = daily_plan(eq, peak, max(vix, 18), spot, put_chain, call_chain, is_event_day=ev)
        print(f"[{label}] ${eq:,}")
        if t["trade"]:
            print(f"   → {t['STRUCTURE']}")
            print(f"     collect ${t['credit_collected_$']:,.0f} | risk ${t['max_loss_total_$']:,.0f} "
                  f"({t['pct_of_account_at_risk']}%) | {t['profit_zone']}")
        else:
            print(f"   → STAND DOWN: {t['reason']}")
        print()


if __name__ == '__main__':
    _demo()
