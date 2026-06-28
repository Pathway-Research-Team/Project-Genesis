"""[research-lab loop 2026-06-17] Untested archetype #14: LATE-DAY / POWER-HOUR CONTINUATION on
SPY/QQQ/IWM (real Polygon 1m -> 5m RTH, 2019-06..2026-06).

Thesis: by the afternoon the day's direction is established and "the trend is your friend into the close"
— if the day is up at decision time T, go long into the 4pm close (continuation); if down, go short.

Crucial cross-check vs the overnight finding: test TWO exits on the SAME signal —
  (A) same-day RTH close  -> pure INTRADAY late-day edge
  (B) next session open    -> holds overnight; if only (B) works, late-day "momentum" is just the
                              overnight drift in disguise (must then beat plain buy-MOC, not zero).
Long-only continuation variant also run (shorts have repeatedly fought drift).

Decision times {14:00,14:30,15:00,15:30} ET; signal = sign(Close[T] - Open[09:30]); strength filter
neighborhood = |Close[T]-Open|/ATR >= k. Entry = next-bar open after T. Cost 5bp; 10bp stress.
Mirrors ORB/VWAP harness (RP grade/boot/null/expc).
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE

CORE = ['SPY', 'QQQ', 'IWM']
COST = RP.COST
RNG = np.random.default_rng(20260617)


def to_5m_rth(mdf):
    rth = mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) &
              (mdf.index.time < pd.Timestamp('16:00').time())]
    agg = rth.resample('5min').agg({'Open': 'first', 'High': 'max', 'Low': 'min',
                                    'Close': 'last', 'Volume': 'sum'}).dropna()
    agg = agg[(agg.index.time >= pd.Timestamp('09:30').time()) &
              (agg.index.time < pd.Timestamp('16:00').time())]
    return agg


def day_groups(df):
    keys = pd.to_datetime(df.index).normalize()
    items = sorted(df.groupby(keys).groups.items(), key=lambda kv: kv[0])
    for k, idx in items:
        yield k, df.loc[idx].sort_index()


def lateday_trades(df5, decision='15:00', long_only=False, strength=0.0):
    """One trade/day: at decision time T enter continuation of (Close[T] vs day Open). Return per-trade
    net for BOTH exits: 'cl' = same-day close, 'on' = next session open (overnight)."""
    Tt = pd.Timestamp(decision).time()
    days = list(day_groups(df5))
    # next-day open lookup
    next_open = {}
    for i in range(len(days) - 1):
        nd = days[i + 1][1]
        next_open[days[i][0]] = nd['Open'].values[0]
    # rough ATR proxy: median daily range over prior 14 days (per ticker) — use day range here
    out = []
    ranges = []
    for k, d in days:
        ranges.append(d['High'].max() - d['Low'].min())
    atrp = pd.Series(ranges).ewm(alpha=1/14., adjust=False).mean().values
    for di, (k, d) in enumerate(days):
        t = d.index.time
        at_or_before = np.where(t <= Tt)[0]
        if len(at_or_before) == 0:
            continue
        ti = at_or_before[-1]
        if ti + 1 >= len(d):
            continue
        dayopen = d['Open'].values[0]
        cT = d['Close'].values[ti]
        move = cT - dayopen
        if atrp[di] > 0 and abs(move) / atrp[di] < strength:
            continue
        direction = 1 if move > 0 else (-1 if move < 0 else 0)
        if direction == 0:
            continue
        if long_only and direction < 0:
            continue
        entry = d['Open'].values[ti + 1]
        if entry <= 0:
            continue
        eod = d['Close'].values[-1]
        net_cl = direction * (eod - entry) / entry - COST
        rec = dict(date=k, dir=direction, net_cl=net_cl, year=pd.Timestamp(k).year)
        if k in next_open:
            no = next_open[k]
            rec['net_on'] = direction * (no - entry) / entry - COST
        out.append(rec)
    return out


def close_pool(df5, decision='15:00'):
    """Same-window LONG drift pool: unconditional long from the post-T bar to the close, net cost."""
    Tt = pd.Timestamp(decision).time()
    out = []
    for k, d in day_groups(df5):
        t = d.index.time
        ab = np.where(t <= Tt)[0]
        if len(ab) == 0:
            continue
        ti = ab[-1]
        if ti + 1 >= len(d):
            continue
        e = d['Open'].values[ti + 1]; eod = d['Close'].values[-1]
        if e > 0:
            out.append((eod - e) / e - COST)
    return np.array(out)


def adjudicate(name, trades, key, pool, drift_long):
    netk = [t[key] for t in trades if key in t]
    if len(netk) < 40:
        return dict(strat=name, n=len(netk), grade='KILL', why='underpowered', _short=True)
    net = np.array(netk)
    sub = [t for t in trades if key in t]
    days = np.array([np.datetime64(pd.Timestamp(t['date']), 'D').astype('int64') for t in sub])
    years = np.array([t['year'] for t in sub])
    dirs = np.array([t['dir'] for t in sub])
    frac_long = float(np.mean(dirs > 0))
    drift = frac_long * drift_long + (1 - frac_long) * (-drift_long)
    exp = RP.expc(net); wr = RP.winrate(net)
    boot = RP.block_boot_mean(net, days, reps=800)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    signed = np.where(RNG.random(len(pool)) < frac_long, pool, -pool)
    nulls = np.array([signed[RNG.integers(0, len(signed), len(net))].mean() for _ in range(2000)])
    p_null = float((nulls >= exp).mean())
    yr_exps = {int(y): RP.expc(net[years == y]) for y in np.unique(years) if (years == y).sum() >= 5}
    best_y = max(yr_exps, key=yr_exps.get) if yr_exps else None
    net_nb = net[years != best_y] if best_y is not None else net
    year_ok = (RP.expc(net_nb) > 0) if len(net_nb) else False
    avgW = net[net > 0].mean() if (net > 0).any() else 0.0
    avgL = net[net < 0].mean() if (net < 0).any() else 0.0
    return dict(strat=name, n=len(net), win=wr, avgW=avgW, avgL=avgL, pf=RP.pf(net), exp=exp, drift=drift,
                ci_lo=lo, p_null=p_null, dd=RP.maxdd(net), year_ok=year_ok, frac_long=frac_long,
                yr_exps=yr_exps, _short=False)


def main():
    print("Loading minute -> 5m ...", flush=True)
    mins = {tk: IE._load_minute(tk) for tk in CORE}
    bars = {tk: to_5m_rth(mins[tk]) for tk in CORE}
    print(f"  SPY {len(bars['SPY'])} 5m bars", flush=True)

    rows = []
    for decision in ['14:00', '14:30', '15:00', '15:30']:
        for long_only in [False, True]:
            for strength in [0.0]:
                # pooled across tickers
                pooled = []; pools = []; drift_longs = []
                for tk in CORE:
                    tr = lateday_trades(bars[tk], decision=decision, long_only=long_only, strength=strength)
                    pooled += tr
                    p = close_pool(bars[tk], decision=decision)
                    pools.append(p); drift_longs.append(RP.expc(p))
                pool_all = np.concatenate(pools); drift_long = float(np.mean(drift_longs))
                lo = 'L' if long_only else 'LS'
                for key, ex in [('net_cl', 'CLOSE'), ('net_on', 'O/NIGHT')]:
                    name = f"LD-{decision}-{lo}-{ex}"
                    res = adjudicate(name, pooled, key, pool_all, drift_long)
                    rows.append(res)

    print("\n" + "=" * 132)
    print(f"{'STRATEGY':<22}{'n':>6}{'%lng':>6}{'win':>6}{'avgW':>7}{'avgL':>7}{'PF':>6}{'exp/t':>9}"
          f"{'drift':>9}{'ci_lo':>9}{'nullP':>7}{'maxDD':>8}{'yr':>4}  VERDICT")
    print("=" * 132)
    surv = []
    for r in rows:
        if r.get('_short'):
            print(f"{r['strat']:<22}{r['n']:>6}  -> {r['why']}"); continue
        if r['exp'] <= 0:
            g, why = 'KILL', 'exp<=0 net cost'
        elif not (r['exp'] > r['drift'] and r['ci_lo'] > 0):
            g, why = 'KILL', 'fails drift/B&H'
        elif r['p_null'] > 0.05:
            g, why = 'KILL', f"null p={r['p_null']:.3f}"
        elif not r['year_ok']:
            g, why = 'KILL', 'dies w/o best yr'
        else:
            g, why = 'PASS-CORE', 'survives core gates'
        r['grade'] = g; r['why'] = why
        if g == 'PASS-CORE':
            surv.append(r)
        print(f"{r['strat']:<22}{r['n']:>6}{r['frac_long']:>6.0%}{r['win']:>6.0%}{r['avgW']*100:>+7.2f}"
              f"{r['avgL']*100:>+7.2f}{r['pf']:>6.2f}{r['exp']*100:>+8.3f}%{r['drift']*100:>+8.3f}%"
              f"{r['ci_lo']*100:>+8.3f}%{r['p_null']:>7.3f}{r['dd']*100:>+7.1f}%{str(r['year_ok'])[:1]:>4}  {g}: {why}")
    # highlight overnight vs close on the same signal
    print("\n--- INTRADAY (close) vs OVERNIGHT exit, same signal (is late-day just the overnight effect?) ---")
    for decision in ['15:00']:
        for r in rows:
            if r['strat'].startswith(f"LD-{decision}-LS") and not r.get('_short'):
                print(f"  {r['strat']:<22} exp {r['exp']*100:+.3f}%  win {r['win']:.0%}  drift {r['drift']*100:+.3f}%  null {r['p_null']:.3f}")
    print(f"\nSURVIVORS past core gates: {len(surv)}")


if __name__ == '__main__':
    main()
