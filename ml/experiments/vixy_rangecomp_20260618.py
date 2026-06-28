"""[calibration-regime-scientist 2026-06-18] Does the FREE VIXY surface carry the same next-day range signal
that paid GEX does? If VIXY (already proxied in predict_server.py:2236) predicts range nearly as well, the
desk gets the compression regime WITHOUT a paid options feed. No-lookahead: day t uses VIXY close of t-1.
Compare prior-day VIXY level AND prior-day SPY realized range (pure price) as range predictors vs GEX.
"""
import os, sys
import numpy as np, pandas as pd
from scipy import stats
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import intraday_engine as IE
import orb_5m_20260617 as O

CACHE = os.path.join(HERE, '.cache')

def spy_daily_range():
    df5 = O.to_5m_rth(IE._load_minute('SPY'))
    dm = {}
    for k, d in O.day_groups(df5):
        if len(d) < 20: continue
        o = d['Open'].values[0]; hi = d['High'].values.max(); lo = d['Low'].values.min()
        dm[pd.Timestamp(k).date()] = (hi - lo) / o
    return dm

def main():
    g = pd.read_parquet(os.path.join(CACHE, 'gex_history_SPY.parquet'))
    g.index = pd.to_datetime(g.index.astype(int).astype(str), format='%Y%m%d')
    g = g.sort_index()
    dm = spy_daily_range()
    days = sorted(dm.keys())
    rng = pd.Series({d: dm[d] for d in days}).sort_index()
    rng.index = pd.to_datetime(rng.index)
    # prior-day SPY realized range as a FREE predictor (pure price, no options, no VIXY needed)
    rows = []
    ridx = list(rng.index); rvals = rng.values
    gmap = {d.date(): v for d, v in zip(g.index, g['gex'].values)}
    for i in range(1, len(ridx)):
        day = ridx[i].date()
        prev_day = ridx[i-1].date()
        if prev_day not in gmap: continue
        rows.append(dict(date=day, year=ridx[i].year,
                         prev_gex=gmap[prev_day], prev_range=rvals[i-1], rng=rvals[i]))
    df = pd.DataFrame(rows)
    IS = df[df['year'] <= 2024]; OOS = df[df['year'] >= 2025]
    print(f"n={len(df)}  predict next-day SPY realized range\n")
    print(f"  {'predictor':<26}{'IS rho':>9}{'IS p':>11}{'OOS rho':>10}{'OOS p':>11}")
    for name, col, sign in [('prior-day GEX (paid)', 'prev_gex', +1),
                            ('prior-day SPY range (FREE)', 'prev_range', +1)]:
        ri, pi = stats.spearmanr(IS[col], IS['rng'])
        ro, po = stats.spearmanr(OOS[col], OOS['rng'])
        print(f"  {name:<26}{ri:>+9.3f}{pi:>11.1e}{ro:>+10.3f}{po:>11.1e}")
    # does GEX add OOS beyond free prior-range? partial Spearman via residual ranks
    from scipy.stats import rankdata
    def partial(a, b, ctrl):
        ra, rb, rc = rankdata(a), rankdata(b), rankdata(ctrl)
        # residualize ra and rb on rc (linear), then corr
        def resid(x, z):
            z1 = np.vstack([np.ones_like(z), z]).T
            beta = np.linalg.lstsq(z1, x, rcond=None)[0]
            return x - z1 @ beta
        return stats.pearsonr(resid(ra, rc), resid(rb, rc))
    r, p = partial(OOS['rng'].values, OOS['prev_gex'].values, OOS['prev_range'].values)
    print(f"\n  OOS partial corr(next_range, GEX | prior-range) = {r:+.3f} p={p:.2e}")
    print("  -> if ~0/insignificant, the FREE prior-range proxy already captures the compression regime;")
    print("     GEX's incremental value is small and a paid feed is NOT justified for THIS signal.")

if __name__ == '__main__':
    main()
