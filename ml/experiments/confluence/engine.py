"""Confluence search engine — leakage-safe data, predicates, forward labeling, combo search.

Mission: find a setup (intersection of indicators) whose forward win rate clears >=80% on the HELD-OUT
2026 window with adequate N and positive expectancy — not an in-sample data-mine. Selection is done on
TRAIN (<=2025) pooled across SPY+QQQ+IWM (a pattern must generalize across all three); 2026 only CONFIRMS.
"""
import os
import sys
import time
import itertools
import numpy as np
import pandas as pd
import requests

sys.path.insert(0, os.path.dirname(__file__))
import indicators as IND

API = os.environ['POLYGON_API_KEY']
TICKERS = ['SPY', 'QQQ', 'IWM']
CACHE = os.path.join(os.path.dirname(__file__), '.cache')
TRAIN_END = '2025-12-31'
TEST_START, TEST_END = '2026-01-01', '2026-06-10'
COST = 2e-4  # 2bp round trip


def _get(url, params, tries=6):
    for i in range(tries):
        r = requests.get(url, params=params)
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            time.sleep(2 + 2 * i); continue
        time.sleep(1)
    r.raise_for_status()


def fetch_daily(ticker, start='2004-01-01', end='2026-06-10'):
    os.makedirs(CACHE, exist_ok=True)
    p = f"{CACHE}/daily_{ticker}_{start}_{end}.parquet"
    if os.path.exists(p):
        return pd.read_parquet(p)
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start}/{end}"
    data = _get(url, {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API})
    df = pd.DataFrame(data['results'])
    df['date'] = pd.to_datetime(df['t'], unit='ms')
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    df = df.set_index('date')[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index()
    df.to_parquet(p)
    return df


def label_forward(df, direction, tp_atr, sl_atr, horizon):
    """Leakage-safe touch bracket. Entry at Open_{t+1}. Scan bars t+1..t+H using their H/L.
    Long: target=entry+tp*ATR_t above, stop=entry-sl*ATR_t below. Short mirrored. STOP-first tie-break,
    gap-through fills at bar open. Returns (net_ret array, win bool array) aligned to signal bar t;
    NaN where the forward window doesn't fit."""
    o = df['Open'].values; h = df['High'].values; l = df['Low'].values; c = df['Close'].values
    atr = IND.atr(df, 14).values
    n = len(df)
    net = np.full(n, np.nan)
    for t in range(n):
        if t + 1 >= n or np.isnan(atr[t]):
            continue
        last = min(t + horizon, n - 1)
        if t + 1 > last:
            continue
        entry = o[t + 1]
        if direction == 'long':
            tgt = entry + tp_atr * atr[t]; stp = entry - sl_atr * atr[t]
        else:
            tgt = entry - tp_atr * atr[t]; stp = entry + sl_atr * atr[t]
        exit_px = None
        for j in range(t + 1, last + 1):
            if direction == 'long':
                if o[j] <= stp: exit_px = o[j]; break        # gap-through stop
                if l[j] <= stp and h[j] >= tgt: exit_px = stp; break  # tie -> stop
                if l[j] <= stp: exit_px = stp; break
                if o[j] >= tgt: exit_px = o[j]; break        # gap-through target
                if h[j] >= tgt: exit_px = tgt; break
            else:
                if o[j] >= stp: exit_px = o[j]; break
                if h[j] >= stp and l[j] <= tgt: exit_px = stp; break
                if h[j] >= stp: exit_px = stp; break
                if o[j] <= tgt: exit_px = o[j]; break
                if l[j] <= tgt: exit_px = tgt; break
        if exit_px is None:
            exit_px = c[last]  # time exit
        gross = (exit_px - entry) / entry if direction == 'long' else (entry - exit_px) / entry
        net[t] = gross - COST
    win = net > 0
    return net, win


def build_predicates(ind, df):
    """Return dict name->boolean np.array. All leakage-safe (indicators already trailing)."""
    P = {}
    def add(name, series):
        P[name] = np.asarray(series).astype(bool)
    c = df['Close']
    # momentum / oscillators
    add('rsi<25', ind['rsi14'] < 25); add('rsi<30', ind['rsi14'] < 30); add('rsi<40', ind['rsi14'] < 40)
    add('rsi>60', ind['rsi14'] > 60); add('rsi>70', ind['rsi14'] > 70); add('rsi>75', ind['rsi14'] > 75)
    add('rsi_rising', ind['rsi_rising'] > 0)
    add('stoch<20', ind['stoch_k'] < 20); add('stoch>80', ind['stoch_k'] > 80)
    add('macd_hist>0', ind['macd_hist'] > 0); add('macd_hist<0', ind['macd_hist'] < 0)
    add('macd_hist_rising', ind['macd_hist_rising'] > 0); add('macd_cross_up', ind['macd_cross_up'] > 0)
    add('macd>signal', ind['macd_line'] > ind['macd_signal'])
    add('roc20>0', ind['roc20'] > 0); add('roc20<0', ind['roc20'] < 0)
    add('roc5>0', ind['roc5'] > 0); add('roc5<0', ind['roc5'] < 0)
    add('adx>25', ind['adx'] > 25); add('adx<20', ind['adx'] < 20); add('di_bull', ind['di_bull'] > 0)
    # trend
    add('c>sma20', c > ind['sma20']); add('c>sma50', c > ind['sma50']); add('c>sma200', c > ind['sma200'])
    add('c<sma20', c < ind['sma20']); add('c<sma50', c < ind['sma50']); add('c<sma200', c < ind['sma200'])
    add('golden', ind['sma50'] > ind['sma200']); add('sma20>50', ind['sma20'] > ind['sma50'])
    add('sma50_up', ind['sma50_slope'] > 0); add('sma200_up', ind['sma200_slope'] > 0)
    add('sma20_up', ind['sma20_slope'] > 0)
    # mean reversion / stretch
    add('bb_pctb<0', ind['bb_pctb'] < 0); add('bb_pctb<0.2', ind['bb_pctb'] < 0.2)
    add('bb_pctb>0.8', ind['bb_pctb'] > 0.8); add('bb_pctb>1', ind['bb_pctb'] > 1)
    add('z<-2', ind['z20'] < -2); add('z<-1.5', ind['z20'] < -1.5); add('z<-1', ind['z20'] < -1)
    add('z>1', ind['z20'] > 1); add('z>1.5', ind['z20'] > 1.5); add('z>2', ind['z20'] > 2)
    add('stretch_lo', ind['dist_sma200_atr'] < -2); add('stretch_hi', ind['dist_sma200_atr'] > 4)
    # volatility regime
    add('atr_lo', ind['atr_pctile'] < 0.3); add('atr_hi', ind['atr_pctile'] > 0.7)
    add('squeeze', ind['bb_bw_pctile'] < 0.2); add('expansion', ind['bb_bw_pctile'] > 0.8)
    add('atr_rising', ind['atr_rising'] > 0)
    # price-action structure
    add('consec_up>=2', ind['consec_up'] >= 2); add('consec_up>=3', ind['consec_up'] >= 3)
    add('consec_dn>=2', ind['consec_dn'] >= 2); add('consec_dn>=3', ind['consec_dn'] >= 3)
    add('gap_up', ind['gap'] > 0); add('gap_dn', ind['gap'] < 0)
    add('inside', ind['inside_day'] > 0); add('outside', ind['outside_day'] > 0); add('nr7', ind['nr7'] > 0)
    add('up_day', ind['up_day'] > 0); add('down_day', ind['up_day'] == 0)
    add('close_strong', ind['close_pos'] > 0.7); add('close_weak', ind['close_pos'] < 0.3)
    # breakouts / 52w
    add('hh20', ind['hh20'] > 0); add('ll20', ind['ll20'] > 0)
    add('near_hh20', ind['near_hh20'] > 0); add('near_ll20', ind['near_ll20'] > 0)
    add('near_52wh', ind['pct_of_52w_high'] > 0.95); add('off_52wl', ind['pct_above_52w_low'] < 1.05)
    # volume
    add('vol>1.5x', ind['vol_ratio'] > 1.5); add('vol>2x', ind['vol_ratio'] > 2.0)
    add('vol_rising', ind['vol_rising'] > 0)
    # calendar
    add('turn_of_month', ind['turn_of_month'] > 0)
    add('mon', ind['dow'] == 0); add('fri', ind['dow'] == 4)
    return P


def _trim_to_contiguous(df, max_gap_days=40):
    """Keep only the most recent contiguous block (drop data before any gap > max_gap_days).
    Handles QQQ's 2005-2010 data hole; leaves complete series (SPY/IWM) untouched."""
    dt = pd.to_datetime(df.index)
    gaps = dt.to_series().diff().dt.days
    big = gaps[gaps > max_gap_days]
    if len(big):
        start = big.index[-1]  # first bar after the last big gap
        df = df[df.index >= start]
    return df


def load_all():
    data = {}
    for tk in TICKERS:
        df = _trim_to_contiguous(fetch_daily(tk))
        ind = IND.compute(df)
        data[tk] = (df, ind)
    return data
