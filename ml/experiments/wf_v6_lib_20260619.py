# [ml-engineer 2026-06-19] Walk-forward V6 intraday durability + opening-range A/B — shared lib.
# Reason: DECISIVE VALIDATION job. Builds hourly/daily bars (minute-resample for 2019-2026,
#   Polygon native fetch for pre-2019 tail, both disk-cached), reproduces train_time_split.py
#   create_features EXACTLY, plus an optional leakage-safe opening-range (9:30-10:00) feature
#   block computed from MINUTE data. VALIDATION ONLY — no promotion, no serving/live writes.
# Revisit: throwaway; delete after the durability verdict is logged.

import os
import glob
import pickle
import warnings
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import requests

warnings.filterwarnings('ignore')

API = os.environ['POLYGON_API_KEY']  # required from env — never hardcode
HERE = os.path.dirname(__file__)
MINCACHE = os.path.join(HERE, '.cache')                 # existing minute parquet cache
HDCACHE = os.path.join(HERE, '.cache', 'wf_hd_20260619')  # hourly/daily cache for THIS job
os.makedirs(HDCACHE, exist_ok=True)


# ---------------------------------------------------------------------------
# Polygon fetch (with retry) — used only for the pre-2019 training tail and daily bars
# ---------------------------------------------------------------------------
def _get_with_retry(url, params, retries=4, timeout=60):
    import time
    last = None
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, timeout=timeout)
            if r.status_code == 429:
                time.sleep(15)
                continue
            return r
        except requests.RequestException as e:
            last = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Polygon fetch failed after {retries}: {url} ({last})")


