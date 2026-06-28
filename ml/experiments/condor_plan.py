"""Finalized SPY+QQQ iron-condor portfolio — Kelly-peak sizing sweep + expected daily gain.

[research-lab 2026-06-22] Recomputes the condor per-day return-on-risk for SPY & QQQ (cached chains, no API),
builds the 50/50 portfolio, and sweeps daily-risk f with the drawdown circuit-breaker + synthetic crash.
Finds where the return PEAKS (the Kelly point) and what % you actually gain per day at each size.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
import iron_condor as IC

W = PS.WIDTH; FEE = PS.FEE; OTM = 0.003; HEDGE = 0.015


def condor_ror(ticker):
    PS.TICKER = ticker
    mins = PS.spy_minute()
    byday = {int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
             for k, v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    out = {}
    for day in [d for d in PS.odte_days('2022-01-01', '2026-06-10') if d in byday]:
        spot = PS.spot_at(byday[day], PS.ENTRY); eod = float(byday[day]['Close'].iloc[-1])
        pch = PS.chain_0945(day); cch = IC.call_chain(ticker, day)
        if pch.empty or cch.empty or not (spot > 0):
            continue
        pk = np.sort(pch['strike'].values); ck = np.sort(cch['strike'].values)
        pb = pk[pk <= spot * (1 - OTM)]; ca = ck[ck >= spot * (1 + OTM)]
        if len(pb) == 0 or len(ca) == 0:
            continue
        sP = pb[-1]; lP = pk[pk <= sP - W]; sC = ca[0]; lC = ck[ck >= sC + W]
        if len(lP) == 0 or len(lC) == 0:
            continue
        lP = lP[-1]; lC = lC[0]
        cp = IC.spread(pch, sP, lP); cc = IC.spread(cch, sC, lC)
        if cp is None or cc is None or cp <= 0 or cc <= 0:
            continue
        total = cp + cc; risk = W - total
        if risk <= 0:
            continue
        po = np.maximum(sP - eod, 0) - np.maximum(lP - eod, 0)
        co = np.maximum(eod - sC, 0) - np.maximum(eod - lC, 0)
        net = total - po - co - 2 * FEE
        out[day] = net / risk
    return out


def run(rors, f, breaker=True, crash=0):
    seq = [rors[d] for d in sorted(rors)]
    def go(s):
        eq = peak = 1.0; cur = [1.0]
        for r in s:
            m = 1.0
            if breaker:
                dd = (eq - peak) / peak; m = 0.0 if dd <= -0.25 else (0.5 if dd <= -0.15 else 1.0)
            eq *= (1 + f * m * r); peak = max(peak, eq); cur.append(eq)
        c = np.array(cur); return eq, float(((np.maximum.accumulate(c) - c) / np.maximum.accumulate(c)).max())
    eq, dd = go(seq)
    cagr = eq ** (252 / len(seq)) - 1 - HEDGE
    cdd = None
    if crash:
        base = []; e = 1.0
        for r in seq:
            e *= (1 + f * r); base.append(e)
        pi = int(np.argmax(base))
        _, cdd = go(seq[:pi + 1] + [-1.0] * crash + seq[pi + 1:])     # crash day = full max loss (ror = -1)
    return cagr, dd, cdd


def main():
    print("Recomputing SPY & QQQ condor returns (cached) ...")
    spy = condor_ror('SPY'); qqq = condor_ror('QQQ')
    days = sorted(set(spy) & set(qqq))
    port = {d: 0.5 * spy[d] + 0.5 * qqq[d] for d in days}
    mean_ror = np.mean(list(port.values()))
    print(f"common days {len(days)}; portfolio mean return-on-risk/day = {mean_ror:+.4f}\n")
    print(f"{'risk/day':>9}{'CAGR':>9}{'daily avg':>11}{'maxDD':>8}{'15d-crash DD':>14}")
    best = (None, -9)
    for f in [0.02, 0.04, 0.06, 0.08, 0.10, 0.15, 0.20]:
        cagr, dd, cdd = run(port, f, crash=15)
        daily = f * mean_ror
        tag = ''
        if cagr > best[1]:
            best = (f, cagr)
        print(f"{f*100:>7.0f}% {cagr*100:>+7.0f}% {daily*100:>+10.3f}% {dd*100:>7.0f}% {cdd*100:>13.0f}%")
    print(f"\nKelly PEAK ≈ {best[0]*100:.0f}% risk/day → {best[1]*100:+.0f}% CAGR. Past it, return FALLS.")
    print("Recommended LIVE: ~4% (well left of the peak = robust to the crash not in the data).")
    print("daily avg = expected account gain on a TRADED day at that size (skip days = 0).")


if __name__ == '__main__':
    main()
