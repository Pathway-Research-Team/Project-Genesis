"""
STEP 0 - Bar alignment probe for OGF backtest.
Fetch a few days of SPY hourly, localize EXACTLY like backtest_v6.py, print RTH bar timestamps.
Determine: session-anchored (09:30) vs clock-hour-anchored (09:00/10:00/...).
Also verify today_open from first RTH bar + prev_close from prior DAILY bar (adjusted=true).
"""
import os
import pandas as pd
import requests
from datetime import timedelta

API = os.environ['POLYGON_API_KEY']


def fetch_hourly(ticker, start, end):
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/hour/{start}/{end}"
    params = {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API}
    r = requests.get(url, params=params).json()
    df = pd.DataFrame(r['results'])
    df['datetime'] = pd.to_datetime(df['t'], unit='ms')
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    df = df.set_index('datetime')
    # EXACT tz path from backtest_v6.py:43
    df.index = df.index.tz_localize('UTC').tz_convert('America/New_York')
    return df[['Open', 'High', 'Low', 'Close', 'Volume']]


def fetch_daily(ticker, start, end):
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start}/{end}"
    params = {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': API}
    r = requests.get(url, params=params).json()
    df = pd.DataFrame(r['results'])
    df['date'] = pd.to_datetime(df['t'], unit='ms').dt.date
    df = df.rename(columns={'o': 'Open', 'h': 'High', 'l': 'Low', 'c': 'Close', 'v': 'Volume'})
    df = df.set_index('date')
    return df[['Open', 'High', 'Low', 'Close', 'Volume']]


if __name__ == '__main__':
    # Pick a normal week and also a known half-day (2025-11-28 = day after Thanksgiving, early close 13:00)
    hourly = fetch_hourly('SPY', '2025-11-24', '2025-12-02')
    daily = fetch_daily('SPY', '2025-11-17', '2025-12-02')

    print("=== SPY HOURLY BARS (America/New_York), all bars by day ===")
    for day in sorted(set(hourly.index.date)):
        day_bars = hourly[hourly.index.date == day]
        # RTH window 09:00-16:30 like backtest_v6
        rth = day_bars[(day_bars.index.time >= pd.Timestamp('09:00').time()) &
                       (day_bars.index.time <= pd.Timestamp('16:30').time())]
        stamps = [f"{ts.strftime('%H:%M')}" for ts in rth.index]
        print(f"\n{day} ({pd.Timestamp(day).day_name()}): {len(rth)} RTH bars")
        print("   timestamps:", stamps)
        if len(rth) > 0:
            first = rth.iloc[0]
            print(f"   FIRST RTH bar: {rth.index[0].strftime('%H:%M')}  O={first['Open']:.2f} H={first['High']:.2f} L={first['Low']:.2f} C={first['Close']:.2f}")

    print("\n=== DAILY BARS ===")
    for d, row in daily.iterrows():
        print(f"  {d} O={row['Open']:.2f} H={row['High']:.2f} L={row['Low']:.2f} C={row['Close']:.2f}")

    # Cross-check: today_open (first RTH hourly open) vs daily Open for a normal day
    print("\n=== today_open (first RTH hourly bar) vs DAILY Open cross-check ===")
    for day in sorted(set(hourly.index.date)):
        if day not in daily.index:
            continue
        day_bars = hourly[hourly.index.date == day]
        rth = day_bars[(day_bars.index.time >= pd.Timestamp('09:00').time()) &
                       (day_bars.index.time <= pd.Timestamp('16:30').time())]
        if len(rth) == 0:
            continue
        first_open = rth.iloc[0]['Open']
        daily_open = daily.loc[day]['Open']
        diff = (first_open - daily_open) / daily_open * 1e4
        print(f"  {day}: first_RTH_open={first_open:.2f} daily_open={daily_open:.2f} diff={diff:+.1f}bp")
