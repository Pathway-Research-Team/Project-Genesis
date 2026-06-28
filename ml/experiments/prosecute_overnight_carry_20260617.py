"""[research-lab loop 2026-06-17] PROSECUTION of the one real lead: intraday-momentum -> overnight carry
(up-by-T -> hold overnight). Watchlist B-. Pre-registered next tests, executed here:
  (1) MULTIPLE-TESTING DEFLATION — White's Reality Check (max-stat bootstrap) + Bonferroni across the
      8-cell overnight family (4 decision times x {LS,L}) on the SELECTION EDGE vs unconditional overnight.
  (2) TRUE OUT-OF-SAMPLE SPLIT — pick the best cell on 2019-2022, validate UNTOUCHED on 2023-2026.
  (3) EX-2020 robustness on the selected cell.
  (4) MOO AUCTION-SLIPPAGE stress (+2 / +5 bp on the overnight exit).
The honest statistic is the SELECTION EDGE = E[overnight | signal] - E[overnight | all days, same window],
NOT the raw return (raw return is mostly the overnight beta we already put on watchlist).
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import lateday_continuation_20260617 as LD

CORE = ['SPY', 'QQQ', 'IWM']
COST = RP.COST
RNG = np.random.default_rng(20260617)
DECISIONS = ['14:00', '14:30', '15:00', '15:30']
MODES = [('LS', False), ('L', True)]


def overnight_uncond(df5, decision):
    """Unconditional benchmark: every day, long from post-T bar open to NEXT session open, net cost.
    Returns list of (date, net)."""
    Tt = pd.Timestamp(decision).time()
    days = list(LD.day_groups(df5))
    next_open = {days[i][0]: days[i + 1][1]['Open'].values[0] for i in range(len(days) - 1)}
    out = []
    for k, d in days:
        if k not in next_open:
            continue
        t = d.index.time
        ab = np.where(t <= Tt)[0]
        if len(ab) == 0:
            continue
        ti = ab[-1]
        if ti + 1 >= len(d):
            continue
        e = d['Open'].values[ti + 1]
        if e > 0:
            out.append((k, (next_open[k] - e) / e - COST))
    return out


def build():
    bars = {tk: LD.to_5m_rth(IE._load_minute(tk)) for tk in CORE}
    cells = {}            # (decision,mode) -> dict(cond=[(date,net,year)], uncond=[(date,net,year)])
    for decision in DECISIONS:
        # unconditional benchmark (same for both modes; depends only on decision time)
        unc = []
        for tk in CORE:
            for k, v in overnight_uncond(bars[tk], decision):
                unc.append((k, v, pd.Timestamp(k).year))
        for mlabel, lo in MODES:
            cond = []
            for tk in CORE:
                tr = LD.lateday_trades(bars[tk], decision=decision, long_only=lo, strength=0.0)
                for t in tr:
                    if 'net_on' in t:
                        cond.append((t['date'], t['net_on'], t['year']))
            cells[(decision, mlabel)] = dict(cond=cond, unc=unc)
    return cells


def edge_of(cell, extra_slip=0.0, yr_lo=None, yr_hi=None):
    def filt(rows):
        out = []
        for (k, v, y) in rows:
            if yr_lo is not None and y < yr_lo:
                continue
            if yr_hi is not None and y > yr_hi:
                continue
            out.append((k, v - extra_slip, y))
        return out
    cond = filt(cell['cond']); unc = filt(cell['unc'])
    if len(cond) < 30 or len(unc) < 30:
        return None
    mc = np.mean([v for _, v, _ in cond]); mu = np.mean([v for _, v, _ in unc])
    return dict(edge=mc - mu, cond_mean=mc, unc_mean=mu, n_cond=len(cond), cond=cond, unc=unc)


def daykey(rows):
    return np.array([np.datetime64(pd.Timestamp(k), 'D').astype('int64') for k, _, _ in rows])


def paired_block_boot_edge(cond, unc, reps=3000):
    """Day-block bootstrap of (mean cond - mean unc). Resample the union of days; within each picked day
    take that day's cond and unc obs. Returns bootstrap edge distribution."""
    cd = {}; ud = {}
    for k, v, _ in cond:
        cd.setdefault(np.datetime64(pd.Timestamp(k), 'D'), []).append(v)
    for k, v, _ in unc:
        ud.setdefault(np.datetime64(pd.Timestamp(k), 'D'), []).append(v)
    days = np.array(sorted(set(list(cd.keys()) + list(ud.keys()))))
    out = np.empty(reps)
    for r in range(reps):
        pick = days[RNG.integers(0, len(days), len(days))]
        c = []; u = []
        for d in pick:
            if d in cd: c.extend(cd[d])
            if d in ud: u.extend(ud[d])
        out[r] = (np.mean(c) if c else 0.0) - (np.mean(u) if u else 0.0)
    return out


