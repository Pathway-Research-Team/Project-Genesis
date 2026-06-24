# [ml-engineer 2026-06-20] Leakage-safe DAILY dip-in-uptrend backtest harness (lib).
# Reason: re-verify MEMORY claim (~+0.8%/trade real entry edge vs 88% bracket illusion) under HONEST
#         D+1-open entry, DOLLARS not win-rate, B&H risk-adjusted benchmark, random-uptrend-day null.
# Revisit: stable; data cache is offline (Polygon adjusted daily aggregates, earliest 2003-09-10 on plan).
"""
Daily dip-in-uptrend harness — LIBRARY.

Signal on the CLOSE of day D (uses ONLY closes <= D):
    uptrend = Close_D > SMA200_D
    dip     = z20_D = (Close_D - SMA20_D) / STD20_D < z_thresh   (default -2)

LEAKAGE RULE: you only KNOW Close_D at the close of D. You cannot trade D's close as if you
had a time machine. The HONEST entry is the NEXT bar's OPEN (D+1 open). We also support
entry='D_close' purely for comparison (it captures overnight drift D-close->D+1-open and is
therefore optimistic / not realizable as stated).

Exit after hold_days trading days, at the OPEN (honest) or 'close'.

Per-trade net return = (exit_px / entry_px - 1) - cost   (cost = full round trip).

Two views:
  (a) all-signals per-trade table (overlaps allowed) -> expectancy / distribution stats
  (b) single-position equity curve (one trade at a time, cash when flat) + always-invested B&H
      equity over the SAME calendar span -> risk-adjusted dollars (CAGR/Sharpe/maxDD/exposure).

Random-uptrend-day null: same #entries PER YEAR drawn from all uptrend days (Close>SMA200) that
year, SAME entry/exit mechanics. Isolates dip-TIMING from generic uptrend drift.
"""
import os, sys, json, time, glob, urllib.request
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
os.makedirs(CACHE, exist_ok=True)

TRADING_DAYS = 252.0


# --------------------------------------------------------------------------------------
# DATA: Polygon adjusted daily aggregates (split/dividend back-adjusted). Cached offline.
# --------------------------------------------------------------------------------------
def fetch_daily(tk, frm='2003-01-01', to='2026-06-19'):
    api = os.environ.get('POLYGON_API_KEY')
    if not api:
        raise RuntimeError("POLYGON_API_KEY not in environment (no hardcoded fallback by policy).")
    url = (f"https://api.polygon.io/v2/aggs/ticker/{tk}/range/1/day/{frm}/{to}"
           f"?adjusted=true&sort=asc&limit=50000&apiKey={api}")
    with urllib.request.urlopen(url, timeout=90) as r:
        j = json.loads(r.read().decode())
    res = j.get('results', [])
    if not res:
        raise RuntimeError(f"Polygon returned no daily bars for {tk} {frm}..{to} (status={j.get('status')})")
    df = pd.DataFrame(res)
    df['datetime'] = pd.to_datetime(df['t'], unit='ms')
    df = (df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
            .set_index('datetime')[['Open', 'High', 'Low', 'Close', 'Volume']]
            .sort_index())
    df.index = df.index.normalize()
    return df


def trim_contiguous(df, max_gap_days=40):
    """Drop everything before the LAST suspicious calendar gap (>max_gap_days).
    QQQ has a multi-year hole (QQQQ->QQQ migration ~Dec2004); without this it injects a phantom +42% bar.
    SPY/IWM are clean and untouched."""
    dt = pd.to_datetime(df.index)
    gaps = dt.to_series().diff().dt.days
    big = gaps[gaps > max_gap_days]
    if len(big):
        cut = big.index[-1]
        df = df[df.index >= cut]
    return df


