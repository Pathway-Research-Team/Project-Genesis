"""Research-Lab iteration — Turn-of-Month (TOM) seasonality on SPY/QQQ/IWM (daily).
Disposable, dated 2026-06-17. Thesis: equities are strong in the window {last N1 trading days of month
+ first N2 of next} (month-end fund inflows). Judge by DOLLARS net 5bp/window, vs buy-and-hold and a
random-window null, year-by-year, per-ticker, parameter neighborhood. Honest: close-to-close (no divs),
split-adjusted Polygon daily."""
import numpy as np, pandas as pd

TICKERS = ['SPY', 'QQQ', 'IWM']
CACHE = '/Users/caylanwilcox/code/Project-Genesis/ml/experiments/confluence/.cache'
COST = 0.0005  # 5bp round-trip per window (one entry+exit per month)
rng = np.random.default_rng(42)


def load(t):
    df = pd.read_parquet(f'{CACHE}/daily_{t}_2004-01-01_2026-06-16.parquet').sort_index()
    df['ret'] = df['Close'].pct_change()
    df['ym'] = df.index.to_period('M')
    df['rank'] = df.groupby('ym').cumcount()              # 0 = first trading day of month
    df['rrank'] = df.groupby('ym').cumcount(ascending=False)  # 0 = last trading day
    return df.dropna(subset=['ret'])


def tom_windows(df, n1, n2):
    """Return list of (year, gross_window_return) for the TOM window = last n1 of month M + first n2 of M+1."""
    is_last = df['rrank'] < n1
    is_first = df['rank'] < n2
    key = pd.Series(pd.NaT, index=df.index, dtype='period[M]')
    key[is_last] = df['ym'][is_last]
    key[is_first] = (df['ym'][is_first] - 1)  # attach first-of-month days to the prior month's window
    out = []
    for k, idx in df.groupby(key).groups.items():
        sub = df.loc[idx].sort_index()
        gross = float(np.prod(1 + sub['ret'].values) - 1)
        yr = sub.index[-1].year
        out.append((yr, gross, len(sub)))
    return out


def metrics(nets):
    nets = np.array(nets)
    wins = nets[nets > 0]; losses = nets[nets < 0]
    pf = wins.sum() / abs(losses.sum()) if losses.sum() != 0 else np.inf
    eq = np.cumprod(1 + nets); peak = np.maximum.accumulate(eq); dd = (eq / peak - 1).min()
    return dict(n=len(nets), win=float((nets > 0).mean()), avg_win=float(wins.mean()) if len(wins) else 0.0,
                avg_loss=float(losses.mean()) if len(losses) else 0.0, pf=float(pf),
                exp=float(nets.mean()), total=float(eq[-1] - 1), maxdd=float(dd))


def day_block_ci(nets, reps=2000):
    nets = np.array(nets); n = len(nets)
    means = [rng.choice(nets, n, replace=True).mean() for _ in range(reps)]
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def random_null(df, n_windows, win_len, reps=2000):
    """Random contiguous win_len-day windows, same count; null distribution of mean net return."""
    r = df['ret'].values; N = len(r); obs_means = []
    starts_max = N - win_len
    for _ in range(reps):
        s = rng.integers(0, starts_max, n_windows)
        ms = [np.prod(1 + r[i:i + win_len]) - 1 - COST for i in s]
        obs_means.append(np.mean(ms))
    return np.array(obs_means)


print(f"{'TURN-OF-MONTH SEASONALITY':=^88}")
print(f"cost {COST*1e4:.0f}bp/window | window = last N1 of month + first N2 of next | net = gross - cost\n")

