"""[research-lab loop 2026-06-17] Test-queue item #1: 5-minute Opening Range Breakout (ORB) and
Opening Range Failure (ORF) on SPY/QQQ/IWM (real Polygon minute bars 2019-06 .. 2026-06).

DOLLAR-FIRST, honest. Exit = same-day RTH close (16:00). One trade per day max (first qualifying break).
Returns are SIGNED (long-break = long, short-break = short). Each direction is judged against its OWN
same-window drift baseline (long-drift for longs; short-drift = -long-drift for shorts), random-entry null
on the same direction/window, year-by-year (drop best year), per-ticker, and a parameter neighborhood on
the opening-range length and an optional ATR buffer. Cost = 5bp round-trip (RP.COST). Stress at 10bp printed.

Reuses research_program (RP) grade/boot/null/expc and intraday_engine (IE) minute loader.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE

CORE = ['SPY', 'QQQ', 'IWM']
COST = RP.COST            # 5e-4 round trip
RNG = np.random.default_rng(20260617)


def to_5m_rth(mdf):
    """1-min -> 5-min RTH (09:30-16:00 ET). last bar of day is 15:55 (close == EOD close)."""
    rth = mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) &
              (mdf.index.time < pd.Timestamp('16:00').time())]
    agg = rth.resample('5min').agg({'Open': 'first', 'High': 'max', 'Low': 'min',
                                    'Close': 'last', 'Volume': 'sum'}).dropna()
    agg = agg[(agg.index.time >= pd.Timestamp('09:30').time()) &
              (agg.index.time < pd.Timestamp('16:00').time())]
    return agg


def day_groups(df):
    keys = pd.to_datetime(df.index).normalize()
    for k, idx in df.groupby(keys).groups.items():
        yield k, df.loc[idx].sort_index()


def orb_trades(df5, or_minutes=30, buf_atr=0.0, kind='breakout',
               last_entry='15:30', fail_within=6):
    """Return list of dicts per trade: date, dir(+1/-1), net (signed, cost-applied), gross, year.
    kind='breakout': first post-OR 5m CLOSE beyond OR -> enter next-bar open, exit EOD close.
    kind='failure' : first post-OR break that, within `fail_within` bars, CLOSES back inside OR -> fade.
    buf_atr: require break to exceed OR edge by buf_atr * (OR range) (0 = plain).
    """
    or_end = (pd.Timestamp('09:30') + pd.Timedelta(minutes=or_minutes)).time()
    cutoff = pd.Timestamp(last_entry).time()
    trades = []
    for k, d in day_groups(df5):
        t = d.index.time
        orm = (t >= pd.Timestamp('09:30').time()) & (t < or_end)
        if orm.sum() < 2:
            continue
        orhi = d['High'].values[orm].max(); orlo = d['Low'].values[orm].min()
        rng = orhi - orlo
        if rng <= 0:
            continue
        post = d[(t >= or_end)]
        if len(post) < 3:
            continue
        O = post['Open'].values; H = post['High'].values; L = post['Low'].values; C = post['Close'].values
        tt = post.index.time
        eod = C[-1]
        up_lvl = orhi + buf_atr * rng; dn_lvl = orlo - buf_atr * rng
        # find first close beyond OR
        sig_i = None; sig_dir = 0
        for i in range(len(post)):
            if C[i] > up_lvl:
                sig_i, sig_dir = i, +1; break
            if C[i] < dn_lvl:
                sig_i, sig_dir = i, -1; break
        if sig_i is None:
            continue
        if kind == 'breakout':
            if sig_i + 1 >= len(post):
                continue
            if tt[sig_i] > cutoff:
                continue
            entry = O[sig_i + 1]; direction = sig_dir
        else:  # failure / fade
            # after the break, look for a close back inside the OR within fail_within bars
            fail_i = None
            for j in range(sig_i + 1, min(sig_i + 1 + fail_within, len(post))):
                if sig_dir == +1 and C[j] < orhi:
                    fail_i = j; break
                if sig_dir == -1 and C[j] > orlo:
                    fail_i = j; break
            if fail_i is None or fail_i + 1 >= len(post):
                continue
            if tt[fail_i] > cutoff:
                continue
            entry = O[fail_i + 1]; direction = -sig_dir   # fade the failed break
        if entry <= 0:
            continue
        gross = direction * (eod - entry) / entry
        trades.append(dict(date=k, dir=direction, gross=gross, net=gross - COST,
                           year=pd.Timestamp(k).year))
    return trades


def long_pool_net(df5, or_minutes=30):
    """Unconditional same-window baseline: every post-OR bar as a hypothetical LONG entry (next-open)
    held to EOD close, net of cost. This is the drift / random-entry pool for LONGS (negate for shorts)."""
    or_end = (pd.Timestamp('09:30') + pd.Timedelta(minutes=or_minutes)).time()
    out = []
    for k, d in day_groups(df5):
        t = d.index.time
        post = d[(t >= or_end)]
        if len(post) < 3:
            continue
        O = post['Open'].values; C = post['Close'].values; eod = C[-1]
        for i in range(len(post) - 1):
            e = O[i + 1]
            if e > 0:
                out.append((eod - e) / e - COST)
    return np.array(out)


def adjudicate(name, trades, drift_long, tag):
    if len(trades) < 40:
        return dict(strat=name, n=len(trades), grade='Kill', why='underpowered (n<40)', tag=tag)
    net = np.array([t['net'] for t in trades])
    days = np.array([np.datetime64(pd.Timestamp(t['date']), 'D').astype('int64') for t in trades])
    years = np.array([t['year'] for t in trades])
    dirs = np.array([t['dir'] for t in trades])
    # signed drift baseline: longs vs +drift_long, shorts vs -drift_long, blended by realized mix
    frac_long = float(np.mean(dirs > 0))
    drift = frac_long * drift_long + (1 - frac_long) * (-drift_long)
    exp = RP.expc(net); wr = RP.winrate(net)
    avgW = net[net > 0].mean() if (net > 0).any() else 0.0
    avgL = net[net < 0].mean() if (net < 0).any() else 0.0
    boot = RP.block_boot_mean(net, days, reps=800)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    # random-entry null: signed pool matching the realized direction mix
    n = len(net)
    # build a signed pool: long entries from +pool, short entries from -pool, in the realized proportion
    # (approx: draw each null trade's direction from realized dir distribution)
    base_pool = None  # set by caller via closure; we pass drift_long-derived pool through globals
    sig_mean = exp
    # use RP.random_entry_p against a signed pool constructed here
    pool_long = _POOL_CACHE[tag]
    signed_pool = np.where(RNG.random(len(pool_long)) < frac_long, pool_long, -pool_long)
    nulls = np.array([signed_pool[RNG.integers(0, len(signed_pool), n)].mean() for _ in range(2000)])
    p_null = float((nulls >= sig_mean).mean())
    beats_bh = (exp > drift) and (lo > 0)
    yr_exps = {int(y): RP.expc(net[years == y]) for y in np.unique(years) if (years == y).sum() >= 5}
    best_y = max(yr_exps, key=yr_exps.get) if yr_exps else None
    net_no_best = net[years != best_y] if best_y is not None else net
    year_ok = (RP.expc(net_no_best) > 0) if len(net_no_best) else False
    return dict(strat=name, n=n, win=wr, avgW=avgW, avgL=avgL, pf=RP.pf(net), exp=exp, drift=drift,
                ci_lo=lo, ci_hi=hi, p_null=p_null, dd=RP.maxdd(net), year_ok=year_ok,
                frac_long=frac_long, yr_exps=yr_exps, beats_bh=beats_bh, tag=tag, net=net,
                days=days, years=years, dirs=dirs)


_POOL_CACHE = {}


def main():
    print("Loading minute bars and resampling to 5m RTH ...", flush=True)
    d5 = {}
    for tk in CORE:
        m = IE._load_minute(tk)
        d5[tk] = to_5m_rth(m)
        print(f"  {tk}: {len(d5[tk])} 5m RTH bars  {d5[tk].index.min()} .. {d5[tk].index.max()}", flush=True)

    configs = []
    for kind in ['breakout', 'failure']:
        for orm in [15, 30]:
            configs.append((kind, orm, 0.0))
    # neighborhood buffers added later for the survivor(s)

    rows = []
    for kind, orm, buf in configs:
        # build same-window long pool per ticker for nulls/drift
        for tk in CORE:
            _POOL_CACHE[f"{kind}_{orm}_{tk}"] = long_pool_net(d5[tk], orm)
        # pooled across tickers
        pooled = []
        per_ticker = {}
        drift_longs = []
        pool_all = []
        for tk in CORE:
            tr = orb_trades(d5[tk], or_minutes=orm, buf_atr=buf, kind=kind)
            for t in tr:
                t['tk'] = tk
            per_ticker[tk] = tr
            pooled += tr
            dl = RP.expc(_POOL_CACHE[f"{kind}_{orm}_{tk}"])
            drift_longs.append(dl)
            pool_all.append(_POOL_CACHE[f"{kind}_{orm}_{tk}"])
        _POOL_CACHE[f"{kind}_{orm}_POOLED"] = np.concatenate(pool_all)
        drift_long = float(np.mean(drift_longs))
        name = f"ORB-{kind}-{orm}m"
        res = adjudicate(name, pooled, drift_long, tag=f"{kind}_{orm}_POOLED")
        # per-ticker expectancy + spy
        pt_exp = {}
        for tk in CORE:
            tr = per_ticker[tk]
            pt_exp[tk] = (RP.expc(np.array([x['net'] for x in tr])), len(tr))
        res['pt_exp'] = pt_exp
        res['spy_exp'] = pt_exp['SPY'][0]
        res['ticker_ok'] = all(v[0] > 0 for v in pt_exp.values() if v[1] >= 15)
        rows.append(res)

    print("\n" + "=" * 132)
    print(f"{'STRATEGY':<18}{'n':>6}{'%long':>7}{'win':>7}{'avgW':>7}{'avgL':>7}{'PF':>6}{'exp/t':>9}"
          f"{'drift':>9}{'ci_lo':>9}{'nullP':>7}{'SPYexp':>9}{'yrOK':>6}{'tkOK':>6}  VERDICT")
    print("=" * 132)
    for r in rows:
        if r.get('grade') == 'Kill' and 'win' not in r:
            print(f"{r['strat']:<18}{r['n']:>6}  -> {r['why']}")
            continue
        # final grade (gate order matches mission)
        if r['exp'] <= 0:
            g, why = 'KILL', 'expectancy <=0 net cost'
        elif not r['beats_bh']:
            g, why = 'KILL', 'fails B&H/drift (ci_lo<=0 or exp<=drift)'
        elif r['p_null'] > 0.05:
            g, why = 'KILL', f"random-entry null p={r['p_null']:.3f}"
        elif not r['year_ok']:
            g, why = 'KILL', 'edge dies w/o best year'
        elif not r['ticker_ok']:
            g, why = 'WATCH', 'not all tickers positive'
        else:
            g, why = 'PASS-so-far', 'survives core gates -> neighborhood next'
        r['grade'] = g; r['why'] = why
        print(f"{r['strat']:<18}{r['n']:>6}{r['frac_long']:>7.0%}{r['win']:>7.0%}{r['avgW']*100:>+7.2f}"
              f"{r['avgL']*100:>+7.2f}{r['pf']:>6.2f}{r['exp']*100:>+8.3f}%{r['drift']*100:>+8.3f}%"
              f"{r['ci_lo']*100:>+8.3f}%{r['p_null']:>7.3f}{r['spy_exp']*100:>+8.3f}%"
              f"{str(r['year_ok']):>6}{str(r['ticker_ok']):>6}  {g}: {why}")

    print("\nPer-ticker exp/t (net 5bp) and by-year:")
    for r in rows:
        if 'pt_exp' not in r:
            continue
        pt = '  '.join(f"{tk}:n{v[1]}:{v[0]*100:+.3f}%" for tk, v in r['pt_exp'].items())
        yr = ' '.join(f"{y}:{e*100:+.2f}" for y, e in sorted(r.get('yr_exps', {}).items()))
        print(f"  {r['strat']:<18} {pt}")
        print(f"  {'':<18} by-year: {yr}")

    # 10bp stress for any non-killed
    print("\n10bp cost stress (double cost) for cells that passed core gates:")
    any_pass = False
    for r in rows:
        if r.get('grade') in ('PASS-so-far', 'WATCH'):
            any_pass = True
            net10 = r['net'] - (10e-4 - COST)
            print(f"  {r['strat']:<18} exp@10bp={RP.expc(net10)*100:+.3f}%/t  win@10bp={RP.winrate(net10):.0%}")
    if not any_pass:
        print("  (none passed core gates)")


if __name__ == '__main__':
    main()
