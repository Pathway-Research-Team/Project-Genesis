"""
STEP 0c - Lock the today_open basis.
Compare three candidate 'today_open' values across several days:
  A) hourly 09:00 bar Open (contaminated by premarket 09:00-09:30)
  B) minute 09:30 bar Open (true RTH open)
  C) daily bar Open (Polygon official RTH open, adjusted=true)
prev_close = prior DAILY close.
Decide which basis is honest AND matches prev_close basis (both must be RTH/adjusted=true).
"""
import os
import pandas as pd
import requests

API = os.environ['POLYGON_API_KEY']


def fetch(ticker, tf, start, end):
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/{tf}/{start}/{end}"
    params = {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API}
    r = requests.get(url, params=params).json()
    df = pd.DataFrame(r['results'])
    df['datetime'] = pd.to_datetime(df['t'], unit='ms')
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    df = df.set_index('datetime')
    df.index = df.index.tz_localize('UTC').tz_convert('America/New_York')
    return df[['Open', 'High', 'Low', 'Close', 'Volume']]


def fetch_daily(ticker, start, end):
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start}/{end}"
    params = {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API}
    r = requests.get(url, params=params).json()
    df = pd.DataFrame(r['results'])
    df['date'] = pd.to_datetime(df['t'], unit='ms').dt.date
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    return df.set_index('date')[['Open', 'High', 'Low', 'Close', 'Volume']]


for tk in ['SPY', 'QQQ', 'IWM']:
    print(f"\n===== {tk} =====")
    daily = fetch_daily(tk, '2025-11-17', '2025-12-02')
    print(f"{'day':<12}{'hr0900_O':>10}{'min0930_O':>11}{'daily_O':>10}{'prevDailyC':>12}")
    for day in ['2025-11-24', '2025-11-25', '2025-11-26', '2025-12-01', '2025-12-02']:
        h = fetch(tk, 'hour', day, day)
        m = fetch(tk, 'minute', day, day)
        hr0900 = h[h.index.time == pd.Timestamp('09:00').time()]['Open']
        min0930 = m[m.index.time == pd.Timestamp('09:30').time()]['Open']
        a = hr0900.iloc[0] if len(hr0900) else float('nan')
        b = min0930.iloc[0] if len(min0930) else float('nan')
        d = pd.Timestamp(day).date()
        c = daily.loc[d]['Open'] if d in daily.index else float('nan')
        # prev daily close
        idx = list(daily.index)
        pc = daily.iloc[idx.index(d) - 1]['Close'] if d in daily.index and idx.index(d) > 0 else float('nan')
        print(f"{day:<12}{a:>10.2f}{b:>11.2f}{c:>10.2f}{pc:>12.2f}")
