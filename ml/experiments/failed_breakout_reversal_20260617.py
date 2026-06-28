"""[research-lab loop 2026-06-17] Archetype #15: REVERSAL AFTER FAILED BREAKDOWN/BREAKOUT off prior-day
levels (the "spring" / stop-run reversal). SPY/QQQ/IWM, real 5m & 15m RTH 2019-06..2026-06.

Thesis: when price pokes BELOW the prior-day low (PDL) and then RECLAIMS it (closes back above), the
breakdown trapped shorts/sellers who must cover -> reversal up (long). Mirror: poke ABOVE prior-day high
(PDH) then close back below -> trapped longs -> reversal down (short). This is a MEAN-REVERSION/stop-run
archetype distinct from the (dead) continuation breakouts; the regime test showed high-vol breakouts
mean-revert, so a *failed* breakout has a real prior.

Entry = next-bar open after the reclaim/reject. One trade/day/direction (first occurrence), cutoff 15:30.
Exits: same-day close (CLOSE = the mission's intraday) AND next session open (O/NIGHT = overnight cross-check).
Cost 5bp; mirrors the late-day/VWAP harness (RP boot/null/expc).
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
    for k, idx in sorted(df.groupby(keys).groups.items(), key=lambda kv: kv[0]):
        yield k, df.loc[idx].sort_index()


def trades(df, kind='breakdown', last_entry='15:30'):
    """kind='breakdown'(long): poke < PDL then close back > PDL -> long.
       kind='breakout'(short): poke > PDH then close back < PDH -> short."""
    days = list(day_groups(df))
    pdh = {}; pdl = {}
    for i in range(1, len(days)):
        prev = days[i - 1][1]
        pdh[days[i][0]] = prev['High'].max(); pdl[days[i][0]] = prev['Low'].min()
    next_open = {}
    for i in range(len(days) - 1):
        next_open[days[i][0]] = days[i + 1][1]['Open'].values[0]
    cutoff = pd.Timestamp(last_entry).time()
    out = []
    for k, d in days:
        if k not in pdh:
            continue
        H = d['High'].values; L = d['Low'].values; C = d['Close'].values; O = d['Open'].values
        tt = d.index.time
        lvlH = pdh[k]; lvlL = pdl[k]
        eod = C[-1]
        sig_i = None; direction = 0
        poked = False
        for i in range(len(d) - 1):
            if kind == 'breakdown':
                if L[i] < lvlL:
                    poked = True
                if poked and C[i] > lvlL and L[i] >= lvlL:  # reclaim bar closes back above, didn't re-break low
                    sig_i, direction = i, +1; break
            else:  # breakout / short
                if H[i] > lvlH:
                    poked = True
                if poked and C[i] < lvlH and H[i] <= lvlH:
                    sig_i, direction = i, -1; break
        if sig_i is None or sig_i + 1 >= len(d) or tt[sig_i] > cutoff:
            continue
        entry = O[sig_i + 1]
        if entry <= 0:
            continue
        rec = dict(date=k, dir=direction, net_cl=direction * (eod - entry) / entry - COST,
                   year=pd.Timestamp(k).year)
        if k in next_open:
            rec['net_on'] = direction * (next_open[k] - entry) / entry - COST
        out.append(rec)
    return out


def long_pool(df, last_entry='15:30'):
    """same-window long drift: every bar (to cutoff) as a long-to-close entry, net cost."""
    cutoff = pd.Timestamp(last_entry).time()
    out = []
    for k, d in day_groups(df):
        O = d['Open'].values; C = d['Close'].values; eod = C[-1]; tt = d.index.time
        for i in range(len(d) - 1):
            if tt[i] > cutoff:
                break
            e = O[i + 1]
            if e > 0:
                out.append((eod - e) / e - COST)
    return np.array(out)


def adjudicate(name, tr, key, pool, drift_long):
    sub = [t for t in tr if key in t]
    if len(sub) < 40:
        return dict(strat=name, n=len(sub), grade='KILL', why='underpowered (n<40)', _short=True)
    net = np.array([t[key] for t in sub])
    days = np.array([np.datetime64(pd.Timestamp(t['date']), 'D').astype('int64') for t in sub])
    years = np.array([t['year'] for t in sub]); dirs = np.array([t['dir'] for t in sub])
    frac_long = float(np.mean(dirs > 0))
    drift = frac_long * drift_long + (1 - frac_long) * (-drift_long)
    exp = RP.expc(net); wr = RP.winrate(net)
    boot = RP.block_boot_mean(net, days, reps=800)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    signed = np.where(RNG.random(len(pool)) < frac_long, pool, -pool)
    nulls = np.array([signed[RNG.integers(0, len(signed), len(net))].mean() for _ in range(2000)])
    p_null = float((nulls >= exp).mean())
    yr = {int(y): RP.expc(net[years == y]) for y in np.unique(years) if (years == y).sum() >= 5}
    by = max(yr, key=yr.get) if yr else None
    nb = net[years != by] if by is not None else net
    year_ok = (RP.expc(nb) > 0) if len(nb) else False
    avgW = net[net > 0].mean() if (net > 0).any() else 0.0
    avgL = net[net < 0].mean() if (net < 0).any() else 0.0
    return dict(strat=name, n=len(net), win=wr, avgW=avgW, avgL=avgL, pf=RP.pf(net), exp=exp, drift=drift,
                ci_lo=lo, p_null=p_null, dd=RP.maxdd(net), year_ok=year_ok, frac_long=frac_long, _short=False)


def main():
    print("Loading minute bars ...", flush=True)
    mins = {tk: IE._load_minute(tk) for tk in CORE}
    rows = []
    for tf in [5, 15]:
        bars = {tk: to_rth(mins[tk], tf) for tk in CORE}
        pool_all = np.concatenate([long_pool(bars[tk]) for tk in CORE])
        drift_long = float(np.mean([RP.expc(long_pool(bars[tk])) for tk in CORE]))
        for kind, lab in [('breakdown', 'FailBkdn-LONG'), ('breakout', 'FailBkout-SHORT')]:
            pooled = []
            for tk in CORE:
                pooled += trades(bars[tk], kind=kind)
            for key, ex in [('net_cl', 'CLOSE'), ('net_on', 'O/NIGHT')]:
                rows.append(adjudicate(f"{lab}-{tf}m-{ex}", pooled, key, pool_all, drift_long))

    print("\n" + "=" * 124)
    print(f"{'STRATEGY':<26}{'n':>6}{'%lng':>6}{'win':>6}{'avgW':>7}{'avgL':>7}{'PF':>6}{'exp/t':>9}"
          f"{'drift':>9}{'ci_lo':>9}{'nullP':>7}{'maxDD':>8}{'yr':>4}  VERDICT")
    print("=" * 124)
    surv = []
    for r in rows:
        if r.get('_short'):
            print(f"{r['strat']:<26}{r['n']:>6}  -> {r['why']}"); continue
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
        print(f"{r['strat']:<26}{r['n']:>6}{r['frac_long']:>6.0%}{r['win']:>6.0%}{r['avgW']*100:>+7.2f}"
              f"{r['avgL']*100:>+7.2f}{r['pf']:>6.2f}{r['exp']*100:>+8.3f}%{r['drift']*100:>+8.3f}%"
              f"{r['ci_lo']*100:>+8.3f}%{r['p_null']:>7.3f}{r['dd']*100:>+7.1f}%{str(r['year_ok'])[:1]:>4}  {g}: {why}")
    print(f"\nSURVIVORS past core gates (CLOSE=intraday is the mission; O/NIGHT is the overnight cross-check): {len(surv)}")
    for r in surv:
        print(f"   -> {r['strat']}: exp {r['exp']*100:+.3f}% win {r['win']:.0%} null {r['p_null']:.3f}")


if __name__ == '__main__':
    main()
