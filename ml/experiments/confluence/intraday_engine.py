"""Intraday (hourly) adapter for the confluence search. Aggregates the cached 1-min bars to hourly RTH
bars for SPY/QQQ/IWM, then reuses the SAME indicator library + predicates + leakage-safe touch labeling.

Hourly-scaled indicators (e.g. 200-hour SMA ~= 30 trading days, 20-hour z-score, 14-hour ATR) are valid
technical indicators at intraday resolution. Horizon is in HOURLY bars (intraday-to-short-swing hold).
Walk-forward folds span the available 2019-2026 intraday history.
"""
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import engine as E
import indicators as IND

# minute caches written by backtest_ogf_v2 (full range) + SPY parquet
MIN_CACHE = os.path.join(os.path.dirname(__file__), '..', '.cache')
TICKERS = E.TICKERS


def _load_minute(ticker):
    """Load the full cached minute series for a ticker (2019-2026)."""
    if ticker == 'SPY':
        # SPY: parquet 2020-2024 + cached polygon 2019 and 2025-2026
        import importlib.util
        spec = importlib.util.spec_from_file_location("ogf2", os.path.join(os.path.dirname(__file__), '..', 'backtest_ogf_v2.py'))
        ogf2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(ogf2)
        return ogf2.fetch_minute('SPY', '2019-06-01', '2026-06-10')
    p = f"{MIN_CACHE}/min_{ticker}_2019-06-01_2026-06-10.parquet"
    return pd.read_parquet(p)


def _to_hourly_rth(mdf):
    """Resample 1-min -> 1-hour RTH (09:30-16:00 ET) bars. mdf index is tz-aware America/New_York."""
    rth = mdf[(mdf.index.time >= pd.Timestamp('09:30').time()) &
              (mdf.index.time < pd.Timestamp('16:00').time())]
    agg = rth.resample('1h').agg({'Open': 'first', 'High': 'max', 'Low': 'min',
                                  'Close': 'last', 'Volume': 'sum'}).dropna()
    # keep only bars inside RTH start times (drop empty overnight buckets already dropped by dropna)
    agg = agg[(agg.index.time >= pd.Timestamp('09:30').time()) &
              (agg.index.time < pd.Timestamp('16:00').time())]
    return agg


def load_all_hourly():
    data = {}
    for tk in TICKERS:
        h = _to_hourly_rth(_load_minute(tk))
        ind = IND.compute(h)
        data[tk] = (h, ind)
    return data


if __name__ == '__main__':
    d = load_all_hourly()
    for tk in TICKERS:
        h, ind = d[tk]
        print(f"{tk}: {len(h)} hourly RTH bars  {h.index.min()}..{h.index.max()}")
