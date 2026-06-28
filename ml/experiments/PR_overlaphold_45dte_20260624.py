# [portfolio-risk-architect 2026-06-24] Overlapping-hold realism for the 45-DTE put spread (PW4)
# Reason: naive longer_dte_crash.py CI clusters by expiration but never models ~6 concurrent open
#   spreads -> the -$3000 tail lands on an already-exposed book; portfolio max-DD/CVaR >> per-trade worst.
# Revisit: re-run with full 2018 Polygon closes (need POLYGON_API_KEY) to include volmageddon leg.
"""
Consumes the SAME 20-delta $10-wide 45-DTE SPY put-spread construction as longer_dte_crash.py
(settle owed = max(0,sK-Se)-max(0,lK-Se), the corrected formula), but adds the portfolio layer my
seat owns: build the per-trade (entry,expiry,net,risk) ledger, then compute CONCURRENT exposure,
overlapping-hold equity curve, portfolio max-DD, and CVaR vs the naive per-trade picture.

SPY daily closes from the cached parquet (2018-09 onward => covers COVID-2020, 2022 bear, 2025 tape).
Entry chains pulled live via Theta (cached per (exp) so resumable). NO POLYGON_API_KEY needed.
"""
import os, sys, datetime as dt, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS

RNG = np.random.default_rng(7); FEE = 0.04; WIDTH = 10.0; TGT_DELTA = 0.20
CACHE = os.path.join(HERE, '.cache', 'pw4_overlap_entrychains')
os.makedirs(CACHE, exist_ok=True)

def load_closes():
    df = pd.read_parquet(os.path.join(HERE, '.cache', 'daily_SPY_2018_2026.parquet'))
    s = pd.Series(df['Close'].values,
                  index=[int(pd.Timestamp(d).strftime('%Y%m%d')) for d in df.index]).sort_index()
    return s

