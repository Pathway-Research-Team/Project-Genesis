"""[research-lab loop 2026-06-18] OPTION ORDER FLOW — the genuinely-new untested signal (user: "we have
options order-flow already" — correct; Theta option_history_trade_quote gives trades + NBBO at trade time).
We tested EQUITY order flow (SPY tape) before; this is OPTION flow: aggressive call-buying vs put-buying,
the directional bet informed traders express in options. Does net bullish option flow lead SPY?

STEP A (this script, venv_theta): for each day, pull the full 0DTE SPY chain trades+quotes, classify each
trade by the QUOTE RULE (price>=ask = aggressive BUY, <=bid = SELL), and aggregate per 5-min ET bucket:
  net_bull_vol  = sum( agg_sign * call_sign * size )      # call-buy & put-sell = +bullish
  net_bull_prem = sum( agg_sign * call_sign * size*price ) # premium-weighted
  opt_vol       = sum(size)
Cache to .cache/optflow_SPY_{day}.parquet. STEP B (separate, main venv) aligns to SPY 5m and tests IC/decile/lag.
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import theta_client as TC

CACHE = os.path.join(HERE, '.cache')
c = TC.client()


def day_optflow(day):
    """day=date. Cache 5-min net bullish option flow. Returns the DataFrame or None."""
    fp = os.path.join(CACHE, f"optflow_SPY_{day.strftime('%Y%m%d')}.parquet")
    if os.path.exists(fp):
        return pd.read_parquet(fp)
    try:
        tq = c.option_history_trade_quote('SPY', expiration=day, date=day, strike='*', right='both',
                                          start_time='09:30:00', end_time='16:00:00')
    except Exception as e:
        print(f"  {day} ERR {type(e).__name__}: {str(e)[:60]}"); return None
    if tq is None or len(tq) == 0:
        return None
    tq = tq[(tq['bid'] > 0) & (tq['ask'] > 0) & (tq['size'] > 0)].copy()
    agg = np.where(tq['price'].values >= tq['ask'].values, 1,
                   np.where(tq['price'].values <= tq['bid'].values, -1, 0))
    callsign = np.where(tq['right'].str.upper().str[0].values == 'C', 1, -1)
    bull = agg * callsign * tq['size'].values
    bull_prem = bull * tq['price'].values
    t = pd.to_datetime(tq['trade_timestamp']).dt.tz_convert('America/New_York')
    g = pd.DataFrame({'net_bull': bull, 'net_bull_prem': bull_prem, 'opt_vol': tq['size'].values}, index=t)
    out = g.resample('5min').sum()
    out = out[(out.index.time >= pd.Timestamp('09:30').time()) & (out.index.time < pd.Timestamp('16:00').time())]
    out = out[out['opt_vol'] > 0]
    try: out.to_parquet(fp)
    except Exception: pass
    return out


def main():
    # day list: passed as args YYYYMMDD ... or default last ~40 trading days from SPY 5m cache via a saved list
    if len(sys.argv) > 1:
        days = [dt.datetime.strptime(a, '%Y%m%d').date() for a in sys.argv[1:]]
    else:
        # fallback: use the representative cspread_days table's dates (already on disk)
        tab = pd.read_parquet(os.path.join(CACHE, 'cspread_days.parquet'))
        days = [dt.datetime.strptime(d, '%Y%m%d').date() for d in sorted(tab['day'])][-40:]
    import time
    t0 = time.time(); got = 0
    for i, d in enumerate(days):
        o = day_optflow(d)
        if o is not None and len(o):
            got += 1
        if (i + 1) % 5 == 0:
            print(f"  {i+1}/{len(days)} days ({time.time()-t0:.0f}s), {got} cached", flush=True)
    print(f"DONE: {got}/{len(days)} days cached in {time.time()-t0:.0f}s")


if __name__ == '__main__':
    main()
