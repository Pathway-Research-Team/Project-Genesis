"""[research-lab loop 2026-06-18] STEP B: does NET BULLISH OPTION FLOW lead SPY?
Loads cached 5-min option-flow bars (optflow_SPY_*.parquet) + SPY 5m closes, aligns, and tests whether
net bullish option flow (call-buying minus put-buying, quote-rule classified) predicts SPY's next 15/30 min.
Same framework as the equity order-flow test (IC + extreme-decile forward return + day-block CI), PLUS the
1-bar EXECUTION-LAG control (observe flow in bucket t, act at t+1) — the control that killed the weak signals.
"""
import os, sys, glob
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O

CACHE = os.path.join(HERE, '.cache')


def main():
    spy = O.to_5m_rth(IE._load_minute('SPY'))
    spc = spy['Close']
    spc.index = pd.to_datetime(spc.index).tz_convert('America/New_York')
    rows = []
    files = sorted(glob.glob(f"{CACHE}/optflow_SPY_*.parquet"))
    print(f"option-flow days cached: {len(files)}")
    for f in files:
        o = pd.read_parquet(f)
        if len(o) < 20:
            continue
        o.index = pd.to_datetime(o.index).tz_convert('America/New_York')
        day = pd.to_datetime(o.index[0]).normalize()
        # align SPY 5m close to the same buckets
        c = spc.reindex(o.index)
        if c.isna().mean() > 0.3:
            continue
        c = c.ffill()
        imb = o['net_bull'].values / np.maximum(o['opt_vol'].values, 1)      # flow imbalance [-1,1]
        cc = c.values; n = len(o); tt = o.index.time
        for t in range(3, n):
            if t + 6 >= n:
                continue
            if not (pd.Timestamp('09:45').time() <= tt[t] <= pd.Timestamp('15:30').time()):
                continue
            rows.append(dict(day=np.datetime64(day, 'D').astype('int64'),
                             imb=imb[t], imb3=np.mean(imb[t-2:t+1]),
                             fwd15=(cc[t+3]-cc[t])/cc[t], fwd30=(cc[t+6]-cc[t])/cc[t],
                             fwd15_lag=(cc[t+4]-cc[t+1])/cc[t+1]))
    d = pd.DataFrame(rows)
    if len(d) < 100:
        print(f"only {len(d)} rows — pull still warming up, re-run when more days cached"); return
    print(f"n={len(d)} aligned 5m option-flow rows\n")

    def decile(sig, fwd, lbl):
        x = d[sig].values; f = d[fwd].values; days = d['day'].values
        hi = np.percentile(x, 90); lo = np.percentile(x, 10)
        ic = np.corrcoef(x, f)[0, 1]
        out = f"  {lbl:<22} IC={ic:+.4f}"
        for nm, mask, dirn in [('top→long', x >= hi, +1), ('bot→short', x <= lo, -1)]:
            fr = f[mask] * dirn
            if mask.sum() < 20:
                continue
            b = RP.block_boot_mean(fr, days[mask], reps=400); clo, chi = np.percentile(b, [2.5, 97.5])
            out += f" | {nm} fwd={fr.mean()*100:+.4f}% CI[{clo*100:+.4f},{chi*100:+.4f}]{'*' if clo>0 else ''}"
        print(out)

    print("Net bullish option flow → SPY forward (trade WITH flow: bullish→long):")
    decile('imb3', 'fwd15', 'flow→fwd15min')
    decile('imb3', 'fwd30', 'flow→fwd30min')
    print("\n1-BAR EXECUTION LAG (observe flow at t, act t+1 — the realistic, decisive control):")
    decile('imb3', 'fwd15_lag', 'flow→fwd15 LAGGED')
    print("\n('*' = day-block CI excludes 0. Positive IC = bullish flow LEADS price up. Compare to equity-flow IC≈−0.07.)")


if __name__ == '__main__':
    main()
