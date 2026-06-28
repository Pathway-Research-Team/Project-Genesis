"""QUANT RESEARCH PROGRAM — dollar-first adjudication of 8 strategy families on SPY/QQQ/IWM (+extras).

Grades every (strategy, ticker, horizon) A/B/C/Kill on DOLLAR expectancy net of cost, with the full battery:
hold-to-horizon expectancy (primary), win/avgW/avgL/PF/maxDD, BUY-&-HOLD-over-same-windows (drift) comparison,
RANDOM-ENTRY null (p on dollars), YEAR-BY-YEAR (2020-removal check), PER-TICKER, PARAMETER-NEIGHBORHOOD.

Lesson baked in (3 prior kills): WIN RATE FROM A BRACKET IS A COSTUME. The grade is dollar expectancy and
beating buy-and-hold/random-entry over the SAME windows — NOT win rate, and NOT lift-over-base-rate.
"""
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import indicators as IND

CACHE = os.path.join(HERE, 'confluence', '.cache')
COST = 5e-4                       # 5bp round trip (live-realistic)
RNG = np.random.default_rng(20260617)
CORE = ['SPY', 'QQQ', 'IWM']
EXTRA = ['DIA', 'XLK', 'XLF', 'XLE', 'TLT', 'GLD']   # out-of-universe / expansion (data permitting)


def trim_contiguous(df, max_gap_days=40):
    dt = pd.to_datetime(df.index); gaps = dt.to_series().diff().dt.days
    big = gaps[gaps > max_gap_days]
    return df[df.index >= big.index[-1]] if len(big) else df


