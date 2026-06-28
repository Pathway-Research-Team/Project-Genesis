"""DEEPER EDGE #5 — EXPECTED-MOVE-sized iron condor (let the options market set the fence width).

[research-lab 2026-06-22] User intuition: high-vol days are dangerous for the condor. The SOUND version isn't
to *predict* vol (we proved skipping high-VIX days HURTS, #1) — it's to size the fence to the market's OWN
expected move (the 0DTE ATM straddle), so the strikes auto-widen when a big move is priced in.

Compare strike placement: FIXED 0.30% OTM (current) vs k × expected-move (k = ATM-straddle multiple).
Hypothesis to check honestly: for fairly-priced options the EXPECTANCY is ~constant across strikes (you're
always selling the same VRP) — what changes is win-rate and the TAIL. A smoother tail would let you size up.

SPY, cached chains, no API. Run: ml/venv_theta/bin/python ml/experiments/em_condor.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
import iron_condor as IC

W = PS.WIDTH; FEE = PS.FEE


def atm_straddle(pch, cch, spot):
    """Expected-move proxy = ATM put mid + ATM call mid (the 0DTE straddle price)."""
    pk = pch['strike'].values; ck = cch['strike'].values
    pa = pk[np.argmin(np.abs(pk - spot))]; ca = ck[np.argmin(np.abs(ck - spot))]
    pr = pch.loc[pch['strike'] == pa]; cr = cch.loc[cch['strike'] == ca]
    if pr.empty or cr.empty:
        return None
    pm = (float(pr['bid'].iloc[0]) + float(pr['ask'].iloc[0])) / 2
    cm = (float(cr['bid'].iloc[0]) + float(cr['ask'].iloc[0])) / 2
    return pm + cm


def condor_net(pch, cch, spot, eod, sP, sC):
    lP = sP - W; lC = sC + W
    cp = IC.spread(pch, sP, lP); cc = IC.spread(cch, sC, lC)
    if cp is None or cc is None or cp <= 0 or cc <= 0:
        return None
    total = cp + cc; risk = W - total
    if risk <= 0:
        return None
    po = np.maximum(sP - eod, 0) - np.maximum(lP - eod, 0)
    co = np.maximum(eod - sC, 0) - np.maximum(eod - lC, 0)
    net = total - po - co - 2 * FEE
    return net, risk


def nearest(strikes, target, side):
    if side == 'put':
        c = strikes[strikes <= target]; return c[-1] if len(c) else None
    c = strikes[strikes >= target]; return c[0] if len(c) else None


def main():
    PS.TICKER = 'SPY'
    mins = PS.spy_minute()
    byday = {int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
             for k, v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    days = [d for d in PS.odte_days('2022-01-01', '2026-06-10') if d in byday]

    configs = {'FIXED 0.30% OTM': ('pct', 0.003),
               'EM × 0.5': ('em', 0.5), 'EM × 0.75': ('em', 0.75),
               'EM × 1.0': ('em', 1.0), 'EM × 1.25': ('em', 1.25)}
    res = {k: [] for k in configs}
    for day in days:
        spot = PS.spot_at(byday[day], PS.ENTRY); eod = float(byday[day]['Close'].iloc[-1])
        if not (spot > 0):
            continue
        pch = PS.chain_0945(day); cch = IC.call_chain('SPY', day)
        if pch.empty or cch.empty:
            continue
        pk = np.sort(pch['strike'].values); ck = np.sort(cch['strike'].values)
        em = atm_straddle(pch, cch, spot)
        for name, (mode, k) in configs.items():
            if mode == 'pct':
                tP = spot * (1 - k); tC = spot * (1 + k)
            else:
                if em is None:
                    continue
                tP = spot - k * em; tC = spot + k * em
            sP = nearest(pk, tP, 'put'); sC = nearest(ck, tC, 'call')
            if sP is None or sC is None:
                continue
            r = condor_net(pch, cch, spot, eod, sP, sC)
            if r is not None:
                res[name].append(r[0] / r[1])         # return-on-risk (comparable across strike widths)

    print(f"SPY condor — strike placement comparison ({len(days)} days). All as return-on-risk/trade.\n")
    print(f"{'config':<18}{'n':>5}{'win':>6}{'exp(RoR)':>10}{'avgW':>8}{'avgL':>8}{'worst':>8}{'CVaR5%':>8}{'~CAGR@4%':>10}")
    for name in configs:
        a = np.array(res[name])
        if len(a) < 20:
            print(f"{name:<18} thin"); continue
        p5 = np.percentile(a, 5); cvar = a[a <= p5].mean()
        aw = a[a > 0].mean(); al = a[a < 0].mean() if (a < 0).any() else 0
        # rough CAGR at 4% risk (no breaker, simple) for ranking
        eq = np.prod(1 + 0.04 * a); cagr = eq ** (252 / len(a)) - 1
        print(f"{name:<18}{len(a):>5}{np.mean(a>0):>6.0%}{a.mean():>+10.4f}{aw:>+8.3f}{al:>+8.3f}"
              f"{a.min():>+8.2f}{cvar:>+8.2f}{cagr*100:>+9.0f}%")
    print("\nREAD: if EM-sizing barely changes exp but SHRINKS the tail (worst/CVaR/avgL), it's a smoother "
          "equity curve → you can size up safely. If it also lifts exp, it's a free upgrade.")


if __name__ == '__main__':
    main()
