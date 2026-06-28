"""[research-lab loop 2026-06-17] Strategic-note priority #1: INTRADAY OVERSOLD MEAN-REVERSION SNAPBACK
to VWAP on SPY/QQQ/IWM (real Polygon 1m -> 5m & 15m RTH, 2019-06..2026-06).

This is the ONE family that can *legitimately* show a 75-85% win rate (small mean-reversion target). So it
gets the mission's own anti-illusion scrutiny: we report the BRACKET (high win rate) AND the honest
hold-to-EOD dollars AND the PAIRED buy&hold from the same entries, plus maxDD and the worst-trade tail.
The bracket is only credible if its dollars (a) clear cost, (b) beat hold-to-EOD from the SAME entries
(i.e. the small target is not just clipping winners), and (c) the rare large stop-outs don't eat the edge.

Long-only oversold snapback. Deviation below session VWAP measured in ATR units (frozen at signal, no peek):
  dev = (VWAP[i] - Close[i]) / ATR[i];  enter long when dev >= D (price stretched below fair value).
Entry = next-bar open. Bracket: target = E + D*ATR (snap to ~VWAP), stop = E - S*ATR, conservative
stop-first if both touched in a bar, gap fills at open; time-exit = EOD close. Cost 5bp; 10bp stress.

Mirrors ORB/VWAP harness (RP grade/boot/null/expc) so results are comparable.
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


def atr_series(df, n=14):
    h = df['High'].values; l = df['Low'].values; c = df['Close'].values
    pc = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    atr = pd.Series(tr).ewm(alpha=1.0 / n, adjust=False).mean().values
    return atr


def day_groups(df):
    keys = pd.to_datetime(df.index).normalize()
    for k, idx in df.groupby(keys).groups.items():
        yield k, df.loc[idx].sort_index()


def snapback_trades(df, atr, D=1.5, S=2.0, warmup=3, last_entry='15:30', bracket=True):
    """Long oversold-snapback trades. Returns per-trade dicts with bracket net AND paired hold-to-EOD net."""
    cutoff = pd.Timestamp(last_entry).time()
    # map global atr by index position within df
    idxpos = {ts: i for i, ts in enumerate(df.index)}
    trades = []
    for k, d in day_groups(df):
        if len(d) < warmup + 3:
            continue
        vwap = (np.cumsum(((d['High'] + d['Low'] + d['Close']) / 3).values * d['Volume'].values) /
                np.maximum(np.cumsum(d['Volume'].values), 1e-9))
        O = d['Open'].values; H = d['High'].values; L = d['Low'].values; C = d['Close'].values
        tt = d.index.time
        gpos = np.array([idxpos[ts] for ts in d.index])
        a = atr[gpos]
        eod = C[-1]
        sig_i = None
        for i in range(warmup, len(d) - 1):
            if a[i] <= 0 or np.isnan(vwap[i]):
                continue
            dev = (vwap[i] - C[i]) / a[i]
            if dev >= D and C[i] < vwap[i]:
                sig_i = i; break
        if sig_i is None or sig_i + 1 >= len(d) or tt[sig_i] > cutoff:
            continue
        E = O[sig_i + 1]
        if E <= 0:
            continue
        ae = a[sig_i]
        eod_net = (eod - E) / E - COST           # paired hold-to-EOD from same entry
        if not bracket:
            trades.append(dict(date=k, net=eod_net, eod_net=eod_net, year=pd.Timestamp(k).year))
            continue
        target = E + D * ae; stop = E - S * ae
        exitp = eod
        for j in range(sig_i + 1, len(d)):
            oj, hj, lj = O[j], H[j], L[j]
            if lj <= stop:                       # conservative: stop checked first
                exitp = min(oj, stop) if oj < stop else stop
                break
            if hj >= target:
                exitp = max(oj, target) if oj > target else target
                break
        br_net = (exitp - E) / E - COST
        trades.append(dict(date=k, net=br_net, eod_net=eod_net, year=pd.Timestamp(k).year))
    return trades


def long_drift_pool(df, warmup=3):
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


def stats_block(name, trades, pool, tag, use_eod=False):
    if len(trades) < 40:
        return dict(strat=name, n=len(trades), grade='KILL', why='underpowered (n<40)', _short=True)
    key = 'eod_net' if use_eod else 'net'
    net = np.array([t[key] for t in trades])
    eod = np.array([t['eod_net'] for t in trades])     # paired B&H-to-EOD from same entries
    days = np.array([np.datetime64(pd.Timestamp(t['date']), 'D').astype('int64') for t in trades])
    years = np.array([t['year'] for t in trades])
    exp = RP.expc(net); wr = RP.winrate(net)
    avgW = net[net > 0].mean() if (net > 0).any() else 0.0
    avgL = net[net < 0].mean() if (net < 0).any() else 0.0
    boot = RP.block_boot_mean(net, days, reps=800)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    drift = RP.expc(pool)                                # unconditional long drift, same windows
    paired_bh = RP.expc(eod)                             # hold-to-EOD from SAME entries
    nulls = np.array([pool[RNG.integers(0, len(pool), len(net))].mean() for _ in range(2000)])
    p_null = float((nulls >= exp).mean())
    # paired bracket-vs-EOD test: does the bracket beat just holding to EOD from the same entries?
    diff = net - eod
    dboot = RP.block_boot_mean(diff, days, reps=800)
    dlo, dhi = np.percentile(dboot, 2.5), np.percentile(dboot, 97.5)
    yr_exps = {int(y): RP.expc(net[years == y]) for y in np.unique(years) if (years == y).sum() >= 5}
    best_y = max(yr_exps, key=yr_exps.get) if yr_exps else None
    net_no_best = net[years != best_y] if best_y is not None else net
    year_ok = (RP.expc(net_no_best) > 0) if len(net_no_best) else False
    worst5 = np.sort(net)[:5]
    return dict(strat=name, n=len(net), win=wr, avgW=avgW, avgL=avgL, pf=RP.pf(net), exp=exp,
                drift=drift, paired_bh=paired_bh, ci_lo=lo, ci_hi=hi, p_null=p_null, dd=RP.maxdd(net),
                year_ok=year_ok, yr_exps=yr_exps, diff_lo=dlo, diff_hi=dhi, diff_mean=RP.expc(diff),
                worst5=worst5, _short=False)


def main():
    print("Loading minute bars ...", flush=True)
    mins = {tk: IE._load_minute(tk) for tk in CORE}
    rows = []
    for tf in [5, 15]:
        bars = {tk: to_rth(mins[tk], tf) for tk in CORE}
        atrs = {tk: atr_series(bars[tk]) for tk in CORE}
        pools = {tk: long_drift_pool(bars[tk]) for tk in CORE}
        pool_all = np.concatenate([pools[tk] for tk in CORE])
        print(f"  [{tf}m] SPY {len(bars['SPY'])} bars", flush=True)
        for D in [1.0, 1.5, 2.0]:
            for S in [2.0]:
                pooled = []; per_ticker = {}
                for tk in CORE:
                    tr = snapback_trades(bars[tk], atrs[tk], D=D, S=S, bracket=True)
                    per_ticker[tk] = tr; pooled += tr
                # bracket version
                rb = stats_block(f"snap-D{D}-S{S}-{tf}m[BRKT]", pooled, pool_all, tag='b', use_eod=False)
                # hold-to-EOD version (same entries, no bracket)
                re = stats_block(f"snap-D{D}-{tf}m[EOD]", pooled, pool_all, tag='e', use_eod=True)
                for rr in (rb, re):
                    if not rr.get('_short'):
                        pt = {tk: (RP.expc(np.array([x['net' if 'BRKT' in rr['strat'] else 'eod_net'] for x in per_ticker[tk]])), len(per_ticker[tk])) for tk in CORE}
                        rr['pt_exp'] = pt; rr['spy_exp'] = pt['SPY'][0]
                        rr['ticker_ok'] = all(v[0] > 0 for v in pt.values() if v[1] >= 15)
                rows.append(rb); rows.append(re)

    print("\n" + "=" * 150)
    print(f"{'STRATEGY':<22}{'n':>5}{'win':>6}{'avgW':>7}{'avgL':>7}{'PF':>6}{'exp/t':>9}{'drift':>9}"
          f"{'pairBH':>9}{'ci_lo':>9}{'nullP':>7}{'maxDD':>8}{'SPYexp':>8}{'yr':>4}{'tk':>4}  VERDICT")
    print("=" * 150)
    survivors = []
    for r in rows:
        if r.get('_short'):
            print(f"{r['strat']:<22}{r['n']:>5}  -> {r['why']}"); continue
        is_brkt = 'BRKT' in r['strat']
        if r['exp'] <= 0:
            g, why = 'KILL', 'exp<=0 net cost'
        elif not (r['exp'] > r['drift'] and r['ci_lo'] > 0):
            g, why = 'KILL', 'fails drift/B&H (ci_lo<=0 or exp<=drift)'
        elif is_brkt and not (r['diff_lo'] > 0):
            g, why = 'KILL', f"bracket clips winners (vs paired-EOD diff CI [{r['diff_lo']*100:+.3f},{r['diff_hi']*100:+.3f}] incl<=0)"
        elif r['p_null'] > 0.05:
            g, why = 'KILL', f"random-null p={r['p_null']:.3f}"
        elif not r['year_ok']:
            g, why = 'KILL', 'dies w/o best year'
        elif not r['ticker_ok']:
            g, why = 'WATCH', 'not all tickers +'
        else:
            g, why = 'PASS-CORE', 'survives core gates'
        r['grade'] = g; r['why'] = why
        if g in ('PASS-CORE', 'WATCH'):
            survivors.append(r)
        print(f"{r['strat']:<22}{r['n']:>5}{r['win']:>6.0%}{r['avgW']*100:>+7.2f}{r['avgL']*100:>+7.2f}"
              f"{r['pf']:>6.2f}{r['exp']*100:>+8.3f}%{r['drift']*100:>+8.3f}%{r['paired_bh']*100:>+8.3f}%"
              f"{r['ci_lo']*100:>+8.3f}%{r['p_null']:>7.3f}{r['dd']*100:>+7.2f}%{r['spy_exp']*100:>+7.3f}%"
              f"{str(r['year_ok'])[:1]:>4}{str(r['ticker_ok'])[:1]:>4}  {g}: {why}")

    print("\n--- bracket cells: win-rate vs honest dollars (the illusion check) ---")
    for r in [x for x in rows if not x.get('_short') and 'BRKT' in x['strat']]:
        ys = " ".join(f"{y}:{e*100:+.2f}%" for y, e in sorted(r['yr_exps'].items()))
        print(f"  {r['strat']:<22} win {r['win']:.0%}  exp {r['exp']*100:+.3f}%  paired-EOD {r['paired_bh']*100:+.3f}%  "
              f"diff {r['diff_mean']*100:+.3f}%[{r['diff_lo']*100:+.3f},{r['diff_hi']*100:+.3f}]  worst5 {[round(w*100,2) for w in r['worst5']]}")
        print(f"  {'':<22} yr {ys}")
    print(f"\nSURVIVORS past core gates: {len(survivors)}")


if __name__ == '__main__':
    main()
