"""Gamma-regime re-test of the killed intraday setups (POINT-IN-TIME, no look-ahead).

[research-lab 2026-06-17] The experiment the options data was bought for. For each trade on day T we attach
the regime from the PRIOR trading day's EOD GEX (known before T's open):
    GEX > 0  -> dealers long gamma  -> they fade moves  -> MEAN-REVERSION regime
    GEX < 0  -> dealers short gamma -> they chase moves  -> MOMENTUM / TREND regime

PRE-REGISTERED hypotheses (decide BEFORE looking):
  H1: ORB breakout (continuation) has positive net-cost expectancy in NEGATIVE-gamma days.
  H2: Oversold-snapback (mean-reversion) has positive net-cost expectancy in POSITIVE-gamma days.
A regime cell only counts if exp>0 net 5bp AND the day-block 95% CI lower bound > 0.

Run (needs minute cache + gex_history_*.parquet built by gex_history.py):
    export POLYGON_API_KEY=...   # for IE minute loader (reads cache)
    ml/venv/bin/python ml/experiments/regime_retest.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE

CORE = ['SPY', 'QQQ', 'IWM']
COST = RP.COST
CACHE = os.path.join(HERE, '.cache')


def to_5m(mdf):
    rth = mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) & (mdf.index.time < pd.Timestamp('16:00').time())]
    agg = rth.resample('5min').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'}).dropna()
    return agg[(agg.index.time >= pd.Timestamp('09:30').time()) & (agg.index.time < pd.Timestamp('16:00').time())]


def atr14(d):
    h, l, c = d['High'].values, d['Low'].values, d['Close'].values
    pc = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h - l, np.maximum(np.abs(h - pc), np.abs(l - pc)))
    return pd.Series(tr).ewm(alpha=1/14., adjust=False).mean().values


def day_groups(df):
    keys = pd.to_datetime(df.index).normalize()
    for k, idx in sorted(df.groupby(keys).groups.items(), key=lambda kv: kv[0]):
        yield int(pd.Timestamp(k).strftime('%Y%m%d')), df.loc[idx].sort_index()


def orb_breakout(df5):
    """First 15m OR break, signed continuation, EOD exit. -> list of (date_int, net)."""
    out = []
    for day, d in day_groups(df5):
        t = d.index.time
        orm = (t >= pd.Timestamp('09:30').time()) & (t < pd.Timestamp('09:45').time())
        if orm.sum() < 2:
            continue
        orhi, orlo = d['High'].values[orm].max(), d['Low'].values[orm].min()
        post = d[t >= pd.Timestamp('09:45').time()]
        if len(post) < 3:
            continue
        O, C, tt = post['Open'].values, post['Close'].values, post.index.time
        eod = C[-1]; sig = None; dr = 0
        for i in range(len(post)):
            if C[i] > orhi: sig, dr = i, +1; break
            if C[i] < orlo: sig, dr = i, -1; break
        if sig is None or sig + 1 >= len(post) or tt[sig] > pd.Timestamp('15:30').time():
            continue
        e = O[sig + 1]
        if e > 0:
            out.append((day, dr * (eod - e) / e - COST))
    return out


def oversold_snapback(df5):
    """Long when stretched (VWAP-Close)/ATR>=1.0, EOD exit. -> list of (date_int, net)."""
    out = []
    a = atr14(df5)
    pos = {ts: i for i, ts in enumerate(df5.index)}
    for day, d in day_groups(df5):
        if len(d) < 6:
            continue
        vwap = (np.cumsum(((d['High'] + d['Low'] + d['Close']) / 3).values * d['Volume'].values) /
                np.maximum(np.cumsum(d['Volume'].values), 1e-9))
        O, C = d['Open'].values, d['Close'].values
        av = a[np.array([pos[ts] for ts in d.index])]
        eod = C[-1]; tt = d.index.time
        for i in range(3, len(d) - 1):
            if av[i] > 0 and (vwap[i] - C[i]) / av[i] >= 1.0 and C[i] < vwap[i]:
                if tt[i] > pd.Timestamp('15:30').time():
                    break
                e = O[i + 1]
                if e > 0:
                    out.append((day, (eod - e) / e - COST))
                break
    return out


def prior_day_regime(ticker):
    """date_int -> +1/-1 regime from the PRIOR trading day's GEX. Empty if series missing."""
    fp = os.path.join(CACHE, f'gex_history_{ticker}.parquet')
    if not os.path.exists(fp):
        return {}
    g = pd.read_parquet(fp).sort_index()
    dates = list(g.index.astype(int)); gex = g['gex'].values
    return {dates[i]: (1 if gex[i - 1] > 0 else -1) for i in range(1, len(dates))}


def cell(net):
    net = np.asarray(net)
    if len(net) < 20:
        return f"n={len(net):<4} (underpowered)"
    days = np.arange(len(net))            # already 1 trade/day so each is its own block
    boot = RP.block_boot_mean(net, days, reps=1500)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    flag = '  <== POSITIVE-CI EDGE' if lo > 0 else ''
    return (f"n={len(net):<4} win={RP.winrate(net):4.0%} exp={RP.expc(net)*100:+.3f}% "
            f"CI[{lo*100:+.3f},{hi*100:+.3f}] PF={RP.pf(net):.2f}{flag}")


def main():
    print("=" * 100)
    print("GAMMA-REGIME RE-TEST — prior-day GEX, net 5bp. H1: ORB+ in NEG-gamma. H2: oversold+ in POS-gamma.")
    print("=" * 100)
    setups = {'ORB-breakout': orb_breakout, 'Oversold-snapback': oversold_snapback}
    pooled = {s: {'pos': [], 'neg': [], 'all': []} for s in setups}
    for tk in CORE:
        reg = prior_day_regime(tk)
        if not reg:
            print(f"\n{tk}: no gex_history yet — run gex_history.py first."); continue
        df5 = to_5m(IE._load_minute(tk))
        cov = sorted(reg.keys())
        print(f"\n### {tk}  (GEX days {cov[0]}..{cov[-1]}, n={len(reg)})")
        for sname, fn in setups.items():
            trades = [(d, n) for (d, n) in fn(df5) if d in reg]
            pos = [n for d, n in trades if reg[d] > 0]
            neg = [n for d, n in trades if reg[d] < 0]
            allt = [n for d, n in trades]
            pooled[sname]['pos'] += pos; pooled[sname]['neg'] += neg; pooled[sname]['all'] += allt
            print(f"  {sname:18} ALL  {cell(allt)}")
            print(f"  {'':18} POS  {cell(pos)}")
            print(f"  {'':18} NEG  {cell(neg)}")
    print("\n" + "=" * 100 + "\nPOOLED (SPY+QQQ+IWM)")
    for sname in setups:
        print(f"  {sname:18} ALL  {cell(pooled[sname]['all'])}")
        print(f"  {'':18} POS  {cell(pooled[sname]['pos'])}   <- H2 looks here (oversold)")
        print(f"  {'':18} NEG  {cell(pooled[sname]['neg'])}   <- H1 looks here (ORB)")
    print("\nVERDICT: a regime cell is real only if exp>0 AND CI lower bound >0. Else gamma-conditioning fails too.")


if __name__ == '__main__':
    main()
