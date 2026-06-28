"""[research-lab loop 2026-06-17] SPY-FOCUSED gamma deep-dive, championship-trader lens.
Question: on the days dealer-gamma says SPY should TREND (negative GEX), is there a positive-EXPECTANCY,
good reward:risk, SELECTIVE directional day-trade? (Not chasing win rate — chasing expectancy x R:R, the way
Robbins World Cup traders actually win: asymmetric payoff + only trade A+ setups.)

No-lookahead: classify day t by EOD dealer-GEX of day t-1.
Buckets: gamma terciles (T1 most negative .. T3 most positive). Hypothesis: T1 (strong short-gamma) trends hardest.
Trade family on a trend-favorable day: at decision time T, FOLLOW the morning move (dir = sign(close[T]-open)),
hold to close. Report expectancy, win, avgW/avgL, reward:risk, profit factor, day-block CI, by-year.
Selectivity test: T1 gamma AND a decisive morning move (|move| above median) = the "A+ trend day".
SPY only, current gamma history (~351 days, growing). Cost 5bp; also 1bp (championship traders trade futures cheap).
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
RNG = np.random.default_rng(20260617)


def load_gex():
    g = pd.read_parquet(os.path.join(CACHE, 'gex_history_SPY.parquet'))
    g.index = pd.to_datetime(g.index.astype(int).astype(str), format='%Y%m%d')
    return g.sort_index()


def build(decision='11:00'):
    g = load_gex()
    Tt = pd.Timestamp(decision).time()
    di = {}
    for k, d in O.day_groups(O.to_5m_rth(IE._load_minute('SPY'))):
        t = d.index.time
        ab = np.where(t <= Tt)[0]
        if len(ab) == 0 or ab[-1] + 1 >= len(d):
            continue
        ti = ab[-1]
        di[pd.Timestamp(k).date()] = (d['Open'].values[0], d['Open'].values[ti + 1], d['Close'].values[-1])
    rows = []
    gd = list(g.index)
    for i in range(1, len(gd)):
        day = gd[i].date()
        if day not in di:
            continue
        op, e, cl = di[day]
        if op <= 0 or e <= 0:
            continue
        rows.append(dict(date=day, year=gd[i].year, prev_gex=g['gex'].values[i - 1],
                         morning=(e - op) / op, rest=(cl - e) / cl * (cl / e),  # rest = (cl-e)/e
                         rest_ret=(cl - e) / e))
    df = pd.DataFrame(rows)
    df['rest'] = df['rest_ret']
    return df


def report(net, days, label, cost_note=''):
    net = np.asarray(net)
    if len(net) < 12:
        print(f"  {label:<26} n={len(net):3d} (underpowered)"); return None
    exp = net.mean(); win = np.mean(net > 0)
    aw = net[net > 0].mean() if (net > 0).any() else 0.0
    al = net[net < 0].mean() if (net < 0).any() else 0.0
    rr = (aw / abs(al)) if al < 0 else float('inf')
    boot = RP.block_boot_mean(net, days, reps=800)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    flag = 'EDGE (CI>0)' if lo > 0 else ('neg' if exp < 0 else 'CI spans 0')
    print(f"  {label:<26} n={len(net):3d}  exp={exp*100:+.3f}%  win={win:.0%}  "
          f"avgW/avgL={aw*100:+.2f}/{al*100:+.2f}  R:R={rr:.2f}  PF={RP.pf(net):.2f}  "
          f"CI95[{lo*100:+.3f},{hi*100:+.3f}]  {flag}{cost_note}")
    return dict(exp=exp, win=win, rr=rr, lo=lo, hi=hi, net=net, days=days)


def main():
    for decision in ['10:30', '11:00', '12:00']:
        df = build(decision)
        n = len(df)
        # gamma terciles by prev_gex (T1 = most negative)
        q1, q2 = np.percentile(df['prev_gex'], [33, 67])
        T1 = df[df['prev_gex'] <= q1]      # most negative gamma -> should trend hardest
        T2 = df[(df['prev_gex'] > q1) & (df['prev_gex'] <= q2)]
        T3 = df[df['prev_gex'] > q2]       # most positive gamma -> should pin/revert
        print(f"\n================ DECISION {decision}  (SPY, n={n} days, "
              f"{df['date'].min()}..{df['date'].max()}, neg-gamma {np.mean(df['prev_gex']<0):.0%}) ================")
        print(f"  gamma terciles: T1<={q1/1e9:+.1f}bn  T2  T3>{q2/1e9:+.1f}bn")
        print("  -- MECHANISM: corr(morning move, rest-of-day move) by gamma tercile --")
        for lab, sub in [('T1 most-neg gamma', T1), ('T2 mid', T2), ('T3 most-pos gamma', T3)]:
            if len(sub) > 5:
                cc = np.corrcoef(sub['morning'], sub['rest'])[0, 1]
                print(f"     {lab:<20} n={len(sub):3d}  corr(M,R)={cc:+.3f}")

        print("  -- TREND TRADE: follow morning move -> hold close, by tercile (net 5bp) --")
        def dk(sub): return np.array([np.datetime64(d, 'D').astype('int64') for d in sub['date'].values])
        for lab, sub in [('T1 follow (short-gamma)', T1), ('T2 follow', T2), ('T3 follow', T3)]:
            d = np.sign(sub['morning'].values)
            net = d * sub['rest'].values - COST
            m = d != 0
            report(net[m], dk(sub)[m], lab)

        # selectivity within T1: decisive morning move (A+ trend day)
        if len(T1) > 20:
            print("  -- A+ SELECTIVITY: within T1 (short-gamma), split by morning-move strength --")
            med = np.median(np.abs(T1['morning'].values))
            strong = T1[np.abs(T1['morning']) >= med]
            weak = T1[np.abs(T1['morning']) < med]
            for lab, sub in [('T1 + STRONG morning', strong), ('T1 + weak morning', weak)]:
                d = np.sign(sub['morning'].values); net = d * sub['rest'].values - COST; m = d != 0
                report(net[m], dk(sub)[m], lab)
            # 1bp cost (futures-cheap) on the A+ cell
            d = np.sign(strong['morning'].values); net1 = d * strong['rest'].values - 1e-4; m = d != 0
            report(net1[m], dk(strong)[m], 'T1+STRONG @1bp', cost_note='  <- cheap-cost')

        # year-by-year for T1 follow at this decision
        if decision == '11:00' and len(T1) > 20:
            print("  -- T1 follow by year (net 5bp) --")
            d = np.sign(T1['morning'].values); net = d * T1['rest'].values - COST
            for y in sorted(T1['year'].unique()):
                mm = (T1['year'].values == y) & (d != 0)
                if mm.sum() >= 5:
                    print(f"     {y}: n={mm.sum():3d}  exp={net[mm].mean()*100:+.3f}%  win={np.mean(net[mm]>0):.0%}")


if __name__ == '__main__':
    main()
