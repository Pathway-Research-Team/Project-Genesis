"""[edge-prosecutor 2026-06-24] Falsification of PW4-45dte-putspread-forward-resolve.

Re-runs the SPXW 45-DTE 20-delta put spread OFFLINE from cached chains (ml/experiments/.cache/spxw_entry_*.parquet
+ spxw_eod_*.parquet). CORRECTED settle owed=max(0,sK-Se)-max(0,lK-Se) (same formula as spx_45dte.py:75).
NO Theta calls — pure replay of cached data, deterministic.

Prosecutes THREE pre-registered failure modes the council/architect did NOT quantify:
  (C1) The 'cluster by expiration' CI collapses to IID (1 trade per exp). Real dependence is OVERLAPPING HOLDS
       (~6 spreads open at once). Re-cluster the bootstrap by CALENDAR-WEEK-of-EXPIRY blocks AND by a moving
       block over the time-ordered series -> does CI-low move further below 0? (Wider CI = MORE uncertain.)
  (C2) WIDTH/STRIKE-DISCIPLINE: the $-3000+ worst trades were sparse-strike wide spreads (actual width >> $75
       because no strike existed at sK-75). Cap to trades whose realized width is within tolerance of target
       AND short delta within [0.15,0.25]. Does the edge survive narrowing? (architect gate 1)
  (C3) OVERLAPPING-HOLD PORTFOLIO: build the real concurrent-exposure equity curve (each trade ties up risk for
       its full ~45d hold; ~6 open at once). Report portfolio max-DD and CVaR(5%) in $ of risk, and the
       overlapping-hold Sharpe vs a defensive cash/bond benchmark proxy. (architect gate 2 + KILL trigger)
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(HERE, '.cache')
RNG = np.random.default_rng(7); FEE = 0.40; WIDTH = 75.0; TGT_DELTA = 0.20

def build_ledger(delta_band=None, width_tol=None):
    vix = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet'))
    cal = sorted(int(pd.Timestamp(d).strftime('%Y%m%d')) for d in vix.index)
    fridays = []
    d = dt.date(2018, 1, 5)
    while d <= dt.date(2026, 6, 30):
        if d.weekday() == 4: fridays.append(d)
        d += dt.timedelta(days=1)
    rows = []
    for exp in fridays:
        expi = int(exp.strftime('%Y%m%d'))
        fp = os.path.join(CACHE, f'spxw_entry_{expi}.parquet')
        ep = os.path.join(CACHE, f'spxw_eod_{expi}.parquet')
        if not (os.path.exists(fp) and os.path.exists(ep)): continue
        g = pd.read_parquet(fp)
        if g.empty: continue
        ev = pd.read_parquet(ep)
        if len(ev) == 0 or pd.isna(ev['s'].iloc[0]): continue
        Se = float(ev['s'].iloc[0])
        # entry trading day ~45d before expiry (closest cal day) -> for time-ordering & overlap
        target = exp - dt.timedelta(days=45)
        candc = [x for x in cal if x < expi and abs((dt.date(int(str(x)[:4]),int(str(x)[4:6]),int(str(x)[6:8]))-target).days) <= 4]
        if not candc: continue
        entry = min(candc, key=lambda x: abs((dt.date(int(str(x)[:4]),int(str(x)[4:6]),int(str(x)[6:8]))-target).days))
        g = g.drop_duplicates('strike', keep='last'); g['ad'] = g['delta'].abs()
        g = g[(g['ad'] > 0.02) & (g['ad'] < 0.5) & (g['bid'] > 0.20)]
        if len(g) < 3: continue
        short = g.iloc[(g['ad'] - TGT_DELTA).abs().argmin()]
        sK = float(short['strike']); sdelta = float(short['ad'])
        below = g[g['strike'] <= sK - WIDTH]
        if below.empty: continue
        lr = below.iloc[-1]; lK = float(lr['strike'])
        credit = float(short['bid']) - float(lr['ask']); w = sK - lK
        if credit <= 0 or credit >= w or w <= 0: continue
        owed = max(0, sK - Se) - max(0, lK - Se)
        net = credit - owed - FEE
        rows.append(dict(exp=expi, entry=entry, yr=int(str(expi)[:4]), net=net, npw=net/w,
                         risk=w-credit, credit=credit, w=w, sdelta=sdelta))
    df = pd.DataFrame(rows).sort_values('entry').reset_index(drop=True)
    if delta_band is not None:
        df = df[(df.sdelta >= delta_band[0]) & (df.sdelta <= delta_band[1])]
    if width_tol is not None:
        df = df[np.abs(df.w - WIDTH) <= width_tol]
    return df.reset_index(drop=True)

def ci_iid(x, n=4000):
    bs = [x[RNG.integers(0, len(x), len(x))].mean() for _ in range(n)]
    return np.percentile(bs, 2.5), np.percentile(bs, 97.5)

def ci_movingblock(x, block, n=4000):
    # circular moving-block bootstrap on time-ordered series -> respects overlapping-hold serial dependence
    N = len(x); nb = int(np.ceil(N/block)); out = []
    xx = np.concatenate([x, x[:block]])
    for _ in range(n):
        starts = RNG.integers(0, N, nb)
        samp = np.concatenate([xx[s:s+block] for s in starts])[:N]
        out.append(samp.mean())
    return np.percentile(out, 2.5), np.percentile(out, 97.5)

def overlap_drawdown(df):
    # each trade ties risk from entry for ~45 calendar days until exp; pnl realized at exp.
    # build a daily portfolio cumulative-pnl series (pnl booked at exp date), and a concurrent-risk series.
    df = df.sort_values('exp')
    pnl = df.set_index('exp')['net'].groupby(level=0).sum().cumsum()
    eq = pnl.values  # cumulative $/contract realized
    peak = np.maximum.accumulate(eq); dd = eq - peak
    maxdd = dd.min()
    # concurrent open count: how many holds open at each entry
    ents = sorted(df['entry'].tolist()); exps = sorted(df['exp'].tolist())
    def d2date(x): return dt.date(int(str(x)[:4]),int(str(x)[4:6]),int(str(x)[6:8]))
    maxconc = 0
    for e in df['entry']:
        ed = d2date(e)
        conc = sum(1 for _,r in df.iterrows() if d2date(r['entry']) <= ed <= d2date(r['exp']))
        maxconc = max(maxconc, conc)
    cvar5 = df['net'].sort_values().iloc[:max(1,int(0.05*len(df)))].mean()
    return maxdd, maxconc, cvar5

def report(tag, df):
    if len(df) < 15:
        print(f"[{tag}] thin n={len(df)}"); return
    x = df['npw'].values
    lo_i, hi_i = ci_iid(x)
    lo_b, hi_b = ci_movingblock(x, block=6)   # ~6 concurrent holds
    maxdd, maxconc, cvar5 = overlap_drawdown(df)
    print(f"\n[{tag}] n={len(df)}  mean net/$width {x.mean():+.4f}  win {(df.net>0).mean():.0%}")
    print(f"    CI(IID-as-shipped)        [{lo_i:+.4f},{hi_i:+.4f}]   {'ZERO IN' if lo_i<=0<=hi_i else 'CLEARS 0'}")
    print(f"    CI(moving-block b=6,overlap)[{lo_b:+.4f},{hi_b:+.4f}]   {'ZERO IN' if lo_b<=0<=hi_b else 'CLEARS 0'}")
    print(f"    worst trade net ${df.net.min()*100:+.0f}/contract  | CVaR5% ${cvar5*100:+.0f}/contract")
    print(f"    OVERLAP: max concurrent holds={maxconc}  portfolio max-DD ${maxdd*100:+.0f}/contract (cum realized)")
    return dict(n=len(df), mean=x.mean(), lo_b=lo_b, hi_b=hi_b, maxdd=maxdd, cvar5=cvar5)

if __name__ == '__main__':
    print("=== PW4 45-DTE put-spread prosecution (SPXW, cached, corrected settle) ===")
    base = build_ledger()
    report("BASELINE (as-shipped)", base)
    disc = build_ledger(delta_band=(0.15,0.25), width_tol=10.0)
    report("WIDTH+DELTA DISCIPLINE", disc)
    # how many trades dropped by discipline & where the worst losses live
    if len(base):
        worst = base.nsmallest(8, 'net')[['exp','net','w','sdelta','credit']]
        print("\n  8 worst trades (net $/contract, realized width, short delta):")
        for _,r in worst.iterrows():
            print(f"    {r['exp']}  net ${r['net']*100:+.0f}  width ${r['w']:.0f}  delta {r['sdelta']:.2f}  credit ${r['credit']:.1f}")
