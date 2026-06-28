"""Fetch the FREE control datasets (no subscription): CBOE VIX-family term structure + OPEX dates.

[research-lab 2026-06-17] Retires the VIXY proxy and gives event-day flags — both $0.
Run:  ml/venv/bin/python ml/experiments/fetch_free_controls.py     (only needs requests + pandas)
Writes to ml/experiments/.cache/: vix_termstructure.parquet, opex_dates.parquet
"""
import os
import io
import requests
import pandas as pd

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.cache')
CBOE = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{}_History.csv"
SYMS = ['VIX', 'VIX9D', 'VIX3M', 'VVIX']


def fetch_vix_family():
    cols = {}
    for s in SYMS:
        r = requests.get(CBOE.format(s), timeout=30)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        df['DATE'] = pd.to_datetime(df['DATE'])
        val = 'CLOSE' if 'CLOSE' in df.columns else s          # VVIX file is DATE,VVIX
        cols[s] = df.set_index('DATE')[val].rename(s)
        print(f"  {s}: {len(df)} days, {df['DATE'].min().date()} .. {df['DATE'].max().date()}")
    vix = pd.concat(cols.values(), axis=1).sort_index()
    # term-structure signals (the thing VIXY could not give you honestly)
    vix['slope_9d_30d'] = vix['VIX9D'] / vix['VIX']     # >1 = front-end stress / backwardation
    vix['slope_30d_3m'] = vix['VIX'] / vix['VIX3M']     # >1 = backwardation (fear), <1 = contango (calm)
    return vix


def opex_dates(start='2010-01-01', end='2026-12-31'):
    """3rd Friday of each month (monthly OPEX); quad-witching = 3rd Fri of Mar/Jun/Sep/Dec."""
    days = pd.date_range(start, end, freq='D')
    fridays = days[days.weekday == 4]
    rows = []
    for (y, m), grp in pd.Series(fridays).groupby([fridays.year, fridays.month]):
        third = grp.sort_values().iloc[2] if len(grp) >= 3 else grp.iloc[-1]
        rows.append(dict(date=third, opex=True, quad_witch=(m in (3, 6, 9, 12))))
    return pd.DataFrame(rows)


def main():
    os.makedirs(CACHE, exist_ok=True)
    print("Fetching CBOE VIX term structure ...")
    vix = fetch_vix_family()
    vix.to_parquet(os.path.join(CACHE, 'vix_termstructure.parquet'))
    print(f"  -> .cache/vix_termstructure.parquet  (latest: VIX {vix['VIX'].iloc[-1]:.2f}, "
          f"9d/30d {vix['slope_9d_30d'].iloc[-1]:.3f}, 30d/3m {vix['slope_30d_3m'].iloc[-1]:.3f})")
    opex = opex_dates()
    opex.to_parquet(os.path.join(CACHE, 'opex_dates.parquet'))
    print(f"  -> .cache/opex_dates.parquet  ({len(opex)} OPEX days, {opex['quad_witch'].sum()} quad-witch)")
    print("\nFOMC/CPI/NFP dates are not auto-fetched (need the Fed/BLS pages or an econ-cal API) — "
          "add them as a small hardcoded list if/when an event overlay is needed.")


if __name__ == '__main__':
    main()
