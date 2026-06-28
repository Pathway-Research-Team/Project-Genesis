"""Leakage-safe technical indicator library for the confluence search.

EVERY indicator at bar t uses ONLY bars with index <= t (trailing windows, no centering, no shift(-k)).
Returns a DataFrame of indicator columns aligned to the input daily OHLCV frame.
"""
import numpy as np
import pandas as pd


def _rma(series, n):
    """Wilder's RMA (used by RSI/ATR/ADX). Trailing, leakage-safe."""
    return series.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()


def true_range(df):
    pc = df['Close'].shift(1)
    return pd.concat([df['High'] - df['Low'],
                      (df['High'] - pc).abs(),
                      (df['Low'] - pc).abs()], axis=1).max(axis=1)


def atr(df, n=14):
    return _rma(true_range(df), n)


def rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0)
    dn = (-d).clip(lower=0)
    rs = _rma(up, n) / _rma(dn, n)
    return 100 - 100 / (1 + rs)


def stoch_k(df, n=14):
    ll = df['Low'].rolling(n).min()
    hh = df['High'].rolling(n).max()
    return 100 * (df['Close'] - ll) / (hh - ll)


def macd(close, fast=12, slow=26, sig=9):
    ema_f = close.ewm(span=fast, adjust=False).mean()
    ema_s = close.ewm(span=slow, adjust=False).mean()
    line = ema_f - ema_s
    signal = line.ewm(span=sig, adjust=False).mean()
    return line, signal, line - signal


def adx(df, n=14):
    up = df['High'].diff()
    dn = -df['Low'].diff()
    plus_dm = ((up > dn) & (up > 0)) * up
    minus_dm = ((dn > up) & (dn > 0)) * dn
    tr = true_range(df)
    atr_n = _rma(tr, n)
    plus_di = 100 * _rma(plus_dm, n) / atr_n
    minus_di = 100 * _rma(minus_dm, n) / atr_n
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    return _rma(dx, n), plus_di, minus_di


def bollinger_pctb(close, n=20, k=2.0):
    ma = close.rolling(n).mean()
    sd = close.rolling(n).std(ddof=0)
    upper = ma + k * sd
    lower = ma - k * sd
    return (close - lower) / (upper - lower), (upper - lower) / ma  # %b, bandwidth/price


def compute(df):
    """df: daily OHLCV with columns Open/High/Low/Close/Volume, DatetimeIndex (or date index). Returns indicators df."""
    out = pd.DataFrame(index=df.index)
    c, h, l, v = df['Close'], df['High'], df['Low'], df['Volume']

    # --- trend / moving averages ---
    for n in (10, 20, 50, 100, 200):
        out[f'sma{n}'] = c.rolling(n).mean()
        out[f'ema{n}'] = c.ewm(span=n, adjust=False).mean()
    out['dist_sma20'] = (c - out['sma20']) / out['sma20']
    out['dist_sma50'] = (c - out['sma50']) / out['sma50']
    out['dist_sma200'] = (c - out['sma200']) / out['sma200']
    out['sma50_slope'] = out['sma50'].diff(10) / out['sma50']
    out['sma200_slope'] = out['sma200'].diff(20) / out['sma200']
    out['sma20_slope'] = out['sma20'].diff(5) / out['sma20']

    # --- ATR / volatility ---
    a = atr(df, 14)
    out['atr14'] = a
    out['atr_pct'] = a / c
    out['atr_pctile'] = a.rolling(252).rank(pct=True)
    out['atr_rising'] = (a > a.shift(5)).astype(float)
    pb, bw = bollinger_pctb(c, 20, 2.0)
    out['bb_pctb'] = pb
    out['bb_bw'] = bw
    out['bb_bw_pctile'] = bw.rolling(252).rank(pct=True)  # low => squeeze

    # --- momentum / oscillators ---
    out['rsi14'] = rsi(c, 14)
    out['rsi14_prev'] = out['rsi14'].shift(1)
    out['rsi_rising'] = (out['rsi14'] > out['rsi14'].shift(1)).astype(float)
    out['stoch_k'] = stoch_k(df, 14)
    ml, ms, mh = macd(c)
    out['macd_line'] = ml
    out['macd_signal'] = ms
    out['macd_hist'] = mh
    out['macd_hist_rising'] = (mh > mh.shift(1)).astype(float)
    out['macd_cross_up'] = ((ml > ms) & (ml.shift(1) <= ms.shift(1))).astype(float)
    out['roc5'] = c.pct_change(5)
    out['roc10'] = c.pct_change(10)
    out['roc20'] = c.pct_change(20)
    adx_v, pdi, mdi = adx(df, 14)
    out['adx'] = adx_v
    out['di_bull'] = (pdi > mdi).astype(float)

    # --- z-score / mean reversion ---
    ma20 = c.rolling(20).mean()
    sd20 = c.rolling(20).std(ddof=0)
    out['z20'] = (c - ma20) / sd20
    out['dist_sma200_atr'] = (c - out['sma200']) / a  # how stretched from 200 in ATR units

    # --- price-action structure ---
    out['ret1'] = c.pct_change(1)
    out['up_day'] = (c > df['Open']).astype(float)
    out['gap'] = (df['Open'] - c.shift(1)) / c.shift(1)
    out['inside_day'] = ((h < h.shift(1)) & (l > l.shift(1))).astype(float)
    out['outside_day'] = ((h > h.shift(1)) & (l < l.shift(1))).astype(float)
    rng = (h - l)
    out['nr7'] = (rng == rng.rolling(7).min()).astype(float)
    out['close_pos'] = (c - l) / (h - l)  # where close sits in the day's range
    # consecutive up/down closes
    up = (c > c.shift(1)).astype(int)
    dn = (c < c.shift(1)).astype(int)
    out['consec_up'] = up * (up.groupby((up != up.shift()).cumsum()).cumcount() + 1)
    out['consec_dn'] = dn * (dn.groupby((dn != dn.shift()).cumsum()).cumcount() + 1)
    # breakouts / proximity to highs-lows
    out['hh20'] = (c >= c.rolling(20).max()).astype(float)
    out['ll20'] = (c <= c.rolling(20).min()).astype(float)
    out['near_hh20'] = (c >= 0.99 * c.rolling(20).max()).astype(float)
    out['near_ll20'] = (c <= 1.01 * c.rolling(20).min()).astype(float)
    out['pct_of_52w_high'] = c / c.rolling(252).max()
    out['pct_above_52w_low'] = c / c.rolling(252).min()

    # --- volume ---
    out['vol_ratio'] = v / v.rolling(20).mean()
    out['vol_rising'] = (v > v.shift(1)).astype(float)

    # --- calendar ---
    idx = pd.to_datetime(df.index)
    out['dow'] = idx.dayofweek
    out['dom'] = idx.day
    out['month'] = idx.month
    out['turn_of_month'] = ((idx.day >= 28) | (idx.day <= 3)).astype(float)

    return out
