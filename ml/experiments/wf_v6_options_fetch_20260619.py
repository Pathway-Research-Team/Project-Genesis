# [ml-engineer 2026-06-19] STEP 2 of the OPTIONS walk-forward: for each EARLY/LATE high-conf
# day (2021-2025; 2026 reuses cache), pull the SAME-DAY-EXPIRY (0DTE) ATM option from Theta —
# CALL if pred up, PUT if pred down — entry at the decision-time ask, exit at close bid.
# Reason: STEP 1 gives per-day high-conf preds; this resolves them to REAL 0DTE option PnL while
#   HONESTLY handling 0DTE availability: SPY had M/W/F exps in 2021 expanding to daily ~2022; QQQ
#   ~late-2021; IWM ~2022. If no same-day expiry exists for a high-conf day, FLAG it 'no-0DTE' and
#   EXCLUDE it (never substitute a longer-dated option). Reports % of high-conf days tradeable.
# Cache: quotes -> .cache/wfopt_{ticker}_{day}_{strike}_{right}.parquet ; availability + entries
#   manifest -> .cache/wf_opt_entries_{head}.parquet [ticker,day,year,strike,right,prob,pred_dir,
#   label,underlying,has_0dte].
# Runs under ml/venv_theta with `source .env.research.local`. POLYGON_API_KEY (.env.vercel.local)
# only needed for the underlying-at-decision price (cached minute/hourly already present).
# VALIDATION ONLY — no promotion, no serving/live writes.

import os, sys, glob, time, datetime as dt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import theta_client as TC

HEADS = {'early': '10:00', 'late': '14:00'}   # decision/entry clock per head (HONEST convention)
TICKERS = ['SPY', 'QQQ', 'IWM']
YEARS = [2021, 2022, 2023, 2024, 2025]        # 2026 reuses existing v6oq caches

_strike_cache = {}   # (ticker, ymd) -> sorted np.array of same-day-expiry strikes, or None


def has_0dte_strikes(c, ticker, ymd):
    """Return sorted strike array if a same-day expiry exists for ticker on ymd, else None.
    Honest availability probe: option_list_strikes(expiration=that_day)."""
    key = (ticker, ymd)
    if key in _strike_cache:
        return _strike_cache[key]
    fp = os.path.join(CACHE, f'wf_strk_{ticker}_{ymd}.parquet')
    if os.path.exists(fp):
        try:
            df = pd.read_parquet(fp)
            arr = np.sort(df['strike'].values.astype(float)) if len(df) else None
        except Exception:
            arr = None
        _strike_cache[key] = arr
        return arr
    d = dt.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
    try:
        ks = c.option_list_strikes(ticker, expiration=d)
        if ks is None or len(ks) == 0:
            arr = None
        else:
            arr = np.sort(ks['strike'].values.astype(float))
    except Exception as ex:
        if 'NoData' in type(ex).__name__ or 'NoData' in str(ex):
            arr = None
        else:
            # transient/other error: do NOT cache a False negative
            print(f"    [strike-probe ERR] {ticker} {ymd}: {type(ex).__name__} {ex}", flush=True)
            _strike_cache[key] = None
            return None
    try:
        pd.DataFrame({'strike': (arr if arr is not None else [])}).to_parquet(fp)
    except Exception:
        pass
    _strike_cache[key] = arr
    return arr


def atm_strike(strikes, underlying):
    """Nearest available same-day-expiry strike to the decision-time underlying."""
    if strikes is None or len(strikes) == 0 or underlying is None:
        return None
    return float(strikes[int(np.argmin(np.abs(strikes - underlying)))])


def fetch_quote(c, ticker, ymd, strike, right):
    """Pull (and cache) 1-min bid/ask path for the 0DTE option on its expiry day."""
    fp = os.path.join(CACHE, f"wfopt_{ticker}_{ymd}_{int(strike)}_{right}.parquet")
    if os.path.exists(fp):
        try:
            return pd.read_parquet(fp)
        except Exception:
            pass
    d = dt.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
    try:
        q = c.option_history_quote(ticker, expiration=d, interval='1m', date=d, strike=str(int(strike)),
                                   right=right, start_time='09:30:00', end_time='16:00:00')
    except Exception as ex:
        print(f"    [quote ERR] {ticker} {ymd} {int(strike)}{right}: {type(ex).__name__}", flush=True)
        return None
    if q is None or len(q) == 0:
        return None
    q = q[(q['bid'] > 0) & (q['ask'] > 0)].copy()
    if 'timestamp' in q.columns:
        q['min'] = pd.to_datetime(q['timestamp']).dt.strftime('%H:%M')
    try:
        q.to_parquet(fp)
    except Exception:
        pass
    return q


