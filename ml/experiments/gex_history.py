"""Build a resumable daily dealer-gamma (GEX) time series for SPY/QQQ/IWM from Theta Data.

[research-lab 2026-06-17] The prerequisite for the gamma-regime re-test. For each trading day it computes
EOD total GEX per ticker and appends to .cache/gex_history_{TICKER}.parquet. RESUMABLE: skips days already
stored, so you can run it in chunks / background and re-run safely.

Trading calendar = the dates in .cache/vix_termstructure.parquet (free CBOE calendar we already cached).

Run (needs Theta env):
    set -a && source .env.research.local && set +a
    ml/venv_theta/bin/python ml/experiments/gex_history.py 2025-01-01 2026-06-10
"""
import os, sys, time
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import theta_client as TC
import gex as GEX

CACHE = os.path.join(HERE, '.cache')
MAX_DTE = 30           # near-dated gamma dominates; smaller chain = faster pulls


def trading_days(start, end):
    vix = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet'))
    idx = pd.to_datetime(vix.index)
    days = idx[(idx >= pd.Timestamp(start)) & (idx <= pd.Timestamp(end))]
    return [int(d.strftime('%Y%m%d')) for d in sorted(days)]


def load_series(ticker):
    fp = os.path.join(CACHE, f'gex_history_{ticker}.parquet')
    if os.path.exists(fp):
        return pd.read_parquet(fp)
    return pd.DataFrame(columns=['date', 'spot', 'gex', 'n_contracts', 'total_oi']).set_index('date')


def main():
    start = sys.argv[1] if len(sys.argv) > 1 else '2025-01-01'
    end = sys.argv[2] if len(sys.argv) > 2 else '2026-06-10'
    days = trading_days(start, end)
    print(f"GEX build {start}..{end}: {len(days)} trading days x {len(TC.ROOTS)} tickers (max_dte={MAX_DTE})")
    t0 = time.time()
    for ticker in TC.ROOTS:
        done = set(load_series(ticker).index.astype(int))
        todo = [d for d in days if d not in done]
        print(f"\n{ticker}: {len(done)} cached, {len(todo)} to pull")
        rows = []
        for i, day in enumerate(todo):
            try:
                ch = TC.chain_eod(ticker, day, max_dte=MAX_DTE)
                if ch is None or ch.empty:
                    continue
                spot = TC.spot_from_chain(ch)
                total, _ = GEX.compute_gex(ch, spot, day)
                rows.append(dict(date=int(day), spot=spot, gex=total,
                                 n_contracts=len(ch), total_oi=float(ch['open_interest'].sum())))
            except Exception as e:
                print(f"  {day} ERR {type(e).__name__}: {e}")
                continue
            if (i + 1) % 20 == 0:
                el = time.time() - t0
                print(f"  {ticker} {i+1}/{len(todo)}  ({el:.0f}s, {el/(i+1):.1f}s/day)  last GEX {total/1e9:+.2f}bn")
                _flush(ticker, rows); rows = []
        _flush(ticker, rows)
    print(f"\nDONE in {time.time()-t0:.0f}s")


def _flush(ticker, rows):
    """Read-modify-write: merge new rows into the on-disk series, dedup by date. Crash/stop-safe."""
    if not rows:
        return
    fp = os.path.join(CACHE, f'gex_history_{ticker}.parquet')
    full = pd.concat([load_series(ticker), pd.DataFrame(rows).set_index('date')])
    full = full[~full.index.duplicated(keep='last')].sort_index()
    full.to_parquet(fp)


if __name__ == '__main__':
    main()
