"""[research-lab loop 2026-06-17] SPY gamma + TRAILING-STOP exit (championship-style asymmetric payoff).
User's idea: don't just hold-to-close — enter with the trend, CUT LOSERS FAST, LET WINNERS RUN via a trailing
stop. That is how Robbins-style traders manufacture reward:risk > 1. Test whether it creates positive
expectancy on the gamma-trend (negative-GEX) days, on the real intraday 5m path.

No-lookahead: day t classified by EOD dealer-GEX of day t-1. Enter at decision T in the direction of the
morning move (trend-follow). Manage on 5m bars with a chandelier trailing stop:
  long:  high_water=max(highs since entry); stop=high_water - trail; exit when a bar low <= stop, else close.
  short: mirror. trail/initial-stop in % of entry. Grid trail in {0.3%,0.5%,0.75%,1.0%}.
Report by gamma tercile: expectancy net 5bp, win, avgW/avgL, reward:risk, PF, day-block CI, vs fixed hold-to-close.
SPY only. NOTE: sample is still 2022-2023-heavy until the 2024-26 backfill fills (flagged in output).
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O

COST = RP.COST
CACHE = os.path.join(HERE, '.cache')
DECISION = '11:00'


def load_gex():
    g = pd.read_parquet(os.path.join(CACHE, 'gex_history_SPY.parquet'))
    g.index = pd.to_datetime(g.index.astype(int).astype(str), format='%Y%m%d')
    return g.sort_index()


def day_paths():
    """date -> (day_open, entry_open, highs[], lows[], closes[]) for 5m bars AFTER decision T."""
    Tt = pd.Timestamp(DECISION).time()
    out = {}
    for k, d in O.day_groups(O.to_5m_rth(IE._load_minute('SPY'))):
        t = d.index.time
        ab = np.where(t <= Tt)[0]
        if len(ab) == 0 or ab[-1] + 1 >= len(d):
            continue
        ti = ab[-1]
        post = d.iloc[ti + 1:]
        if len(post) < 2:
            continue
        out[pd.Timestamp(k).date()] = (d['Open'].values[0], post['Open'].values[0],
                                       post['High'].values, post['Low'].values, post['Close'].values)
    return out


def trail_exit(entry, highs, lows, closes, direction, trail):
    """Chandelier trailing stop in % of entry. Returns exit price."""
    dist = entry * trail
    if direction > 0:
        hw = entry; stop = entry - dist
        for i in range(len(closes)):
            hw = max(hw, highs[i]); stop = max(stop, hw - dist)
            if lows[i] <= stop:
                return stop
        return closes[-1]
    else:
        lw = entry; stop = entry + dist
        for i in range(len(closes)):
            lw = min(lw, lows[i]); stop = min(stop, lw + dist)
            if highs[i] >= stop:
                return stop
        return closes[-1]


def main():
    g = load_gex()
    yr = g.groupby(g.index.year).size().to_dict()
    paths = day_paths()
    rows = []
    gd = list(g.index)
    for i in range(1, len(gd)):
        day = gd[i].date()
        if day not in paths:
            continue
        op, e, H, L, C = paths[day]
        if op <= 0 or e <= 0:
            continue
        direction = 1 if e > op else (-1 if e < op else 0)   # morning move sign (trend-follow)
        if direction == 0:
            continue
        rows.append(dict(date=day, year=gd[i].year, prev_gex=g['gex'].values[i - 1],
                         entry=e, H=H, L=L, C=C, direction=direction,
                         hold_close=direction * (C[-1] - e) / e))
    df = pd.DataFrame(rows)
    q1, q2 = np.percentile(df['prev_gex'], [33, 67])
    print(f"SPY gamma+trailing-stop  (n={len(df)} days, by-year={yr})")
    print(f"  *** SAMPLE STILL 2022-23-HEAVY until backfill fills 2024-25 — preliminary ***")
    print(f"  decision={DECISION}, trend-follow morning move, terciles T1<={q1/1e9:+.1f}bn .. T3>{q2/1e9:+.1f}bn\n")

    def dk(sub): return np.array([np.datetime64(d, 'D').astype('int64') for d in sub['date'].values])

    def stats(net, days, label):
        if len(net) < 12:
            print(f"  {label:<34} n={len(net):3d} (underpowered)"); return
        exp = net.mean(); aw = net[net > 0].mean() if (net > 0).any() else 0; al = net[net < 0].mean() if (net < 0).any() else 0
        rr = aw / abs(al) if al < 0 else float('inf')
        boot = RP.block_boot_mean(net, days, reps=600); lo, hi = np.percentile(boot, [2.5, 97.5])
        flag = 'EDGE(CI>0)' if lo > 0 else ('neg' if exp < 0 else 'CI~0')
        print(f"  {label:<34} n={len(net):3d} exp={exp*100:+.3f}% win={np.mean(net>0):.0%} "
              f"R:R={rr:.2f}(W{aw*100:+.2f}/L{al*100:+.2f}) PF={RP.pf(net):.2f} CI[{lo*100:+.3f},{hi*100:+.3f}] {flag}")

    for tlab, sub in [('T1 short-gamma(trend)', df[df['prev_gex'] <= q1]),
                      ('T2 mid', df[(df['prev_gex'] > q1) & (df['prev_gex'] <= q2)]),
                      ('T3 long-gamma(pin)', df[df['prev_gex'] > q2])]:
        print(f"-- {tlab}  (n={len(sub)}) --")
        stats(sub['hold_close'].values - COST, dk(sub), 'hold-to-close (baseline)')
        for trail in (0.003, 0.005, 0.0075, 0.010):
            net = np.array([sub.iloc[j]['direction'] *
                            (trail_exit(sub.iloc[j]['entry'], sub.iloc[j]['H'], sub.iloc[j]['L'],
                                        sub.iloc[j]['C'], sub.iloc[j]['direction'], trail) - sub.iloc[j]['entry'])
                            / sub.iloc[j]['entry'] - COST for j in range(len(sub))])
            stats(net, dk(sub), f'trail {trail*100:.2f}%')
        print()

    print("Read: a trailing stop should LIFT reward:risk (R:R) above the ~0.9 of hold-to-close if winners")
    print("genuinely run on trend days. Positive expectancy needs CI[lo]>0. Verdict waits on full 2024-26 sample.")


if __name__ == '__main__':
    main()
