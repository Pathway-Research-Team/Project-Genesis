"""Full characterization of the validated intraday (hourly) oversold-bounce signal: rsi<30 & adx>25 (long)."""
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import engine as E
import intraday_engine as IE

data = IE.load_all_hourly()


def masked(direction, tp, sl, H, rsi_thr=30, adx_thr=25):
    nets, wins, years, tks = [], [], [], []
    for tk in IE.TICKERS:
        h, ind = data[tk]
        net, win = E.label_forward(h, direction, tp, sl, H)
        m = (np.asarray(ind['rsi14']) < rsi_thr) & (np.asarray(ind['adx']) > adx_thr)
        v = (~np.isnan(net)) & m
        nets.append(net[v]); wins.append(win[v].astype(float))
        years.append(pd.to_datetime(h.index).year.values[v]); tks.append(np.array([tk]*v.sum()))
    return np.concatenate(nets), np.concatenate(wins), np.concatenate(years), np.concatenate(tks)


def st(net, win):
    n = len(net)
    if n == 0:
        return None
    gw = net[net > 0].sum(); gl = -net[net <= 0].sum()
    return dict(n=n, win=win.mean(), exp=net.mean(), pf=(gw/gl if gl > 0 else float('inf')),
               aw=net[net > 0].mean() if (net > 0).any() else 0,
               al=net[net <= 0].mean() if (net <= 0).any() else 0)


print("=" * 80)
print("INTRADAY SIGNAL: LONG when hourly RSI14 < 30 AND ADX14 > 25 (oversold bounce in a strong move)")
print("=" * 80)

print("\n--- 1. BRACKET ROBUSTNESS (hourly-ATR target/stop, H in hourly bars) ---")
print(f"{'bracket':<20}{'n':>6}{'win':>8}{'exp':>10}{'PF':>7}")
for tp, sl, H in [(0.5,2.0,12),(0.5,2.0,8),(0.5,1.5,12),(0.75,2.0,12),(1.0,2.0,16),(1.0,1.5,12),(1.0,1.0,12)]:
    net, win, yr, tk = masked('long', tp, sl, H)
    s = st(net, win)
    print(f"tp{tp}/sl{sl}/H{H:<10}{s['n']:>6}{s['win']:>7.1%}{s['exp']*100:>+9.3f}%{s['pf']:>7.2f}")

print("\n--- 2. HEADLINE BRACKET tp=0.5 sl=2.0 H=12h ---")
net, win, yr, tk = masked('long', 0.5, 2.0, 12)
s = st(net, win)
print(f"  POOLED n={s['n']} win={s['win']:.1%} exp={s['exp']*100:+.3f}% PF={s['pf']:.2f} "
      f"avg_win={s['aw']*100:+.2f}% avg_loss={s['al']*100:+.2f}%")
for t in IE.TICKERS:
    mm = tk == t; x = st(net[mm], win[mm])
    if x: print(f"    {t}: n={x['n']:4d} win={x['win']:.1%} exp={x['exp']*100:+.3f}% PF={x['pf']:.2f}")
print("  per-year:")
for y in range(2019, 2027):
    mm = yr == y; x = st(net[mm], win[mm])
    if x and x['n'] >= 5: print(f"    {y}: n={x['n']:4d} win={x['win']:.1%} exp={x['exp']*100:+.3f}%")

# base + lift
bw = []
for t in IE.TICKERS:
    h, ind = data[t]; nb, wb = E.label_forward(h, 'long', 0.5, 2.0, 12); v = ~np.isnan(nb)
    bw.append(wb[v].astype(float))
base = np.concatenate(bw).mean()
print(f"  base win (all bars same bracket): {base:.1%}  -> lift +{(s['win']-base)*100:.1f} pts")

print("\n--- 3. THRESHOLD NEIGHBORHOOD ---")
print("  rsi (adx>25):", end=' ')
for r in [25, 30, 35, 40]:
    net, win, yr, tk = masked('long', 0.5, 2.0, 12, rsi_thr=r)
    print(f"rsi<{r}:{win.mean():.0%}/n{len(win)}", end='  ')
print("\n  adx (rsi<30):", end=' ')
for a in [20, 25, 30]:
    net, win, yr, tk = masked('long', 0.5, 2.0, 12, adx_thr=a)
    print(f"adx>{a}:{win.mean():.0%}/n{len(win)}", end='  ')
print("\n\n--- ACTIONABLE RULE ---")
print("""  TICKERS: SPY/QQQ/IWM, hourly RTH bars.
  ENTRY (buy at next hourly bar's open) when current hourly bar closes with:
     RSI14(hourly) < 30   AND   ADX14(hourly) > 25
  EXIT first of: target entry+0.5*ATR14h, stop entry-2.0*ATR14h, time = 12 hourly bars (~2 sessions).""")
