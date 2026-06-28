"""Intraday (hourly) arm of the research program — same dollar-first battery as research_program.py,
on hourly RTH bars for SPY/QQQ/IWM (2019-2026). Horizons in HOURLY bars (3 ~= half session, 6 ~= 1 session).
Reuses the exact strategy masks, hold-to-horizon labeling, drift/null/year/ticker/grade machinery.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import indicators as IND


def main():
    data = IE.load_all_hourly()                      # SPY/QQQ/IWM hourly + indicators
    CORE = IE.TICKERS
    avail = {tk: (data[tk][0], data[tk][1]) for tk in CORE}
    print(f"loaded hourly: {CORE} ({len(avail['SPY'][0])} bars each)\n")

    horizons = [3, 6]                                # ~half session, ~1 session
    results = []
    names = RP.strategies(*avail['SPY']).keys()
    for name in names:
        for H in horizons:
            pooled_net, pooled_days, pooled_year, per_ticker, all_net_pool = [], [], [], {}, []
            for tk in CORE:
                df, ind = avail[tk]
                sig = RP.strategies(df, ind)[name]
                net = RP.hold_to_h(df, H)
                v = sig & ~np.isnan(net)
                pooled_net.append(net[v]); pooled_days.append(RP.daykey(df)[v])
                pooled_year.append(pd.to_datetime(df.index).year.values[v])
                all_net_pool.append(net[~np.isnan(net)]); per_ticker[tk] = net[v]
            sn = np.concatenate(pooled_net); sd = np.concatenate(pooled_days)
            sy = np.concatenate(pooled_year); alln = np.concatenate(all_net_pool)
            n = len(sn)
            if n < 30:
                continue
            exp = RP.expc(sn); wr = RP.winrate(sn)
            avgW = sn[sn > 0].mean() if (sn > 0).any() else 0
            avgL = sn[sn < 0].mean() if (sn < 0).any() else 0
            boot = RP.block_boot_mean(sn, sd, reps=600)
            lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
            drift = RP.expc(alln)
            _, _, p_null = RP.random_entry_p(sn, alln, n)
            beats_bh = (exp > drift) and (lo > 0)
            yrs = {y: sn[sy == y] for y in np.unique(sy)}
            yr_exps = {int(y): RP.expc(v) for y, v in yrs.items() if len(v) >= 5}
            best_y = max(yr_exps, key=yr_exps.get) if yr_exps else None
            sn_no_best = sn[sy != best_y] if best_y is not None else sn
            year_ok = (RP.expc(sn_no_best) > 0) if len(sn_no_best) else False
            ticker_ok = all(RP.expc(per_ticker[t]) > 0 and len(per_ticker[t]) >= 15 for t in CORE if len(per_ticker[t]) >= 15)
            spy_exp = RP.expc(per_ticker['SPY']) if len(per_ticker['SPY']) else np.nan
            st = dict(exp=exp, p_null=p_null, maxdd=RP.maxdd(sn), n=n, beats_bh=beats_bh,
                      year_ok=year_ok, ticker_ok=ticker_ok, neigh_ok=True)
            g, why = RP.grade(st)
            results.append(dict(strat=name, H=H, n=n, win=wr, avgW=avgW, avgL=avgL, pf=RP.pf(sn),
                                exp=exp, drift=drift, dd=RP.maxdd(sn), p_null=p_null, spy_exp=spy_exp,
                                grade=g, why=why, yr_exps=yr_exps))
    order = {'A': 0, 'B': 1, 'C': 2, 'Kill': 3}
    results.sort(key=lambda r: (order.get(r['grade'], 9), -r['exp']))
    print("="*120)
    print(f"{'STRATEGY (hourly)':<24}{'H':>3}{'n':>6}{'win':>7}{'avgW':>7}{'avgL':>7}{'PF':>6}{'exp/t':>8}{'drift':>8}{'nullP':>7}{'SPYexp':>8}  GRADE")
    print("="*120)
    for r in results:
        print(f"{r['strat']:<24}{r['H']:>3}{r['n']:>6}{r['win']:>6.0%}{r['avgW']*100:>+7.2f}{r['avgL']*100:>+7.2f}"
              f"{r['pf']:>6.2f}{r['exp']*100:>+7.2f}%{r['drift']*100:>+7.2f}%{r['p_null']:>7.3f}{r['spy_exp']*100:>+7.2f}%  {r['grade']}: {r['why']}")
    for grp, lbl in [('A','A. TRADEABLE'),('B','B. WATCHLIST'),('Kill','C. KILLED')]:
        gr = [r for r in results if r['grade']==grp]
        print(f"\n### INTRADAY {lbl} ({len(gr)})")
        for r in gr:
            print(f"  {r['strat']} H{r['H']}h: exp {r['exp']*100:+.3f}%/t vs drift {r['drift']*100:+.3f}%, nullP {r['p_null']:.3f}, win {r['win']:.0%}, n{r['n']} | {r['why']}")


if __name__ == '__main__':
    main()
