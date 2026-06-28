# [edge-prosecutor 2026-06-17] KILL down-day overnight mean-reversion (oversold-bounce carry) on SPY/QQQ/IWM
# Reason: most-down quintile/decile overnight return does NOT beat the unconditional overnight beta; White\'s Reality Check FWER p=0.99; OOS edge CI spans 0 (p=0.245); selection-edge is NEGATIVE at every cost 1/2/5bp.
# Revisit: stable kill (mirror of the killed up-momentum carry). Re-attempt only with genuinely new data; do NOT re-run graded close-vs-open/c2c/z overnight conditioning on these ETFs.
"""[edge-prosecutor 2026-06-17] PROSECUTION of the MIRROR of the killed up-momentum carry:
"DOWN-DAY OVERNIGHT MEAN-REVERSION" -> the more the day sold off into the 4pm close, the better the
overnight (close->next open) return. This is the oversold-bounce sibling of the up-by-2pm carry that was
already KILLED (prosecute_overnight_carry_20260617.py: OOS +0.009%/t p=0.34, fails White's Reality Check).

The coarse binary "ON_dn = overnight only after a down day" was tested in overnight_decomp_20260617 and
FAILED selectivity (random-night null p=0.089). This script tests the SHARPER graded claim with the full
hostile battery the lab requires:

  Conditioning vars (per ticker, point-in-time, known at the 4pm close):
    (A) intraday  = close/open - 1                 (how far below the open it closed)
    (B) c2c       = close/prior_close - 1          (down vs yesterday)
    (C) z_intra   = intraday z-scored on trailing 60-day mean/std (graded "how unusual the selloff")
  Buckets: quintiles Q1(most down) .. Q5(most up), per ticker, computed on a TRAILING window (no leak).
  Overnight leg: buy 4pm RTH close, sell next 9:30 RTH open, net cost {1,2,5}bp round-trip.

  Honest statistic = SELECTION EDGE = E[overnight | Q1 most-down] - E[overnight | all nights] (same ticker).
  Family for deflation = {A,B,C} x {pooled, per-ticker} on the Q1 selection edge -> White's Reality Check.
  TRUE OOS: pick the winning (var) on 2019-2022, validate UNTOUCHED on 2023-2026.
  Per-year fragility on the winner. Cost stress at 1/2/5bp.

All entries/exits use ONLY past+present info available at the decision instant (4pm close). The quintile
edges are inclusive in IS; the OOS uses IS-fixed quintile breakpoints to avoid look-ahead in bucketing.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import intraday_engine as IE

CORE = ['SPY', 'QQQ', 'IWM']
RNG = np.random.default_rng(20260617)
ZWIN = 60          # trailing window for z-score (no leak: shifted)


def daily_from_minute(tk):
    """Build per-day RTH open(09:30 first), close(15:55 last), prior_close, next_open from minute bars.
    Returns DataFrame indexed by date with columns: open, close, prior_close, next_open, year."""
    m = IE._load_minute(tk)
    rth = m[(m.index.time >= pd.Timestamp('09:30').time()) &
            (m.index.time < pd.Timestamp('16:00').time())]
    g = rth.groupby(rth.index.normalize())
    d = pd.DataFrame({
        'open':  g['Open'].first(),
        'close': g['Close'].last(),
    }).dropna()
    d = d.sort_index()
    d['prior_close'] = d['close'].shift(1)
    d['next_open']   = d['open'].shift(-1)
    d['year'] = d.index.year
    return d


def build_rows(d):
    """Per day: conditioning vars (point-in-time at 4pm close) + the SUBSEQUENT overnight raw return."""
    intraday = d['close'] / d['open'] - 1.0
    c2c      = d['close'] / d['prior_close'] - 1.0
    # trailing z of intraday (shifted so today's value not in its own mean/std)
    mu = intraday.shift(1).rolling(ZWIN).mean()
    sd = intraday.shift(1).rolling(ZWIN).std()
    z_intra = (intraday - mu) / sd
    overnight = d['next_open'] / d['close'] - 1.0    # raw overnight leg (no cost yet)
    out = pd.DataFrame({
        'date': d.index,
        'year': d['year'].values,
        'A_intraday': intraday.values,
        'B_c2c': c2c.values,
        'C_zintra': z_intra.values,
        'overnight_raw': overnight.values,
    })
    out = out.dropna(subset=['overnight_raw'])    # need a next open
    return out


def block_boot_edge(cond_vals, cond_days, all_vals, all_days, reps=3000):
    """Day-block bootstrap of (mean cond - mean all). Resample union of days; per picked day take that
    day's cond obs and all obs. cond/all are arrays of overnight returns; *_days are int64 day keys."""
    cd, ad = {}, {}
    for v, k in zip(cond_vals, cond_days):
        cd.setdefault(k, []).append(v)
    for v, k in zip(all_vals, all_days):
        ad.setdefault(k, []).append(v)
    days = np.array(sorted(set(list(cd.keys()) + list(ad.keys()))))
    out = np.empty(reps)
    for r in range(reps):
        pick = days[RNG.integers(0, len(days), len(days))]
        c, a = [], []
        for dd in pick:
            if dd in cd: c.extend(cd[dd])
            if dd in ad: a.extend(ad[dd])
        out[r] = (np.mean(c) if c else 0.0) - (np.mean(a) if a else 0.0)
    return out


