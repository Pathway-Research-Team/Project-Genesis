"""[research-lab loop 2026-06-18] MULTI-TIMEFRAME MOMENTUM CONFLUENCE for scalping.
User hypothesis: single-TF momentum was noise (IC~0), but maybe when 1m, 5m, 15m momentum ALL AGREE
(confluence), that aligned push predicts short-horizon continuation. Conditioning on agreement is a distinct
test from the linear IC. Test it well-powered on full SPY 1m history (2019-2026).

No-lookahead: mom over last {1,5,15} min up to bar t; forward = next {5,15} min, same day. Entry window 09:45-15:30.
Confluence-long = mom1>0 & mom5>0 & mom15>0 (and strength variant: each |mom| above a percentile).
Trade in the alignment direction; report directional forward mean, hit rate, day-block CI. Compare vs single-TF.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE


def rth_1m(mdf):
    return mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) & (mdf.index.time < pd.Timestamp('16:00').time())]


def build(d1):
    recs = []
    keys = pd.to_datetime(d1.index).normalize()
    for k, idx in d1.groupby(keys).groups.items():
        d = d1.loc[idx].sort_index()
        c = d['Close'].values; t = d.index.time; n = len(d)
        if n < 40:
            continue
        def mom(j, lag): return (c[j] - c[j-lag]) / c[j-lag] if j-lag >= 0 else np.nan
        for j in range(15, n):
            if j + 15 >= n:
                continue
            if not (pd.Timestamp('09:45').time() <= t[j] <= pd.Timestamp('15:30').time()):
                continue
            m1 = mom(j, 1); m5 = mom(j, 5); m15 = mom(j, 15)
            if np.isnan(m1) or np.isnan(m5) or np.isnan(m15):
                continue
            recs.append((m1, m5, m15, (c[j+5]-c[j])/c[j], (c[j+15]-c[j])/c[j],
                         np.datetime64(pd.Timestamp(k).date(), 'D').astype('int64')))
    return pd.DataFrame(recs, columns=['m1', 'm5', 'm15', 'fwd5', 'fwd15', 'day'])


def report(net, days, label):
    if len(net) < 30:
        print(f"  {label:<34} n={len(net)} (thin)"); return
    boot = RP.block_boot_mean(net, days, reps=400); lo, hi = np.percentile(boot, [2.5, 97.5])
    flag = '  <-- EDGE (CI>0)' if lo > 0 else ''
    print(f"  {label:<34} n={len(net):6d} fwd={net.mean()*100:+.4f}% hit={np.mean(net>0)*100:.1f}% "
          f"CI[{lo*100:+.4f},{hi*100:+.4f}]{flag}")


def main():
    d1 = rth_1m(IE._load_minute('SPY'))
    df = build(d1)
    print(f"SPY 1m confluence test: {len(df)} signal-rows\n")
    for fwd, lbl in [('fwd5', '5min'), ('fwd15', '15min')]:
        f = df[fwd].values; days = df['day'].values
        up = (df['m1'] > 0) & (df['m5'] > 0) & (df['m15'] > 0)
        dn = (df['m1'] < 0) & (df['m5'] < 0) & (df['m15'] < 0)
        aligned = up | dn
        dirn = np.where(up, 1, np.where(dn, -1, 0))
        print(f"==== forward {lbl} ====")
        # baseline: single-TF (5m momentum sign)
        s = np.sign(df['m5'].values)
        report((s * f)[s != 0], days[s != 0], 'single-TF (5m mom sign)')
        # confluence: all 3 agree, trade alignment direction
        report((dirn * f)[aligned], days[aligned], 'CONFLUENCE 1m+5m+15m agree')
        # strength: each |mom| in top half of its abs distribution
        thr1 = np.median(np.abs(df['m1'])); thr5 = np.median(np.abs(df['m5'])); thr15 = np.median(np.abs(df['m15']))
        strong = aligned & (np.abs(df['m1']) > thr1) & (np.abs(df['m5']) > thr5) & (np.abs(df['m15']) > thr15)
        report((dirn * f)[strong], days[strong], 'STRONG confluence (each>median)')
        # very strong: top quartile each
        q1 = np.percentile(np.abs(df['m1']), 75); q5 = np.percentile(np.abs(df['m5']), 75); q15 = np.percentile(np.abs(df['m15']), 75)
        vs = aligned & (np.abs(df['m1']) > q1) & (np.abs(df['m5']) > q5) & (np.abs(df['m15']) > q15)
        report((dirn * f)[vs], days[vs], 'VERY-STRONG confluence (each>p75)')
        # contrarian check: do aligned moves REVERT instead? (trade against)
        report((-dirn * f)[strong], days[strong], 'FADE strong confluence (against)')
        print()
    print("EDGE only if a confluence cell's directional forward has CI excluding 0. Compare to single-TF.")
    print("If FADE is the one with CI>0, the aligned move reverts (mean-reversion), not continues.")


if __name__ == '__main__':
    main()
