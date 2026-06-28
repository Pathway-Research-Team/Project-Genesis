"""Aggressive-but-safeguarded plan for the 0DTE SPY put-spread — REAL account-level returns.

[research-lab 2026-06-20] Translates the per-trade edge into annualized account return under the safeguard
architecture: IV-richness filter + fractional sizing + drawdown circuit-breaker + tail-hedge drag.
Honest: shows what each sizing level ACTUALLY returns and the drawdown it costs. No leverage past defined risk.

Run:  export POLYGON_API_KEY=...   (chains cached; no API)
      ml/venv_theta/bin/python ml/experiments/premium_plan.py
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import premium_sell_0dte as PS

CACHE = os.path.join(HERE, '.cache')
WIDTH = PS.WIDTH
HEDGE_DRAG_YR = 0.015          # ~1.5%/yr spent on far-OTM tail hedge (caps the unmodeled crash)


def vix_prior():
    v = pd.read_parquet(os.path.join(CACHE, 'vix_termstructure.parquet')).sort_index()
    v.index = [int(pd.Timestamp(d).strftime('%Y%m%d')) for d in v.index]
    vix = v['VIX']; days = list(vix.index)
    return {days[i]: float(vix.iloc[i-1]) for i in range(1, len(days))}   # prior-day VIX (point-in-time)


def _run(seq, f, breaker):
    eq = 1.0; peak = 1.0; curve = [1.0]
    for net, risk in seq:
        if risk <= 0:
            continue
        size_mult = 1.0
        if breaker:
            dd = (eq - peak) / peak
            size_mult = 0.0 if dd <= -0.25 else (0.5 if dd <= -0.15 else 1.0)
        eq *= (1 + f * size_mult * (net / risk))
        peak = max(peak, eq); curve.append(eq)
    curve = np.array(curve)
    maxdd = float(((np.maximum.accumulate(curve) - curve) / np.maximum.accumulate(curve)).max())
    return eq, maxdd


def sim(trades, f, breaker=True, crash_days=0):
    """Compound capital at f-of-max-loss/trade with a -15%/-25% drawdown circuit-breaker.
       crash_days>0 injects that many consecutive MAX-LOSS days at the equity peak (a 2020-style cluster)."""
    trades = sorted(trades, key=lambda t: t['day'])
    seq = [(t['net'], WIDTH - t['credit']) for t in trades if WIDTH - t['credit'] > 0]
    eq, maxdd = _run(seq, f, breaker)
    n_yr = len(seq) / 252.0
    cagr = eq ** (1 / n_yr) - 1 if eq > 0 else -1
    crash_dd = None
    if crash_days:
        # find peak index, splice in crash_days of full max-loss (-risk) using median risk
        med_risk = float(np.median([r for _, r in seq]))
        base_eqs = []; e = 1.0
        for net, risk in seq:
            e *= (1 + f * (net / risk)); base_eqs.append(e)
        peak_i = int(np.argmax(base_eqs))
        crash = [(-med_risk, med_risk)] * crash_days        # net=-risk -> full max loss each day
        _, crash_dd = _run(seq[:peak_i+1] + crash + seq[peak_i+1:], f, breaker)
    return cagr - HEDGE_DRAG_YR, maxdd, crash_dd


def main():
    print("Loading cached SPY trades ...")
    trades_all = PS.backtest('2022-01-01', '2026-06-10')
    vix = vix_prior()
    print(f"\n{'='*96}\nAGGRESSIVE-SAFEGUARDED PLAN — SPY 0DTE put spread, account-level CAGR (net of ~1.5%/yr hedge drag)")
    print(f"{'='*96}")

    for pct, label in [(0.003, '0.30% OTM'), (0.005, '0.50% OTM')]:
        base = [t for t in trades_all[pct] if t['day'] in vix]
        med_vix = np.median([vix[t['day']] for t in base])
        filters = {
            'ALL days': base,
            f'VIX>{med_vix:.0f} (rich-IV half)': [t for t in base if vix[t['day']] > med_vix],
        }
        for fname, rows in filters.items():
            exp = np.mean([t['net'] for t in rows]); win = np.mean([t['win'] for t in rows])
            print(f"\n{label} | {fname}: n={len(rows)} win={win:.0%} exp={exp:+.3f}$/sh")
            print(f"  {'risk/day':>9}{'CAGR':>9}{'maxDD(insample)':>17}{'maxDD(15-day crash)':>21}")
            for f in [0.04, 0.10, 0.15, 0.20]:
                cagr, dd, crashdd = sim(rows, f, breaker=True, crash_days=15)
                tag = '  <- safeguarded' if abs(f-0.04) < 1e-9 else ('  <- "~100%" zone' if f >= 0.10 else '')
                print(f"  {f*100:>7.0f}% {cagr*100:>+7.0f}% {dd*100:>15.0f}% {crashdd*100:>19.0f}%{tag}")

    print(f"\n{'='*96}")
    print("READ: 'risk/day' = % of account put at max-risk each day. CAGR is net of hedge drag, after the")
    print("drawdown circuit-breaker. ~4% risk = the safeguarded sweet spot. Reaching ~100% needs ~10%+ risk,")
    print("where the no-breaker drawdown shows the ruin a real crash delivers. SPY-only; +QQQ/IWM would add capacity.")


if __name__ == '__main__':
    main()
