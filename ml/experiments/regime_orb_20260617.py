"""[research-lab loop 2026-06-17] REGIME CONDITIONING — the strategic-note #1 remaining intraday lead.
Hypothesis: intraday *direction* is not a global coin flip; opening-range breakout (killed unconditionally)
should TREND on high-volatility / large-gap opens (trend-day catalyst) and chop otherwise. If a regime bucket
flips ORB to positive net-cost expectancy with a day-block CI excluding 0, that's a conditional intraday edge.

Pre-registered, small: ONE strategy (15m-OR breakout, same-day-close exit, signed continuation), bucketed by
TWO entry-time regimes known before the trade:
  R_gap = |dayOpen - prevClose| / ATR14(daily)      (overnight gap magnitude)
  R_or  = (OR_high - OR_low) / ATR14(daily)         (opening-range expansion)
Terciles low/mid/high. Require the HIGH bucket to beat its own drift + CI>0 + most years + both regimes.
Full-sample tercile thresholds (existence test — if no edge here, causal thresholds won't help; flagged).
SPY/QQQ/IWM, real 5m RTH 2019-06..2026-06, cost 5bp. Mirrors ORB harness (RP boot/null/expc).
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE

CORE = ['SPY', 'QQQ', 'IWM']
COST = RP.COST
RNG = np.random.default_rng(20260617)


def to_5m_rth(mdf):
    rth = mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) &
              (mdf.index.time < pd.Timestamp('16:00').time())]
    agg = rth.resample('5min').agg({'Open': 'first', 'High': 'max', 'Low': 'min',
                                    'Close': 'last', 'Volume': 'sum'}).dropna()
    agg = agg[(agg.index.time >= pd.Timestamp('09:30').time()) &
              (agg.index.time < pd.Timestamp('16:00').time())]
    return agg


def day_groups(df):
    keys = pd.to_datetime(df.index).normalize()
    for k, idx in sorted(df.groupby(keys).groups.items(), key=lambda kv: kv[0]):
        yield k, df.loc[idx].sort_index()


def build(df5, or_minutes=15, last_entry='15:30'):
    """Return per-day ORB-breakout trades (signed continuation, EOD exit, net cost) tagged with regimes."""
    days = list(day_groups(df5))
    # daily series for ATR + prev close
    dop, dhi, dlo, dcl, dkey = [], [], [], [], []
    for k, d in days:
        dop.append(d['Open'].values[0]); dhi.append(d['High'].max())
        dlo.append(d['Low'].min()); dcl.append(d['Close'].values[-1]); dkey.append(k)
    dop = np.array(dop); dhi = np.array(dhi); dlo = np.array(dlo); dcl = np.array(dcl)
    prevclose = np.concatenate([[dcl[0]], dcl[:-1]])
    tr = np.maximum(dhi - dlo, np.maximum(np.abs(dhi - prevclose), np.abs(dlo - prevclose)))
    atr = pd.Series(tr).ewm(alpha=1/14., adjust=False).mean().values
    or_end = pd.Timestamp('09:45').time(); cutoff = pd.Timestamp(last_entry).time()
    trades = []
    for di, (k, d) in enumerate(days):
        if atr[di] <= 0:
            continue
        t = d.index.time
        orm = (t >= pd.Timestamp('09:30').time()) & (t < or_end)
        if orm.sum() < 2:
            continue
        orhi = d['High'].values[orm].max(); orlo = d['Low'].values[orm].min()
        rng = orhi - orlo
        if rng <= 0:
            continue
        post = d[t >= or_end]
        if len(post) < 3:
            continue
        O = post['Open'].values; C = post['Close'].values; tt = post.index.time
        eod = C[-1]
        sig_i = None; direction = 0
        for i in range(len(post)):
            if C[i] > orhi:
                sig_i, direction = i, +1; break
            if C[i] < orlo:
                sig_i, direction = i, -1; break
        if sig_i is None or sig_i + 1 >= len(post) or tt[sig_i] > cutoff:
            continue
        entry = O[sig_i + 1]
        if entry <= 0:
            continue
        net = direction * (eod - entry) / entry - COST
        R_gap = abs(dop[di] - prevclose[di]) / atr[di]
        R_or = rng / atr[di]
        trades.append(dict(date=k, dir=direction, net=net, year=pd.Timestamp(k).year,
                           R_gap=R_gap, R_or=R_or))
    return trades


def block_ci(net, days, reps=2000):
    b = RP.block_boot_mean(net, days, reps=reps)
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def report_bucketed(all_trades, regime_key, label):
    net = np.array([t['net'] for t in all_trades])
    reg = np.array([t[regime_key] for t in all_trades])
    days = np.array([np.datetime64(pd.Timestamp(t['date']), 'D').astype('int64') for t in all_trades])
    years = np.array([t['year'] for t in all_trades])
    q1, q2 = np.percentile(reg, [33.33, 66.67])
    buckets = [('LOW', reg <= q1), ('MID', (reg > q1) & (reg <= q2)), ('HIGH', reg > q2)]
    print(f"\n--- ORB-breakout bucketed by {label} (terciles; n={len(net)}) ---")
    print(f"{'bucket':<8}{'n':>6}{'win':>6}{'exp/t':>9}{'ci_lo':>9}{'ci_hi':>9}{'PF':>6}  per-year(+/total)")
    for name, m in buckets:
        v = net[m]; dv = days[m]; yv = years[m]
        if len(v) < 30:
            print(f"{name:<8}{len(v):>6}  underpowered"); continue
        lo, hi = block_ci(v, dv)
        yrs = [RP.expc(v[yv == y]) for y in np.unique(yv) if (yv == y).sum() >= 5]
        ypos = sum(1 for e in yrs if e > 0)
        flag = '  <-- POSITIVE CI' if lo > 0 else ''
        print(f"{name:<8}{len(v):>6}{RP.winrate(v):>6.0%}{RP.expc(v)*100:>+8.3f}%{lo*100:>+8.3f}%{hi*100:>+8.3f}%"
              f"{RP.pf(v):>6.2f}  {ypos}/{len(yrs)} yrs +{flag}")


def main():
    print("Loading minute -> 5m ...", flush=True)
    mins = {tk: IE._load_minute(tk) for tk in CORE}
    allt = []; per_tk = {}
    for tk in CORE:
        tr = build(to_5m_rth(mins[tk]))
        for t in tr:
            t['tk'] = tk
        per_tk[tk] = tr; allt += tr
    print(f"  pooled ORB-breakout trades: {len(allt)}  ({', '.join(tk+':'+str(len(per_tk[tk])) for tk in CORE)})")

    report_bucketed(allt, 'R_or', 'OPENING-RANGE expansion (OR/ATR)')
    report_bucketed(allt, 'R_gap', 'OVERNIGHT GAP magnitude (|gap|/ATR)')

    # per-ticker robustness of the HIGH-R_or bucket (the pre-registered prime hypothesis)
    print("\n--- HIGH opening-range-expansion bucket, per ticker (does the catalyst-day breakout edge exist anywhere?) ---")
    for tk in CORE:
        tr = per_tk[tk]
        reg = np.array([t['R_or'] for t in tr]); net = np.array([t['net'] for t in tr])
        days = np.array([np.datetime64(pd.Timestamp(t['date']), 'D').astype('int64') for t in tr])
        thr = np.percentile(reg, 66.67); m = reg > thr
        v = net[m]
        if len(v) >= 30:
            lo, hi = block_ci(v, days[m])
            print(f"  {tk}: HIGH-bucket n{len(v)} win{RP.winrate(v):.0%} exp{RP.expc(v)*100:+.3f}% CI[{lo*100:+.3f},{hi*100:+.3f}] PF{RP.pf(v):.2f}")

    print("\nVERDICT: a conditional edge exists ONLY if a HIGH bucket shows exp>0 with CI lower bound >0 "
          "AND holds per-ticker. Otherwise regime-conditioning of ORB is also dead.")


if __name__ == '__main__':
    main()
