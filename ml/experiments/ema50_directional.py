"""User idea — does "price below its EMA50 -> shoots up" predict a tradeable up-move? (SPY)

[research-lab 2026-06-22] Directional bet via a moving average (a known-killed family). Fair test:
when SPY is below its 50-day EMA at the open, is the day's move UP, big enough to (a) beat a fair benchmark
and (b) clear a long-call premium? Also test the mirror (above EMA50) and intraday vs to-close horizons.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS

COST = 5e-4   # 5bp underlying round-trip


def main():
    PS.TICKER = 'SPY'
    m = PS.spy_minute()
    days = sorted(set(int(pd.Timestamp(k).strftime('%Y%m%d')) for k in pd.to_datetime(m.index).normalize()))
    byday = {int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
             for k, v in m.groupby(pd.to_datetime(m.index).normalize()).__iter__()}
    # daily closes + EMA50
    dc = pd.Series({d: float(byday[d]['Close'].iloc[-1]) for d in byday})
    ema = dc.ewm(span=50, adjust=False).mean()
    rows = []
    dl = list(dc.index)
    for i in range(50, len(dl)):
        d = dl[i]; prev = dl[i - 1]
        bar = byday[d]; op = float(bar['Open'].iloc[0]); spot945 = PS.spot_at(bar, '09:45'); eod = float(bar['Close'].iloc[-1])
        if not (spot945 > 0):
            continue
        below = dc[prev] < ema[prev]                  # prior close below its EMA50 (price under the average)
        intraday = (eod - spot945) / spot945          # 9:45 -> close (the tradeable intraday window)
        fullday = (eod - op) / op                     # open -> close
        rows.append(dict(day=d, below=below, intraday=intraday, fullday=fullday))
    df = pd.DataFrame(rows)

    def show(name, sub):
        if len(sub) < 20:
            print(f"  {name:<26} n={len(sub)} thin"); return
        it = sub['intraday'].values; fd = sub['fullday'].values
        print(f"  {name:<26} n={len(sub):>4}  up-rate(intraday)={np.mean(it>0):>4.0%}  "
              f"mean intraday={it.mean()*100:>+6.3f}%  mean full-day={fd.mean()*100:>+6.3f}%")
    print(f"SPY {len(df)} days — does 'price below EMA50' predict an up-day?\n")
    show("ALL days", df)
    show("BELOW EMA50 (the signal)", df[df['below']])
    show("ABOVE EMA50", df[~df['below']])
    # context: a long ATM 0DTE call costs ~0.2-0.25% of spot in premium; intraday move must clear that
    bsub = df[df['below']]['intraday'].values
    print(f"\n  Signal-day intraday mean = {bsub.mean()*100:+.3f}%  (need ~+0.20%+ just to clear a long-call premium, and to BEAT")
    print(f"  the ALL-day baseline of {df['intraday'].mean()*100:+.3f}%). Day-block check: signal vs all, diff = "
          f"{(bsub.mean()-df['intraday'].mean())*100:+.3f}%.")
    print("\nVERDICT: a tradeable directional signal needs the BELOW-EMA50 mean to clearly EXCEED both the all-day")
    print("baseline AND a call premium. If it's ~0 or just matches drift, it's the killed dip-family (drift, not skill).")


if __name__ == '__main__':
    main()
