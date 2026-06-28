"""[research-lab 2026-06-18] Does V6's high-confidence direction edge make money through REAL 0DTE options?
For each high-conf EARLY day: buy ATM 0DTE call (pred up) / put (pred down) at the 10:00 ET decision (real ask),
sell at the close ~15:55 (real bid). Real Theta quotes, real spread. Compare to the underlying (+0.37%/t, 74% win).
Reads .cache/v6_opt_entries.parquet. Runs under ml/venv_theta.
"""
import os, sys, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'confluence'))
import theta_client as TC
CACHE = os.path.join(HERE, '.cache')
c = TC.client()


def opt_pnl(ticker, day_str, strike, right):
    fp = os.path.join(CACHE, f"v6oq_{ticker}_{day_str}_{strike}_{right}.parquet")
    if os.path.exists(fp):
        q = pd.read_parquet(fp)
    else:
        day = dt.datetime.strptime(day_str, '%Y%m%d').date()
        try:
            q = c.option_history_quote(ticker, expiration=day, interval='1m', date=day, strike=str(strike),
                                       right=right, start_time='09:30:00', end_time='16:00:00')
        except Exception:
            return None
        if q is None or len(q) == 0:
            return None
        q = q[(q['bid'] > 0) & (q['ask'] > 0)].copy()
        q['min'] = pd.to_datetime(q['timestamp']).dt.strftime('%H:%M') if 'timestamp' in q.columns else None
        try: q.to_parquet(fp)
        except Exception: pass
    s = q.dropna(subset=['min'])
    ent = s[s['min'] >= '10:00']
    if len(ent) == 0:
        return None
    entry_ask = float(ent['ask'].iloc[0]); exit_bid = float(s['bid'].iloc[-1])
    if entry_ask <= 0:
        return None
    return (exit_bid - entry_ask) / entry_ask


def main():
    t = pd.read_parquet(os.path.join(CACHE, 'v6_opt_entries.parquet'))
    res = []
    for r in t.itertuples():
        p = opt_pnl(r.ticker, r.day, int(r.strike), r.right)
        if p is not None:
            res.append(dict(ticker=r.ticker, right=r.right, pnl=p))
    d = pd.DataFrame(res)
    print(f"V6 high-conf 0DTE OPTION trades (buy ATM @10:00 ask, sell @close bid), n={len(d)} of {len(t)}:")
    x = d['pnl'].values
    rng = np.random.default_rng(3); b = [np.mean(rng.choice(x, len(x), replace=True)) for _ in range(3000)]
    print(f"  win {np.mean(x>0)*100:.1f}%  exp/trade {x.mean()*100:+.1f}%  avgWin {x[x>0].mean()*100:+.1f}% "
          f"avgLoss {x[x<0].mean()*100:+.1f}%  CI[{np.percentile(b,2.5)*100:+.1f},{np.percentile(b,97.5)*100:+.1f}]")
    print(f"  median {np.median(x)*100:+.1f}%  | on $1000/trade: avg ${x.mean()*1000:+.0f}/trade")
    print(f"  per ticker exp/t %:", {tk: round(d[d.ticker==tk]['pnl'].mean()*100,1) for tk in ['SPY','QQQ','IWM']})
    print(f"  calls exp {d[d.right=='C']['pnl'].mean()*100:+.1f}% (n{len(d[d.right=='C'])}) | puts exp {d[d.right=='P']['pnl'].mean()*100:+.1f}% (n{len(d[d.right=='P'])})")


if __name__ == '__main__':
    main()
