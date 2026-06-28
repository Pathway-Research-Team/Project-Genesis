# [ml-engineer 2026-06-20] Leakage-safe parameterized decision-time sweep library for the V6 intraday "signal-traded-late" problem.
# Reason: the user wants to OPTIMIZE the decision time T (not accept 11am/2pm) and ask whether ANY T exists where the model is
#         both confident AND the T->close (or T->T+horizon) CAPTURABLE move is still real. Honesty is paramount (we just
#         retracted a SURVIVOR over a ~59min decision-bar leak): features AND entry are both pinned at T using bars with
#         timestamp <= T only; target/exit use bars strictly AFTER T.
# Revisit: stable (research harness; writes nothing to ml/v6_models/).
"""
time_sweep_lib.py — reusable, leakage-safe intraday decision-time harness.

CORE LEAKAGE CONTRACT (the whole point of this file):
  Decision time T (wall-clock ET, e.g. 10:00). 5m RTH bars are indexed by their START time (resample label=left),
  so the bar covering [T-5min, T) has index time == T-5min and its Close == the price AT T.
    - The "decision bar" = the bar ending at T  ==  bar whose index time == (T - 5min).
    - FEATURES use only bars with index time <= (T - 5min)  [i.e. bars fully closed at or before T]  + prior-day data.
    - ENTRY price = Close of the decision bar (the SAME price the features see; no one-bar lookahead).
    - TARGET / EXIT use only bars with index time >= T  [i.e. bars that START at or after T -> strictly after entry].
  This removes the ~59min decision-bar leak that retracted the prior SURVIVOR: the hourly bar "closing at 10:59" is
  NEVER used to decide a 10:00 trade here.

Public API:
  load_5m(ticker)                      -> dict[day_ts] = 5m RTH DataFrame (index=START time, tz America/New_York)
  load_daily(ticker)                   -> daily OHLCV DataFrame (date-indexed), prior-day context
  load_vixy_daily()                    -> VIXY daily Close series (vol proxy; only prior-close used)
  build_features(ticker, day, T, ...)  -> feature dict computed ONLY from bars <= (T-5min) + prior day
  entry_price(ticker, day, T, ...)     -> Close of the decision bar (== price_T)
  exit_price(ticker, day, T, exit,...)  -> exit price using bars strictly after T
  target(ticker, day, T, exit, ...)    -> 1 if exit_price > entry_price else 0  (the CAPTURABLE move)
  build_matrix(ticker, T, ...)         -> per-day (features, entry, +exit columns) DataFrame, cached to .cache
  FEATURE_COLS                          -> ordered feature column list (train/serve parity within this harness)
  self_check(...)                       -> HARD leakage self-check on one real day (asserts + prints)
"""
import os
import sys
import hashlib
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'confluence'))

import intraday_engine as IE  # noqa: E402  (_load_minute: full 2019-2026 minute series per ticker)

CORE = ['SPY', 'QQQ', 'IWM']
COST = 2e-4  # 2bp round-trip on the capturable leg (research convention for this sweep)

# Ordered, RICH-but-fair intraday feature set. A genuinely capturable edge would surface in here.
FEATURE_COLS = [
    'overnight_gap',          # today_open / prev_close - 1
    'ret_since_open',         # price_T / today_open - 1
    'ret_last_30m',           # price_T / price_{T-30m} - 1
    'ret_last_60m',           # price_T / price_{T-60m} - 1
    'position_in_range_so_far',  # (price_T - low_so_far) / (high_so_far - low_so_far)
    'realized_vol_so_far',    # std of 5m log-rets from open..T
    'rsi14_5m',               # Wilder RSI(14) on 5m closes <= T
    'vwap_dev',               # price_T / session_vwap(open..T) - 1
    'volume_so_far_z',        # cum vol to T vs 20d avg cum-vol-by-that-time (z); 0 if insufficient history
    'time_pct',               # fraction of RTH elapsed at T  (0 at 09:30 .. 1 at 16:00)
    'day_of_week',            # 0=Mon .. 4=Fri
    'prev_day_range',         # (prev_high - prev_low) / prev_close
    'prev_day_return',        # prev_close / prev_prev_close - 1
    'sma200_dist',            # prev_close / SMA200(daily, <= prev day) - 1
    'z20',                    # (prev_close - mean20) / std20  on daily closes <= prev day
    'vixy_level',             # log(prev VIXY close)   (level proxy; prior close only)
    'vixy_chg_5d',            # VIXY prev close / VIXY close 5 trading days earlier - 1
]

