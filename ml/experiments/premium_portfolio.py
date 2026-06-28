"""SPY+QQQ portfolio sim for the 0DTE put-spread plan (IWM dropped — its CI straddles 0).

[research-lab 2026-06-21] Combines the two validated single-name edges. SPY/QQQ are ~0.9 correlated, so the
diversification helps NORMAL-day variance but NOT the crash (they breach together). Quantifies the real uplift.

Run:  set -a && source .env.research.local && set +a ; export POLYGON_API_KEY=...
      ml/venv_theta/bin/python ml/experiments/premium_portfolio.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS

CACHE = os.path.join(HERE, '.cache')
WIDTH = PS.WIDTH
HEDGE = 0.015


def ror_by_day(ticker, pct=0.003):
    PS.TICKER = ticker
    rows = PS.backtest('2022-01-01', '2026-06-10')[pct]
    return {t['day']: t['net'] / (WIDTH - t['credit']) for t in rows if WIDTH - t['credit'] > 0}


def vix_prior():
    v = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet')).sort_index()
    v.index = [int(pd.Timestamp(d).strftime('%Y%m%d')) for d in v.index]
    return {list(v.index)[i]: float(v['VIX'].iloc[i - 1]) for i in range(1, len(v))}


def sim(day_rets, f, breaker=True):
    eq = peak = 1.0; curve = [1.0]
    for d in sorted(day_rets):
        r = day_rets[d]
        m = 1.0
        if breaker:
            dd = (eq - peak) / peak
            m = 0.0 if dd <= -0.25 else (0.5 if dd <= -0.15 else 1.0)
        eq *= (1 + f * m * r); peak = max(peak, eq); curve.append(eq)
    curve = np.array(curve); yrs = len(day_rets) / 252
    cagr = eq ** (1 / yrs) - 1 if eq > 0 else -1
    dd = float(((np.maximum.accumulate(curve) - curve) / np.maximum.accumulate(curve)).max())
    return cagr - HEDGE, dd


def main():
    print("Loading SPY & QQQ trades (cached) ...")
    spy = ror_by_day('SPY'); qqq = ror_by_day('QQQ')
    vix = vix_prior()
    common = sorted(set(spy) & set(qqq) & set(vix))
    print(f"common trading days: {len(common)}")
    # daily portfolio return-on-deployed-risk: split each day's risk budget 50/50 across SPY+QQQ
    port = {d: 0.5 * spy[d] + 0.5 * qqq[d] for d in common}
    spy_only = {d: spy[d] for d in common}
    qqq_only = {d: qqq[d] for d in common}
    # rich-IV variant
    rich = [d for d in common if vix[d] > 17]
    port_rich = {d: port[d] for d in rich}

    # correlation of the two single-name daily RoRs (diversification reality check)
    s = np.array([spy[d] for d in common]); q = np.array([qqq[d] for d in common])
    print(f"corr(SPY-day, QQQ-day RoR) = {np.corrcoef(s, q)[0,1]:.2f}  (high => crash hits both)\n")

    print(f"{'config':<26}{'risk/day':>9}{'CAGR':>8}{'maxDD':>8}")
    for name, dr in [('SPY only', spy_only), ('QQQ only', qqq_only),
                     ('SPY+QQQ (50/50)', port), ('SPY+QQQ rich-IV (VIX>17)', port_rich)]:
        for f in [0.04, 0.06]:
            cagr, dd = sim(dr, f)
            print(f"{name:<26}{f*100:>8.0f}%{cagr*100:>+7.0f}%{dd*100:>7.0f}%")
        print()
    print("NOTE: risk/day is the TOTAL daily risk budget (split across names). maxDD net of breaker + hedge drag.")
    print("Diversification lifts CAGR-per-drawdown on normal days; the ~0.9 corr means it does NOT cut crash risk.")


if __name__ == '__main__':
    main()
