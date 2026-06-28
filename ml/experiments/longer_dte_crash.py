"""45-DTE SPY put-spread through the REAL crashes (2018 volmageddon, 2020 COVID) — the decisive tail test.

[research-lab 2026-06-22] The 2022-26 sample had no true crash. Premium selling lives or dies on the
2018/2020-type event a 45-DTE spread HOLDS THROUGH. Theta has the history. Self-contained on Theta:
SPY daily closes via stock_history_eod; entry chain via option_history_greeks_eod. 20-delta put spread,
$10 wide, hold to expiry, CORRECT settle, conservative fills.
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
RNG = np.random.default_rng(7); FEE = 0.04; WIDTH = 10.0; TGT_DELTA = 0.20


def main():
    c = PS.TC.client()
    import requests
    API=os.environ['POLYGON_API_KEY']
    url=f"https://api.polygon.io/v2/aggs/ticker/SPY/range/1/day/2018-01-01/2026-06-30"
    js=requests.get(url, params={'adjusted':'false','sort':'asc','limit':50000,'apiKey':API}).json()
    closes=pd.Series({int(pd.Timestamp(r['t'],unit='ms').strftime('%Y%m%d')):r['c'] for r in js['results']}).sort_index()
    cal = list(closes.index)
    fridays = []
    d = dt.date(2018, 1, 5)
    while d <= dt.date(2026, 6, 30):
        if d.weekday() == 4:
            fridays.append(d)
        d += dt.timedelta(days=1)
    rows = []
    for exp in fridays:
        expi = int(exp.strftime('%Y%m%d'))
        if expi not in closes.index:
            continue
        target = exp - dt.timedelta(days=45)
        cand = [x for x in cal if x < expi and abs((dt.date(int(str(x)[:4]), int(str(x)[4:6]), int(str(x)[6:8])) - target).days) <= 4]
        if not cand:
            continue
        entry = min(cand, key=lambda x: abs((dt.date(int(str(x)[:4]), int(str(x)[4:6]), int(str(x)[6:8])) - target).days))
        ed = dt.date(int(str(entry)[:4]), int(str(entry)[4:6]), int(str(entry)[6:8]))
        try:
            g = c.option_history_greeks_eod(symbol='SPY', expiration=exp, start_date=ed, end_date=ed, right='P')
        except Exception:
            continue
        if g is None or len(g) == 0:
            continue
        g = g.drop_duplicates('strike', keep='last'); g['ad'] = g['delta'].abs()
        g = g[(g['ad'] > 0.02) & (g['ad'] < 0.5) & (g['bid'] > 0.05)]
        if len(g) < 3:
            continue
        short = g.iloc[(g['ad'] - TGT_DELTA).abs().argmin()]
        sK = float(short['strike']); lr = g[g['strike'] <= sK - WIDTH]
        if lr.empty:
            continue
        lr = lr.iloc[-1]; lK = float(lr['strike'])
        credit = float(short['bid']) - float(lr['ask']); w = sK - lK
        if credit <= 0 or credit >= w or w <= 0:
            continue
        Se = closes[expi]
        owed = max(0, sK - Se) - max(0, lK - Se)
        net = credit - owed - FEE
        rows.append(dict(exp=expi, yr=int(str(expi)[:4]), net=net, npw=net / w, risk=w - credit, credit=credit))
    df = pd.DataFrame(rows)
    print(f"SPY 45-DTE 20-delta put spread, hold to expiry, 2018-2026 — n={len(df)} trades (incl. real crashes)\n")
    x = df['npw'].values; days = df['exp'].values
    uniq = np.unique(days); by = {d: x[days == d] for d in uniq}
    bs = [np.concatenate([by[d] for d in RNG.choice(uniq, len(uniq))]).mean() for _ in range(2000)]
    lo, hi = np.percentile(bs, 2.5), np.percentile(bs, 97.5)
    print(f"  net per $ width {x.mean():+.4f}  CI[{lo:+.4f},{hi:+.4f}]  win {(df.net>0).mean():.0%}  worst trade ${df.net.min()*100:+.0f}")
    ror = (df.net / df.risk).mean()
    print(f"  return-on-risk/trade {ror:+.1%}  -> ~{(1+ror)**8-1:+.0%}/yr (8 cycles, in-sample)\n")
    print(f"  {'year':<6}{'n':>4}{'net/contract':>14}{'win':>6}{'worst':>9}  <- watch 2018 & 2020")
    for y in sorted(df.yr.unique()):
        s = df[df.yr == y]
        print(f"  {y:<6}{len(s):>4}{s.net.mean()*100:>+13.0f}${(s.net>0).mean():>6.0%}{s.net.min()*100:>+9.0f}")
    print("\n  VERDICT: a premium-selling edge is only real if it SURVIVES 2018 & 2020 with the multi-year")
    print("  total still positive. If a single crash year erases years of gains, it's pennies-before-a-steamroller.")


if __name__ == '__main__':
    main()
