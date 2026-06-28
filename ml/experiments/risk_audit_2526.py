"""Portfolio-Risk audit of the SPY+QQQ 0DTE iron-condor — 2025-2026 focus.

# [portfolio-risk-architect 2026-06-22] Throwaway audit: corr/Kelly/breaker/hedge in the recent regime.
# Reason: verify the 4%-sizing / diversification / circuit-breaker claims hold out-of-2022-bear-sample.
# Revisit: stable (throwaway research script).

Reuses condor_plan.condor_ror (cached chains, no API). Splits FULL vs 2025-2026.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import condor_plan as CP

def load():
    spy = CP.condor_ror('SPY'); qqq = CP.condor_ror('QQQ')
    days = sorted(set(spy) & set(qqq))
    return spy, qqq, days

def yr(d):  # int YYYYMMDD -> year
    return d // 10000

def block_boot_ci(x, stat=np.mean, block=5, n=2000, seed=0):
    rng = np.random.default_rng(seed); x = np.asarray(x); N = len(x)
    if N == 0: return (np.nan, np.nan)
    nb = int(np.ceil(N / block)); out = []
    for _ in range(n):
        starts = rng.integers(0, max(1, N - block + 1), size=nb)
        idx = np.concatenate([np.arange(s, s + block) for s in starts])[:N]
        out.append(stat(x[idx]))
    return (float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5)))

def section(t): print(f"\n{'='*78}\n{t}\n{'='*78}")

def main():
    spy, qqq, days = load()
    days_2526 = [d for d in days if yr(d) >= 2025]
    days_full = days
    print(f"common days: full={len(days_full)}  2025-2026={len(days_2526)}")

    # ---------- (1) CORRELATION: full vs 2025-26, and on WORST days ----------
    section("(1) SPY/QQQ CONDOR DAILY-RETURN CORRELATION — full vs 2025-2026")
    for label, dd in [('FULL 2022-2026', days_full), ('2025-2026 only', days_2526)]:
        s = np.array([spy[d] for d in dd]); q = np.array([qqq[d] for d in dd])
        port = 0.5 * s + 0.5 * q
        rho = np.corrcoef(s, q)[0, 1]
        # downside / tail correlation: condition on the WORST portfolio days
        for tag, thr in [('all days', None), ('port worst-decile days', 10), ('port worst-5% days', 5)]:
            if thr is None:
                sub = np.ones(len(port), bool)
            else:
                cut = np.percentile(port, thr); sub = port <= cut
            if sub.sum() >= 3:
                rs = np.corrcoef(s[sub], q[sub])[0, 1]
                # fraction of worst-day losses where BOTH sleeves lose
                both_lose = np.mean((s[sub] < 0) & (q[sub] < 0))
                print(f"  {label:<16} {tag:<24} n={sub.sum():>4}  corr={rs:+.2f}  both-sleeves-lose={both_lose:.0%}")
        # diversification benefit: realized vol of port vs avg of single-name vols
        vp = port.std(); vavg = 0.5 * (s.std() + q.std())
        var_red = 1 - vp / vavg
        # same, restricted to worst-decile
        cut = np.percentile(port, 10); m = port <= cut
        vp_t = port[m].std(); vavg_t = 0.5*(s[m].std()+q[m].std())
        print(f"  {label:<16} variance-reduction(all)={var_red:.0%}   on worst-decile={1-vp_t/(vavg_t+1e-12):.0%}\n")

    # ---------- (2) KELLY / SIZING SWEEP: full vs 2025-26 ----------
    section("(2) KELLY/SIZING SWEEP — does the peak move in 2025-2026?")
    for label, dd in [('FULL 2022-2026', days_full), ('2025-2026 only', days_2526)]:
        port = {d: 0.5*spy[d]+0.5*qqq[d] for d in dd}
        mean_ror = np.mean(list(port.values()))
        lo, hi = block_boot_ci(np.array(list(port.values())))
        print(f"\n  [{label}]  n={len(port)}  mean RoR/day={mean_ror:+.4f}  block-CI[{lo:+.4f},{hi:+.4f}]")
        print(f"  {'risk/day':>9}{'CAGR':>9}{'maxDD':>8}{'15d-crash':>11}")
        best = (None, -9)
        for f in [0.02,0.04,0.06,0.08,0.10,0.12,0.15,0.20]:
            cagr, ddd, cdd = CP.run(port, f, crash=15)
            if cagr > best[1]: best=(f,cagr)
            print(f"  {f*100:>7.0f}% {cagr*100:>+7.0f}% {ddd*100:>6.0f}% {cdd*100:>10.0f}%")
        print(f"  -> Kelly PEAK ~{best[0]*100:.0f}% risk/day")

if __name__ == '__main__':
    main()