def dkey(dates):
    return np.array([np.datetime64(pd.Timestamp(x), 'D').astype('int64') for x in dates])


def q1_edge(rows, var, cost, yr_lo=None, yr_hi=None, breakpoints=None):
    """Selection edge of the MOST-DOWN quintile (Q1) of `var` vs ALL nights, net `cost`.
    If breakpoints given, use them (fixed from IS) instead of computing quintiles in this slice."""
    r = rows.copy()
    if yr_lo is not None: r = r[r['year'] >= yr_lo]
    if yr_hi is not None: r = r[r['year'] <= yr_hi]
    r = r.dropna(subset=[var])
    if len(r) < 50:
        return None
    on = r['overnight_raw'].values - cost
    if breakpoints is None:
        q20 = np.percentile(r[var].values, 20)
    else:
        q20 = breakpoints
    mask = r[var].values <= q20      # most-down quintile
    cond_on = on[mask]
    if len(cond_on) < 30:
        return None
    edge = float(np.mean(cond_on) - np.mean(on))
    return dict(var=var, q20=float(q20), edge=edge,
                cond_mean=float(np.mean(cond_on)), all_mean=float(np.mean(on)),
                n_cond=int(mask.sum()), n_all=len(on),
                cond_on=cond_on, cond_days=dkey(r['date'].values[mask]),
                all_on=on, all_days=dkey(r['date'].values))


def quintile_profile(rows, var, cost):
    """Mean overnight return per quintile of `var` (Q1 most-down -> Q5 most-up), net cost. Pooled."""
    r = rows.dropna(subset=[var]).copy()
    on = r['overnight_raw'].values - cost
    qs = pd.qcut(r[var].values, 5, labels=False, duplicates='drop')
    prof = []
    for q in range(5):
        m = qs == q
        if m.sum() == 0:
            prof.append((q, np.nan, 0)); continue
        prof.append((q, float(np.mean(on[m])), int(m.sum())))
    return prof


