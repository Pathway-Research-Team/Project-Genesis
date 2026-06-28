"""Longer-dated (~45 DTE) SPY put-spread — does the VRP survive costs when premium >> bid/ask?

[research-lab 2026-06-22] The 0DTE edge died because the premium was tiny vs the spread cost. Principled next
test: at ~45 DTE the premium is dollars (not pennies) against ~the same spread cost -> far better edge/cost.
Sell the ~20-delta put spread (canonical premium trade), $10 wide, hold to monthly expiry. Conservative fills
(short@bid, long@ask), $0.04/sh fee (2 legs in + settle). CORRECT settle. Cluster CI by expiration (holds overlap).

Run: set -a && source .env.research.local && set +a; export POLYGON_API_KEY=...; ml/venv_theta/bin/python ml/experiments/longer_dte.py
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
RNG = np.random.default_rng(7); FEE = 0.04; WIDTH = 10.0; TGT_DELTA = 0.20


def monthly_expirations(y0=2022, y1=2026):
    # ALL Fridays (weekly + monthly expirations) for power
    out = []
    d = dt.date(y0, 1, 1)
    while d <= dt.date(y1, 6, 30):
        if d.weekday() == 4:
            out.append(d)
        d += dt.timedelta(days=1)
    return out


def main():
    PS.TICKER = 'SPY'
    m = PS.spy_minute()
    dclose = pd.Series({int(pd.Timestamp(k).strftime('%Y%m%d')): float(v['Close'].iloc[-1])
                        for k, v in m.groupby(pd.to_datetime(m.index).normalize()).__iter__()}).sort_index()
    tdays = list(dclose.index)
    c = PS.TC.client()
    rows = []
    for exp in monthly_expirations():
        expi = int(exp.strftime('%Y%m%d'))
        if expi not in dclose.index:          # expiry must be a trading day we have a close for
            continue
        # entry day = closest trading day to 45 DTE before expiry
        target = exp - dt.timedelta(days=45)
        cand = [d for d in tdays if abs((dt.date(int(str(d)[:4]), int(str(d)[4:6]), int(str(d)[6:8])) - target).days) <= 4 and d < expi]
        if not cand:
            continue
        entry = min(cand, key=lambda d: abs((dt.date(int(str(d)[:4]), int(str(d)[4:6]), int(str(d)[6:8])) - target).days))
        ed = dt.date(int(str(entry)[:4]), int(str(entry)[4:6]), int(str(entry)[6:8]))
        try:
            g = c.option_history_greeks_eod(symbol='SPY', expiration=exp, start_date=ed, end_date=ed, right='P')
        except Exception:
            continue
        if g is None or len(g) == 0:
            continue
        g = g.drop_duplicates('strike', keep='last')
        g['absdelta'] = g['delta'].abs()
        g = g[(g['absdelta'] > 0.02) & (g['absdelta'] < 0.5) & (g['bid'] > 0.05)]
        if len(g) < 3:
            continue
        short = g.iloc[(g['absdelta'] - TGT_DELTA).abs().argmin()]
        sK = float(short['strike']); lK = sK - WIDTH
        lr = g[g['strike'] == lK]
        if lr.empty:
            # nearest available below
            below = g[g['strike'] <= lK]
            if below.empty: continue
            lr = below.iloc[[-1]]; lK = float(lr['strike'].iloc[0])
        credit = float(short['bid']) - float(lr['ask'].iloc[0])
        w = sK - lK
        if credit <= 0 or credit >= w:
            continue
        Sexp = dclose[expi]
        owed = max(0, sK - Sexp) - max(0, lK - Sexp)
        net = credit - owed - FEE
        rows.append(dict(exp=expi, entry=entry, sK=sK, lK=lK, w=w, credit=credit, net=net,
                         net_per_w=net / w, risk=w - credit, dte=(exp - ed).days))
    df = pd.DataFrame(rows)
    if len(df) < 15:
        print(f"thin (n={len(df)})"); return
    # cluster CI by expiration
    days = df['exp'].values; x = df['net_per_w'].values
    uniq = np.unique(days); by = {d: x[days == d] for d in uniq}
    bs = [np.concatenate([by[d] for d in RNG.choice(uniq, len(uniq))]).mean() for _ in range(2000)]
    lo, hi = np.percentile(bs, 2.5), np.percentile(bs, 97.5)
    print(f"SPY ~45-DTE 20-delta put spread, ${WIDTH:.0f} wide, hold to expiry — n={len(df)} monthly trades\n")
    print(f"  mean credit ${df.credit.mean():.2f}  (vs 0DTE ~$0.30) ; risk/contract ~${df.risk.mean()*100:.0f}")
    print(f"  net/contract ${df.net.mean()*100:+.0f}  | net per $ of width {df.net_per_w.mean():+.4f}  CI[{lo:+.4f},{hi:+.4f}]  win {(df.net>0).mean():.0%}")
    print(f"  worst trade ${df.net.min()*100:+.0f}/contract  | avg DTE {df.dte.mean():.0f}")
    # return on risk per trade, and a rough annualized (each trade ~45 days, ~8 non-overlapping cycles/yr)
    ror = (df.net / df.risk).mean()
    print(f"  return-on-risk/trade {ror:+.1%}  -> ~{(1+ror)**8-1:+.0%}/yr if ~8 cycles (NON-overlapping, in-sample)")
    for y in sorted(set(int(str(e)[:4]) for e in df.exp)):
        s = df[df.exp.astype(str).str[:4] == str(y)]
        if len(s) >= 4:
            print(f"    {y}: net/contract ${s.net.mean()*100:+.0f}  win {(s.net>0).mean():.0%}  n{len(s)}")
    print("\n  VERDICT: survives only if net per-$-width CI EXCLUDES 0 (unlike 0DTE which died on cost).")


if __name__ == '__main__':
    main()
