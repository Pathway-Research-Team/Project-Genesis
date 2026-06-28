"""[research-lab loop 2026-06-17] Test-queue item #5: does carrying OVERNIGHT change the picture?
Every prior intraday test exited at the close, discarding the overnight component. Index ETFs are known
to earn most of their drift overnight. Decompose the daily return and test it honestly.

  overnight_ret[d] = open[d]/close[d-1] - 1     (buy MOC, sell next MOO)
  intraday_ret[d]  = close[d]/open[d]   - 1     (buy MOO, sell same-day MOC)
  full_ret[d]      = close[d]/close[d-1]- 1     (buy & hold)

Strategies (daily; one round-trip/day for the traded ones):
  ON_all : hold overnight every night         net = overnight_ret - cost
  ID_all : hold intraday every day            net = intraday_ret  - cost
  ON_up  : overnight only when close[d-1] > SMA50 (uptrend regime)   [selective]
  ON_dn  : overnight only after a DOWN day (overnight mean-reversion) [selective]

HONEST COST REALITY: trading every day = ~250 round-trips/yr. At 5bp that is ~12.5%/yr of cost drag,
which can exceed the entire overnight premium. So we report 1bp / 2bp / 5bp side by side and annualize.

Markets: SPY/QQQ/IWM. Window: 2010-01-01 .. present (multi-regime, official daily auction OHLC from cache).
Gates: expectancy net cost; vs buy-and-hold full; random-NIGHT null (selective only — always-in is degenerate
vs its own B&H); year-by-year; per-ticker; gap-risk tail & maxDD; SMA-length neighborhood.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP

CORE = ['SPY', 'QQQ', 'IWM']
RNG = np.random.default_rng(20260617)
START = pd.Timestamp('2010-01-01')


def series(tk):
    df = RP.load_daily(tk)
    idx = df.index.tz_localize(None) if getattr(df.index, 'tz', None) is not None else df.index
    df = df[idx >= START]
    o = df['Open'].values; c = df['Close'].values
    prev_c = np.r_[np.nan, c[:-1]]
    on = o / prev_c - 1.0
    idr = c / o - 1.0
    full = c / prev_c - 1.0
    sma50 = pd.Series(c, index=df.index).rolling(50).mean().values
    prev_sma = np.r_[np.nan, sma50[:-1]]
    prev_full = np.r_[np.nan, full[:-1]]
    year = pd.to_datetime(df.index).year.values
    day = RP.daykey(df)
    valid = ~np.isnan(on) & ~np.isnan(idr)
    return dict(on=on, idr=idr, full=full, prev_c=prev_c, prev_sma=prev_sma,
                prev_full=prev_full, year=year, day=day, valid=valid, n=len(df),
                idx=df.index)


def ann(mean_daily, ntrade_per_year=252):
    return (1 + mean_daily) ** ntrade_per_year - 1


def stats(net, days, years, label):
    net = net[~np.isnan(net)]
    exp = RP.expc(net); wr = RP.winrate(net)
    aw = net[net > 0].mean() if (net > 0).any() else 0.0
    al = net[net < 0].mean() if (net < 0).any() else 0.0
    boot = RP.block_boot_mean(net, days[:len(net)] if len(days) == len(net) else days, reps=600)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    tail1 = np.percentile(net, 1)   # 1% worst day
    return dict(label=label, n=len(net), win=wr, avgW=aw, avgL=al, pf=RP.pf(net),
                exp=exp, ci_lo=lo, ci_hi=hi, dd=RP.maxdd(net), tail1=tail1)


def main():
    S = {tk: series(tk) for tk in CORE}
    for tk in CORE:
        print(f"{tk}: {S[tk]['n']} daily bars  {S[tk]['idx'].min().date()} .. {S[tk]['idx'].max().date()}")
    print()

    # ---- pooled gross expectancy of each leg (no cost) and win rate ----
    print("GROSS daily expectancy & win-rate (pooled SPY/QQQ/IWM, 2010-present, no cost):")
    for leg in ('on', 'idr', 'full'):
        x = np.concatenate([S[tk][leg][S[tk]['valid']] for tk in CORE])
        print(f"  {leg:4s}: mean/day {x.mean()*100:+.4f}%  win {np.mean(x>0):.1%}  ann {ann(x.mean())*100:+.1f}%/yr")
    print("  -> the equity premium is an OVERNIGHT phenomenon; intraday is the leftover.\n")

    # ---- strategies at 1/2/5 bp ----
    defs = [
        ('ON_all', lambda s: (s['on'], s['valid'])),
        ('ID_all', lambda s: (s['idr'], s['valid'])),
        ('ON_up',  lambda s: (s['on'], s['valid'] & (s['prev_c'] > s['prev_sma']))),
        ('ON_dn',  lambda s: (s['on'], s['valid'] & (s['prev_full'] < 0))),
    ]
    for cost_bp in (1, 2, 5):
        cost = cost_bp * 1e-4
        print(f"===== COST {cost_bp}bp round-trip =====")
        print(f"{'strategy':<8}{'n':>7}{'win':>7}{'avgW':>8}{'avgL':>8}{'PF':>6}{'exp/day':>10}{'ann':>9}"
              f"{'ci_lo/day':>11}{'maxDD':>8}{'tail1%':>8}")
        rowcache = {}
        for name, fn in defs:
            nets = []; days = []; years = []
            for tk in CORE:
                s = S[tk]; leg, mask = fn(s)
                net = (leg - cost)[mask]
                nets.append(net); days.append(s['day'][mask]); years.append(s['year'][mask])
            net = np.concatenate(nets); day = np.concatenate(days); yr = np.concatenate(years)
            st = stats(net, day, yr, name); st['yr'] = {int(y): RP.expc(net[yr == y]) for y in np.unique(yr)}
            st['per_tk'] = {}
            for tk in CORE:
                s = S[tk]; leg, mask = fn(s); ntk = (leg - cost)[mask]
                st['per_tk'][tk] = RP.expc(ntk)
            rowcache[name] = (st, net, day, yr)
            print(f"{name:<8}{st['n']:>7}{st['win']:>7.1%}{st['avgW']*100:>+8.3f}{st['avgL']*100:>+8.3f}"
                  f"{st['pf']:>6.2f}{st['exp']*100:>+9.4f}%{ann(st['exp'])*100:>+8.1f}%"
                  f"{st['ci_lo']*100:>+10.4f}%{st['dd']*100:>+7.1f}%{st['tail1']*100:>+7.2f}%")
        # buy & hold full (cost once, negligible) as the benchmark
        bh = np.concatenate([S[tk]['full'][S[tk]['valid']] for tk in CORE])
        print(f"{'B&H':<8}{len(bh):>7}{np.mean(bh>0):>7.1%}{'':>8}{'':>8}{'':>6}{bh.mean()*100:>+9.4f}%"
              f"{ann(bh.mean())*100:>+8.1f}%{'':>11}{RP.maxdd(bh)*100:>+7.1f}%{np.percentile(bh,1)*100:>+7.2f}%")
        if cost_bp == 5:
            # selective gates at the strict cost: random-night null + beats always-in
            print("\n  Selective gates @5bp:")
            on_all_exp = rowcache['ON_all'][0]['exp']
            for name in ('ON_up', 'ON_dn'):
                st, net, day, yr = rowcache[name]
                # random-night null: sample same count of nights from the ON_all pool
                pool = np.concatenate([(S[tk]['on'] - 5e-4)[S[tk]['valid']] for tk in CORE])
                nulls = np.array([pool[RNG.integers(0, len(pool), st['n'])].mean() for _ in range(2000)])
                p = float((nulls >= st['exp']).mean())
                yrvals = list(st['yr'].values()); pos_years = np.mean([v > 0 for v in yrvals])
                print(f"    {name}: exp {st['exp']*100:+.4f}%/night vs ON_all {on_all_exp*100:+.4f}; "
                      f"random-night p={p:.3f}; years>0 {pos_years:.0%}; per-ticker "
                      + ' '.join(f"{tk}:{e*100:+.4f}" for tk, e in st['per_tk'].items()))
        print()

    # ---- year-by-year for ON_all and ID_all at 2bp (the realistic cost for these ETFs) ----
    print("Year-by-year exp/day @2bp (ON_all vs ID_all), pooled:")
    cost = 2e-4
    for name, fn in [('ON_all', defs[0][1]), ('ID_all', defs[1][1])]:
        nets = []; years = []
        for tk in CORE:
            s = S[tk]; leg, mask = fn(s); nets.append((leg - cost)[mask]); years.append(s['year'][mask])
        net = np.concatenate(nets); yr = np.concatenate(years)
        line = ' '.join(f"{y}:{RP.expc(net[yr==y])*100:+.3f}" for y in np.unique(yr))
        print(f"  {name}: {line}")

    # ---- SMA neighborhood for ON_up @2bp ----
    print("\nNeighborhood (ON_up trend filter SMA length) @2bp, pooled exp/night:")
    cost = 2e-4
    for L in (20, 50, 100, 150, 200):
        nets = []
        for tk in CORE:
            df = RP.load_daily(tk); _ix = df.index.tz_localize(None) if getattr(df.index,'tz',None) is not None else df.index; df = df[_ix >= START]
            c = df['Close'].values; sma = pd.Series(c, index=df.index).rolling(L).mean().values
            o = df['Open'].values; prev_c = np.r_[np.nan, c[:-1]]; prev_sma = np.r_[np.nan, sma[:-1]]
            on = o / prev_c - 1.0
            mask = ~np.isnan(on) & (prev_c > prev_sma)
            nets.append((on - cost)[mask])
        net = np.concatenate(nets)
        print(f"  SMA{L:>3}: n={len(net):5d}  exp {RP.expc(net)*100:+.4f}%/night  win {RP.winrate(net):.1%}")


if __name__ == '__main__':
    main()
