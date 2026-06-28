"""Theta Data client — SPY/QQQ/IWM option chains via the `thetadata` PYTHON LIBRARY (no Terminal needed).

[research-lab 2026-06-17] OPTIONS PRO. Validated live 2026-06-17 against the account.

SETUP (one time):
    python3.12 -m venv ml/venv_theta
    ml/venv_theta/bin/pip install thetadata python-dotenv pandas pyarrow   # library needs Python 3.12+
    # secrets live in .env.research.local (git-ignored):  THETADATA_API_KEY=...
    set -a && source .env.research.local && set +a

ONE bulk call gives the whole near-dated chain with everything we need:
    option_history_greeks_eod(symbol, expiration='*', start_date, end_date, max_dte=N)
      -> per (expiration,strike,right): gamma, implied_vol, bid, ask, OHLC, AND underlying_price  (no Polygon needed!)
    option_history_open_interest(symbol, expiration='*', start_date, end_date, max_dte=N)
      -> per (expiration,strike,right): open_interest
Merge on (expiration,strike,right). Strikes are already in DOLLARS; right is PUT/CALL.
"""
import os
import pandas as pd
from datetime import date as _date

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.cache')
ROOTS = ['SPY', 'QQQ', 'IWM']
_CLIENT = None


def client():
    global _CLIENT
    if _CLIENT is None:
        from thetadata import ThetaClient
        _CLIENT = ThetaClient(dataframe_type="pandas")
    return _CLIENT


def _d(yyyymmdd):
    s = str(yyyymmdd).replace('-', '')
    return _date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def _exp_int(series):
    return pd.to_datetime(series).dt.strftime('%Y%m%d').astype(int)


def chain_eod(root, yyyymmdd, max_dte=60, use_cache=True):
    """Tidy per-strike near-dated chain for one date. Columns:
       root, exp(int YYYYMMDD), strike($), right(C/P), open_interest, gamma, iv, bid, ask, mid, underlying_price.
       Two bulk calls, merged. Cached to .cache parquet."""
    os.makedirs(CACHE, exist_ok=True)
    fp = os.path.join(CACHE, f"optchain_{root}_{yyyymmdd}.parquet")
    if use_cache and os.path.exists(fp):
        return pd.read_parquet(fp)

    d = _d(yyyymmdd)
    c = client()
    g = c.option_history_greeks_eod(symbol=root, expiration='*', start_date=d, end_date=d, max_dte=max_dte)
    oi = c.option_history_open_interest(symbol=root, expiration='*', start_date=d, end_date=d, max_dte=max_dte)
    if g is None or len(g) == 0 or oi is None or len(oi) == 0:
        return pd.DataFrame()

    g = g.copy()
    g['exp'] = _exp_int(g['expiration'])
    g['right'] = g['right'].astype(str).str.upper().str[0]      # PUT/CALL -> P/C
    keys = ['symbol', 'exp', 'strike', 'right']
    g = g.drop_duplicates(subset=keys, keep='last')

    oi = oi.copy()
    oi['exp'] = _exp_int(oi['expiration'])
    oi['right'] = oi['right'].astype(str).str.upper().str[0]
    oi = oi.drop_duplicates(subset=keys, keep='last')[keys + ['open_interest']]

    m = g.merge(oi, on=keys, how='inner')
    m['root'] = root
    m['mid'] = (m['bid'].astype(float) + m['ask'].astype(float)) / 2.0
    out = m[['root', 'exp', 'strike', 'right', 'open_interest', 'gamma', 'implied_vol',
             'bid', 'ask', 'mid', 'underlying_price']].rename(columns={'implied_vol': 'iv'})
    out = out.astype({'exp': int, 'strike': float, 'open_interest': float})
    out.to_parquet(fp)
    return out


def spot_from_chain(chain):
    """Underlying price as reported by Theta in the chain (median guards against stray rows)."""
    return float(chain['underlying_price'].median()) if len(chain) else None


if __name__ == '__main__':
    import sys
    day = int(sys.argv[1]) if len(sys.argv) > 1 else 20260612
    try:
        print(f"authenticated; pulling SPY chain for {day} ...")
        ch = chain_eod('SPY', day, max_dte=45, use_cache=False)
        print(f"OK — {len(ch)} contracts, spot {spot_from_chain(ch):.2f}")
        print(ch.head(4).to_string())
    except Exception as e:
        print("FAIL:", type(e).__name__, e)
