"""[research-lab loop 2026-06-17] Test-queue item #2: intraday VWAP reclaim continuation (long) and
VWAP loss / rejection (short) on SPY/QQQ/IWM (real Polygon minute bars 2019-06 .. 2026-06).

DOLLAR-FIRST, honest. Session-anchored VWAP = cum(typical_price * volume)/cum(volume), reset each RTH day.
Signal = first CLOSE that crosses VWAP, after a warmup, before the entry cutoff. Enter NEXT bar open,
exit same-day RTH close (16:00). One trade/day. Returns SIGNED (reclaim=long, loss=short). Each direction
judged vs its OWN same-window drift, signed random-entry null, drop-best-year, per-ticker, 10bp stress.

Tested on 5m and 15m RTH bars separately. Trend-confirmed neighborhood variant (cross bar closes on the
trade side of the session open) added for any cell that survives the core gates.

Reuses research_program (RP) grade/boot/null/expc machinery and intraday_engine (IE) minute loader,
exactly mirroring orb_5m_20260617.py so results are comparable.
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


def to_rth(mdf, minutes):
    rth = mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) &
              (mdf.index.time < pd.Timestamp('16:00').time())]
    agg = rth.resample(f'{minutes}min').agg({'Open': 'first', 'High': 'max', 'Low': 'min',
                                             'Close': 'last', 'Volume': 'sum'}).dropna()
    agg = agg[(agg.index.time >= pd.Timestamp('09:30').time()) &
              (agg.index.time < pd.Timestamp('16:00').time())]
    return agg


def day_groups(df):
    keys = pd.to_datetime(df.index).normalize()
    for k, idx in df.groupby(keys).groups.items():
        yield k, df.loc[idx].sort_index()


def session_vwap(d):
    tp = (d['High'].values + d['Low'].values + d['Close'].values) / 3.0
    vol = d['Volume'].values.astype(float)
    cpv = np.cumsum(tp * vol)
    cv = np.cumsum(vol)
    cv[cv == 0] = np.nan
    return cpv / cv


def vwap_trades(df, kind='reclaim', warmup=3, last_entry='15:30', trend_confirm=False):
    """kind='reclaim': first close crossing UP through VWAP -> long next open, exit EOD.
       kind='loss'   : first close crossing DOWN through VWAP -> short next open, exit EOD.
       warmup: require >= warmup bars elapsed (VWAP stabilization) before a signal counts.
       trend_confirm: also require the cross bar to close on the trade side of the SESSION OPEN."""
    cutoff = pd.Timestamp(last_entry).time()
    trades = []
    for k, d in day_groups(df):
        if len(d) < warmup + 3:
            continue
        vwap = session_vwap(d)
        C = d['Close'].values; O = d['Open'].values
        tt = d.index.time
        sess_open = O[0]
        eod = C[-1]
        above = C > vwap
        sig_i = None; direction = 0
        for i in range(warmup, len(d) - 1):
            if np.isnan(vwap[i]) or np.isnan(vwap[i - 1]):
                continue
            crossed_up = (C[i - 1] <= vwap[i - 1]) and (C[i] > vwap[i])
            crossed_dn = (C[i - 1] >= vwap[i - 1]) and (C[i] < vwap[i])
            if kind == 'reclaim' and crossed_up:
                if trend_confirm and not (C[i] > sess_open):
                    continue
                sig_i, direction = i, +1; break
            if kind == 'loss' and crossed_dn:
                if trend_confirm and not (C[i] < sess_open):
                    continue
                sig_i, direction = i, -1; break
        if sig_i is None or sig_i + 1 >= len(d):
            continue
        if tt[sig_i] > cutoff:
            continue
        entry = O[sig_i + 1]
        if entry <= 0:
            continue
        gross = direction * (eod - entry) / entry
        trades.append(dict(date=k, dir=direction, gross=gross, net=gross - COST,
                           year=pd.Timestamp(k).year))
    return trades


def drift_pool(df, warmup=3):
    """Same-window LONG baseline: every post-warmup bar as a hypothetical long next-open entry held to
    EOD close, net of cost. Drift / random-entry pool for LONGS (negate for shorts)."""
    out = []
    for k, d in day_groups(df):
        if len(d) < warmup + 3:
            continue
        O = d['Open'].values; C = d['Close'].values; eod = C[-1]
        for i in range(warmup, len(d) - 1):
            e = O[i + 1]
            if e > 0:
                out.append((eod - e) / e - COST)
    return np.array(out)


def adjudicate(name, trades, drift_long, pool_long, tag):
    if len(trades) < 40:
        return dict(strat=name, n=len(trades), grade='KILL', why='underpowered (n<40)', tag=tag, _short=True)
    net = np.array([t['net'] for t in trades])
    days = np.array([np.datetime64(pd.Timestamp(t['date']), 'D').astype('int64') for t in trades])
    years = np.array([t['year'] for t in trades])
    dirs = np.array([t['dir'] for t in trades])
    frac_long = float(np.mean(dirs > 0))
    drift = frac_long * drift_long + (1 - frac_long) * (-drift_long)
    exp = RP.expc(net); wr = RP.winrate(net)
    avgW = net[net > 0].mean() if (net > 0).any() else 0.0
    avgL = net[net < 0].mean() if (net < 0).any() else 0.0
    boot = RP.block_boot_mean(net, days, reps=800)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    n = len(net)
    signed_pool = np.where(RNG.random(len(pool_long)) < frac_long, pool_long, -pool_long)
    nulls = np.array([signed_pool[RNG.integers(0, len(signed_pool), n)].mean() for _ in range(2000)])
    p_null = float((nulls >= exp).mean())
    beats_bh = (exp > drift) and (lo > 0)
    yr_exps = {int(y): RP.expc(net[years == y]) for y in np.unique(years) if (years == y).sum() >= 5}
    best_y = max(yr_exps, key=yr_exps.get) if yr_exps else None
    net_no_best = net[years != best_y] if best_y is not None else net
    year_ok = (RP.expc(net_no_best) > 0) if len(net_no_best) else False
    return dict(strat=name, n=n, win=wr, avgW=avgW, avgL=avgL, pf=RP.pf(net), exp=exp, drift=drift,
                ci_lo=lo, ci_hi=hi, p_null=p_null, dd=RP.maxdd(net), year_ok=year_ok,
                frac_long=frac_long, yr_exps=yr_exps, beats_bh=beats_bh, tag=tag, _short=False)


def main():
    print("Loading minute bars ...", flush=True)
    mins = {tk: IE._load_minute(tk) for tk in CORE}
    for tk in CORE:
        print(f"  {tk}: {len(mins[tk])} 1m bars  {mins[tk].index.min()} .. {mins[tk].index.max()}", flush=True)

    rows = []
    for tf in [5, 15]:
        bars = {tk: to_rth(mins[tk], tf) for tk in CORE}
        for tk in CORE:
            b = bars[tk]
            if tk == 'SPY':
                print(f"  [{tf}m] SPY {len(b)} RTH bars  {b.index.min()} .. {b.index.max()}", flush=True)
        for kind, label in [('reclaim', 'VWAP-reclaim-long'), ('loss', 'VWAP-loss-short')]:
            for tc in [False, True]:
                pooled = []; per_ticker = {}; drift_longs = []; pools = []
                for tk in CORE:
                    tr = vwap_trades(bars[tk], kind=kind, warmup=3, trend_confirm=tc)
                    per_ticker[tk] = tr; pooled += tr
                    pool = drift_pool(bars[tk], warmup=3)
                    drift_longs.append(RP.expc(pool)); pools.append(pool)
                drift_long = float(np.mean(drift_longs))
                pool_all = np.concatenate(pools)
                tcs = '+trend' if tc else ''
                name = f"{label}{tcs}-{tf}m"
                res = adjudicate(name, pooled, drift_long, pool_all, tag=name)
                if not res.get('_short'):
                    pt = {tk: (RP.expc(np.array([x['net'] for x in per_ticker[tk]])), len(per_ticker[tk])) for tk in CORE}
                    res['pt_exp'] = pt; res['spy_exp'] = pt['SPY'][0]
                    res['ticker_ok'] = all(v[0] > 0 for v in pt.values() if v[1] >= 15)
                rows.append(res)

    print("\n" + "=" * 140)
    print(f"{'STRATEGY':<26}{'n':>6}{'%long':>7}{'win':>7}{'avgW':>7}{'avgL':>7}{'PF':>6}{'exp/t':>9}"
          f"{'drift':>9}{'ci_lo':>9}{'nullP':>7}{'SPYexp':>9}{'yrOK':>6}{'tkOK':>6}  VERDICT")
    print("=" * 140)
    survivors = []
    for r in rows:
        if r.get('_short'):
            print(f"{r['strat']:<26}{r['n']:>6}  -> {r['why']}")
            continue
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
            g, why = 'PASS-CORE', 'survives core gates'
        r['grade'] = g; r['why'] = why
        if g in ('PASS-CORE', 'WATCH'):
            survivors.append(r)
        print(f"{r['strat']:<26}{r['n']:>6}{r['frac_long']:>7.0%}{r['win']:>7.0%}{r['avgW']*100:>+7.2f}"
              f"{r['avgL']*100:>+7.2f}{r['pf']:>6.2f}{r['exp']*100:>+8.3f}%{r['drift']*100:>+8.3f}%"
              f"{r['ci_lo']*100:>+8.3f}%{r['p_null']:>7.3f}{r['spy_exp']*100:>+8.3f}%"
              f"{str(r['year_ok']):>6}{str(r['ticker_ok']):>6}  {g}: {why}")

    print("\n--- per-year exp for the 4 least-bad cells (by exp) ---")
    for r in sorted([x for x in rows if not x.get('_short')], key=lambda z: -z['exp'])[:4]:
        ys = " ".join(f"{y}:{e*100:+.2f}%" for y, e in sorted(r['yr_exps'].items()))
        pt = " ".join(f"{tk}:{v[0]*100:+.3f}%(n{v[1]})" for tk, v in r['pt_exp'].items())
        print(f"  {r['strat']:<26} exp{r['exp']*100:+.3f}% | yr {ys}")
        print(f"  {'':<26} pt  {pt}")

    print(f"\nSURVIVORS past core gates: {len(survivors)}")
    print("VERDICT:", "NO SURVIVOR — VWAP cross carries no tradeable directional edge" if not survivors
          else f"{len(survivors)} cell(s) need neighborhood + 10bp stress")


if __name__ == '__main__':
    main()