def main():
    print("Loading minute -> daily RTH (open/close/next_open) for SPY/QQQ/IWM ...", flush=True)
    daily = {tk: daily_from_minute(tk) for tk in CORE}
    rows = {tk: build_rows(daily[tk]) for tk in CORE}
    for tk in CORE:
        print(f"  {tk}: {len(rows[tk])} day-rows  {str(rows[tk]['date'].min())[:10]}..{str(rows[tk]['date'].max())[:10]}", flush=True)
    pooled = pd.concat([rows[tk] for tk in CORE], ignore_index=True)

    VARS = ['A_intraday', 'B_c2c', 'C_zintra']

    # ---- 0) unconditional overnight beta (the watchlist baseline) net of cost ----
    print("\n=== (0) UNCONDITIONAL overnight beta (pooled, the watchlist baseline) ===")
    for cost in (1e-4, 2e-4, 5e-4):
        on = pooled['overnight_raw'].values - cost
        wr = float(np.mean(on > 0))
        print(f"  net {int(cost*1e4)}bp: mean={np.mean(on)*100:+.4f}%/night  win={wr:.1%}  n={len(on)}")

    # ---- 1) quintile profile: does the MOST-DOWN bucket have the best overnight return? ----
    print("\n=== (1) QUINTILE PROFILE of overnight return by conditioning var (pooled, net 5bp) ===")
    print("    Q1=most-DOWN intraday close ... Q5=most-UP. Mean overnight %/night.")
    for var in VARS:
        prof = quintile_profile(pooled, var, 5e-4)
        cells = "  ".join([f"Q{q+1}:{m*100:+.4f}%(n{n})" for q, m, n in prof])
        print(f"  {var:<12} {cells}")

    # ---- 2) Q1 selection edge per var, pooled + per ticker, with day-block bootstrap CI ----
    print("\n=== (2) Q1 (most-down) SELECTION EDGE vs ALL nights (net 5bp), day-block bootstrap CI95 ===")
    print(f"{'scope':<10}{'var':<12}{'n_cond':>7}{'condM%':>9}{'allM%':>8}{'edge%':>8}{'CIlo%':>8}{'CIhi%':>8}{'p1>0':>7}")
    family = {}   # (scope,var) -> dict(edge, boot)
    for scope, src in [('POOLED', pooled)] + [(tk, rows[tk]) for tk in CORE]:
        for var in VARS:
            e = q1_edge(src, var, 5e-4)
            if e is None:
                print(f"{scope:<10}{var:<12}  insufficient"); continue
            b = block_boot_edge(e['cond_on'], e['cond_days'], e['all_on'], e['all_days'], reps=3000)
            lo, hi = np.percentile(b, 2.5), np.percentile(b, 97.5)
            p1 = float(np.mean(b <= 0))
            family[(scope, var)] = dict(e=e, b=b)
            print(f"{scope:<10}{var:<12}{e['n_cond']:>7}{e['cond_mean']*100:>+9.4f}{e['all_mean']*100:>+8.4f}"
                  f"{e['edge']*100:>+8.4f}{lo*100:>+8.4f}{hi*100:>+8.4f}{p1:>7.3f}")

    # ---- 3) White's Reality Check over the family (best-of-family deflation) ----
    print("\n=== (3) WHITE'S REALITY CHECK over the Q1-edge family (FWER, max-stat bootstrap) ===")
    keys = list(family.keys())
    best = max(keys, key=lambda k: family[k]['e']['edge'])
    best_edge = family[best]['e']['edge']
    reps = family[keys[0]]['b'].shape[0]
    null_max = np.full(reps, -np.inf)
    for k in keys:
        centered = family[k]['b'] - family[k]['e']['edge']     # null-center each cell
        null_max = np.maximum(null_max, centered)
    rc_p = float(np.mean(null_max >= best_edge))
    best_p1 = float(np.mean(family[best]['b'] <= 0))
    bonf = min(1.0, best_p1 * len(keys))
    print(f"  family size = {len(keys)} cells ({{A,B,C}} x {{POOLED,SPY,QQQ,IWM}})")
    print(f"  best cell = {best[0]}-{best[1]}  observed Q1 edge = {best_edge*100:+.4f}%/night")
    print(f"  White's Reality Check p (FWER) = {rc_p:.3f}    Bonferroni best-cell p = {bonf:.3f} (raw {best_p1:.3f} x {len(keys)})")

    # ---- 4) TRUE OOS: select winning var on 2019-2022 (pooled), validate on 2023-2026 ----
    print("\n=== (4) TRUE OOS: pick best var on 2019-2022, validate UNTOUCHED on 2023-2026 (net 5bp) ===")
    is_e = {}
    for var in VARS:
        e = q1_edge(pooled, var, 5e-4, yr_hi=2022)
        if e is not None:
            is_e[var] = e
    sel = max(is_e, key=lambda v: is_e[v]['edge'])
    is_bp = is_e[sel]['q20']     # FIX the Q1 breakpoint from in-sample
    print(f"  IS(2019-2022) winner var = {sel}  IS Q1 edge = {is_e[sel]['edge']*100:+.4f}%/night  (IS Q1 breakpoint={is_bp:.5f})")
    oos = q1_edge(pooled, sel, 5e-4, yr_lo=2023, breakpoints=is_bp)
    if oos is None:
        print("  OOS: insufficient")
    else:
        b = block_boot_edge(oos['cond_on'], oos['cond_days'], oos['all_on'], oos['all_days'], reps=3000)
        lo, hi = np.percentile(b, 2.5), np.percentile(b, 97.5)
        p1 = float(np.mean(b <= 0))
        print(f"  OOS(2023-2026): Q1 edge={oos['edge']*100:+.4f}%/night  CI95[{lo*100:+.4f},{hi*100:+.4f}]  "
              f"condM={oos['cond_mean']*100:+.4f}% (n{oos['n_cond']}) vs allM={oos['all_mean']*100:+.4f}%  p1>0={p1:.3f}")

    # ---- 5) per-year fragility on the best pooled var (full sample) ----
    print(f"\n=== (5) PER-YEAR Q1 selection edge (pooled, var={best[1]}, net 5bp) ===")
    for y in sorted(pooled['year'].unique()):
        sub = pooled[pooled['year'] == y]
        e = q1_edge(sub, best[1], 5e-4)
        if e is None:
            print(f"  {y}: insufficient"); continue
        print(f"  {y}: Q1 edge={e['edge']*100:+.4f}%/night  condM={e['cond_mean']*100:+.4f}% (n{e['n_cond']})  allM={e['all_mean']*100:+.4f}%")

    # ---- 6) cost stress on the best pooled var Q1 (raw conditional + selection edge) ----
    print(f"\n=== (6) COST STRESS on Q1 (pooled, var={best[1]}) ===")
    for cost in (1e-4, 2e-4, 5e-4):
        e = q1_edge(pooled, best[1], cost)
        print(f"  net {int(cost*1e4)}bp: Q1 raw overnight={e['cond_mean']*100:+.4f}%/night  selection-edge={e['edge']*100:+.4f}%/night  "
              f"(all-nights raw={e['all_mean']*100:+.4f}%)")

    # ---- 7) the user's specific 'tonight' scenario: how extreme is today vs history? ----
    print("\n=== (7) Context: where does a SPY ~ -1.25% intraday close rank in the conditioning distribution? ===")
    for tk in CORE:
        intr = (daily[tk]['close']/daily[tk]['open'] - 1.0).dropna()
        for thr in (-0.0125,):
            pct = float(np.mean(intr <= thr))
            print(f"  {tk}: P(intraday close <= {thr*100:.2f}%) = {pct:.1%}  (a -1.25% close is ~{pct*100:.0f}th pctile down day)")


if __name__ == '__main__':
    main()