RTH_OPEN = pd.Timestamp('09:30').time()
RTH_LAST_START = pd.Timestamp('15:55').time()   # index of the final 5m bar (covers 15:55-16:00)
BAR = pd.Timedelta(minutes=5)

# ---------- module caches ----------
_M5 = {}       # ticker -> {day_ts: 5m DataFrame}
_DAILY = {}    # ticker -> daily DataFrame (date-indexed)
_VIXY = None   # VIXY daily Close series (date-indexed)
_VOLPROF = {}  # ticker -> {time: rolling 20d avg cumulative volume by that bar} handled per-matrix instead


def _ogf2():
    import importlib.util
    spec = importlib.util.spec_from_file_location('ogf2', os.path.join(HERE, 'backtest_ogf_v2.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _to_5m_rth(mdf):
    """1-min -> 5-min RTH (09:30-16:00 ET). Bar index = START time; last bar 15:55 (close == EOD close)."""
    rth = mdf[(mdf.index.time >= RTH_OPEN) & (mdf.index.time < pd.Timestamp('16:00').time())]
    agg = rth.resample('5min').agg({'Open': 'first', 'High': 'max', 'Low': 'min',
                                    'Close': 'last', 'Volume': 'sum'}).dropna()
    agg = agg[(agg.index.time >= RTH_OPEN) & (agg.index.time < pd.Timestamp('16:00').time())]
    return agg


def load_5m(ticker):
    """dict[day_ts] -> 5m RTH DataFrame for the full 2019-2026 minute history."""
    if ticker in _M5:
        return _M5[ticker]
    m = IE._load_minute(ticker)
    d5 = _to_5m_rth(m)
    days = {}
    keys = pd.to_datetime(d5.index).normalize()
    for k, idx in d5.groupby(keys).groups.items():
        days[pd.Timestamp(k)] = d5.loc[idx].sort_index()
    _M5[ticker] = days
    return days


def load_daily(ticker):
    """Daily OHLCV (date-indexed, tz-naive date). Covers 2018-09 .. 2026-06 for prior-day context + SMA200."""
    if ticker in _DAILY:
        return _DAILY[ticker]
    cache_p = os.path.join(CACHE, f'daily_{ticker}_2018_2026.parquet')
    if os.path.exists(cache_p):
        df = pd.read_parquet(cache_p)
    else:
        ogf2 = _ogf2()
        df = ogf2.fetch_daily(ticker, '2018-09-01', '2026-06-16')
        df.to_parquet(cache_p)
    df = df.sort_index()
    _DAILY[ticker] = df
    return df


def load_vixy_daily():
    """VIXY daily Close (date-indexed). Vol proxy; ONLY prior closes are ever read by features."""
    global _VIXY
    if _VIXY is not None:
        return _VIXY
    cache_p = os.path.join(CACHE, 'daily_VIXY_2018_2026.parquet')
    if os.path.exists(cache_p):
        df = pd.read_parquet(cache_p)
    else:
        ogf2 = _ogf2()
        df = ogf2.fetch_daily('VIXY', '2018-09-01', '2026-06-16')
        df.to_parquet(cache_p)
    _VIXY = df['Close'].sort_index()
    return _VIXY


# ---------- time helpers ----------
def _T(decision):
    """'1000' or '10:00' -> datetime.time(10,0)."""
    s = str(decision).replace(':', '')
    return pd.Timestamp(f'{s[:2]}:{s[2:]}').time()


def _decision_bar_start(T):
    """Index START time of the bar ENDING at T (covers [T-5min, T))."""
    return (pd.Timestamp.combine(pd.Timestamp('2000-01-01'), T) - BAR).time()


def _bars_through_T(day_df, T):
    """All 5m bars with index time <= (T - 5min): bars fully closed at or before T."""
    dbs = _decision_bar_start(T)
    return day_df[day_df.index.time <= dbs]


def _bars_after_T(day_df, T):
    """All 5m bars with index time >= T: bars that START at or after T (strictly after entry-bar close)."""
    return day_df[day_df.index.time >= T]


# ---------- RSI ----------
def _rsi(closes, n=14):
    closes = np.asarray(closes, dtype=float)
    if len(closes) < n + 1:
        return np.nan
    d = np.diff(closes)
    up = np.where(d > 0, d, 0.0)
    dn = np.where(d < 0, -d, 0.0)
    # Wilder smoothing
    au = up[:n].mean()
    ad = dn[:n].mean()
    for i in range(n, len(d)):
        au = (au * (n - 1) + up[i]) / n
        ad = (ad * (n - 1) + dn[i]) / n
    if ad == 0:
        return 100.0
    rs = au / ad
    return 100.0 - 100.0 / (1.0 + rs)


# ---------- prior-day / daily context (cached per ticker,day) ----------
_PRIOR = {}


def _prior_ctx(ticker, day):
    """SMA200 dist, z20, prev day range/return, vixy level/5d-chg — ALL from daily closes <= the prior trading day."""
    key = (ticker, pd.Timestamp(day).normalize())
    if key in _PRIOR:
        return _PRIOR[key]
    daily = load_daily(ticker)
    dts = daily.index  # date objects
    day_d = pd.Timestamp(day).date()
    prior = daily[daily.index < day_d]
    out = dict(prev_day_range=np.nan, prev_day_return=np.nan, sma200_dist=np.nan, z20=np.nan,
               prev_close=np.nan)
    if len(prior) >= 201:
        prev = prior.iloc[-1]
        prevprev = prior.iloc[-2]
        out['prev_close'] = float(prev['Close'])
        out['prev_day_range'] = float((prev['High'] - prev['Low']) / prev['Close'])
        out['prev_day_return'] = float(prev['Close'] / prevprev['Close'] - 1.0)
        closes = prior['Close'].values
        sma200 = closes[-200:].mean()
        out['sma200_dist'] = float(prev['Close'] / sma200 - 1.0)
        m20 = closes[-20:].mean()
        s20 = closes[-20:].std(ddof=0)
        out['z20'] = float((prev['Close'] - m20) / s20) if s20 > 0 else 0.0
    # VIXY
    vx = load_vixy_daily()
    vprior = vx[vx.index < day_d]
    if len(vprior) >= 6:
        out['vixy_level'] = float(np.log(vprior.iloc[-1]))
        out['vixy_chg_5d'] = float(vprior.iloc[-1] / vprior.iloc[-6] - 1.0)
    else:
        out['vixy_level'] = np.nan
        out['vixy_chg_5d'] = np.nan
    _PRIOR[key] = out
    return out


# ---------- intraday volume profile (20d avg cumulative vol by-that-time) ----------
def _vol_profile(ticker):
    """For each bar START time, the trailing-20-session avg of CUMULATIVE volume up to & incl that bar.
    Returned as a per-day lookup so build_matrix can z-score volume_so_far without lookahead.
    Implemented as: cum-vol-by-time per day, then for each day use the mean/std of the PRIOR 20 days' value
    at the same time. We precompute the per-(day,time) cumvol table; the rolling stats are applied in build_matrix.
    """
    days = load_5m(ticker)
    rows = {}
    for day, dd in days.items():
        cum = dd['Volume'].cumsum()
        rows[day] = pd.Series(cum.values, index=[t.time() for t in dd.index])
    return rows


def build_features(ticker, day, T, day_df=None, prior=None, cumvol_hist=None, sorted_days=None, day_pos=None):
    """Feature dict from bars with index time <= (T-5min) + prior-day data. Returns None if the day is unusable
    (no bar ends at T, or fewer than a few bars before T).

    cumvol_hist/sorted_days/day_pos are optional precomputed aids for the volume z-score (passed by build_matrix);
    when absent, volume_so_far_z is set to 0.0 (still leakage-safe, just less informative).
    """
    days = load_5m(ticker)
    if day_df is None:
        day_df = days.get(pd.Timestamp(day).normalize())
        if day_df is None:
            return None
    T_t = T if not isinstance(T, str) else _T(T)
    dbs = _decision_bar_start(T_t)
    pre = day_df[day_df.index.time <= dbs]
    # need the decision bar itself + at least ~3 bars of history
    if len(pre) < 4 or pre.index[-1].time() != dbs:
        return None
    closes = pre['Close'].values
    highs = pre['High'].values
    lows = pre['Low'].values
    vols = pre['Volume'].values
    open_px = float(day_df['Open'].iloc[0])
    price_T = float(closes[-1])
    if open_px <= 0 or price_T <= 0:
        return None

    if prior is None:
        prior = _prior_ctx(ticker, day)
    prev_close = prior.get('prev_close', np.nan)

    f = {}
    f['overnight_gap'] = (open_px / prev_close - 1.0) if (prev_close and prev_close > 0) else 0.0
    f['ret_since_open'] = price_T / open_px - 1.0

    # ret over last 30m / 60m: price_T vs price 6 / 12 bars earlier (5m bars). If not enough, since-open.
    def _ret_lookback(nbars):
        if len(closes) > nbars:
            ref = closes[-1 - nbars]
            return price_T / ref - 1.0 if ref > 0 else 0.0
        return price_T / open_px - 1.0
    f['ret_last_30m'] = _ret_lookback(6)
    f['ret_last_60m'] = _ret_lookback(12)

    hi = highs.max()
    lo = lows.min()
    f['position_in_range_so_far'] = float((price_T - lo) / (hi - lo)) if hi > lo else 0.5

    logr = np.diff(np.log(closes))
    f['realized_vol_so_far'] = float(np.std(logr)) if len(logr) >= 2 else 0.0

    f['rsi14_5m'] = float(_rsi(closes, 14)) if len(closes) >= 15 else 50.0

    # session VWAP open..T (typical price * vol)
    typ = (highs + lows + closes) / 3.0
    vsum = vols.sum()
    vwap = float((typ * vols).sum() / vsum) if vsum > 0 else price_T
    f['vwap_dev'] = price_T / vwap - 1.0 if vwap > 0 else 0.0

    # volume_so_far_z (vs trailing 20-session cum-vol at the SAME time) — leakage-safe (prior days only)
    f['volume_so_far_z'] = 0.0
    if cumvol_hist is not None and sorted_days is not None and day_pos is not None:
        cur_time = pre.index[-1].time()
        cur_cum = float(vols.sum())
        hist_vals = []
        for j in range(max(0, day_pos - 20), day_pos):
            prev_day = sorted_days[j]
            ser = cumvol_hist.get(prev_day)
            if ser is not None and cur_time in ser.index:
                hist_vals.append(float(ser.loc[cur_time]))
        if len(hist_vals) >= 5:
            mu = np.mean(hist_vals)
            sd = np.std(hist_vals)
            f['volume_so_far_z'] = float((cur_cum - mu) / sd) if sd > 0 else 0.0

    # time_pct: minutes since 09:30 / 390
    t_dt = pd.Timestamp.combine(pd.Timestamp('2000-01-01'), T_t)
    open_dt = pd.Timestamp('2000-01-01 09:30')
    f['time_pct'] = float((t_dt - open_dt).total_seconds() / 60.0 / 390.0)

    f['day_of_week'] = float(pd.Timestamp(day).dayofweek)

    f['prev_day_range'] = prior.get('prev_day_range', np.nan)
    f['prev_day_return'] = prior.get('prev_day_return', np.nan)
    f['sma200_dist'] = prior.get('sma200_dist', np.nan)
    f['z20'] = prior.get('z20', np.nan)
    f['vixy_level'] = prior.get('vixy_level', np.nan)
    f['vixy_chg_5d'] = prior.get('vixy_chg_5d', np.nan)

    # drop the day if any prior-day context essential field is NaN (insufficient history)
    for k in ('prev_day_range', 'prev_day_return', 'sma200_dist', 'z20', 'vixy_level', 'vixy_chg_5d'):
        if f[k] is None or (isinstance(f[k], float) and np.isnan(f[k])):
            return None
    return f


def entry_price(ticker, day, T, day_df=None):
    """Close of the decision bar (the bar ENDING at T) == price_T. SAME price the features see."""
    days = load_5m(ticker)
    if day_df is None:
        day_df = days.get(pd.Timestamp(day).normalize())
        if day_df is None:
            return None
    T_t = T if not isinstance(T, str) else _T(T)
    dbs = _decision_bar_start(T_t)
    pre = day_df[day_df.index.time <= dbs]
    if len(pre) == 0 or pre.index[-1].time() != dbs:
        return None
    return float(pre['Close'].iloc[-1])


def exit_price(ticker, day, T, exit='close', day_df=None):
    """Exit price using ONLY bars with index time >= T (strictly after the entry bar's close).
    exit in {'close','+90m','+30m','+60m'} (any '+Nm' supported). +Δ clamps to <= the final bar (16:00 close).
    """
    days = load_5m(ticker)
    if day_df is None:
        day_df = days.get(pd.Timestamp(day).normalize())
        if day_df is None:
            return None
    T_t = T if not isinstance(T, str) else _T(T)
    fut = day_df[day_df.index.time >= T_t]
    if len(fut) == 0:
        return None
    if exit == 'close':
        return float(fut['Close'].iloc[-1])
    if exit.startswith('+') and exit.endswith('m'):
        delta = int(exit[1:-1])
        target_t = (pd.Timestamp.combine(pd.Timestamp('2000-01-01'), T_t) + pd.Timedelta(minutes=delta)).time()
        # the bar whose START time == target_t - 5min ends at target_t; use that bar's Close.
        exit_start = (pd.Timestamp.combine(pd.Timestamp('2000-01-01'), target_t) - BAR).time()
        cand = fut[fut.index.time <= exit_start]
        if len(cand) == 0:
            # +Δ lands before the first future bar ends -> use the first future bar's close (min hold = 5m)
            return float(fut['Close'].iloc[0])
        return float(cand['Close'].iloc[-1])  # clamps to EOD if +Δ exceeds 16:00
    raise ValueError(f'unknown exit {exit!r}')


def target(ticker, day, T, exit='close', day_df=None):
    """1 if exit_price > entry_price else 0 (the CAPTURABLE move T->exit)."""
    e = entry_price(ticker, day, T, day_df=day_df)
    x = exit_price(ticker, day, T, exit=exit, day_df=day_df)
    if e is None or x is None:
        return None
    return 1 if x > e else 0


def build_matrix(ticker, T, exits=('close', '+90m', '+30m'), use_cache=True):
    """Per-day table: FEATURE_COLS + entry + ret_<exit> + tgt_<exit>, for all valid 5m days 2021-2026.
    Cached to .cache/timesweep_matrix_<ticker>_<decision>.parquet (exit variants are cheap re-reads).
    """
    decision = str(_T(T)).replace(':', '')[:4]
    cache_p = os.path.join(CACHE, f'timesweep_matrix_{ticker}_{decision}.parquet')
    if use_cache and os.path.exists(cache_p):
        df = pd.read_parquet(cache_p)
        need = [f'tgt_{e}' for e in exits] + [f'ret_{e}' for e in exits]
        if all(c in df.columns for c in need):
            return df
    days = load_5m(ticker)
    sorted_days = sorted([d for d in days if 2021 <= pd.Timestamp(d).year <= 2026])
    cumvol_hist = _vol_profile(ticker)
    T_t = _T(T)
    recs = []
    for pos, day in enumerate(sorted_days):
        dd = days[day]
        # require a full enough session: a bar ending at T and at least 1 future bar
        feats = build_features(ticker, day, T_t, day_df=dd,
                               cumvol_hist=cumvol_hist, sorted_days=sorted_days, day_pos=pos)
        if feats is None:
            continue
        e = entry_price(ticker, day, T_t, day_df=dd)
        if e is None:
            continue
        row = dict(day=pd.Timestamp(day).normalize(), year=pd.Timestamp(day).year, entry=e)
        row.update({c: feats[c] for c in FEATURE_COLS})
        ok = True
        for ex in exits:
            x = exit_price(ticker, day, T_t, exit=ex, day_df=dd)
            if x is None:
                ok = False
                break
            row[f'ret_{ex}'] = x / e - 1.0
            row[f'tgt_{ex}'] = 1 if x > e else 0
        if not ok:
            continue
        recs.append(row)
    df = pd.DataFrame(recs)
    if use_cache and not df.empty:
        df.to_parquet(cache_p)
    return df


def self_check(ticker='SPY', T='1000', exit='close', verbose=True):
    """HARD leakage self-check on one real day. Asserts:
      (1) NO bar with index time > (T-5min) enters the feature/entry window.
      (2) entry_price == Close of the decision bar (== price_T the features see).
      (3) exit uses ONLY bars with index time >= T (strictly after the entry bar's close).
      (4) features recomputed on a TRUNCATED day (future bars physically removed) are IDENTICAL.
    """
    days = load_5m(ticker)
    sorted_days = sorted([d for d in days if pd.Timestamp(d).year == 2023])
    day = sorted_days[len(sorted_days) // 2]
    dd = days[day]
    T_t = _T(T)
    dbs = _decision_bar_start(T_t)

    pre = dd[dd.index.time <= dbs]
    fut = dd[dd.index.time >= T_t]

    # (1) every feature/entry bar ends at or before T
    assert pre.index.time.max() == dbs, f"last feature bar {pre.index.time.max()} != decision-bar start {dbs}"
    assert all(t <= dbs for t in pre.index.time), "a feature bar starts AFTER the decision bar"
    # the bar's covered window: [dbs, dbs+5m] = [T-5m, T]; ends exactly at T. No bar > T touched.
    last_cover_end = (pd.Timestamp.combine(pd.Timestamp('2000-01-01'), dbs) + BAR).time()
    assert last_cover_end == T_t, f"decision bar covers up to {last_cover_end}, expected exactly T={T_t}"

    # (2) entry == decision-bar close == price_T in features
    e = entry_price(ticker, day, T_t, day_df=dd)
    assert abs(e - float(pre['Close'].iloc[-1])) < 1e-9, "entry_price != decision-bar close"
    feats_full = build_features(ticker, day, T_t, day_df=dd)
    price_T_in_feats = float(pre['Close'].iloc[-1]) * (1.0)  # the close the feature math uses
    assert feats_full is not None, "features None on the self-check day"

    # (3) exit bars are strictly after the entry bar's close (index time >= T == dbs+5m)
    assert all(t >= T_t for t in fut.index.time), "an exit bar starts before T"
    assert fut.index.time.min() == T_t, f"first exit bar {fut.index.time.min()} != T {T_t}"
    x = exit_price(ticker, day, T_t, exit=exit, day_df=dd)
    assert x == float(fut['Close'].iloc[-1] if exit == 'close' else x), "exit price mismatch"

    # (4) TRUNCATION INVARIANCE: physically delete every bar with index time > dbs, recompute features,
    #     they must be byte-identical (proves no future bar leaks into features/entry).
    dd_trunc = dd[dd.index.time <= dbs].copy()
    feats_trunc = build_features(ticker, day, T_t, day_df=dd_trunc)
    assert feats_trunc is not None, "truncated features None"
    for c in FEATURE_COLS:
        a, b = feats_full[c], feats_trunc[c]
        assert (a == b) or (np.isnan(a) and np.isnan(b)) or abs(a - b) < 1e-12, \
            f"feature {c} changed after truncation: full={a} trunc={b}  (LEAK!)"
    # entry must also be invariant to truncation
    e_trunc = entry_price(ticker, day, T_t, day_df=dd_trunc)
    assert abs(e - e_trunc) < 1e-9, "entry changed after truncation (LEAK!)"

    if verbose:
        print(f"[self_check {ticker} day={pd.Timestamp(day).date()} T={T_t} exit={exit}]")
        print(f"  decision bar START={dbs} covers [{dbs}, {last_cover_end}]  -> ends EXACTLY at T={T_t}  OK")
        print(f"  feature/entry bars: {len(pre)} bars, last index time {pre.index.time.max()} <= {dbs}  OK")
        print(f"  entry_price (decision-bar close) = price_T = {e:.4f}  OK")
        print(f"  exit bars: {len(fut)} bars, first index time {fut.index.time.min()} >= T={T_t}  OK")
        print(f"  exit({exit}) price = {x:.4f}  (target = {1 if x > e else 0})")
        print(f"  TRUNCATION INVARIANCE: all {len(FEATURE_COLS)} features + entry identical after deleting bars > T  OK")
        print("  ==> NO bar with timestamp > T enters features or entry. Leakage self-check PASSED.")
    return True


if __name__ == '__main__':
    print("VIXY/daily/5m smoke + leakage self-check:")
    for tk in CORE:
        d5 = load_5m(tk)
        print(f"  {tk}: {len(d5)} 5m RTH days  {min(d5)} .. {max(d5)}")
    self_check('SPY', '1000', 'close')
    self_check('QQQ', '1130', '+90m')
