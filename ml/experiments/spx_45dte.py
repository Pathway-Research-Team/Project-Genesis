"""SPX (SPXW) 45-DTE 20-delta put spread — richest-premium instrument; best shot at significance.

[research-lab 2026-06-22] The SPY 45-DTE lead was positive (+13%/yr) but CI included zero. SPX has the richest
variance-risk-premium (institutional hedging demand) + cash settlement (no assignment) + 1256 tax. Same trade:
sell ~20-delta put, buy $75 lower (~1.3% width, matched to the SPY test), hold to PM-settle. Conservative fills.
Settle = SPX close at expiry from Theta underlying_price (Polygon indices not authorized). 2 pulls/trade, cached.
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
RNG = np.random.default_rng(7); FEE = 0.40; WIDTH = 75.0; TGT_DELTA = 0.20; CACHE = os.path.join(HERE, '.cache')


def settle_spot(c, exp):
    fp = os.path.join(CACHE, f'spxw_eod_{int(exp.strftime("%Y%m%d"))}.parquet')
    if os.path.exists(fp):
        v = pd.read_parquet(fp); return float(v['s'].iloc[0]) if len(v) else None
    try:
        g = c.option_history_greeks_eod(symbol='SPXW', expiration=exp, start_date=exp, end_date=exp, right='P')
        s = float(g['underlying_price'].median()) if g is not None and len(g) else None
    except Exception:
        s = None
    pd.DataFrame({'s': [s] if s else []}).to_parquet(fp); return s


def main():
    c = PS.TC.client()
    # trading calendar from cached VIX dates (back to 1990)
    vix = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet'))
    cal = sorted(int(pd.Timestamp(d).strftime('%Y%m%d')) for d in vix.index)
    fridays = []
    d = dt.date(2018, 1, 5)
    while d <= dt.date(2026, 6, 30):
        if d.weekday() == 4:
            fridays.append(d)
        d += dt.timedelta(days=1)
    rows = []
    for fi, exp in enumerate(fridays):
        expi = int(exp.strftime('%Y%m%d'))
        target = exp - dt.timedelta(days=45)
        cand = [x for x in cal if x < expi and abs((dt.date(int(str(x)[:4]), int(str(x)[4:6]), int(str(x)[6:8])) - target).days) <= 4]
        if not cand:
            continue
        entry = min(cand, key=lambda x: abs((dt.date(int(str(x)[:4]), int(str(x)[4:6]), int(str(x)[6:8])) - target).days))
        ed = dt.date(int(str(entry)[:4]), int(str(entry)[4:6]), int(str(entry)[6:8]))
        fp = os.path.join(CACHE, f'spxw_entry_{expi}.parquet')
        if os.path.exists(fp):
            g = pd.read_parquet(fp)
        else:
            try:
                g = c.option_history_greeks_eod(symbol='SPXW', expiration=exp, start_date=ed, end_date=ed, right='P')
                g = g[['strike', 'delta', 'bid', 'ask', 'underlying_price']] if g is not None and len(g) else pd.DataFrame()
            except Exception:
                g = pd.DataFrame()
            g.to_parquet(fp)
        if g.empty:
            continue
        g = g.drop_duplicates('strike', keep='last'); g['ad'] = g['delta'].abs()
        g = g[(g['ad'] > 0.02) & (g['ad'] < 0.5) & (g['bid'] > 0.20)]
        if len(g) < 3:
            continue
        short = g.iloc[(g['ad'] - TGT_DELTA).abs().argmin()]
        sK = float(short['strike']); below = g[g['strike'] <= sK - WIDTH]
        if below.empty:
            continue
        lr = below.iloc[-1]; lK = float(lr['strike'])
        credit = float(short['bid']) - float(lr['ask']); w = sK - lK
        if credit <= 0 or credit >= w or w <= 0:
            continue
        Se = settle_spot(c, exp)
        if Se is None:
            continue
        owed = max(0, sK - Se) - max(0, lK - Se)
        net = credit - owed - FEE
        rows.append(dict(exp=expi, yr=int(str(expi)[:4]), net=net, npw=net / w, risk=w - credit, credit=credit))
        if (fi + 1) % 60 == 0:
            print(f"  ...{fi+1}/{len(fridays)} (kept {len(rows)})", flush=True)
    df = pd.DataFrame(rows)
    if len(df) < 20:
        print(f"thin (n={len(df)}) — SPXW history may not reach back far enough");
        if len(df): print(df.groupby('yr').size())
        return
    x = df['npw'].values; days = df['exp'].values
    uniq = np.unique(days); by = {d: x[days == d] for d in uniq}
    bs = [np.concatenate([by[d] for d in RNG.choice(uniq, len(uniq))]).mean() for _ in range(2000)]
    lo, hi = np.percentile(bs, 2.5), np.percentile(bs, 97.5)
    print(f"\nSPX(SPXW) 45-DTE 20-delta put spread, ${WIDTH:.0f} wide, hold to PM-settle — n={len(df)}\n")
    print(f"  net per $ width {x.mean():+.4f}  CI[{lo:+.4f},{hi:+.4f}]  win {(df.net>0).mean():.0%}  mean credit ${df.credit.mean():.1f}")
    ror = (df.net / df.risk).mean()
    print(f"  return-on-risk/trade {ror:+.1%}  -> ~{(1+ror)**8-1:+.0%}/yr (8 cycles, in-sample)\n")
    print(f"  {'year':<6}{'n':>4}{'net/contract$':>14}{'win':>6}")
    for y in sorted(df.yr.unique()):
        s = df[df.yr == y]
        print(f"  {y:<6}{len(s):>4}{s.net.mean()*100:>+13.0f}{(s.net>0).mean():>6.0%}")
    print(f"\n  vs SPY 45-DTE: +0.0141/width, CI[-0.014,+0.039] (not sig). Does SPX's richer premium clear zero?")


if __name__ == '__main__':
    main()