def main():
    c = PS.TC.client()
    closes = load_closes()
    cal = list(closes.index)
    fridays = []
    d = dt.date(2018, 9, 7)               # start where cached closes begin
    while d <= dt.date(2026, 6, 12):
        if d.weekday() == 4:
            fridays.append(d)
        d += dt.timedelta(days=1)

    rows = []
    for exp in fridays:
        expi = int(exp.strftime('%Y%m%d'))
        if expi not in closes.index:
            continue
        target = exp - dt.timedelta(days=45)
        cand = [x for x in cal if x < expi and abs((dt.date(int(str(x)[:4]),int(str(x)[4:6]),int(str(x)[6:8])) - target).days) <= 4]
        if not cand:
            continue
        entry = min(cand, key=lambda x: abs((dt.date(int(str(x)[:4]),int(str(x)[4:6]),int(str(x)[6:8])) - target).days))
        ed = dt.date(int(str(entry)[:4]), int(str(entry)[4:6]), int(str(entry)[6:8]))
        cf = os.path.join(CACHE, f'g_{expi}.parquet')
        if os.path.exists(cf):
            g = pd.read_parquet(cf)
        else:
            try:
                g = c.option_history_greeks_eod(symbol='SPY', expiration=exp, start_date=ed, end_date=ed, right='P')
            except Exception:
                continue
            if g is None or len(g) == 0:
                continue
            g.to_parquet(cf)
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
        rows.append(dict(entry=entry, exp=expi, yr=int(str(expi)[:4]),
                         net=net, risk=w - credit, credit=credit))

    df = pd.DataFrame(rows).sort_values('entry').reset_index(drop=True)
    n = len(df)
    print(f"=== PW4 45-DTE SPY put spread — OVERLAPPING-HOLD realism (cached closes 2018-09..2026-06) ===")
    print(f"n trades = {n}  (note: 2018 volmageddon Feb leg EXCLUDED — cached closes start 2018-09)\n")

    # ---- naive per-trade (reproduce the published frame) ----
    x = (df['net']/WIDTH).values
    print(f"[NAIVE per-trade]   net/$width {x.mean():+.4f}   win {(df.net>0).mean():.0%}   worst trade ${df.net.min()*100:+.0f}")
    ror = (df.net/df.risk).mean()
    print(f"                    return-on-risk/trade {ror:+.1%}   naive worst single trade = the headline -$ tail\n")

    # ---- CONCURRENCY: how many spreads open at once ----
    edates = pd.to_datetime(df['entry'].astype(str), format='%Y%m%d')
    xdates = pd.to_datetime(df['exp'].astype(str), format='%Y%m%d')
    # daily timeline
    alldays = pd.date_range(edates.min(), xdates.max(), freq='B')
    conc = pd.Series(0, index=alldays)
    for s, e in zip(edates, xdates):
        conc.loc[s:e] += 1
    print(f"[CONCURRENCY]       mean open spreads {conc[conc>0].mean():.1f}   max simultaneously open {int(conc.max())}")

    # ---- OVERLAPPING-HOLD equity: book risk = sum of concurrent risk; PnL accrues at EXPIRY ----
    # Cash-on-risk model: at each expiry, realize net; capital tied up = sum(risk of open spreads).
    # Equity curve in $ per 1 contract/expiry, accounting that losses cluster (crash hits all open holds).
    realize = pd.Series(0.0, index=alldays)
    for e, nt in zip(xdates, df['net'].values):
        realize.loc[realize.index.asof(e) if e in realize.index else e] = realize.get(e, 0.0)
    # build realized pnl per business day at expiry
    pnl_at_exp = pd.Series(0.0, index=alldays)
    for e, nt in zip(xdates, df['net'].values):
        key = e if e in pnl_at_exp.index else pnl_at_exp.index[pnl_at_exp.index.searchsorted(e)-1]
        pnl_at_exp.loc[key] += nt * 100.0   # $ per contract
    eq = pnl_at_exp.cumsum()
    peak = eq.cummax()
    dd = eq - peak
    print(f"[OVERLAP EQUITY]    final $ {eq.iloc[-1]:+.0f}/contract   portfolio max-DD ${dd.min():+.0f}   (vs naive single worst ${df.net.min()*100:+.0f})")

    # ---- MARK-TO-MARKET crash stress: worst rolling window where multiple holds expire in/near crash ----
    # cluster losses: sum of net over any 30-bus-day window (proxy for a crash hitting the open book)
    roll = pnl_at_exp.rolling(window=30, min_periods=1).sum()
    print(f"[30-day cluster]    worst 30-bus-day realized PnL ${roll.min():+.0f}/contract  (concurrent tail, NOT one trade)")

    # ---- CVaR (expected shortfall) of per-trade net, 5% and 10% ----
    nets = np.sort(df['net'].values) * 100.0
    for q in (0.05, 0.10):
        k = max(1, int(len(nets)*q))
        print(f"[CVaR {int(q*100)}%]          mean of worst {k} trades = ${nets[:k].mean():+.0f}/contract   (avg tail loss)")

    # ---- day-block CI clustered by EXPIRY but reported PER-EXPIRY-DOLLAR (honest unit) ----
    days = df['exp'].values; uniq = np.unique(days); by = {d: x[days==d] for d in uniq}
    bs = [np.concatenate([by[d] for d in RNG.choice(uniq, len(uniq))]).mean() for _ in range(2000)]
    lo, hi = np.percentile(bs, 2.5), np.percentile(bs, 97.5)
    print(f"\n[day-block CI]      net/$width {x.mean():+.4f}  CI[{lo:+.4f},{hi:+.4f}]  (cached-window subset)")

    print("\n  --- by year ---")
    for y in sorted(df.yr.unique()):
        s = df[df.yr==y]
        print(f"  {y}  n={len(s):>2}  net/contract ${s.net.mean()*100:>+6.0f}  win {(s.net>0).mean():>4.0%}  worst ${s.net.min()*100:>+7.0f}")

if __name__ == '__main__':
    main()
