"""DEEPER EDGE #7 — EMA-skewed condor (lean the fence with the weak directional tilt).

[research-lab 2026-06-22] Below-EMA50 days tilt UP (+0.11% intraday vs −0.00% above). Too small to TRADE
directionally (doesn't clear a call premium), but maybe enough to LEAN the condor: on below-EMA50 days shift
the whole fence UP by `skew` (give the upside room, sell the put a touch closer); on above-EMA50 shift DOWN.
Compare vs the symmetric condor. SPY, cached chains, no API.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
import iron_condor as IC

W = PS.WIDTH; FEE = PS.FEE


def nearest(strikes, target, side):
    if side == 'put':
        c = strikes[strikes <= target]; return c[-1] if len(c) else None
    c = strikes[strikes >= target]; return c[0] if len(c) else None


def net_ror(pch, cch, spot, eod, sP, sC):
    lP = sP - W; lC = sC + W
    cp = IC.spread(pch, sP, lP); cc = IC.spread(cch, sC, lC)
    if cp is None or cc is None or cp <= 0 or cc <= 0:
        return None
    total = cp + cc; risk = W - total
    if risk <= 0:
        return None
    po = np.maximum(sP - eod, 0) - np.maximum(lP - eod, 0)
    co = np.maximum(eod - sC, 0) - np.maximum(eod - lC, 0)
    return (total - po - co - 2 * FEE) / risk


def main():
    PS.TICKER = 'SPY'
    m = PS.spy_minute()
    byday = {int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
             for k, v in m.groupby(pd.to_datetime(m.index).normalize()).__iter__()}
    dc = pd.Series({d: float(byday[d]['Close'].iloc[-1]) for d in byday})
    ema = dc.ewm(span=50, adjust=False).mean()
    days = [d for d in PS.odte_days('2022-01-01', '2026-06-10') if d in byday]
    dl = list(dc.index)
    below = {dl[i]: bool(dc[dl[i-1]] < ema[dl[i-1]]) for i in range(1, len(dl))}

    res = {'SYMMETRIC': [], 'SKEW 0.10%': [], 'SKEW 0.20%': []}
    for day in days:
        if day not in below:
            continue
        bar = byday[day]; spot = PS.spot_at(bar, '09:45'); eod = float(bar['Close'].iloc[-1])
        if not (spot > 0):
            continue
        pch = PS.chain_0945(day); cch = IC.call_chain('SPY', day)
        if pch.empty or cch.empty:
            continue
        pk = np.sort(pch['strike'].values); ck = np.sort(cch['strike'].values)
        sign = 1.0 if below[day] else -1.0            # below EMA50 -> shift fence UP
        for name, skew in [('SYMMETRIC', 0.0), ('SKEW 0.10%', 0.001), ('SKEW 0.20%', 0.002)]:
            shift = sign * skew
            sP = nearest(pk, spot * (1 - 0.003 + shift), 'put')
            sC = nearest(ck, spot * (1 + 0.003 + shift), 'call')
            if sP is None or sC is None:
                continue
            r = net_ror(pch, cch, spot, eod, sP, sC)
            if r is not None:
                res[name].append(r)

    print(f"SPY EMA-skewed condor ({len(days)} days). return-on-risk/trade.\n")
    print(f"{'config':<14}{'n':>5}{'win':>6}{'exp(RoR)':>10}{'avgL':>8}{'worst':>8}{'CVaR5%':>8}{'~CAGR@4%':>10}")
    for name in res:
        a = np.array(res[name])
        if len(a) < 20:
            print(f"{name:<14} thin"); continue
        p5 = np.percentile(a, 5); cvar = a[a <= p5].mean()
        al = a[a < 0].mean() if (a < 0).any() else 0
        cagr = np.prod(1 + 0.04 * a) ** (252 / len(a)) - 1
        print(f"{name:<14}{len(a):>5}{np.mean(a>0):>6.0%}{a.mean():>+10.4f}{al:>+8.3f}{a.min():>+8.2f}"
              f"{cvar:>+8.2f}{cagr*100:>+9.0f}%")
    print("\nREAD: skew helps only if it raises exp or cuts the tail vs SYMMETRIC. If ~equal, the tilt is too")
    print("small to matter and symmetric wins on simplicity.")


if __name__ == '__main__':
    main()
