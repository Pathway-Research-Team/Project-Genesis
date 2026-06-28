"""Research-Lab iteration — VIX-spike contrarian (intermarket / vol-conditioned mean reversion).
Disposable, dated 2026-06-17. Thesis: when the vol proxy VIXY spikes (fear), SPY/QQQ/IWM are oversold and
bounce. External vol signal (VIXY) conditions a long entry. Judge by DOLLARS net 5bp, vs random-entry null
(= does the spike beat a random day's same-N-day forward return = drift), year-by-year, per-ticker,
parameter neighborhood. Honest: VIXY adjusted-close (split-handled), close-to-close, no divs."""
import os, requests, numpy as np, pandas as pd

API = os.environ['POLYGON_API_KEY']
TICKERS = ['SPY', 'QQQ', 'IWM']
CACHE = '/Users/caylanwilcox/code/Project-Genesis/ml/experiments/confluence/.cache'
COST = 0.0005
rng = np.random.default_rng(42)


def fetch_daily(ticker, start='2011-01-03', end='2026-06-16'):
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start}/{end}"
    r = requests.get(url, params={'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API})
    res = r.json().get('results', [])
    df = pd.DataFrame(res)
    df['date'] = pd.to_datetime(df['t'], unit='ms').dt.tz_localize('UTC').dt.tz_convert('America/New_York').dt.normalize()
    df = df.rename(columns={'c': 'Close'}).set_index('date')
    return df[['Close']]


def load_etf(t):
    df = pd.read_parquet(f'{CACHE}/daily_{t}_2004-01-01_2026-06-16.parquet').sort_index()
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    return df[['Close']].rename(columns={'Close': t})


print(f"{'VIX-SPIKE CONTRARIAN (VIXY-conditioned long)':=^90}")
vixy = fetch_daily('VIXY')
print(f"VIXY daily: {vixy.index.min().date()}..{vixy.index.max().date()} n={len(vixy)}")
vixy.index = vixy.index.tz_localize(None)
vixy['vret'] = vixy['Close'].pct_change()

etfs = {t: load_etf(t) for t in TICKERS}


def run(thr, hold):
    """Long each ETF at close of a VIXY-spike day (vret>=thr), hold `hold` days, exit at close. Return per-ticker arrays."""
    out = {}
    for t in TICKERS:
        e = etfs[t].copy()
        e['fwd'] = e[t].shift(-hold) / e[t] - 1.0
        j = e.join(vixy[['vret']], how='inner').dropna(subset=['fwd', 'vret'])
        spike = j['vret'] >= thr
        nets = (j.loc[spike, 'fwd'] - COST).values
        all_fwd = (j['fwd'] - COST).values  # universe for random null
        yrs = j.loc[spike].index.year.values
        out[t] = (nets, all_fwd, yrs)
    return out


def m(nets):
    nets = np.asarray(nets)
    if len(nets) == 0:
        return None
    w = nets[nets > 0]; l = nets[nets < 0]
    pf = w.sum() / abs(l.sum()) if l.sum() != 0 else np.inf
    eq = np.cumprod(1 + nets); dd = (eq / np.maximum.accumulate(eq) - 1).min()
    return dict(n=len(nets), win=(nets > 0).mean(), aw=w.mean() if len(w) else 0, al=l.mean() if len(l) else 0,
                pf=pf, exp=nets.mean(), tot=eq[-1] - 1, dd=dd)


def ci(nets, reps=2000):
    nets = np.asarray(nets); n = len(nets)
    mu = [rng.choice(nets, n, replace=True).mean() for _ in range(reps)]
    return np.percentile(mu, 2.5), np.percentile(mu, 97.5)


def null_p(nets, all_fwd, reps=2000):
    """p = P(random same-count sample of all days has mean >= observed spike mean)."""
    obs = np.mean(nets); n = len(nets)
    mu = [rng.choice(all_fwd, n, replace=True).mean() for _ in range(reps)]
    return float((np.asarray(mu) >= obs).mean()), float(np.mean(all_fwd))


# ---- PRIMARY: thr +10% VIXY day, hold 5 ----
THR, HOLD = 0.10, 5
print(f"\n--- PRIMARY: VIXY day-return >= +{THR*100:.0f}%, hold {HOLD}d, net 5bp ---")
print(f"{'tk':4s} {'n':>4s} {'win%':>6s} {'avgW':>7s} {'avgL':>7s} {'PF':>5s} {'exp':>8s} {'CI95':>20s} {'nullμ':>7s} {'p':>6s}")
res = run(THR, HOLD); pooled = []
for t in TICKERS:
    nets, allf, yrs = res[t]; mm = m(nets); lo, hi = ci(nets); p, nm = null_p(nets, allf)
    pooled += [(t, y, x) for y, x in zip(yrs, nets)]
    print(f"{t:4s} {mm['n']:>4d} {mm['win']*100:>5.1f} {mm['aw']*100:>6.2f}% {mm['al']*100:>6.2f}% {mm['pf']:>5.2f} "
          f"{mm['exp']*100:>7.3f}% [{lo*100:>6.3f},{hi*100:>6.3f}]% {nm*100:>6.3f}% {p:>6.3f}")
alln = [x[2] for x in pooled]; mm = m(alln); lo, hi = ci(alln)
# pooled null: stack all universes
alluniv = np.concatenate([res[t][1] for t in TICKERS]); pp = float((np.asarray([rng.choice(alluniv, len(alln)).mean() for _ in range(2000)]) >= np.mean(alln)).mean())
print(f"{'POOL':4s} {mm['n']:>4d} {mm['win']*100:>5.1f} {mm['aw']*100:>6.2f}% {mm['al']*100:>6.2f}% {mm['pf']:>5.2f} "
      f"{mm['exp']*100:>7.3f}% [{lo*100:>6.3f},{hi*100:>6.3f}]% {np.mean(alluniv)*100:>6.3f}% {pp:>6.3f}")
print(f"  pooled maxDD {mm['dd']*100:.1f}% | pooled total {mm['tot']*100:.1f}%")

# ---- year-by-year (pooled) ----
print("\n--- YEAR-BY-YEAR (pooled mean net/trade) ---")
yd = pd.DataFrame(pooled, columns=['t', 'y', 'net']); yy = yd.groupby('y')['net'].agg(['mean', 'count'])
print(f"  positive years: {int((yy['mean']>0).sum())}/{len(yy)}")
print("  " + "  ".join(f"{int(y)}:{r['mean']*100:+.2f}%(n{int(r['count'])})" for y, r in yy.iterrows()))

# ---- parameter neighborhood ----
print("\n--- PARAMETER NEIGHBORHOOD (pooled exp net, win%, null-p) ---")
for thr in [0.05, 0.08, 0.10, 0.15, 0.20]:
    for hold in [1, 3, 5, 10]:
        r = run(thr, hold); pn = []; un = []
        for t in TICKERS:
            pn += list(r[t][0]); un += list(r[t][1])
        if len(pn) < 20:
            print(f"  thr+{thr*100:>2.0f}% hold{hold:>2d}: n={len(pn):>4d} (too few)"); continue
        pn = np.asarray(pn); un = np.asarray(un)
        p = float((np.asarray([rng.choice(un, len(pn)).mean() for _ in range(1000)]) >= pn.mean()).mean())
        print(f"  thr+{thr*100:>2.0f}% hold{hold:>2d}: n={len(pn):>4d} exp={pn.mean()*100:>7.3f}% win={(pn>0).mean()*100:>4.1f}% null-p={p:.3f}")

print("\nDONE.")