# ---- primary config (1,3) pooled + per ticker ----
N1, N2 = 1, 3
pooled_nets = []
print(f"--- PRIMARY (N1={N1} last, N2={N2} first; ~{N1+N2}d window, ~12/yr) ---")
print(f"{'ticker':6s} {'n':>4s} {'win%':>6s} {'avgW':>7s} {'avgL':>7s} {'PF':>5s} {'exp/win':>8s} {'CI95':>20s} {'total':>8s} {'maxDD':>7s}")
per_ticker = {}
for t in TICKERS:
    df = load(t)
    wins = tom_windows(df, N1, N2)
    nets = [g - COST for (_, g, _) in wins]
    pooled_nets += [(t, yr, g - COST) for (yr, g, _) in wins]
    m = metrics(nets); lo, hi = day_block_ci(nets)
    per_ticker[t] = (df, wins, nets, m, (lo, hi))
    print(f"{t:6s} {m['n']:>4d} {m['win']*100:>5.1f} {m['avg_win']*100:>6.2f}% {m['avg_loss']*100:>6.2f}% "
          f"{m['pf']:>5.2f} {m['exp']*100:>7.3f}% [{lo*100:>6.3f},{hi*100:>6.3f}]% {m['total']*100:>7.1f}% {m['maxdd']*100:>6.1f}%")

allnets = [x[2] for x in pooled_nets]
mp = metrics(allnets); lop, hip = day_block_ci(allnets)
print(f"{'POOL':6s} {mp['n']:>4d} {mp['win']*100:>5.1f} {mp['avg_win']*100:>6.2f}% {mp['avg_loss']*100:>6.2f}% "
      f"{mp['pf']:>5.2f} {mp['exp']*100:>7.3f}% [{lop*100:>6.3f},{hip*100:>6.3f}]% {mp['total']*100:>7.1f}% {mp['maxdd']*100:>6.1f}%")

# ---- buy-and-hold comparison (same period, always long) ----
print("\n--- BUY-AND-HOLD comparison (full period always-long vs TOM-only) ---")
for t in TICKERS:
    df = per_ticker[t][0]
    bh = float(np.prod(1 + df['ret'].values) - 1)
    tom_eq = float(np.prod(1 + np.array(per_ticker[t][2])) - 1)
    days_total = len(df); days_in = sum(n for (_, _, n) in per_ticker[t][1])
    print(f"  {t}: B&H total {bh*100:>8.1f}% | TOM-only total {tom_eq*100:>8.1f}% | "
          f"time-in-market {days_in/days_total*100:>4.1f}% ({days_in}/{days_total}d)")

# ---- random-window null (does TOM beat a random same-length window?) ----
print("\n--- RANDOM-WINDOW NULL (mean net return of a random ~4d window; p = P(null>=obs)) ---")
for t in TICKERS:
    df = per_ticker[t][0]; nets = per_ticker[t][2]; obs = np.mean(nets)
    null = random_null(df, len(nets), N1 + N2)
    p = float((null >= obs).mean())
    print(f"  {t}: obs mean net {obs*100:>7.3f}% | null mean {null.mean()*100:>7.3f}% "
          f"[{np.percentile(null,2.5)*100:.3f},{np.percentile(null,97.5)*100:.3f}] | p={p:.3f}")

# ---- year-by-year (pooled mean net per year) ----
print("\n--- YEAR-BY-YEAR (pooled mean net/window) ---")
ydf = pd.DataFrame(pooled_nets, columns=['t', 'yr', 'net'])
yy = ydf.groupby('yr')['net'].agg(['mean', 'count'])
pos_years = int((yy['mean'] > 0).sum())
print(f"  positive years: {pos_years}/{len(yy)}")
for yr, row in yy.iterrows():
    print(f"    {yr}: {row['mean']*100:>7.3f}%  (n={int(row['count'])})")

# ---- parameter neighborhood ----
print("\n--- PARAMETER NEIGHBORHOOD (pooled exp/window net, win%, p-vs-random) ---")
for (n1, n2) in [(1, 3), (1, 2), (0, 3), (2, 3), (1, 4), (0, 1), (3, 3)]:
    pn = []
    for t in TICKERS:
        df = load(t)
        pn += [g - COST for (_, g, _) in tom_windows(df, n1, n2)]
    pn = np.array(pn)
    print(f"  N1={n1},N2={n2} ({n1+n2}d): n={len(pn):>4d} exp={pn.mean()*100:>7.3f}% win={ (pn>0).mean()*100:>4.1f}% "
          f"total={ (np.cumprod(1+pn)[-1]-1)*100:>7.1f}%")

print("\nDONE.")
