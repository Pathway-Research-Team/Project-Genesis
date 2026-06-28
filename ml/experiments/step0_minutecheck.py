"""
STEP 0b - Confirm what the '09:00' hourly bar actually contains.
Fetch 1-min bars for one normal day + the half-day, and compare to the hourly bar boundaries.
Goal: confirm the 09:00 hourly bar == 09:30-10:00 RTH (30 min) and that its Open == true RTH open.
Also inspect the half-day (2025-11-28) 16:00 bar - is it a settlement print after 13:00 close?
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


for day in ['2025-11-25', '2025-11-28']:
    print(f"\n========== {day} ==========")
    m = fetch('SPY', 'minute', day, day)
    rth_m = m[(m.index.time >= pd.Timestamp('09:25').time()) & (m.index.time <= pd.Timestamp('10:05').time())]
    print("First minute bars around the open (09:25-10:05):")
    for ts, row in rth_m.iterrows():
        print(f"   {ts.strftime('%H:%M')}  O={row['Open']:.2f} C={row['Close']:.2f} V={int(row['Volume'])}")

    h = fetch('SPY', 'hour', day, day)
    print("Hourly bars (full day, all hours):")
    for ts, row in h.iterrows():
        print(f"   {ts.strftime('%H:%M')}  O={row['Open']:.2f} H={row['High']:.2f} L={row['Low']:.2f} C={row['Close']:.2f} V={int(row['Volume'])}")

    # last RTH minute for half-day check
    tail = m[m.index.time >= pd.Timestamp('12:55').time()]
    print("Minute bars 12:55 -> end (close-of-day check):")
    for ts, row in tail.tail(20).iterrows():
        print(f"   {ts.strftime('%H:%M')}  C={row['Close']:.2f} V={int(row['Volume'])}")