def load_daily(tk):
    # prefer the fresh-thru-0616 cache; fall back to any daily_{tk}_* parquet
    cands = [f"{CACHE}/daily_{tk}_2004-01-01_2026-06-16.parquet",
             f"{CACHE}/daily_{tk}_2004-01-01_2026-06-10.parquet"]
    p = next((c for c in cands if os.path.exists(c)), None)
    if p is None:
        import glob
        g = sorted(glob.glob(f"{CACHE}/daily_{tk}_*.parquet"))
        if not g: return None
        p = g[-1]
    df = pd.read_parquet(p)[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()
    return trim_contiguous(df[~df.index.duplicated(keep='first')])


def hold_to_h(df, horizon, cost=COST):
    o = df['Open'].values; c = df['Close'].values; n = len(df)
    net = np.full(n, np.nan)
    for t in range(n):
        if t + 1 >= n: continue
        last = min(t + horizon, n - 1)
        if t + 1 > last: continue
        net[t] = (c[last] - o[t + 1]) / o[t + 1] - cost
    return net


def winrate(x): return float(np.mean(np.asarray(x) > 0)) if len(x) else np.nan
def expc(x): return float(np.mean(x)) if len(x) else np.nan
def pf(net):
    g = net[net > 0].sum(); l = -net[net < 0].sum()
    return g / l if l > 0 else float('inf')
def maxdd(net):
    eq = np.cumprod(1 + net); peak = np.maximum.accumulate(eq)
    return float(((eq - peak) / peak).min()) if len(net) else np.nan
def daykey(df): return pd.to_datetime(df.index).normalize().values.astype('datetime64[D]').astype(np.int64)


def block_boot_mean(net, days, reps=1000):
    uniq = np.unique(days); by = {d: net[days == d] for d in uniq}
    out = np.empty(reps)
    for r in range(reps):
        pick = RNG.choice(uniq, size=len(uniq), replace=True)
        out[r] = expc(np.concatenate([by[d] for d in pick]))
    return out


def random_entry_p(sig_net, all_net, n_sig, reps=2000):
    """Null: mean H-day return of n_sig RANDOM entries (same instrument/window). p = P(null_mean >= signal_mean)."""
    pool = all_net[~np.isnan(all_net)]
    sig_mean = expc(sig_net)
    nulls = np.array([pool[RNG.integers(0, len(pool), n_sig)].mean() for _ in range(reps)])
    p = float((nulls >= sig_mean).mean())
    return sig_mean, float(nulls.mean()), p


# ---------------- STRATEGY ENTRY MASKS (each returns a boolean array over bars; LONG unless noted) ----------------
def strategies(df, ind):
    c = df['Close'].values; o = df['Open'].values; h = df['High'].values; l = df['Low'].values
    sma50 = ind['sma50'].values; sma200 = ind['sma200'].values
    z20 = ind['z20'].values; rsi = ind['rsi14'].values; bbp = ind['bb_bw_pctile'].values
    atrp = ind['atr_pctile'].values; cu = ind['consec_dn'].values
    inside = ind['inside_day'].values.astype(bool); up = (c > o)
    gap = ind['gap'].values; hh20 = ind['hh20'].values.astype(bool)
    sma50_up = ind['sma50_slope'].values > 0
    prev_bbp = np.r_[np.nan, bbp[:-1]]
    S = {}
    S['1_dip_uptrend']            = (c > sma200) & (z20 < -2)
    S['2_volcontract_expand']     = (prev_bbp < 0.25) & (c > np.r_[np.nan, h[:-1]])      # squeeze then break prior high
    S['3_inside_bar_cont']        = inside & up & (c > sma50)
    S['4a_gap_continuation']      = (gap > 0.003) & (c > sma50)                          # gap up >0.3% in uptrend
    S['4b_gap_fade_long']         = (gap < -0.003) & (c > sma200)                        # gap down in uptrend -> fade up
    S['5_pullback_strength']      = (c > sma50) & sma50_up & (cu >= 2)                   # uptrend, 2+ down days
    S['6_meanrev_extreme']        = (z20 < -2)                                           # extreme selloff, no trend filter
    S['7_breakout_compression']   = (prev_bbp < 0.20) & hh20                             # 20d-high breakout after squeeze
    S['8_regime_dip_calm']        = (c > sma200) & (atrp < 0.5) & (z20 < -1.5)           # dip in uptrend, calm vol regime
    return S


def neighborhood(df, ind, name, H):
    """Vary the primary threshold +/- and report hold-to-H exp to prove robustness (not a knife-edge)."""
    c = df['Close'].values; sma200 = ind['sma200'].values; z20 = ind['z20'].values
    rsi = ind['rsi14'].values; net = hold_to_h(df, H)
    out = []
    if name in ('1_dip_uptrend', '6_meanrev_extreme', '8_regime_dip_calm'):
        for thr in (-1.5, -1.75, -2.0, -2.25, -2.5):
            base = (z20 < thr)
            if name == '1_dip_uptrend': base &= (c > sma200)
            if name == '8_regime_dip_calm': base &= (c > sma200) & (ind['atr_pctile'].values < 0.5)
            m = base & ~np.isnan(net)
            if m.sum() >= 20: out.append((f'z<{thr}', int(m.sum()), expc(net[m]) * 100))
    return out


def grade(stats):
    """A/B/C/Kill from the dollar-first rules."""
    exp, p_null, dd, n, beats_bh, yr_ok, ticker_ok, neigh_ok = (
        stats['exp'], stats['p_null'], stats['maxdd'], stats['n'],
        stats['beats_bh'], stats['year_ok'], stats['ticker_ok'], stats['neigh_ok'])
    if n < 40: return 'Kill', 'underpowered (n<40)'
    if exp <= 0: return 'Kill', 'expectancy <=0 net of cost'
    if not beats_bh: return 'Kill', 'does not beat buy&hold/drift over same windows'
    if p_null > 0.05: return 'Kill', f'entry no better than random (p={p_null:.2f})'
    if not yr_ok: return 'Kill', 'edge concentrated in one year (e.g. 2020)'
    # survivors: grade by strength
    reasons = []
    if p_null <= 0.01 and ticker_ok and neigh_ok and yr_ok:
        return 'A', 'beats B&H + random null (p<=0.01), per-ticker + neighborhood robust'
    if not ticker_ok: reasons.append('fails on SPY alone / one-ticker dependent')
    if not neigh_ok: reasons.append('threshold-fragile')
    if p_null > 0.01: reasons.append(f'null p={p_null:.3f} (0.01-0.05)')
    return 'B', '; '.join(reasons) or 'promising but not fully conclusive'


def main():
    horizons = [5, 10]
    avail = {}
    for tk in CORE + EXTRA:
        df = load_daily(tk)
        if df is not None and len(df) > 300:
            avail[tk] = (df, IND.compute(df))
    print(f"loaded daily: {list(avail.keys())}\n")

    results = []
    for name in strategies(*avail['SPY']).keys():
        for H in horizons:
            # pooled over CORE
            pooled_net, pooled_days, pooled_year, per_ticker = [], [], [], {}
            all_net_pool = []
            for tk in CORE:
                df, ind = avail[tk]
                sig = strategies(df, ind)[name]
                net = hold_to_h(df, H)
                v = sig & ~np.isnan(net)
                pooled_net.append(net[v]); pooled_days.append(daykey(df)[v])
                pooled_year.append(pd.to_datetime(df.index).year.values[v])
                all_net_pool.append(net[~np.isnan(net)])
                per_ticker[tk] = net[v]
            sn = np.concatenate(pooled_net); sd = np.concatenate(pooled_days)
            sy = np.concatenate(pooled_year); alln = np.concatenate(all_net_pool)
            n = len(sn)
            if n < 20:
                continue
            exp = expc(sn); wr = winrate(sn)
            avgW = sn[sn > 0].mean() if (sn > 0).any() else 0
            avgL = sn[sn < 0].mean() if (sn < 0).any() else 0
            # buy&hold / drift over same windows: signal mean vs unconditional H-day mean, paired block-boot diff
            boot = block_boot_mean(sn, sd, reps=800)
            lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
            drift = expc(alln)                                   # unconditional H-day hold (the B&H/drift baseline)
            sig_mean, null_mean, p_null = random_entry_p(sn, alln, n)
            beats_bh = (exp > drift) and (lo > 0)                # positive AND beats just-being-in-the-market
            # year-by-year: drop the single best year, is exp still >0?
            yrs = {y: sn[sy == y] for y in np.unique(sy)}
            yr_exps = {int(y): expc(v) for y, v in yrs.items() if len(v) >= 5}
            best_y = max(yr_exps, key=yr_exps.get) if yr_exps else None
            sn_no_best = sn[sy != best_y] if best_y is not None else sn
            year_ok = (expc(sn_no_best) > 0) if len(sn_no_best) else False
            # per-ticker: SPY alone positive?
            ticker_ok = all(expc(per_ticker[t]) > 0 and len(per_ticker[t]) >= 15 for t in CORE if len(per_ticker[t]) >= 15)
            spy_exp = expc(per_ticker['SPY']) if len(per_ticker['SPY']) else np.nan
            # neighborhood (use SPY)
            nb = neighborhood(*avail['SPY'], name, H)
            neigh_ok = (len([x for x in nb if x[2] > 0]) >= max(1, len(nb) - 1)) if nb else True
            st = dict(exp=exp, p_null=p_null, maxdd=maxdd(sn), n=n, beats_bh=beats_bh,
                      year_ok=year_ok, ticker_ok=ticker_ok, neigh_ok=neigh_ok)
            g, why = grade(st)
            results.append(dict(strat=name, H=H, n=n, win=wr, avgW=avgW, avgL=avgL, pf=pf(sn),
                                exp=exp, drift=drift, dd=maxdd(sn), ci_lo=lo, ci_hi=hi,
                                p_null=p_null, spy_exp=spy_exp, year_ok=year_ok, ticker_ok=ticker_ok,
                                neigh_ok=neigh_ok, grade=g, why=why,
                                yr_exps=yr_exps, nb=nb))
    # ---------- REPORT ----------
    order = {'A': 0, 'B': 1, 'C': 2, 'Kill': 3}
    results.sort(key=lambda r: (order.get(r['grade'], 9), -r['exp']))
    print("="*120)
    print(f"{'STRATEGY':<24}{'H':>3}{'n':>5}{'win':>7}{'avgW':>7}{'avgL':>7}{'PF':>6}{'exp/t':>8}{'drift':>8}{'maxDD':>8}{'nullP':>7}{'SPYexp':>8}  GRADE")
    print("="*120)
    for r in results:
        print(f"{r['strat']:<24}{r['H']:>3}{r['n']:>5}{r['win']:>6.0%}{r['avgW']*100:>+7.2f}{r['avgL']*100:>+7.2f}"
              f"{r['pf']:>6.2f}{r['exp']*100:>+7.2f}%{r['drift']*100:>+7.2f}%{r['dd']*100:>+7.1f}%{r['p_null']:>7.3f}"
              f"{r['spy_exp']*100:>+7.2f}%  {r['grade']}: {r['why']}")
    # group summary
    for grp, lbl in [('A','A. TRADEABLE'),('B','B. WATCHLIST'),('Kill','C. KILLED')]:
        gr = [r for r in results if r['grade']==grp]
        print(f"\n### {lbl} ({len(gr)})")
        for r in gr:
            yrs = ' '.join(f"{y}:{e*100:+.1f}" for y,e in sorted(r['yr_exps'].items()))
            print(f"  {r['strat']} H{r['H']}: exp {r['exp']*100:+.2f}%/t vs drift {r['drift']*100:+.2f}%, "
                  f"nullP {r['p_null']:.3f}, win {r['win']:.0%}, PF {r['pf']:.2f}, n{r['n']} | {r['why']}")
            if grp in ('A','B'):
                print(f"      by year: {yrs}")
                if r['nb']: print(f"      neighborhood(SPY): " + '  '.join(f"{t}:n{n}:{e:+.2f}%" for t,n,e in r['nb']))


if __name__ == '__main__':
    main()
