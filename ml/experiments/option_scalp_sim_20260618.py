"""[research-lab loop 2026-06-18] +10%-target 0DTE option scalp on REAL option price paths.
User goal: ~10% per trade, in and out, consistent base hits (not home runs). ~$1000, 0DTE SPY.
Buy ATM 0DTE option at the ASK; exit when round-trip (bid vs entry ask) hits +10% (target) OR -stop OR EOD.
The +10% is measured net of the real bid-ask spread (buy ask, sell bid), so 'hit target' = real +10%.
Question: is EXPECTANCY positive, or do the losers (capped-upside bracket) + theta sink it?

Reads .cache/scalp_entries.parquet (day,time,spot,strike from intraday ATM). Pulls Theta 1-min option quotes
(cached). Runs under ml/venv_theta. Reports by right (call/put/both) and stop level.
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import theta_client as TC

CACHE = os.path.join(HERE, '.cache')
TARGET = 0.10
STOPS = [0.10, 0.25, 0.50, 1.00]   # 1.00 = ride to EOD (0DTE can ->0)
c = TC.client()


def get_quotes(day_str, strike, right):
    fp = os.path.join(CACHE, f"oq_{day_str}_{strike}_{right}.parquet")
    if os.path.exists(fp):
        try: return pd.read_parquet(fp)
        except Exception: return None
    day = dt.datetime.strptime(day_str, '%Y%m%d').date()
    try:
        q = c.option_history_quote('SPY', expiration=day, interval='1m', date=day,
                                   strike=str(strike), right=right,
                                   start_time='09:30:00', end_time='16:00:00')
    except Exception:
        return None
    if q is None or len(q) == 0:
        return None
    q = q[(q['bid'] > 0) & (q['ask'] > 0)].copy()
    q['min'] = pd.to_datetime(q['timestamp']).dt.strftime('%H:%M') if 'timestamp' in q.columns else None
    try: q.to_parquet(fp)
    except Exception: pass
    return q


def sim_one(q, entry_hhmm, stop):
    """Buy at ask at/after entry time; exit at +TARGET (bid) / -stop (bid) / EOD bid. Return net %."""
    if 'min' not in q.columns or q['min'].isna().all():
        return None
    qq = q.dropna(subset=['min']).reset_index(drop=True)
    idx = qq.index[qq['min'] >= entry_hhmm]
    if len(idx) == 0:
        return None
    e = idx[0]
    entry_ask = qq['ask'].iloc[e]
    if entry_ask <= 0:
        return None
    for j in range(e + 1, len(qq)):
        r = (qq['bid'].iloc[j] - entry_ask) / entry_ask
        if r >= TARGET:
            return TARGET
        if r <= -stop:
            return -stop
    return (qq['bid'].iloc[-1] - entry_ask) / entry_ask    # EOD exit at bid


def main():
    tab = pd.read_parquet(os.path.join(CACHE, 'scalp_entries.parquet'))
    print(f"entries: {len(tab)}  ({tab['day'].nunique()} days)  pulling option quotes...", flush=True)
    # pre-pull unique day-strike-right
    pulled = {}
    uniq = tab[['day', 'strike']].drop_duplicates()
    nfail = 0
    for _, row in uniq.iterrows():
        for right in ['C', 'P']:
            k = (row['day'], int(row['strike']), right)
            q = get_quotes(row['day'], int(row['strike']), right)
            pulled[k] = q
            if q is None: nfail += 1
    print(f"  pulled {sum(1 for v in pulled.values() if v is not None)}/{len(pulled)} contracts ({nfail} missing)", flush=True)

    for stop in STOPS:
        results = {'C': [], 'P': []}
        for _, r in tab.iterrows():
            for right in ['C', 'P']:
                q = pulled.get((r['day'], int(r['strike']), right))
                if q is None:
                    continue
                ret = sim_one(q, r['time'], stop)
                if ret is not None:
                    results[right].append(ret)
        allret = results['C'] + results['P']
        def stats(x, lbl):
            x = np.array(x)
            if len(x) < 10:
                print(f"    {lbl:<6} n={len(x)} (thin)"); return
            win = np.mean(x > 0); aw = x[x > 0].mean() if (x > 0).any() else 0; al = x[x < 0].mean() if (x < 0).any() else 0
            hit = np.mean(np.isclose(x, TARGET))
            print(f"    {lbl:<6} n={len(x):3d}  hit+10%={hit*100:4.0f}%  win={win*100:3.0f}%  "
                  f"avgW={aw*100:+5.1f}% avgL={al*100:+6.1f}%  EXPECTANCY={x.mean()*100:+5.2f}%/trade  "
                  f"($/{'1000'}: {x.mean()*1000:+.0f})")
        print(f"\n=== STOP {int(stop*100)}%  (target +{int(TARGET*100)}%, buy ask / sell bid, real spread) ===")
        stats(results['C'], 'CALL'); stats(results['P'], 'PUT'); stats(allret, 'BOTH')

    print("\nRead: 'hit+10%' = % of trades that reached the +10% target. EXPECTANCY is the honest bottom line")
    print("net of the real spread. High hit-rate + negative expectancy = bracket illusion (losers/theta > capped wins).")


if __name__ == '__main__':
    main()
