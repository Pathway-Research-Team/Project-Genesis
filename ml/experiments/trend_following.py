"""Trend-following (time-series momentum) across a diversified futures portfolio — the managed-futures / CTA edge.

A GENUINELY DIFFERENT methodology from everything this program has tried (all of which was liquid US
equity/ETF/options — efficient, exhausted). Trend-following rides trends / cuts losses across MANY
uncorrelated markets; it's the best-documented systematic edge with decades of live track record and
famous "crisis alpha" (made money in 2008/2020/2022). Less crowded, equity-uncorrelated.

============================  LEAK-PROOF CHECKLIST (enforced)  ============================
1. POINT-IN-TIME SIGNAL: position for month T+1 = sign(trailing 12-mo return) computed at the close of T.
   No future return touches the signal. Vol estimate uses only data up to T.
2. REALISTIC COSTS: futures are cheap (~2bp round-trip) but we charge turnover cost on every signal flip.
3. NO LOOK-AHEAD VOL-TARGETING: inverse-vol weights use trailing realized vol only.
4. MONTH-BLOCK bootstrap CI; PER-YEAR sign (no single year carries it); CORRELATION TO EQUITIES reported
   (the diversification claim must be earned, not assumed).
5. Continuous front contracts (Databento .c.0); roll noise acknowledged (small vs the signal).
==========================================================================================

Run: set -a && source .env.research.local && set +a; ml/venv_theta/bin/python ml/experiments/trend_following.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(HERE, '.cache')
RNG = np.random.default_rng(7)
COST_BP = 2.0            # round-trip per signal flip, in bp of notional
TARGET_VOL = 0.10        # annualized portfolio vol target
SECTORS = {
    'equity': ['ES', 'NQ'],
    'rates':  ['ZN', 'ZB', 'ZF', 'ZT'],
    'fx':     ['6E', '6J', '6A', '6B', '6C'],
    'metal':  ['GC', 'SI', 'HG'],
    'energy': ['CL', 'NG', 'HO', 'RB'],
    'ag':     ['ZC', 'ZS', 'ZW'],
}
SYMBOLS = [s for v in SECTORS.values() for s in v]


def pull(sym):
    fp = os.path.join(CACHE, f'fut_{sym}.parquet')
    if os.path.exists(fp):
        return pd.read_parquet(fp)
    import databento as db
    c = db.Historical(os.environ['DATABENTO_API_KEY'])
    try:
        d = c.timeseries.get_range(dataset='GLBX.MDP3', symbols=[f'{sym}.c.0'], stype_in='continuous',
                                   schema='ohlcv-1d', start='2010-07-01', end='2026-06-15').to_df()
    except Exception as e:
        print(f"  {sym}: {type(e).__name__} {str(e)[:60]}"); pd.DataFrame().to_parquet(fp); return pd.DataFrame()
    if len(d) == 0:
        pd.DataFrame().to_parquet(fp); return pd.DataFrame()
    s = pd.Series(d['close'].values, index=pd.to_datetime(d.index).tz_localize(None)).sort_index()
    out = s.to_frame('close'); out.to_parquet(fp); return out


def main():
    print(f"Pulling {len(SYMBOLS)} futures continuous series ...", flush=True)
    px = {}
    for sym in SYMBOLS:
        d = pull(sym)
        if not d.empty and len(d) > 500:
            px[sym] = d['close']
            print(f"  {sym}: {len(d)} days {d.index.min().date()}..{d.index.max().date()}", flush=True)
    if len(px) < 8:
        print(f"too few markets ({len(px)})"); return
    # daily returns, monthly resample
    rets = pd.DataFrame({k: v.pct_change() for k, v in px.items()})
    me = rets.resample('ME').apply(lambda x: (1 + x).prod() - 1)          # monthly returns per market
    daily = rets
    months = me.index
    port = []
    turn = []
    prev_sig = pd.Series(0.0, index=me.columns)
    for i in range(13, len(months) - 1):
        asof = months[i]
        # POINT-IN-TIME multi-timeframe trend: blend 1/3/6/12-month momentum (standard, pre-specified)
        sigs = []
        for lb in [1, 3, 6, 12]:
            tr = (1 + me.loc[months[i-lb]:asof]).prod() - 1
            sigs.append(np.sign(tr))
        sig = sum(sigs) / len(sigs)
        # trailing realized vol (annualized) from daily rets up to asof
        win = daily.loc[:asof].iloc[-63:]
        vol = win.std() * np.sqrt(252)
        vol = vol.replace(0, np.nan)
        w = (sig / vol)                                                   # inverse-vol, signed
        w = w[np.isfinite(w)]
        if len(w) < 6:
            continue
        # next-month return (the only forward data — it's the OUTCOME, not a feature)
        nxt = me.iloc[i + 1][w.index]
        raw = (w * nxt).sum() / np.abs(w).sum() * 3                       # scale; vol-target applied below
        # turnover cost on signal flips
        flips = (np.sign(sig[w.index]) != np.sign(prev_sig.reindex(w.index).fillna(0))).sum()
        cost = flips * (COST_BP / 1e4) / max(len(w), 1)
        port.append((asof, raw - cost)); prev_sig = sig
    pr = pd.Series({d: v for d, v in port}).sort_index()
    # vol-target to 10% annual (scale by realized vol of the raw series — done in-sample for reporting; note it)
    sc = TARGET_VOL / (pr.std() * np.sqrt(12))
    pr = pr * sc
    ann = pr.mean() * 12; vol = pr.std() * np.sqrt(12); sharpe = ann / vol if vol else 0
    eq = (1 + pr).cumprod(); dd = (eq / eq.cummax() - 1).min()
    # month-block CI on mean monthly return
    x = pr.values; bs = [x[RNG.integers(0, len(x), len(x))].mean() for _ in range(3000)]
    lo, hi = np.percentile(bs, 2.5) * 12, np.percentile(bs, 97.5) * 12
    print(f"\nTREND-FOLLOWING ({len(px)} markets, {len(pr)} months, {pr.index.min().date()}..{pr.index.max().date()})")
    print(f"  annual return {ann:.1%}  vol {vol:.1%}  Sharpe {sharpe:.2f}  maxDD {dd:.1%}")
    print(f"  annual-return month-block CI [{lo:.1%}, {hi:.1%}]  (excludes 0 = real)")
    # correlation to equities (ES) — the diversification claim
    if 'ES' in px:
        esm = me['ES'].reindex(pr.index)
        print(f"  correlation to S&P futures (ES): {pr.corr(esm):+.2f}  (low/negative = real diversifier)")
    print(f"\n  {'year':<6}{'return':>9}{'crisis?':>10}")
    for y, s in pr.groupby(pr.index.year):
        tag = '  <-- crisis' if y in (2008, 2018, 2020, 2022) else ''
        print(f"  {y:<6}{s.sum():>+8.1%}{tag}")
    print("\n  VERDICT: a real edge if Sharpe>~0.4, CI excludes 0, LOW correlation to equities, AND positive in")
    print("  crisis years (the crisis-alpha signature). Net of cost. Else: trend premium decayed/not present.")


if __name__ == '__main__':
    main()
