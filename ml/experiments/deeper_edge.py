"""DEEPER EDGE #1 — crash-tail avoidance via VIX term-structure regime (cut the tail -> size up safely).

[research-lab 2026-06-21] The put-spread's only real limit is the crash. If a point-in-time signal flags the
dangerous days, standing down on them should cut the big losses while keeping most of the premium -> higher
risk-adjusted return -> safe to size larger. Test signals (all PRIOR-day, no look-ahead):
  - term structure: VIX vs VIX3M  (VIX>VIX3M = BACKWARDATION = stress/crash-prone)
  - front end:      VIX9D vs VIX   (VIX9D>VIX = near-term fear)
  - VIX spike:      VIX > 5-day avg * 1.15
Bucket the SPY+QQQ 0.30% trades; compare expectancy, win, and TAIL (worst day, CVaR5%) on-signal vs off,
then sim the FILTERED strategy (skip flagged days) vs the base.

Run:  set -a && source .env.research.local && set +a ; export POLYGON_API_KEY=...
      ml/venv_theta/bin/python ml/experiments/deeper_edge.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS

CACHE = os.path.join(HERE, '.cache')
WIDTH = PS.WIDTH; HEDGE = 0.015


def trades_ror(ticker):
    PS.TICKER = ticker
    rows = PS.backtest('2022-01-01', '2026-06-10')[0.003]
    return {t['day']: (t['net'], t['net'] / (WIDTH - t['credit'])) for t in rows if WIDTH - t['credit'] > 0}


def termstruct():
    v = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet')).sort_index()
    v.index = [int(pd.Timestamp(d).strftime('%Y%m%d')) for d in v.index]
    days = list(v.index)
    sig = {}
    vix = v['VIX'].values; v9 = v['VIX9D'].values; v3 = v['VIX3M'].values
    roll = pd.Series(vix).rolling(5).mean().values
    for i in range(5, len(days)):                      # prior-day signal -> for trading day days[i]
        j = i - 1
        sig[days[i]] = dict(backwardation=bool(vix[j] > v3[j]),
                            frontfear=bool(v9[j] > vix[j]),
                            spike=bool(vix[j] > roll[j] * 1.15),
                            vix=float(vix[j]))
    return sig


def stats(rets):
    net = np.array([r[0] for r in rets])
    if len(net) < 20:
        return f"n={len(net):<4} (thin)"
    p5 = np.percentile(net, 5); cvar = net[net <= p5].mean()
    return f"n={len(net):<4} win={np.mean(net>0):4.0%} exp={net.mean():+.3f} worst={net.min():+.2f} CVaR5%={cvar:+.2f}"


def sim(day_rets, f=0.04):
    eq = peak = 1.0; curve = [1.0]
    for d in sorted(day_rets):
        r = day_rets[d][1]; m = 1.0
        dd = (eq - peak) / peak; m = 0.0 if dd <= -0.25 else (0.5 if dd <= -0.15 else 1.0)
        eq *= (1 + f * m * r); peak = max(peak, eq); curve.append(eq)
    curve = np.array(curve); yrs = len(day_rets) / 252
    cagr = eq ** (1 / yrs) - 1 - HEDGE
    dd = float(((np.maximum.accumulate(curve) - curve) / np.maximum.accumulate(curve)).max())
    return cagr, dd


def main():
    print("Loading SPY+QQQ trades + term structure ...")
    spy = trades_ror('SPY'); qqq = trades_ror('QQQ'); sig = termstruct()
    days = sorted(set(spy) & set(qqq) & set(sig))
    # combined daily (50/50): use net for tail stats, ror for sim
    base = {d: (0.5*spy[d][0] + 0.5*qqq[d][0], 0.5*spy[d][1] + 0.5*qqq[d][1]) for d in days}
    print(f"common days: {len(days)}\n")

    print("TAIL by regime (SPY+QQQ combined daily net $/sh):")
    for key in ['backwardation', 'frontfear', 'spike']:
        on = [base[d] for d in days if sig[d][key]]
        off = [base[d] for d in days if not sig[d][key]]
        print(f"  {key:14} ON : {stats(on)}")
        print(f"  {'':14} OFF: {stats(off)}")
    print()

    print(f"{'strategy':<34}{'CAGR':>8}{'maxDD':>8}{'days traded':>13}")
    cg, dd = sim(base); print(f"{'BASE (trade every day)':<34}{cg*100:>+7.0f}%{dd*100:>7.0f}%{len(base):>13}")
    for key in ['backwardation', 'frontfear', 'spike']:
        filt = {d: base[d] for d in days if not sig[d][key]}
        cg, dd = sim(filt)
        print(f"{'SKIP ' + key + ' days':<34}{cg*100:>+7.0f}%{dd*100:>7.0f}%{len(filt):>13}")
    # combined filter: skip if backwardation OR spike
    filt = {d: base[d] for d in days if not (sig[d]['backwardation'] or sig[d]['spike'])}
    cg, dd = sim(filt)
    print(f"{'SKIP backwardation OR spike':<34}{cg*100:>+7.0f}%{dd*100:>7.0f}%{len(filt):>13}")
    print("\nGOAL: a filter that CUTS maxDD/CVaR more than it cuts CAGR => better risk-adjusted => safe to size up.")


if __name__ == '__main__':
    main()