def _fetch_agg(ticker, tf, start, end):
    """Fetch native Polygon aggregates (chunked for hourly)."""
    all_data = []
    cur = pd.to_datetime(start)
    end_ts = pd.to_datetime(end)
    step = 60 if tf == 'hour' else 3650
    while cur < end_ts:
        chunk_end = min(cur + timedelta(days=step), end_ts)
        url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/{tf}/{cur.strftime('%Y-%m-%d')}/{chunk_end.strftime('%Y-%m-%d')}"
        params = {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API}
        data = _get_with_retry(url, params).json()
        if 'results' in data:
            all_data.extend(data['results'])
        cur = chunk_end + timedelta(days=1)
    if not all_data:
        return pd.DataFrame()
    df = pd.DataFrame(all_data).drop_duplicates(subset='t')
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    if tf == 'hour':
        df['datetime'] = pd.to_datetime(df['t'], unit='ms')
        df = df.set_index('datetime')
        df.index = df.index.tz_localize('UTC').tz_convert('America/New_York')
        return df[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()
    else:
        df['date'] = pd.to_datetime(df['t'], unit='ms').dt.date
        df = df.set_index('date')
        return df[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()


# ---------------------------------------------------------------------------
# Minute cache loading + resampling to hourly (byte-identical to native hourly)
# ---------------------------------------------------------------------------
def load_minute(ticker, start, end):
    """Load minute bars from the existing cache, spanning [start, end] inclusive.

    Uses the consolidated files where available (QQQ/IWM), per-year for SPY.
    """
    start = pd.Timestamp(start).tz_localize('America/New_York')
    end = pd.Timestamp(end).tz_localize('America/New_York') + pd.Timedelta(days=1)
    files = sorted(glob.glob(os.path.join(MINCACHE, f'min_{ticker}_*.parquet')))
    frames = []
    for f in files:
        try:
            df = pd.read_parquet(f)
        except Exception:
            continue
        # quick span filter from filename is unreliable; just load + concat + dedup
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    m = pd.concat(frames)
    m = m[~m.index.duplicated(keep='first')].sort_index()
    m = m[(m.index >= start) & (m.index < end)]
    return m


def minute_to_hourly(m):
    """Resample minute -> hourly with label=left, closed=left (matches Polygon native)."""
    if m.empty:
        return pd.DataFrame()
    res = m.resample('1h', label='left', closed='left').agg(
        {'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'}
    ).dropna(subset=['Open'])
    return res


def minute_to_daily(m):
    """Resample minute -> RTH daily bar (9:30-16:00). Open=9:30 open, Close=16:00 close.

    Used ONLY as a fallback if Polygon daily is unavailable for the year. Polygon daily
    is preferred (training used Polygon daily). RTH window matches daily bar semantics.
    """
    if m.empty:
        return pd.DataFrame()
    rth = m[(m.index.time >= pd.Timestamp('09:30').time()) & (m.index.time < pd.Timestamp('16:00').time())]
    g = rth.groupby(rth.index.date).agg(
        {'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last', 'Volume': 'sum'}
    )
    g.index.name = 'date'
    return g


# ---------------------------------------------------------------------------
# Cached hourly / daily assembly for the full walk-forward window
# ---------------------------------------------------------------------------
def get_daily(ticker, start, end):
    key = os.path.join(HDCACHE, f'daily_{ticker}_{start}_{end}.parquet')
    if os.path.exists(key):
        return pd.read_parquet(key)
    df = _fetch_agg(ticker, 'day', start, end)
    if not df.empty:
        df.to_parquet(key)
    return df


def get_hourly(ticker, start, end):
    """Hourly bars across [start, end]. Minute-resample where minute cache exists
    (>=2019-06 for all tickers; >=2020 for SPY per-year, 2019-06 partial), native
    Polygon fetch for the pre-2019 tail. Cached to disk per (ticker,start,end)."""
    key = os.path.join(HDCACHE, f'hourly_{ticker}_{start}_{end}.parquet')
    if os.path.exists(key):
        return pd.read_parquet(key)

    start_ts = pd.Timestamp(start)
    MIN_AVAIL = pd.Timestamp('2019-06-03')  # earliest minute coverage (all tickers)

    parts = []
    # pre-2019 native hourly tail
    if start_ts < MIN_AVAIL:
        native_end = (MIN_AVAIL - pd.Timedelta(days=1)).strftime('%Y-%m-%d')
        nat = _fetch_agg(ticker, 'hour', start, native_end)
        if not nat.empty:
            parts.append(nat)
        min_start = MIN_AVAIL.strftime('%Y-%m-%d')
    else:
        min_start = start

    # minute-resampled hourly for the rest
    m = load_minute(ticker, min_start, end)
    if not m.empty:
        parts.append(minute_to_hourly(m))

    if not parts:
        return pd.DataFrame()
    h = pd.concat(parts)
    h = h[~h.index.duplicated(keep='first')].sort_index()
    h = h[(h.index >= start_ts.tz_localize('America/New_York')) &
          (h.index <= (pd.Timestamp(end) + pd.Timedelta(days=1)).tz_localize('America/New_York'))]
    h.to_parquet(key)
    return h


# ---------------------------------------------------------------------------
# Multi-day daily features — EXACT copy of train_time_split.py:109-153
# ---------------------------------------------------------------------------
def calculate_multi_day_features(daily_df, day_idx):
    features = {}
    if day_idx < 10:
        return {'return_3d': 0, 'return_5d': 0, 'volatility_5d': 0,
                'mean_reversion_signal': 0, 'consecutive_up': 0, 'consecutive_down': 0}
    close_today = daily_df.iloc[day_idx - 1]['Close']
    for days, name in [(3, '3d'), (5, '5d')]:
        if day_idx > days:
            close_past = daily_df.iloc[day_idx - days - 1]['Close']
            features[f'return_{name}'] = (close_today - close_past) / close_past
        else:
            features[f'return_{name}'] = 0
    returns = []
    for i in range(1, min(6, day_idx)):
        if day_idx - i - 1 >= 0:
            c1 = daily_df.iloc[day_idx - i]['Close']
            c2 = daily_df.iloc[day_idx - i - 1]['Close']
            returns.append((c1 - c2) / c2)
    features['volatility_5d'] = np.std(returns) if len(returns) >= 3 else 0
    prev_return = (daily_df.iloc[day_idx - 1]['Close'] - daily_df.iloc[day_idx - 1]['Open']) / daily_df.iloc[day_idx - 1]['Open']
    features['mean_reversion_signal'] = -prev_return
    consecutive_up = 0
    consecutive_down = 0
    for i in range(1, min(6, day_idx)):
        if daily_df.iloc[day_idx - i]['Close'] > daily_df.iloc[day_idx - i]['Open']:
            if consecutive_down == 0:
                consecutive_up += 1
            else:
                break
        elif daily_df.iloc[day_idx - i]['Close'] < daily_df.iloc[day_idx - i]['Open']:
            if consecutive_up == 0:
                consecutive_down += 1
            else:
                break
    features['consecutive_up'] = consecutive_up
    features['consecutive_down'] = consecutive_down
    return features


# ---------------------------------------------------------------------------
# Base 29 features — EXACT copy of train_time_split.py:156-230
# ---------------------------------------------------------------------------
def create_features(bars_so_far, today_open, prev_day, prev_prev_day, daily_df, day_idx, price_11am=None):
    current_bar = bars_so_far.iloc[-1]
    current_price = current_bar['Close']
    high_so_far = bars_so_far['High'].max()
    low_so_far = bars_so_far['Low'].min()
    hours_since_open = (current_bar.name.hour - 9) + (current_bar.name.minute / 60)
    time_pct = min(max(hours_since_open / 6.5, 0), 1)
    prev_close = prev_day['Close']
    prev_open = prev_day['Open']
    prev_high = prev_day['High']
    prev_low = prev_day['Low']
    gap = (today_open - prev_close) / prev_close
    prev_return = (prev_close - prev_prev_day['Close']) / prev_prev_day['Close']
    prev_range = (prev_high - prev_low) / prev_close
    prev_body = (prev_close - prev_open) / prev_open
    range_so_far = max(high_so_far - low_so_far, 0.0001)
    features = {
        'time_pct': time_pct,
        'gap': gap,
        'gap_size': abs(gap),
        'gap_direction': 1 if gap > 0 else (-1 if gap < 0 else 0),
        'prev_return': prev_return,
        'prev_range': prev_range,
        'prev_body': prev_body,
        'prev_bullish': 1 if prev_close > prev_open else 0,
        'current_vs_open': (current_price - today_open) / today_open,
        'current_vs_open_direction': 1 if current_price > today_open else (-1 if current_price < today_open else 0),
        'position_in_range': (current_price - low_so_far) / range_so_far,
        'range_so_far_pct': range_so_far / today_open,
        'above_open': 1 if current_price > today_open else 0,
        'near_high': 1 if (high_so_far - current_price) < (current_price - low_so_far) else 0,
        'gap_filled': 1 if (gap > 0 and low_so_far <= prev_close) or (gap <= 0 and high_so_far >= prev_close) else 0,
        'morning_reversal': 1 if (gap > 0 and current_price < today_open) or (gap < 0 and current_price > today_open) else 0,
    }
    if len(bars_so_far) >= 2:
        features['last_hour_return'] = (current_price - bars_so_far['Close'].iloc[-2]) / bars_so_far['Close'].iloc[-2]
    else:
        features['last_hour_return'] = 0
    bullish_bars = sum(1 for i in range(len(bars_so_far)) if bars_so_far['Close'].iloc[i] > bars_so_far['Open'].iloc[i])
    features['bullish_bar_ratio'] = bullish_bars / len(bars_so_far)
    if len(bars_so_far) >= 1:
        features['first_hour_return'] = (bars_so_far['Close'].iloc[0] - today_open) / today_open
    else:
        features['first_hour_return'] = 0
    multi_day = calculate_multi_day_features(daily_df, day_idx)
    features.update(multi_day)
    if price_11am is not None:
        features['current_vs_11am'] = (current_price - price_11am) / price_11am
        features['above_11am'] = 1 if current_price > price_11am else 0
    else:
        features['current_vs_11am'] = 0
        features['above_11am'] = 0
    features['is_monday'] = 1 if current_bar.name.dayofweek == 0 else 0
    features['is_friday'] = 1 if current_bar.name.dayofweek == 4 else 0
    return features


# ---------------------------------------------------------------------------
# NEW opening-range-drive feature block — leakage-safe, MINUTE-derived.
# The 9:30-10:00 RTH window (the "opening drive"). Reference open = 9:30 RTH open
# (== daily bar open == today_open). Available at the hour-9 decision (covers 9:30-9:59)
# and remains valid (past data) at hours 10 and 11.
#   or_momentum  = (or_close - or_open) / or_open
#   or_position  = (or_close - or_low) / (or_high - or_low)
#   or_breakout  = +1 if current_price > or_high, -1 if < or_low, else 0  (vs CURRENT price)
# PARITY NOTE: requires the 9:30-10:00 minute window. The serving builder
# (ml/server/v6/features.py) consumes HOURLY bars and CANNOT compute this window
# (the 09:00 hourly bar mixes 30 min premarket with 9:30-9:59) — see report flag.
# ---------------------------------------------------------------------------
def opening_range_block(or_window_df, current_price):
    """or_window_df = minute bars for 9:30-10:00 of the day (RTH opening drive)."""
    if or_window_df is None or len(or_window_df) == 0:
        return {'or_momentum': 0.0, 'or_position': 0.5, 'or_breakout': 0}
    or_open = or_window_df['Open'].iloc[0]
    or_close = or_window_df['Close'].iloc[-1]
    or_high = or_window_df['High'].max()
    or_low = or_window_df['Low'].min()
    rng = max(or_high - or_low, 1e-9)
    or_momentum = (or_close - or_open) / or_open
    or_position = (or_close - or_low) / rng
    if current_price > or_high:
        or_breakout = 1
    elif current_price < or_low:
        or_breakout = -1
    else:
        or_breakout = 0
    return {'or_momentum': or_momentum, 'or_position': or_position, 'or_breakout': or_breakout}


def get_price_at_hour(hourly_df, date, hour):
    try:
        day_start = pd.Timestamp(date).tz_localize('America/New_York').replace(hour=hour, minute=0)
        day_end = day_start + timedelta(hours=1)
        bars = hourly_df[(hourly_df.index >= day_start) & (hourly_df.index < day_end)]
        if len(bars) > 0:
            return bars['Close'].iloc[0]
    except Exception:
        pass
    return None
