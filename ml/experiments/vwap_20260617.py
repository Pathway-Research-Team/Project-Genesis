"""[research-lab loop 2026-06-17] Test-queue item #2: VWAP reclaim continuation & VWAP rejection/bounce
on SPY/QQQ/IWM (real Polygon minute bars 2019-06 .. 2026-06), 5m and 15m RTH bars.

Session VWAP resets each RTH day: VWAP_t = cumsum(typical*vol)/cumsum(vol), typical=(H+L+C)/3.

Strategies (each a clean directional setup; exit = same-day RTH close; hold-to-EOD dollars net 5bp):
  A) RECLAIM/LOSS (continuation cross):
       reclaim-long : prev close < VWAP and curr close > VWAP  -> long next-bar open
       loss-short   : prev close > VWAP and curr close < VWAP  -> short next-bar open
  B) BOUNCE/REJECT (support/resistance):
       support-long : uptrend (close>VWAP) & bar LOW touches/dips <=VWAP but CLOSE>VWAP -> long
       reject-short : downtrend(close<VWAP) & bar HIGH touches/pokes >=VWAP but CLOSE<VWAP -> short
First qualifying signal per day per direction (one trade/day/direction max) to avoid overtrading.
Entries allowed 09:45-15:30 ET. Drift/null baseline = same-window long pool (every entry-window bar held
to EOD, net cost); shorts judged vs -drift. Reuses ORB helpers + research_program grade/boot/null.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O

CORE = ['SPY', 'QQQ', 'IWM']
COST = RP.COST
ENTRY_START = pd.Timestamp('09:45').time()
ENTRY_END = pd.Timestamp('15:30').time()


def to_nm_rth(mdf, n):
    rth = mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) &
              (mdf.index.time < pd.Timestamp('16:00').time())]
    agg = rth.resample(f'{n}min').agg({'Open': 'first', 'High': 'max', 'Low': 'min',
                                       'Close': 'last', 'Volume': 'sum'}).dropna()
    return agg[(agg.index.time >= pd.Timestamp('09:30').time()) &
               (agg.index.time < pd.Timestamp('16:00').time())]


def session_vwap(d):
    tp = (d['High'].values + d['Low'].values + d['Close'].values) / 3.0
    v = d['Volume'].values
    cum_pv = np.cumsum(tp * v); cum_v = np.cumsum(v)
    return np.divide(cum_pv, cum_v, out=tp.copy(), where=cum_v > 0)


def gen_trades(dfn, kind):
    """kind in {reclaim, loss, support, reject}. Returns trade dicts (date, dir, gross, net, year)."""
    trades = []
    for k, d in O.day_groups(dfn):
        if len(d) < 5:
            continue
        vw = session_vwap(d)
        O_ = d['Open'].values; H = d['High'].values; L = d['Low'].values; C = d['Close'].values
        tt = d.index.time
        eod = C[-1]
        sig_i = None; direction = 0
        for i in range(1, len(d) - 1):           # need prev bar and a next bar to enter
            if not (ENTRY_START <= tt[i] <= ENTRY_END):
                continue
            if kind == 'reclaim':
                if C[i-1] < vw[i-1] and C[i] > vw[i]:
                    sig_i, direction = i, +1; break
            elif kind == 'loss':
                if C[i-1] > vw[i-1] and C[i] < vw[i]:
                    sig_i, direction = i, -1; break
            elif kind == 'support':
                if C[i] > vw[i] and L[i] <= vw[i] and C[i-1] > vw[i-1]:   # uptrend, dip to VWAP, hold above
                    sig_i, direction = i, +1; break
            elif kind == 'reject':
                if C[i] < vw[i] and H[i] >= vw[i] and C[i-1] < vw[i-1]:   # downtrend, poke VWAP, close below
                    sig_i, direction = i, -1; break
        if sig_i is None:
            continue
        entry = O_[sig_i + 1]
        if entry <= 0:
            continue
        gross = direction * (eod - entry) / entry
        trades.append(dict(date=k, dir=direction, gross=gross, net=gross - COST,
                           year=pd.Timestamp(k).year))
    return trades


def entry_window_long_pool(dfn):
    out = []
    for k, d in O.day_groups(dfn):
        if len(d) < 5:
            continue
        O_ = d['Open'].values; C = d['Close'].values; tt = d.index.time; eod = C[-1]
        for i in range(len(d) - 1):
            if ENTRY_START <= tt[i] <= ENTRY_END:
                e = O_[i + 1]
                if e > 0:
                    out.append((eod - e) / e - COST)
    return np.array(out)


def main():
    print("Loading minute bars; resampling to 5m and 15m RTH ...", flush=True)
    bars = {5: {}, 15: {}}
    for tk in CORE:
        m = IE._load_minute(tk)
        bars[5][tk] = to_nm_rth(m, 5)
        bars[15][tk] = to_nm_rth(m, 15)
    print("  done.", flush=True)

    KINDS = [('reclaim', 'reclaim-long'), ('loss', 'loss-short'),
             ('support', 'support-long'), ('reject', 'reject-short')]
    rows = []
    for tf in (5, 15):
        # same-window long pool per ticker (for drift/null)
        pools = {tk: entry_window_long_pool(bars[tf][tk]) for tk in CORE}
        for kind, label in KINDS:
            pooled = []; per_ticker = {}; drift_longs = []; pool_all = []
            for tk in CORE:
                tr = gen_trades(bars[tf][tk], kind)
                per_ticker[tk] = tr; pooled += tr
                drift_longs.append(RP.expc(pools[tk])); pool_all.append(pools[tk])
            tag = f"vwap_{kind}_{tf}_POOLED"
            O._POOL_CACHE[tag] = np.concatenate(pool_all)
            drift_long = float(np.mean(drift_longs))
            name = f"VWAP-{label}-{tf}m"
            res = O.adjudicate(name, pooled, drift_long, tag=tag)
            pt_exp = {tk: (RP.expc(np.array([x['net'] for x in per_ticker[tk]])), len(per_ticker[tk])) for tk in CORE}
            res['pt_exp'] = pt_exp
            res['spy_exp'] = pt_exp['SPY'][0] if pt_exp['SPY'][1] else float('nan')
            res['ticker_ok'] = all(v[0] > 0 for v in pt_exp.values() if v[1] >= 15)
            rows.append(res)

    print("\n" + "=" * 134)
    print(f"{'STRATEGY':<22}{'n':>6}{'%long':>7}{'win':>7}{'avgW':>7}{'avgL':>7}{'PF':>6}{'exp/t':>9}"
          f"{'drift':>9}{'ci_lo':>9}{'nullP':>7}{'SPYexp':>9}{'yrOK':>6}{'tkOK':>6}  VERDICT")
    print("=" * 134)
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
              f"{r['ci_lo']*100:>+8.3f}%{r['p_null']:>7.3f}{r['spy_exp']*100:>+8.3f}%"
              f"{str(r['year_ok']):>6}{str(r['ticker_ok']):>6}  {g}: {why}")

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
