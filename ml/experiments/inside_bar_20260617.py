"""[research-lab loop 2026-06-17] Test-queue item #3: volatility-contraction -> expansion.
Inside-bar (IB) and NR7 (narrowest range of last 7 bars) CONTINUATION breakouts on SPY/QQQ/IWM,
15m (primary, per queue) and 5m, real Polygon minute bars 2019-06 .. 2026-06.

Thesis: a contraction bar (inside bar / narrowest-of-7) precedes a volatility EXPANSION; the breakout of
that bar's range continues. Long on close above the contraction bar's high; short on close below its low.

Honest, dollar-first: first qualifying setup per day (time window 10:00-15:00 ET), close-confirmed break,
enter the NEXT bar open (no intrabar fill assumption), exit same-day RTH close. Hold-to-EOD dollars net 5bp.
Variants: plain, and VWAP-trend-filtered (long only if contraction-bar close > session VWAP; short only if <).
Also reports a MECHANISM check: does the post-setup bar's range actually exceed the contraction bar's range?
Reuses ORB/VWAP helpers + research_program grade/boot/null.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O
import vwap_20260617 as V

CORE = ['SPY', 'QQQ', 'IWM']
COST = RP.COST
ENTRY_START = pd.Timestamp('10:00').time()
ENTRY_END = pd.Timestamp('15:00').time()


def gen_trades(dfn, setup='IB', trend_filter=False, nr_n=7):
    """setup in {IB, NR}. Returns trade dicts + a mechanism flag (expand) per trade."""
    trades = []
    for k, d in O.day_groups(dfn):
        if len(d) < 8:
            continue
        vw = V.session_vwap(d)
        O_ = d['Open'].values; H = d['High'].values; L = d['Low'].values; C = d['Close'].values
        rng = H - L; tt = d.index.time
        eod = C[-1]
        # find first contraction bar in window
        ci = None
        for i in range(max(nr_n, 1), len(d) - 2):
            if not (ENTRY_START <= tt[i] <= ENTRY_END):
                continue
            if setup == 'IB':
                if H[i] <= H[i-1] and L[i] >= L[i-1] and rng[i] > 0:
                    ci = i; break
            else:  # NR: narrowest range of last nr_n bars
                if rng[i] == min(rng[i-nr_n+1:i+1]) and rng[i] > 0:
                    ci = i; break
        if ci is None:
            continue
        hi, lo = H[ci], L[ci]
        # close-confirmed break after the contraction bar
        sig_j = None; direction = 0
        for j in range(ci + 1, len(d) - 1):
            if C[j] > hi:
                sig_j, direction = j, +1; break
            if C[j] < lo:
                sig_j, direction = j, -1; break
        if sig_j is None:
            continue
        if trend_filter:
            if direction > 0 and not (C[ci] > vw[ci]):
                continue
            if direction < 0 and not (C[ci] < vw[ci]):
                continue
        entry = O_[sig_j + 1]
        if entry <= 0:
            continue
        expand = rng[sig_j] > rng[ci]      # mechanism: did the breakout bar expand vs the contraction bar?
        gross = direction * (eod - entry) / entry
        trades.append(dict(date=k, dir=direction, gross=gross, net=gross - COST,
                           year=pd.Timestamp(k).year, expand=expand))
    return trades


def main():
    print("Loading minute bars; resampling to 5m + 15m RTH ...", flush=True)
    bars = {5: {}, 15: {}}
    for tk in CORE:
        m = IE._load_minute(tk)
        bars[5][tk] = V.to_nm_rth(m, 5)
        bars[15][tk] = V.to_nm_rth(m, 15)
    print("  done.", flush=True)

    configs = []
    for tf in (15, 5):
        for setup in ('IB', 'NR'):
            for filt in (False, True):
                configs.append((tf, setup, filt))

    rows = []
    for tf, setup, filt in configs:
        pools = {tk: V.entry_window_long_pool(bars[tf][tk]) for tk in CORE}
        pooled = []; per_ticker = {}; drift_longs = []; pool_all = []; expands = []
        for tk in CORE:
            tr = gen_trades(bars[tf][tk], setup=setup, trend_filter=filt)
            per_ticker[tk] = tr; pooled += tr
            drift_longs.append(RP.expc(pools[tk])); pool_all.append(pools[tk])
            expands += [t['expand'] for t in tr]
        fl = 'TF' if filt else 'raw'
        name = f"{setup}-cont-{fl}-{tf}m"
        tag = f"ib_{setup}_{fl}_{tf}_POOLED"
        O._POOL_CACHE[tag] = np.concatenate(pool_all)
        drift_long = float(np.mean(drift_longs))
        res = O.adjudicate(name, pooled, drift_long, tag=tag)
        pt_exp = {tk: (RP.expc(np.array([x['net'] for x in per_ticker[tk]])), len(per_ticker[tk])) for tk in CORE}
        res['pt_exp'] = pt_exp
        res['spy_exp'] = pt_exp['SPY'][0] if pt_exp['SPY'][1] else float('nan')
        res['ticker_ok'] = all(v[0] > 0 for v in pt_exp.values() if v[1] >= 15)
        res['expand_rate'] = float(np.mean(expands)) if expands else float('nan')
        rows.append(res)

    print("\n" + "=" * 140)
    print(f"{'STRATEGY':<22}{'n':>6}{'%long':>7}{'win':>7}{'avgW':>7}{'avgL':>7}{'PF':>6}{'exp/t':>9}"
          f"{'drift':>9}{'ci_lo':>9}{'nullP':>7}{'SPYexp':>9}{'expand':>7}  VERDICT")
    print("=" * 140)
    for r in rows:
        if 'win' not in r:
            print(f"{r['strat']:<22}{r['n']:>6}  -> {r.get('why','')}"); continue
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
        print(f"{r['strat']:<22}{r['n']:>6}{r['frac_long']:>7.0%}{r['win']:>7.0%}{r['avgW']*100:>+7.2f}"
              f"{r['avgL']*100:>+7.2f}{r['pf']:>6.2f}{r['exp']*100:>+8.3f}%{r['drift']*100:>+8.3f}%"
              f"{r['ci_lo']*100:>+8.3f}%{r['p_null']:>7.3f}{r['spy_exp']*100:>+8.3f}%{r['expand_rate']:>7.0%}  {g}: {why}")

    print("\nPer-ticker exp/t (net 5bp) and by-year:")
    for r in rows:
        if 'pt_exp' not in r:
            continue
        pt = '  '.join(f"{tk}:n{v[1]}:{v[0]*100:+.3f}%" for tk, v in r['pt_exp'].items())
        yr = ' '.join(f"{y}:{e*100:+.2f}" for y, e in sorted(r.get('yr_exps', {}).items()))
        print(f"  {r['strat']:<22} {pt}")
        print(f"  {'':<22} by-year: {yr}")

    print("\n10bp cost stress for cells that passed core gates:")
    any_pass = False
    for r in rows:
        if r.get('grade') in ('PASS-so-far', 'WATCH'):
            any_pass = True
            net10 = r['net'] - (10e-4 - COST)
            print(f"  {r['strat']:<22} exp@10bp={RP.expc(net10)*100:+.3f}%/t  win@10bp={RP.winrate(net10):.0%}")
    if not any_pass:
        print("  (none passed core gates)")


if __name__ == '__main__':
    main()