def load_daily(tk, frm='2003-01-01', to='2026-06-19', use_cache=True):
    """Load cached adjusted daily bars (preferred: the dipdaily_ cache we build); else fetch & cache.
    Returns contiguity-trimmed OHLCV indexed by normalized date."""
    cpath = os.path.join(CACHE, f"dipdaily_bars_{tk}.parquet")
    if use_cache and os.path.exists(cpath):
        df = pd.read_parquet(cpath)
    else:
        df = fetch_daily(tk, frm, to)
        try:
            df.to_parquet(cpath)
        except Exception as e:
            print(f"  (cache write skipped for {tk}: {e})", flush=True)
        time.sleep(1)
    df = df[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()
    df = df[~df.index.duplicated(keep='first')]
    return trim_contiguous(df)


# --------------------------------------------------------------------------------------
# INDICATORS: all trailing, closes <= D only. No shift(-k), no centering.
# --------------------------------------------------------------------------------------
def compute_signal_frame(df, z_thresh=-2.0, sma_window=200, z_window=20):
    """Attach SMA(z_window), STD(z_window), z, SMA(sma_window) and the boolean signal.
    z_D = (Close_D - SMA_z_D) / STD_z_D ; signal_D = (Close_D > SMA_long_D) and (z_D < z_thresh).
    Everything at row D uses ONLY closes with index <= D (pandas rolling is trailing)."""
    out = df.copy()
    c = out['Close']
    out['sma_z'] = c.rolling(z_window).mean()
    out['std_z'] = c.rolling(z_window).std(ddof=0)
    out['z'] = (c - out['sma_z']) / out['std_z']
    out['sma_long'] = c.rolling(sma_window).mean()
    out['uptrend'] = c > out['sma_long']
    out['dip'] = out['z'] < z_thresh
    out['signal'] = out['uptrend'] & out['dip']
    # uptrend-eligible (for the null pool): valid long-MA and finite z, in uptrend
    out['uptrend_eligible'] = out['uptrend'] & out['sma_long'].notna() & out['z'].notna()
    return out


# --------------------------------------------------------------------------------------
# ENTRY/EXIT mechanics. entry in {'D1_open','D_close'}; exit in {'open','close'}.
# --------------------------------------------------------------------------------------
def _entry_price_idx(entry):
    """Returns (offset, field) for the ENTRY relative to signal row D.
    'D1_open' -> (1,'Open')  honest: trade the OPEN of the bar AFTER the close that fired the signal.
    'D_close' -> (0,'Close') optimistic comparison: assumes you trade AT D's close (not realizable)."""
    if entry == 'D1_open':
        return 1, 'Open'
    if entry == 'D_close':
        return 0, 'Close'
    raise ValueError(f"bad entry {entry!r}")


def _exit_price_offset(entry_off, hold_days, exit_kind):
    """Exit bar index offset from signal row D and which field.
    Exit 'open'  -> open of (entry_bar + hold_days).
    Exit 'close' -> close of (entry_bar + hold_days - 1)  (hold_days bars held, exit on last held bar's close).
    We anchor holding-period in TRADING DAYS from the ENTRY bar."""
    if exit_kind == 'open':
        return entry_off + hold_days, 'Open'
    if exit_kind == 'close':
        return entry_off + hold_days - 1, 'Close'
    raise ValueError(f"bad exit {exit_kind!r}")


def trade_returns_at(sf, idxs, hold_days, entry, exit_kind, cost):
    """Vectorized per-trade net return for a set of SIGNAL row positions `idxs`.
    Returns dict arrays: entry_pos, exit_pos, entry_px, exit_px, ret_net, entry_date, exit_date.
    Skips any trade whose exit bar would run past the data."""
    O = sf['Open'].values
    C = sf['Close'].values
    n = len(sf)
    e_off, e_field = _entry_price_idx(entry)
    x_off, x_field = _exit_price_offset(e_off, hold_days, exit_kind)
    e_arr = O if e_field == 'Open' else C
    x_arr = O if x_field == 'Open' else C
    rows = []
    for t in idxs:
        ep = t + e_off
        xp = t + x_off
        if ep >= n or xp >= n or xp <= ep:
            continue
        entry_px = e_arr[ep]
        exit_px = x_arr[xp]
        if not (entry_px > 0 and exit_px > 0):
            continue
        rows.append((t, ep, xp, entry_px, exit_px, (exit_px / entry_px - 1.0) - cost))
    if not rows:
        return None
    arr = np.array(rows, dtype=float)
    dates = sf.index.values
    return {
        'sig_pos': arr[:, 0].astype(int),
        'entry_pos': arr[:, 1].astype(int),
        'exit_pos': arr[:, 2].astype(int),
        'entry_px': arr[:, 3],
        'exit_px': arr[:, 4],
        'ret_net': arr[:, 5],
        'entry_date': dates[arr[:, 1].astype(int)],
        'exit_date': dates[arr[:, 2].astype(int)],
        'sig_date': dates[arr[:, 0].astype(int)],
    }


# --------------------------------------------------------------------------------------
# (a) ALL-SIGNALS per-trade table (overlaps allowed)
# --------------------------------------------------------------------------------------
def all_signal_trades(sf, hold_days, entry, exit_kind, cost):
    idxs = np.where(sf['signal'].values)[0]
    return trade_returns_at(sf, idxs, hold_days, entry, exit_kind, cost)


# --------------------------------------------------------------------------------------
# (b) SINGLE-POSITION equity curve (one trade at a time; cash when flat) + B&H curve
# --------------------------------------------------------------------------------------
def single_position_curve(sf, hold_days, entry, exit_kind, cost):
    """Walk dates left->right. When a signal fires and we are FLAT, take the trade (entry at the
    configured bar, exit hold_days later). While in the trade, ignore new signals (one position at a
    time). Returns a daily strategy equity series (cash earns 0) and a list of taken trades."""
    O = sf['Open'].values
    C = sf['Close'].values
    sig = sf['signal'].values
    dates = sf.index
    n = len(sf)
    e_off, e_field = _entry_price_idx(entry)
    x_off, x_field = _exit_price_offset(e_off, hold_days, exit_kind)
    e_arr = O if e_field == 'Open' else C
    x_arr = O if x_field == 'Open' else C

    equity = np.ones(n)             # strategy equity, marked daily on Close
    in_pos = False
    entry_idx = exit_idx = -1
    entry_px = 0.0
    cur = 1.0
    taken = []
    i = 0
    while i < n:
        if not in_pos and sig[i]:
            ep = i + e_off
            xp = i + x_off
            if ep < n and xp < n and xp > ep and e_arr[ep] > 0 and x_arr[xp] > 0:
                in_pos = True
                entry_idx, exit_idx = ep, xp
                entry_px = e_arr[ep]
        # mark equity for today (i): if holding and we are at/after entry bar, mark to today's close
        if in_pos and i >= entry_idx:
            if i < exit_idx:
                equity[i] = cur * (C[i] / entry_px)
            else:  # i == exit_idx: realize at exit price, apply round-trip cost once
                ret = (x_arr[exit_idx] / entry_px - 1.0) - cost
                cur = cur * (1.0 + ret)
                equity[i] = cur
                taken.append({
                    'entry_date': str(pd.Timestamp(dates[entry_idx]).date()),
                    'exit_date': str(pd.Timestamp(dates[exit_idx]).date()),
                    'entry_px': float(entry_px), 'exit_px': float(x_arr[exit_idx]),
                    'ret_net': float(ret),
                })
                in_pos = False
        else:
            equity[i] = cur
        i += 1
    # exposure: days where a position was open (entry_idx..exit_idx inclusive of marks)
    exposed = np.zeros(n, dtype=bool)
    for tr in taken:
        e = dates.get_loc(pd.Timestamp(tr['entry_date']))
        x = dates.get_loc(pd.Timestamp(tr['exit_date']))
        exposed[e:x + 1] = True
    strat = pd.Series(equity, index=dates)
    return strat, taken, exposed


def buy_hold_curve(sf, cost=0.0):
    """Always-invested B&H on Close, normalized to 1 at the first bar, one-time entry cost optional."""
    c = sf['Close'].values
    eq = c / c[0]
    if cost:
        eq = eq * (1.0 - cost)
    return pd.Series(eq, index=sf.index)


# --------------------------------------------------------------------------------------
# Equity-curve metrics
# --------------------------------------------------------------------------------------
def curve_metrics(equity, exposed_mask=None):
    """equity: pd.Series of equity marked daily. Returns CAGR, ann Sharpe (daily rets, all days),
    max drawdown, total return, time-in-market %, return-per-day-exposed."""
    eq = equity.values.astype(float)
    dates = pd.to_datetime(equity.index)
    n = len(eq)
    years = max((dates[-1] - dates[0]).days / 365.25, 1e-9)
    total_ret = eq[-1] / eq[0] - 1.0
    cagr = (eq[-1] / eq[0]) ** (1.0 / years) - 1.0 if eq[-1] > 0 else float('nan')
    dr = np.diff(eq) / eq[:-1]
    sd = np.std(dr, ddof=1) if len(dr) > 1 else 0.0
    sharpe = (np.mean(dr) / sd * np.sqrt(TRADING_DAYS)) if sd > 0 else float('nan')
    run_max = np.maximum.accumulate(eq)
    dd = eq / run_max - 1.0
    max_dd = float(dd.min())
    if exposed_mask is not None:
        n_exp = int(exposed_mask.sum())
        tim = n_exp / n
        rpde = (total_ret / n_exp) if n_exp > 0 else float('nan')
    else:
        n_exp = n
        tim = 1.0
        rpde = total_ret / n
    return {
        'cagr': float(cagr), 'sharpe': float(sharpe), 'max_drawdown': max_dd,
        'total_return': float(total_ret), 'time_in_market_pct': float(tim),
        'days_exposed': n_exp, 'days_total': n,
        'return_per_day_exposed': float(rpde),
    }


# --------------------------------------------------------------------------------------
# Random-uptrend-day null: same #entries PER YEAR, drawn from uptrend-eligible days that year.
# --------------------------------------------------------------------------------------
def random_uptrend_null(sf, sig_positions, hold_days, entry, exit_kind, cost,
                        n_draws=5000, seed=20260620):
    """Observed = dip entries (per-trade net, same mechanics). Null = same per-year count drawn from
    all uptrend-eligible days that year. Returns observed mean/win + null distribution + p-values."""
    rng = np.random.default_rng(seed)
    years = pd.to_datetime(sf.index).year.values
    elig = sf['uptrend_eligible'].values
    # precompute net return for EVERY eligible position once (so null draws are cheap)
    e_off, _ = _entry_price_idx(entry)
    x_off, _ = _exit_price_offset(e_off, hold_days, exit_kind)
    O = sf['Open'].values; C = sf['Close'].values; n = len(sf)
    e_arr = O if entry == 'D1_open' else C
    x_arr = O if exit_kind == 'open' else C
    full_ret = np.full(n, np.nan)
    for t in range(n):
        ep = t + e_off; xp = t + x_off
        if ep < n and xp < n and xp > ep and e_arr[ep] > 0 and x_arr[xp] > 0:
            full_ret[t] = (x_arr[xp] / e_arr[ep] - 1.0) - cost
    # observed (dip) net rets
    obs = full_ret[sig_positions]
    obs = obs[~np.isnan(obs)]
    obs_mean = float(np.mean(obs)); obs_win = float(np.mean(obs > 0)); obs_n = len(obs)
    # per-year pools of eligible-and-tradeable positions, and per-year dip counts
    sig_years = years[sig_positions]
    pools = []
    for y in np.unique(sig_years):
        k = int(np.sum(sig_years == y))
        pool_pos = np.where(elig & (years == y) & ~np.isnan(full_ret))[0]
        pool_ret = full_ret[pool_pos]
        pools.append((pool_ret, k))
    null_mean = np.empty(n_draws); null_win = np.empty(n_draws)
    for r in range(n_draws):
        draws = []
        for pool_ret, k in pools:
            if len(pool_ret) == 0 or k == 0:
                continue
            draws.append(rng.choice(pool_ret, size=k, replace=len(pool_ret) < k))
        if not draws:
            null_mean[r] = np.nan; null_win[r] = np.nan; continue
        agg = np.concatenate(draws)
        null_mean[r] = np.mean(agg); null_win[r] = np.mean(agg > 0)
    p_mean = (np.sum(null_mean >= obs_mean) + 1) / (n_draws + 1)
    p_win = (np.sum(null_win >= obs_win) + 1) / (n_draws + 1)
    return {
        'obs_n': obs_n, 'obs_mean_ret': obs_mean, 'obs_win_pct': obs_win,
        'null_mean_ret_mean': float(np.nanmean(null_mean)),
        'null_mean_ret_p97_5': float(np.nanpercentile(null_mean, 97.5)),
        'null_win_mean': float(np.nanmean(null_win)),
        'null_win_p97_5': float(np.nanpercentile(null_win, 97.5)),
        'p_mean_ge_obs': float(p_mean), 'p_win_ge_obs': float(p_win),
    }


# --------------------------------------------------------------------------------------
# Per-year mean of a per-trade table
# --------------------------------------------------------------------------------------
def per_year_mean(trades):
    if trades is None:
        return {}
    yrs = pd.to_datetime(trades['entry_date']).year
    df = pd.DataFrame({'y': yrs, 'r': trades['ret_net']})
    g = df.groupby('y')['r'].agg(['mean', 'count'])
    return {int(y): {'mean_ret': float(row['mean']), 'n': int(row['count'])}
            for y, row in g.iterrows()}


# --------------------------------------------------------------------------------------
# LEAKAGE SELF-CHECK (printed on real dates)
# --------------------------------------------------------------------------------------
def leakage_selfcheck(sf, hold_days, entry, exit_kind, cost, n_examples=3):
    """Prove on real rows: (1) z_D / sma_long_D recomputed from closes<=D match the stored values
    (no future bars touched); (2) entry bar is strictly AFTER the signal close for D1_open; (3) exit
    bar is hold_days after entry."""
    print("  LEAKAGE SELF-CHECK (recompute signal from closes<=D; show entry is D+1):")
    sig_pos = np.where(sf['signal'].values)[0]
    if len(sig_pos) == 0:
        print("    (no signals to check)"); return
    closes = sf['Close'].values
    z_window = 20
    # recompute z at a few signal rows using ONLY closes[:D+1]
    picks = sig_pos[np.linspace(0, len(sig_pos) - 1, min(n_examples, len(sig_pos))).astype(int)]
    e_off, _ = _entry_price_idx(entry)
    x_off, _ = _exit_price_offset(e_off, hold_days, exit_kind)
    for D in picks:
        win = closes[D - z_window + 1: D + 1]      # closes <= D only
        z_manual = (closes[D] - win.mean()) / win.std(ddof=0)
        z_stored = sf['z'].values[D]
        long_win = closes[max(0, D - 199): D + 1]
        sma200_manual = long_win.mean()
        d_date = pd.Timestamp(sf.index[D]).date()
        e_date = pd.Timestamp(sf.index[D + e_off]).date() if D + e_off < len(sf) else None
        x_date = pd.Timestamp(sf.index[D + x_off]).date() if D + x_off < len(sf) else None
        ok = abs(z_manual - z_stored) < 1e-9
        print(f"    D={d_date}: z(stored)={z_stored:+.3f} z(recomp from closes<=D)={z_manual:+.3f} "
              f"match={ok} | sma200(recomp)={sma200_manual:.2f} Close_D={closes[D]:.2f}>sma200? "
              f"{closes[D] > sma200_manual} | entry={entry}@{e_date} exit={exit_kind}@{x_date} "
              f"(entry strictly after D-close: {D + e_off > D})")
    print(f"    => signal uses ONLY closes<=D; honest entry ({entry}) is the bar at offset +{e_off} "
          f"from D; exit at offset +{x_off}. No future bar feeds the signal.")
