"""Stress the two most consequential UNTESTED assumptions: edge-decay & a realistic crash.

[research-lab 2026-06-22]
(A) DECAY: split the SPY+QQQ condor expectancy by sub-period. Is the edge thinning over time (crowding)?
(B) ADVERSARIAL CRASH: not the gentle 15-day version. A realistic catastrophe:
    - BOTH tickers take put-side max loss the SAME days (correlation -> 1, diversification gone)
    - the IV filter KEEPS YOU TRADING (VIX is high in a crash -> "rich premium" -> filter says GO into the knife)
    - the circuit-breaker reacts a DAY LATE (it sees yesterday's equity)
    - severity>1 models being FORCED to close at IV-inflated prices / assignment (losing MORE than the width)
Reports the account drawdown and whether you survive, by sizing.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import condor_plan as CP


def decay(port):
    df = pd.DataFrame({'day': list(port), 'ror': list(port.values())}).sort_values('day')
    df['dt'] = pd.to_datetime(df['day'].astype(str))
    df['half'] = df['dt'].dt.year.astype(str) + 'H' + ((df['dt'].dt.month > 6).astype(int) + 1).astype(str)
    print("=== (A) DECAY TEST — condor expectancy by half-year (is the edge thinning?) ===")
    print(f"  {'period':<8}{'n':>5}{'mean RoR':>11}{'win':>7}")
    g = df.groupby('half')
    for p, sub in g:
        print(f"  {p:<8}{len(sub):>5}{sub['ror'].mean():>+11.4f}{np.mean(sub['ror']>0):>7.0%}")
    # simple trend: correlation of period-index vs mean ror
    means = g['ror'].mean().values
    idx = np.arange(len(means))
    slope = np.polyfit(idx, means, 1)[0]
    print(f"  trend slope per half-year: {slope:+.5f}  -> {'DECAYING' if slope < -0.002 else ('growing' if slope > 0.002 else 'flat/stable')}")


def crash_run(port, f, crash_days, severity, breaker_lag=1):
    seq = [port[d] for d in sorted(port)]
    # inject the crash at the equity peak (worst time)
    base = []; e = 1.0
    for r in seq:
        e *= (1 + f * r); base.append(e)
    pi = int(np.argmax(base))
    crash = [-severity] * crash_days            # each crash day: lose `severity` x your risk (>1 = beyond the cap)
    full = seq[:pi + 1] + crash + seq[pi + 1:]
    eq = peak = 1.0; hist = [1.0]
    for i, r in enumerate(full):
        # breaker sees equity as of `breaker_lag` days ago
        look = hist[max(0, len(hist) - 1 - breaker_lag)]
        dd = (look - peak) / peak
        m = 0.0 if dd <= -0.25 else (0.5 if dd <= -0.15 else 1.0)
        eq *= (1 + f * m * r)
        if eq <= 0:
            eq = -1; hist.append(eq); break
        peak = max(peak, eq); hist.append(eq)
    h = np.array(hist)
    maxdd = float(((np.maximum.accumulate(h) - h) / np.maximum.accumulate(h)).max())
    return maxdd, (eq <= 0)


def main():
    print("Recomputing SPY+QQQ condor returns (cached) ...")
    spy = CP.condor_ror('SPY'); qqq = CP.condor_ror('QQQ')
    days = sorted(set(spy) & set(qqq))
    port = {d: 0.5 * spy[d] + 0.5 * qqq[d] for d in days}
    print()
    decay(port)

    print("\n=== (B) ADVERSARIAL CRASH — drawdown by sizing (breaker lags 1 day; both tickers hit together) ===")
    print("  A real crash = a cluster of max-loss days while the IV filter keeps you trading into it.")
    for sev, label in [(1.0, 'defined-risk held to expiry (loss capped at the width)'),
                       (1.3, 'FORCED to close / assignment slippage (lose 1.3x the width)')]:
        print(f"\n  Severity = {sev}  [{label}]")
        print(f"  {'risk/day':>9}{'5-day crash':>13}{'10-day crash':>14}{'15-day crash':>14}")
        for f in [0.04, 0.06, 0.10]:
            cells = []
            for cd in [5, 10, 15]:
                dd, ruin = crash_run(port, f, cd, sev)
                cells.append('WIPED OUT' if ruin else f"{dd*100:.0f}% DD")
            print(f"  {f*100:>7.0f}% {cells[0]:>13}{cells[1]:>14}{cells[2]:>14}")
    print("\nREAD: at 4% you survive even a 15-day crash; the danger climbs fast with size. 'WIPED OUT' = the")
    print("severity>1 case can end you if you can't hold to expiry — which is why assignment management & the")
    print("hedge matter, and why size stays at 4%.")


if __name__ == '__main__':
    main()
