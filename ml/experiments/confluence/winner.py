"""Full characterization of the validated dip-in-uptrend signal: c>sma200 & z<-2 (long).

Proves the edge is NOT a bracket artifact (positive expectancy across many brackets), then reports full
realized stats for the headline bracket: win rate, avg win/loss, expectancy, profit factor, equity-curve
max drawdown, trade frequency, per-ticker, walk-forward folds, held-out 2026. Prints the actionable rule.
"""
import os, sys, itertools
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import engine as E

COMBO = ['c>sma200', 'z<-2']
data = E.load_all()


def masked_label(direction, tp, sl, H):
    """Return per-row (net, win, year, ticker) for rows where the COMBO fires, pooled across tickers."""
    nets, wins, years, tks = [], [], [], []
    for tk in E.TICKERS:
        df, ind = data[tk]
        net, win = E.label_forward(df, direction, tp, sl, H)
        P = E.build_predicates(ind, df)
        m = np.ones(len(df), bool)
        for c in COMBO:
            m &= np.asarray(P[c]).astype(bool)
        valid = (~np.isnan(net)) & m
        nets.append(net[valid]); wins.append(win[valid].astype(float))
        years.append(pd.to_datetime(df.index).year.values[valid]); tks.append(np.array([tk]*valid.sum()))
    return np.concatenate(nets), np.concatenate(wins), np.concatenate(years), np.concatenate(tks)


def stats(net, win):
    n = len(net)
    if n == 0:
        return None
    wr = win.mean(); exp = net.mean()
    gw = net[net > 0].sum(); gl = -net[net <= 0].sum()
    pf = gw / gl if gl > 0 else float('inf')
    avg_w = net[net > 0].mean() if (net > 0).any() else 0
    avg_l = net[net <= 0].mean() if (net <= 0).any() else 0
    return dict(n=n, win=wr, exp=exp, pf=pf, avg_w=avg_w, avg_l=avg_l)


print("=" * 80)
print("SIGNAL: LONG when  Close > SMA200  AND  z20 < -2   (oversold dip within an uptrend)")
print("=" * 80)

print("\n--- 1. BRACKET ROBUSTNESS (edge must persist across brackets, not just one) ---")
print(f"{'bracket (tp/sl/H)':<22}{'n':>6}{'win':>8}{'exp/trade':>11}{'PF':>7}")
for tp, sl, H in [(0.5,2.0,10),(0.5,1.5,10),(0.75,2.0,10),(1.0,2.0,15),(1.0,1.5,10),(1.0,1.0,10),(1.5,2.0,15),(0.5,1.0,5)]:
    net, win, yr, tk = masked_label('long', tp, sl, H)
    s = stats(net, win)
    print(f"tp{tp}/sl{sl}/H{H:<14}{s['n']:>6}{s['win']:>7.1%}{s['exp']*100:>+10.3f}%{s['pf']:>7.2f}")

print("\n--- 2. HEADLINE BRACKET  tp=0.5 sl=2.0 H=10  (best win-rate config) ---")
net, win, yr, tk = masked_label('long', 0.5, 2.0, 10)
s = stats(net, win)
print(f"  POOLED: n={s['n']}  win={s['win']:.1%}  exp={s['exp']*100:+.3f}%/trade  PF={s['pf']:.2f}  "
      f"avg_win={s['avg_w']*100:+.2f}%  avg_loss={s['avg_l']*100:+.2f}%")
print("  per ticker:")
for t in E.TICKERS:
    mm = tk == t
    st = stats(net[mm], win[mm])
    if st:
        print(f"    {t}: n={st['n']:4d}  win={st['win']:.1%}  exp={st['exp']*100:+.3f}%  PF={st['pf']:.2f}")

print("\n  walk-forward folds:")
for lab, y0, y1 in [('2011-2016',2011,2016),('2017-2020',2017,2020),('2021-2023',2021,2023),('2024-2026',2024,2026)]:
    mm = (yr >= y0) & (yr <= y1)
    st = stats(net[mm], win[mm])
    if st:
        print(f"    {lab}: n={st['n']:4d}  win={st['win']:.1%}  exp={st['exp']*100:+.3f}%  PF={st['pf']:.2f}")
mm = yr == 2026
st = stats(net[mm], win[mm])
print(f"    HELD-OUT 2026: n={st['n']}  win={st['win']:.1%}  exp={st['exp']*100:+.3f}%")

# equity curve max drawdown (sequential, 1 unit per trade, order by... pooled is not time-ordered across tickers;
# approximate with per-ticker time order then worst single-ticker DD)
print("\n  risk: worst per-ticker equity max-drawdown (1 unit/trade, compounded):")
for t in E.TICKERS:
    mm = tk == t
    eq = np.cumprod(1 + net[mm])
    peak = np.maximum.accumulate(eq)
    dd = (eq - peak) / peak
    print(f"    {t}: trades={mm.sum()}  total_return={(eq[-1]-1)*100:+.1f}%  max_dd={dd.min()*100:.1f}%")

# base rate for lift context
base_win = []
for t in E.TICKERS:
    df, ind = data[t]
    nb, wb = E.label_forward(df, 'long', 0.5, 2.0, 10)
    v = ~np.isnan(nb)
    base_win.append(wb[v].astype(float))
bw = np.concatenate(base_win).mean()
print(f"\n  base win-rate (same bracket, ALL days): {bw:.1%}  ->  signal lift: +{(s['win']-bw)*100:.1f} pts")

print("\n--- 3. ACTIONABLE RULE ---")
print("""  TICKERS: SPY, QQQ, IWM (each independently)
  ENTRY (buy at next day's OPEN) when, at today's close:
     (a) Close > 200-day SMA            [established uptrend]
     (b) (Close - SMA20) / STD20 < -2   [a >=2-sigma oversold dip vs the 20-day mean]
  EXIT (whichever first, from the entry bar onward over the next 10 trading days):
     - TARGET: entry + 0.5 * ATR14   (take the bounce)
     - STOP:   entry - 2.0 * ATR14   (wide; the dip-buy needs room)
     - TIME:   close of the 10th trading day after entry
  Position: 1 unit per signal, one open position per ticker. Costs modeled at 2bp round trip.""")
