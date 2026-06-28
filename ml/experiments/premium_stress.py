"""Crash-stress + per-year breakdown of the 0DTE SPY put-spread (the WATCHLIST candidate).

[research-lab 2026-06-20] Decides whether the premium-seller graduates toward tradeable or stays watchlist.
The whole risk is the tail: defined-risk bounds each day at ~-(width-credit), but a CRASH is a CLUSTER of
max-loss days. We quantify: per-year P&L, the daily-loss tail (VaR/CVaR), worst real streaks, and a SYNTHETIC
2020/2018-style crash injected at the equity peak. Runs on cached chains — no API calls.

Run:  export POLYGON_API_KEY=...   # for IE minute import only (chains are cached)
      ml/venv_theta/bin/python ml/experiments/premium_stress.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS

WIDTH = PS.WIDTH


def maxdd(eq):
    return float((np.maximum.accumulate(eq) - eq).max())


def analyze(rows, label):
    rows = sorted(rows, key=lambda r: r['day'])
    net = np.array([r['net'] for r in rows])
    years = np.array([int(str(r['day'])[:4]) for r in rows])
    credit = np.array([r['credit'] for r in rows])
    eq = np.cumsum(net)
    print(f"\n{'='*92}\n{label}: n={len(net)}  total={eq[-1]:+.1f}$/sh  exp={net.mean():+.4f}  "
          f"maxDD={maxdd(eq):.1f}  ann≈{net.mean()*252:+.1f}$/sh·yr")
    # per year
    print(f"  {'year':<6}{'n':>5}{'win':>6}{'exp/t':>9}{'total':>9}{'maxDD':>8}{'worst day':>11}")
    for y in sorted(set(years)):
        m = years == y; nv = net[m]
        e2 = np.cumsum(nv)
        print(f"  {y:<6}{len(nv):>5}{np.mean(nv>0):>6.0%}{nv.mean():>+9.4f}{e2[-1]:>+9.1f}{maxdd(e2):>8.1f}{nv.min():>+11.2f}")
    # daily-loss tail
    p5, p1 = np.percentile(net, 5), np.percentile(net, 1)
    cvar5 = net[net <= p5].mean()
    maxloss = -(WIDTH - credit).max()      # theoretical worst single day (full width breach, smallest credit)
    print(f"  TAIL: 5%VaR={p5:+.2f}  1%VaR={p1:+.2f}  CVaR5%={cvar5:+.2f}  worst-actual={net.min():+.2f}  "
          f"theoretical-maxloss/day≈{maxloss:+.2f}")
    # worst real streaks
    loss_run, mx = 0, 0
    for x in net:
        loss_run = loss_run + 1 if x < 0 else 0
        mx = max(mx, loss_run)
    roll10 = pd.Series(net).rolling(10).sum().min()
    roll20 = pd.Series(net).rolling(20).sum().min()
    print(f"  STREAKS: longest losing run={mx} days  worst-10d={roll10:+.1f}  worst-20d={roll20:+.1f}")
    return net, eq, float(np.median(credit))


def crash_inject(net, eq, med_credit, n_crash_days=15):
    """Inject a synthetic 2020-March-style cluster at the equity PEAK: n_crash_days of near-max loss.
       A -5% to -12% move blows fully through a 0.3-0.5% OTM $5 spread -> max loss = -(width-credit)."""
    maxloss = -(WIDTH - med_credit)
    peak_i = int(np.argmax(eq))                      # inject at the worst possible time (the peak)
    crash = np.full(n_crash_days, maxloss)
    stressed = np.concatenate([net[:peak_i + 1], crash, net[peak_i + 1:]])
    s_eq = np.cumsum(stressed)
    add_dd = maxdd(s_eq) - maxdd(eq)
    print(f"\n  SYNTHETIC CRASH ({n_crash_days} consecutive max-loss days @ {maxloss:+.2f}/sh, injected at equity peak):")
    print(f"    crash cluster loss      = {crash.sum():+.1f}$/sh")
    print(f"    stressed maxDD          = {maxdd(s_eq):.1f}$/sh  (vs {maxdd(eq):.1f} baseline; +{add_dd:.1f})")
    print(f"    years of avg profit to recover the cluster ≈ {abs(crash.sum())/(net.mean()*252):.2f}")
    print(f"    final equity still      = {s_eq[-1]:+.1f}$/sh  ({'POSITIVE — survives' if s_eq[-1] > 0 else 'NEGATIVE — wiped'})")


def main():
    print("Loading cached trades (no API) ...")
    trades = PS.backtest('2022-01-01', '2026-06-10')
    for pct in [0.003, 0.005]:
        net, eq, medc = analyze(trades[pct], f"short ~{pct*100:.2f}% OTM, ${WIDTH:.0f}-wide")
        for ncd in [10, 15, 20]:
            crash_inject(net, eq, medc, ncd)
    print("\nVERDICT: tradeable-with-sizing if it stays NET POSITIVE after a 15-20 day max-loss cluster "
          "AND the stressed drawdown is tolerable at your contract size. Defined risk guarantees no blow-up.")


if __name__ == '__main__':
    main()
