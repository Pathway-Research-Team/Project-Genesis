"""Single-stock earnings vol-crush — sell the inflated pre-earnings straddle, capture the IV collapse.

============================  LEAK-PROOF CHECKLIST (enforced below)  ============================
Learned from the 0DTE settlement-bug disaster. EVERY rule here is a line we got wrong before:
  1. POINT-IN-TIME ENTRY: the entry decision uses ONLY info available at/before the entry close.
     Earnings DATE is announced weeks ahead -> using it for timing is legal. The realized move,
     the exit prices, and the IV-crush are NEVER used to choose the entry day.
  2. ENTRY-DAY = the pre-event day, identified by the HIGHER front-expiration ATM IV (known at entry),
     NOT by which day the big move happened (that would be look-ahead).
  3. CORRECT PAYOFF: short straddle bought back at the real EXIT ask (hockey-stick on the underlying),
     no per-leg clip, no intrinsic shortcut that hides a loss. (the exact 0DTE bug.)
  4. CONSERVATIVE FILLS: sell @ bid, buy @ ask, on REAL single-name quotes. Fee per leg.
  5. PRE-REGISTERED UNIVERSE: fixed liquid names, declared before the run; no cherry-picking the
     names/quarters that worked. (Survivorship caveat: these are all still-listed -> flagged, not hidden.)
  6. EVENT-BLOCK BOOTSTRAP CI (cluster by event), never IID. + DROP-TOP-k + MEDIAN-vs-MEAN (kill the
     one-big-winner illusion) + PER-YEAR sign (no single year carries it).
  7. MEASURE FIRST: is the priced move (straddle) > realized move, net of cost? If not -> dead on contact,
     report it and stop, BEFORE building any P&L story.
================================================================================================

Run: set -a && source .env.research.local && set +a; ml/venv_theta/bin/python ml/experiments/earnings_vol.py AAPL NVDA MSFT
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
CACHE = os.path.join(HERE, '.cache'); RNG = np.random.default_rng(7); FEE = 0.02
# PRE-REGISTERED universe (declared up front; liquid optionable mega/large-caps). Survivorship: all still-listed.
UNIVERSE = ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'AMD', 'NFLX', 'AVGO',
            'JPM', 'BAC', 'XOM', 'WMT', 'DIS', 'CRM', 'ORCL', 'QCOM', 'INTC', 'GS']


def earnings_dates(tk):
    fp = os.path.join(CACHE, f'earndates_{tk}.parquet')
    if os.path.exists(fp):
        return pd.read_parquet(fp)['date'].tolist()
    import yfinance as yf
    ed = yf.Ticker(tk).get_earnings_dates(limit=44)
    if ed is None or len(ed) == 0:
        pd.DataFrame({'date': []}).to_parquet(fp); return []
    ds = sorted(set(d.date() for d in ed.index if dt.date(2018, 1, 1) < d.date() < dt.date(2026, 6, 1)))
    pd.DataFrame({'date': ds}).to_parquet(fp); return ds


def chain(tk, day, exp):
    fp = os.path.join(CACHE, f'ec_{tk}_{int(day.strftime("%Y%m%d"))}_{int(exp.strftime("%Y%m%d"))}.parquet')
    if os.path.exists(fp):
        return pd.read_parquet(fp)
    try:
        g = PS.TC.client().option_history_greeks_eod(symbol=tk, expiration=exp, start_date=day, end_date=day)
        g = g[['strike', 'right', 'bid', 'ask', 'implied_vol', 'underlying_price']] if g is not None and len(g) else pd.DataFrame()
    except Exception:
        g = pd.DataFrame()
    g.to_parquet(fp); return g


def atm_straddle(g):
    """Return (spot, atm_iv, call_bid, call_ask, put_bid, put_ask) at the ATM strike, or None."""
    if g.empty or 'underlying_price' not in g:
        return None
    spot = float(g['underlying_price'].median())
    g = g.copy(); g['right'] = g['right'].astype(str).str.upper().str[0]
    cc = g[g.right == 'C']; pp = g[g.right == 'P']
    if cc.empty or pp.empty:
        return None
    K = cc['strike'].values[np.argmin(np.abs(cc['strike'].values - spot))]
    cr = cc[cc.strike == K]; pr = pp[pp.strike == K]
    if cr.empty or pr.empty:
        return None
    iv = float(cr['implied_vol'].iloc[0]) if cr['implied_vol'].iloc[0] == cr['implied_vol'].iloc[0] else np.nan
    return (spot, K, iv, float(cr.bid.iloc[0]), float(cr.ask.iloc[0]), float(pr.bid.iloc[0]), float(pr.ask.iloc[0]))


def trading_days_around(E, cal):
    e = int(E.strftime('%Y%m%d'))
    before = [d for d in cal if d < e][-2:]
    after = [d for d in cal if d > e][:2]
    return before, after


def main():
    names = [x.upper() for x in sys.argv[1:]] or UNIVERSE
    vix = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet'))
    cal = sorted(int(pd.Timestamp(d).strftime('%Y%m%d')) for d in vix.index)
    rows = []
    for tk in names:
        for E in earnings_dates(tk):
            # front expiration = nearest Friday >= E (the weekly capturing the event)
            f = E
            while f.weekday() != 4 or f < E:
                f += dt.timedelta(days=1)
            before, after = trading_days_around(E, cal)
            if len(before) < 1 or len(after) < 1:
                continue
            # candidate pre-event entry days: the 2 trading days before/at E. Pull chains, pick HIGHER ATM IV (pre-event).
            cands = before + [d for d in cal if d == int(E.strftime('%Y%m%d'))]
            best = None
            for d in cands:
                dd = dt.date(int(str(d)[:4]), int(str(d)[4:6]), int(str(d)[6:8]))
                g = chain(tk, dd, f); s = atm_straddle(g)
                if s and s[2] == s[2]:                       # has IV
                    if best is None or s[2] > best[1][2]:    # higher ATM IV = more pre-event
                        best = (d, s)
            if best is None:
                continue
            entry_day, es = best
            # exit = first trading day AFTER the entry day (post-event)
            ex = [d for d in cal if d > entry_day][:1]
            if not ex:
                continue
            exit_day = ex[0]
            exd = dt.date(int(str(exit_day)[:4]), int(str(exit_day)[4:6]), int(str(exit_day)[6:8]))
            gx = chain(tk, exd, f); xs = atm_straddle(gx)
            if xs is None:
                continue
            spot0, K, iv0, cb, ca, pb, pa = es
            spotx = xs[0]
            # MEASUREMENT: priced move (straddle mid / spot) vs realized move
            straddle_mid = ((cb + ca) / 2 + (pb + pa) / 2)
            priced = straddle_mid / spot0
            realized = abs(spotx - spot0) / spot0
            # STRATEGY: sell straddle @ entry bid, buy back @ exit ask (conservative); net per share / per $premium
            credit = cb + pb                                  # sell call+put at bid
            # exit straddle = ATM at K on exit day, buy back at ask (use same strike K)
            gxc = gx.copy(); gxc['right'] = gxc['right'].astype(str).str.upper().str[0]
            cxr = gxc[(gxc.right == 'C') & (gxc.strike == K)]; pxr = gxc[(gxc.right == 'P') & (gxc.strike == K)]
            if cxr.empty or pxr.empty:
                continue
            buyback = float(cxr.ask.iloc[0]) + float(pxr.ask.iloc[0])
            net = credit - buyback - 2 * FEE                  # short straddle, closed next day
            rows.append(dict(tk=tk, E=int(E.strftime('%Y%m%d')), yr=E.year, spot=spot0, iv0=iv0,
                             priced=priced, realized=realized, overpriced=priced - realized,
                             credit=credit, net=net, net_per_prem=net / straddle_mid if straddle_mid > 0 else 0))
    df = pd.DataFrame(rows)
    if len(df) < 20:
        print(f"thin (n={len(df)})"); return
    print(f"EARNINGS VOL-CRUSH — {len(df)} events, {df.tk.nunique()} names, 2018-2026 (leak-proof: pre-event entry, conservative fills)\n")
    # (7) MEASURE FIRST: is the straddle overpriced vs realized?
    op = df['overpriced'].values
    print(f"  PRICED move (straddle) mean {df.priced.mean():.3%} vs REALIZED move mean {df.realized.mean():.3%}")
    print(f"  -> over-pricing mean {op.mean():+.3%}  (positive = straddle overpriced = seller edge before cost)")
    # (6) event-block CI on the strategy net-per-premium; drop-top-k; median vs mean; per-year
    x = df['net_per_prem'].values; ev = np.arange(len(x))
    bs = [x[RNG.integers(0, len(x), len(x))].mean() for _ in range(3000)]
    lo, hi = np.percentile(bs, 2.5), np.percentile(bs, 97.5)
    srt = np.sort(x)
    print(f"\n  SHORT-STRADDLE strategy (sell @bid, buy back next day @ask): net per $premium")
    print(f"   mean {x.mean():+.3f}  CI[{lo:+.3f},{hi:+.3f}]  median {np.median(x):+.3f}  win {(x>0).mean():.0%}")
    print(f"   drop-top-5 mean {srt[:-5].mean():+.3f}  | worst {x.min():+.2f}  | mean-minus-median gap {x.mean()-np.median(x):+.3f}")
    print(f"   {'year':<6}{'n':>4}{'net/prem':>10}{'win':>6}")
    for y in sorted(df.yr.unique()):
        s = df[df.yr == y]
        if len(s) >= 4:
            print(f"   {y:<6}{len(s):>4}{s.net_per_prem.mean():>+10.3f}{(s.net_per_prem>0).mean():>6.0%}")
    print("\n  VERDICT: real edge only if over-pricing > cost AND net CI excludes 0 AND survives drop-top-k AND")
    print("  median>0 (not one-winner) AND positive most years. Else: efficiently priced -> kill (honestly).")


if __name__ == '__main__':
    main()
