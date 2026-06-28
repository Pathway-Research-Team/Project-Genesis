import os, datetime as dt
import pandas as pd, numpy as np
CACHE='/Users/caylanwilcox/code/Project-Genesis/ml/experiments/.cache'

def load_ticker(t):
    if t=='SPY':
        files=[f"{CACHE}/min_SPY_2019-06-01_2019-12-31.parquet"]
        files+=[f"{CACHE}/min_SPY_{yr}-01-01_{yr}-12-31.parquet" for yr in [2020,2021,2022,2023,2024]]
        files+=[f"{CACHE}/min_SPY_2025-01-01_2026-06-10.parquet"]
    else:
        files=[f"{CACHE}/min_{t}_2019-06-01_2026-06-10.parquet"]
    parts=[pd.read_parquet(f) for f in files if os.path.exists(f)]
    df=pd.concat(parts).sort_index()
    df=df[~df.index.duplicated(keep='last')]
    return df

def rth(df):
    t=df.index.time
    mask=(t>=dt.time(9,30))&(t<dt.time(16,0))
    return df[mask]

def load_rth_panel():
    """Returns dict t->RTH df, plus a common-minute close matrix (cols SPY/QQQ/IWM)."""
    dfs={t:rth(load_ticker(t)) for t in ['SPY','QQQ','IWM']}
    closes=pd.DataFrame({t:dfs[t]['Close'] for t in ['SPY','QQQ','IWM']})
    # forward-fill within day only would distort; instead inner-join on common index
    closes=closes.dropna()
    return dfs, closes