def main():
    print("Building 8-cell overnight family (4 decision times x {LS,L}) ...", flush=True)
    cells = build()
    keys = list(cells.keys())

    # ---- (1) observed selection edges + per-cell day-block bootstrap one-sided p ----
    print("\n=== 8-cell overnight family: SELECTION EDGE vs unconditional overnight (net 5bp) ===")
    print(f"{'cell':<16}{'n_cond':>7}{'cond%/t':>9}{'uncond%/t':>10}{'edge%/t':>9}{'edgeCIlo':>9}{'edgeCIhi':>9}{'p1side':>8}")
    obs = {}
    boots = {}
    for k in keys:
        e = edge_of(cells[k])
        b = paired_block_boot_edge(e['cond'], e['unc'], reps=3000)
        lo, hi = np.percentile(b, 2.5), np.percentile(b, 97.5)
        p1 = float(np.mean(b <= 0))    # one-sided: P(edge<=0)
        obs[k] = e; boots[k] = b
        lab = f"{k[0]}-{k[1]}"
        print(f"{lab:<16}{e['n_cond']:>7}{e['cond_mean']*100:>+9.3f}{e['unc_mean']*100:>+10.3f}"
              f"{e['edge']*100:>+9.3f}{lo*100:>+9.3f}{hi*100:>+9.3f}{p1:>8.3f}")

    # best cell by observed edge
    best = max(keys, key=lambda k: obs[k]['edge'])
    best_edge = obs[best]['edge']
    print(f"\nBest cell: {best[0]}-{best[1]}  edge={best_edge*100:+.3f}%/t")

    # ---- White's Reality Check: max-stat bootstrap under the null (center each cell at its own mean) ----
    # null-centered bootstrap edge for each cell = boot - observed_edge ; take max across cells per rep.
    reps = boots[keys[0]].shape[0]
    null_max = np.full(reps, -np.inf)
    for k in keys:
        centered = boots[k] - obs[k]['edge']
        null_max = np.maximum(null_max, centered)
    rc_p = float(np.mean(null_max >= best_edge))    # White's Reality Check p-value (FWER)
    # Bonferroni on the best cell's individual p
    best_p1 = float(np.mean(boots[best] <= 0))
    bonf_p = min(1.0, best_p1 * len(keys))
    print(f"  White's Reality Check p (FWER, max-stat) = {rc_p:.3f}")
    print(f"  Bonferroni-adjusted best-cell p          = {bonf_p:.3f}  (raw {best_p1:.3f} x {len(keys)})")

    # ---- (2) TRUE OUT-OF-SAMPLE SPLIT: select on 2019-2022, validate on 2023-2026 ----
    print("\n=== (2) OUT-OF-SAMPLE SPLIT: select best cell on 2019-2022, validate UNTOUCHED on 2023-2026 ===")
    is_edges = {k: edge_of(cells[k], yr_hi=2022) for k in keys}
    is_edges = {k: v for k, v in is_edges.items() if v is not None}
    sel = max(is_edges, key=lambda k: is_edges[k]['edge'])
    print(f"  In-sample (2019-2022) winner: {sel[0]}-{sel[1]}  IS edge={is_edges[sel]['edge']*100:+.3f}%/t")
    oos = edge_of(cells[sel], yr_lo=2023)
    if oos is None:
        print("  OOS: insufficient data")
    else:
        b = paired_block_boot_edge(oos['cond'], oos['unc'], reps=3000)
        lo, hi = np.percentile(b, 2.5), np.percentile(b, 97.5)
        print(f"  OOS (2023-2026): edge={oos['edge']*100:+.3f}%/t  CI95[{lo*100:+.3f}, {hi*100:+.3f}]  "
              f"cond={oos['cond_mean']*100:+.3f}%/t (n{oos['n_cond']}) vs uncond={oos['unc_mean']*100:+.3f}%/t  "
              f"p1side={float(np.mean(b<=0)):.3f}")

    # ---- (3) EX-2020 on the overall best cell ----
    print("\n=== (3) EX-2020 robustness on the best cell ===")
    full = obs[best]
    # rebuild without 2020
    cond_no20 = [(k, v, y) for (k, v, y) in full['cond'] if y != 2020]
    unc_no20 = [(k, v, y) for (k, v, y) in full['unc'] if y != 2020]
    mc = np.mean([v for _, v, _ in cond_no20]); mu = np.mean([v for _, v, _ in unc_no20])
    b = paired_block_boot_edge(cond_no20, unc_no20, reps=3000)
    lo, hi = np.percentile(b, 2.5), np.percentile(b, 97.5)
    print(f"  {best[0]}-{best[1]} ex-2020: edge={ (mc-mu)*100:+.3f}%/t  CI95[{lo*100:+.3f}, {hi*100:+.3f}]  "
          f"cond={mc*100:+.3f}% n{len(cond_no20)}  p1side={float(np.mean(b<=0)):.3f}")

    # ---- (4) MOO slippage stress on the best cell (raw conditional return, not edge) ----
    print("\n=== (4) MOO auction-slippage stress on the best cell (conditional raw return net of EXTRA slip) ===")
    for s in (0.0, 2e-4, 5e-4):
        e = edge_of(cells[best], extra_slip=s)
        cmean = e['cond_mean']
        print(f"  +{int(s*1e4)}bp extra: conditional raw={cmean*100:+.3f}%/t  selection-edge={e['edge']*100:+.3f}%/t")


if __name__ == '__main__':
    main()
