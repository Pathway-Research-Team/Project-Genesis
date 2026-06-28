"""DEEPER EDGE #3 — iron condor: add the CALL side to the 0DTE put spread (double premium vs double breach).

[research-lab 2026-06-21] Sell a put spread (rides WITH the market's up-drift) AND a call spread (fights it).
The condor collects more premium but adds upside-breach risk on rallies. Honest test: does the extra call
credit beat the extra call losses? Conservative fills (sell bid / buy ask), settle 4pm intrinsic, 2x fees.

Run:  set -a && source .env.research.local && set +a ; export POLYGON_API_KEY=...
      ml/venv_theta/bin/python ml/experiments/iron_condor.py SPY 2024-01-01 2026-06-10
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS
import research_program as RP

CACHE = os.path.join(HERE, '.cache')
WIDTH = PS.WIDTH; FEE = PS.FEE; ENTRY = PS.ENTRY; OTM = 0.003


def call_chain(ticker, day):
    fp = os.path.join(CACHE, f'opt0dteC_{ticker}_{day}.parquet')
    if os.path.exists(fp):
        return pd.read_parquet(fp)
    s = str(day); d = dt.date(int(s[:4]), int(s[4:6]), int(s[6:8]))
    try:
        q = PS.TC.client().option_history_quote(symbol=ticker, expiration=d, date=d, right='C', strike='*',
                                                 start_time='09:45:00', end_time='09:46:00', interval='1m')
    except Exception:
        pd.DataFrame().to_parquet(fp); return pd.DataFrame()
    if q is None or len(q) == 0:
        pd.DataFrame().to_parquet(fp); return pd.DataFrame()
    q = q.sort_values('timestamp').drop_duplicates('strike', keep='first')
    out = q[['strike', 'bid', 'ask']].copy(); out['strike'] = out['strike'].astype(float)
    out.to_parquet(fp); return out


def spread(chain, short_K, long_K):
    sb = chain.loc[chain['strike'] == short_K, 'bid']
    la = chain.loc[chain['strike'] == long_K, 'ask']
    if sb.empty or la.empty:
        return None
    return float(sb.iloc[0]) - float(la.iloc[0])


def main():
    ticker = sys.argv[1] if len(sys.argv) > 1 else 'SPY'
    start = sys.argv[2] if len(sys.argv) > 2 else '2024-01-01'
    end = sys.argv[3] if len(sys.argv) > 3 else '2026-06-10'
    PS.TICKER = ticker
    mins = PS.spy_minute()
    byday = {int(pd.Timestamp(k).strftime('%Y%m%d')): v.sort_index()
             for k, v in mins.groupby(pd.to_datetime(mins.index).normalize()).__iter__()}
    days = [d for d in PS.odte_days(start, end) if d in byday]
    print(f"{ticker} iron-condor {start}..{end}: {len(days)} days")

    put_only, call_only, condor = [], [], []
    for i, day in enumerate(days):
        spot = PS.spot_at(byday[day], ENTRY); eod = float(byday[day]['Close'].iloc[-1])
        if not (spot > 0):
            continue
        pch = PS.chain_0945(day)                  # put chain (cached from earlier)
        cch = call_chain(ticker, day)             # call chain (pulled here)
        if pch.empty or cch.empty:
            continue
        pk = np.sort(pch['strike'].values); ck = np.sort(cch['strike'].values)
        pbelow = pk[pk <= spot * (1 - OTM)]; cabove = ck[ck >= spot * (1 + OTM)]
        if len(pbelow) == 0 or len(cabove) == 0:
            continue
        sP = pbelow[-1]; lP = pk[pk <= sP - WIDTH]; sC = cabove[0]; lC = ck[ck >= sC + WIDTH]
        if len(lP) == 0 or len(lC) == 0:
            continue
        lP = lP[-1]; lC = lC[0]
        cp = spread(pch, sP, lP); cc = spread(cch, sC, lC)
        if cp is None or cc is None or cp <= 0 or cc <= 0:
            continue
        put_owed = np.maximum(sP - eod, 0) - np.maximum(lP - eod, 0)
        call_owed = np.maximum(eod - sC, 0) - np.maximum(eod - lC, 0)
        put_only.append(cp - put_owed - FEE)
        call_only.append(cc - call_owed - FEE)
        condor.append((cp + cc) - put_owed - call_owed - 2 * FEE)
        if (i + 1) % 150 == 0:
            print(f"  {i+1}/{len(days)}")

    print(f"\n{'leg':<14}{'n':>5}{'win':>6}{'exp/sh':>9}{'avgW':>8}{'avgL':>8}{'worst':>8}{'CVaR5%':>8}{'total':>9}")
    for name, arr in [('PUT only', put_only), ('CALL only', call_only), ('IRON CONDOR', condor)]:
        a = np.array(arr)
        if len(a) < 20:
            print(f"{name:<14} thin"); continue
        p5 = np.percentile(a, 5); cvar = a[a <= p5].mean()
        aw = a[a > 0].mean(); al = a[a < 0].mean() if (a < 0).any() else 0
        print(f"{name:<14}{len(a):>5}{np.mean(a>0):>6.0%}{a.mean():>+9.3f}{aw:>+8.3f}{al:>+8.3f}"
              f"{a.min():>+8.2f}{cvar:>+8.2f}{a.sum():>+9.1f}")
    print("\nVERDICT: IRON CONDOR helps only if its exp >= PUT-only AND its tail isn't worse. "
          "If CALL-only is weak/negative (fights up-drift), the condor just imports that drag.")


if __name__ == '__main__':
    main()