# ---- decision-time underlying from cached hourly bars (read parquet directly; no Polygon/requests) ----
HDCACHE = os.path.join(CACHE, 'wf_hd_20260619')


def load_decision_underlying():
    """Map (ticker, day) -> {'10:00': open_of_10:00_bar, '14:00': open_of_14:00_bar}.
    Reads the STEP-1 hourly parquet cache directly (no lib import => no requests dep)."""
    out = {}
    for t in TICKERS:
        fp = os.path.join(HDCACHE, f'hourly_{t}_2005-01-01_2026-06-10.parquet')
        if not os.path.exists(fp):
            print(f"  [underlying] MISSING hourly cache {fp}", flush=True)
            continue
        h = pd.read_parquet(fp)
        for day, g in h.groupby(h.index.date):
            o10 = g[[ts.hour == 10 for ts in g.index]]
            o14 = g[[ts.hour == 14 for ts in g.index]]
            out[(t, day)] = {
                '10:00': float(o10['Open'].iloc[0]) if len(o10) else None,
                '14:00': float(o14['Open'].iloc[0]) if len(o14) else None,
            }
    return out


def build_entries():
    """For each head, gather high-conf days from STEP 1 honest pred parquets (2021-2025),
    resolve 0DTE availability + ATM strike + entry direction. Returns dict head->DataFrame."""
    c = TC.client()
    und = load_decision_underlying()
    result = {}
    for head, dec in HEADS.items():
        rows = []
        n_hc = 0; n_avail = 0
        for Y in YEARS:
            fp = os.path.join(CACHE, f'wf_preds_{head}_{Y}_honest.parquet')
            if not os.path.exists(fp):
                print(f"  [build] MISSING {fp}", flush=True)
                continue
            preds = pd.read_parquet(fp)
            hc = preds[preds['highconf']].copy()
            for r in hc.itertuples():
                n_hc += 1
                day = pd.Timestamp(r.day).date()
                ymd = day.strftime('%Y%m%d')
                strikes = has_0dte_strikes(c, r.ticker, ymd)
                u = und.get((r.ticker, day), {}).get(dec)
                k = atm_strike(strikes, u)
                has = k is not None
                if has:
                    n_avail += 1
                rows.append(dict(ticker=r.ticker, day=ymd, year=Y, strike=(int(k) if has else None),
                                 right=('C' if r.pred_dir == 1 else 'P'), prob=float(r.prob),
                                 pred_dir=int(r.pred_dir), label=int(r.label),
                                 underlying=(float(u) if u is not None else None), has_0dte=has))
        df = pd.DataFrame(rows)
        out = os.path.join(CACHE, f'wf_opt_entries_{head}.parquet')
        df.to_parquet(out)
        print(f"[entries:{head}] high-conf={n_hc}  tradeable-0DTE={n_avail} "
              f"({100*n_avail/max(n_hc,1):.0f}%)  -> {out}", flush=True)
        result[head] = df
    return result


def fetch_all(entries):
    c = TC.client()
    for head, df in entries.items():
        avail = df[df['has_0dte']]
        print(f"\n[fetch:{head}] {len(avail)} tradeable 0DTE quotes to pull/cache ...", flush=True)
        ok = 0; miss = 0
        for i, r in enumerate(avail.itertuples()):
            q = fetch_quote(c, r.ticker, r.day, r.strike, r.right)
            if q is not None and len(q):
                ok += 1
            else:
                miss += 1
            if (i + 1) % 50 == 0:
                print(f"   {head}: {i+1}/{len(avail)} (ok={ok} miss={miss})", flush=True)
        print(f"[fetch:{head}] DONE ok={ok} miss={miss} of {len(avail)}", flush=True)


if __name__ == '__main__':
    t0 = time.time()
    print("STEP 2: 0DTE availability + ATM resolution + quote fetch (2021-2025; 2026 cached separately)\n", flush=True)
    entries = build_entries()
    fetch_all(entries)
    print(f"\nDONE in {time.time()-t0:.0f}s", flush=True)
