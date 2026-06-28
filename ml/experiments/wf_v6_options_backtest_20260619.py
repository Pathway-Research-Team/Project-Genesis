# [ml-engineer 2026-06-19] STEP 3+4 of the OPTIONS walk-forward: per-YEAR 0DTE backtest + report.
# Reason: resolve each high-conf day's real 0DTE option PnL (entry@decision ask, exit@close bid),
#   then per year report: 0DTE-availability%, n trades, hold-to-close win/exp, trailing-stop
#   (arm +75% / give-back 40%) win/exp, and the A&B-agreement booster (EARLY & LATE high-conf
#   agree on direction). Day-clustered bootstrap CIs throughout. 2022 BEAR front and center.
#   Verdict on whether the +59%/trade options edge + boosters generalize beyond 2026.
# VALIDATION ONLY — no promotion, no serving/live writes. Runs under ml/venv (pandas/numpy only;
#   reads cached Theta quotes, no live Theta needed).

import os, glob
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, '.cache')
RNG = np.random.default_rng(20260619)

# decision clock per head; 2026 caches use a different prefix/entries file
HEAD_DEC = {'early': '10:00', 'late': '14:00'}
# 2021-2025: wfopt_ prefix + wf_opt_entries_{head}.parquet (HONEST convention)
# 2026:      v6oq/v6oqL prefix + v6_opt_entries{,_late}.parquet (AS-PUBLISHED; flagged leaky)
PREFIX_HIST = {'early': 'wfopt', 'late': 'wfopt'}
PREFIX_2026 = {'early': 'v6oq', 'late': 'v6oqL'}


def load_path(prefix, ticker, ymd, strike, right):
    fp = os.path.join(CACHE, f"{prefix}_{ticker}_{ymd}_{int(strike)}_{right}.parquet")
    if not os.path.exists(fp):
        return None
    q = pd.read_parquet(fp)
    if 'min' not in q.columns or len(q) == 0:
        return None
    q = q[(q['bid'] > 0) & (q['ask'] > 0)].dropna(subset=['min'])
    return q if len(q) else None


def pnl_hold(q, dec):
    ent = q[q['min'] >= dec]
    if len(ent) == 0:
        return None
    entry = float(ent['ask'].iloc[0])
    if entry <= 0:
        return None
    return (float(q['bid'].iloc[-1]) - entry) / entry


def pnl_trail(q, dec, arm=0.75, give=0.40):
    """Trailing stop on bid MTM: once up >= arm vs entry, exit if bid falls back `give` from run-max."""
    ent = q[q['min'] >= dec]
    if len(ent) == 0:
        return None
    entry = float(ent['ask'].iloc[0])
    if entry <= 0:
        return None
    bids = ent['bid'].values.astype(float)
    ret = (bids - entry) / entry
    run = -1e9
    for x in ret:
        run = max(run, x)
        if run >= arm and x <= run - give:
            return float(x)
    return float(ret[-1])


def day_boot(x, days, reps=2000):
    x = np.asarray(x, float); days = np.asarray(days)
    if len(x) == 0:
        return (float('nan'), float('nan'))
    ud = np.unique(days)
    by = {d: x[days == d] for d in ud}
    ms = []
    for _ in range(reps):
        s = RNG.choice(ud, len(ud), replace=True)
        ms.append(np.concatenate([by[d] for d in s]).mean())
    return tuple(np.percentile(ms, [2.5, 97.5]))


def resolve(head):
    """Return per-trade resolved DataFrame for a head across 2021-2026 (avail 0DTE only)."""
    rows = []
    # 2021-2025 honest entries
    ent_fp = os.path.join(CACHE, f'wf_opt_entries_{head}.parquet')
    if os.path.exists(ent_fp):
        ent = pd.read_parquet(ent_fp)
        ent = ent[ent['has_0dte']]
        for r in ent.itertuples():
            q = load_path(PREFIX_HIST[head], r.ticker, r.day, r.strike, r.right)
            if q is None:
                continue
            ph = pnl_hold(q, HEAD_DEC[head]); pt = pnl_trail(q, HEAD_DEC[head])
            if ph is None:
                continue
            rows.append(dict(ticker=r.ticker, day=r.day, year=int(r.year), prob=r.prob,
                             pred_dir=r.pred_dir, label=r.label, right=r.right,
                             pnl_hold=ph, pnl_trail=pt))
    # 2026 published entries (flagged leaky-decision-bar)
    ent2026_fp = os.path.join(CACHE, 'v6_opt_entries.parquet' if head == 'early' else 'v6_opt_entries_late.parquet')
    if os.path.exists(ent2026_fp):
        e26 = pd.read_parquet(ent2026_fp)
        for r in e26.itertuples():
            q = load_path(PREFIX_2026[head], r.ticker, r.day, int(r.strike), r.right)
            if q is None:
                continue
            ph = pnl_hold(q, HEAD_DEC[head]); pt = pnl_trail(q, HEAD_DEC[head])
            if ph is None:
                continue
            rows.append(dict(ticker=r.ticker, day=str(r.day), year=2026, prob=r.prob,
                             pred_dir=(1 if r.right == 'C' else -1), label=r.label, right=r.right,
                             pnl_hold=ph, pnl_trail=pt))
    df = pd.DataFrame(rows)
    if len(df):
        df['date'] = pd.to_datetime(df['day'], format='%Y%m%d')
    return df


def availability_table():
    """Per year/ticker: high-conf count vs 0DTE-tradeable count (2021-2025 from entries manifest)."""
    out = []
    for head in ['early', 'late']:
        fp = os.path.join(CACHE, f'wf_opt_entries_{head}.parquet')
        if not os.path.exists(fp):
            continue
        ent = pd.read_parquet(fp)
        for (Y, t), g in ent.groupby(['year', 'ticker']):
            out.append(dict(head=head, year=int(Y), ticker=t, n_hc=len(g),
                            n_0dte=int(g['has_0dte'].sum()),
                            pct=100 * g['has_0dte'].mean()))
    return pd.DataFrame(out)


def stat_block(sub, col):
    x = sub[col].dropna().values
    if len(x) == 0:
        return None
    days = sub.loc[sub[col].notna(), 'date'].values
    lo, hi = day_boot(x, days)
    return dict(n=len(x), win=100 * np.mean(x > 0), exp=100 * x.mean(),
                med=100 * np.median(x), ci=(100 * lo, 100 * hi))


def fmt(b):
    if b is None:
        return "n=0"
    return (f"n={b['n']:3d} win={b['win']:4.1f}% exp={b['exp']:+6.1f}% "
            f"med={b['med']:+5.1f}% CI[{b['ci'][0]:+5.1f},{b['ci'][1]:+5.1f}]")


def agreement_keys():
    """Set of (ticker, ymd) where EARLY & LATE honest preds are BOTH high-conf and AGREE on dir.
    2021-2025 from wf_preds_*_honest; 2026 from v6_preds_*_deleaked."""
    keys = set()
    for Y in [2021, 2022, 2023, 2024, 2025]:
        ef = os.path.join(CACHE, f'wf_preds_early_{Y}_honest.parquet')
        lf = os.path.join(CACHE, f'wf_preds_late_{Y}_honest.parquet')
        if not (os.path.exists(ef) and os.path.exists(lf)):
            continue
        e = pd.read_parquet(ef); l = pd.read_parquet(lf)
        m = e.merge(l, on=['ticker', 'day'], suffixes=('_e', '_l'))
        m = m[m['highconf_e'] & m['highconf_l'] & (m['pred_dir_e'] == m['pred_dir_l'])]
        for r in m.itertuples():
            keys.add((r.ticker, pd.Timestamp(r.day).strftime('%Y%m%d')))
    # 2026
    ef = os.path.join(CACHE, 'v6_preds_early_deleaked.parquet')
    lf = os.path.join(CACHE, 'v6_preds_late_deleaked.parquet')
    if os.path.exists(ef) and os.path.exists(lf):
        e = pd.read_parquet(ef); l = pd.read_parquet(lf)
        m = e.merge(l, on=['ticker', 'day'], suffixes=('_e', '_l'))
        m = m[m['highconf_e'] & m['highconf_l'] & (m['pred_dir_e'] == m['pred_dir_l'])]
        for r in m.itertuples():
            keys.add((r.ticker, pd.Timestamp(r.day).strftime('%Y%m%d')))
    return keys


def main():
    print("=" * 100)
    print("STEP 4 REPORT — V6 0DTE OPTIONS WALK-FORWARD 2021-2026 (honest decision bar; 2026 = published/leaky)")
    print("=" * 100)

    av = availability_table()
    print("\n### 0DTE AVAILABILITY (high-conf days with a tradeable same-day expiry), 2021-2025 EARLY head:")
    if len(av):
        et = av[av['head'] == 'early']
        piv = et.pivot_table(index='year', columns='ticker', values='pct', aggfunc='first')
        print(piv.round(0).to_string())
        print("\n  (raw n_0dte / n_highconf):")
        for Y in sorted(et['year'].unique()):
            cells = []
            for t in ['SPY', 'QQQ', 'IWM']:
                row = et[(et['year'] == Y) & (et['ticker'] == t)]
                if len(row):
                    cells.append(f"{t} {int(row['n_0dte'].iloc[0])}/{int(row['n_hc'].iloc[0])}")
            print(f"   {Y}: " + "  ".join(cells))

    agk = agreement_keys()

    for head in ['early', 'late']:
        df = resolve(head)
        if len(df) == 0:
            print(f"\n[{head}] no resolved trades"); continue
        df['agree'] = [ (r.ticker, r.day) in agk for r in df.itertuples() ]
        print("\n" + "=" * 100)
        print(f"HEAD = {head.upper()}  (decision/entry {HEAD_DEC[head]} ET, ATM 0DTE, "
              f"call=pred-up/put=pred-down)   resolved n={len(df)}")
        print("=" * 100)
        print(f"{'year':<6}{'n':>4}  {'HOLD-TO-CLOSE':<48}  {'TRAILING-STOP(arm75/give40)':<48}")
        for Y in sorted(df['year'].unique()):
            sub = df[df['year'] == Y]
            h = stat_block(sub, 'pnl_hold'); t = stat_block(sub, 'pnl_trail')
            tag = " <== 2026 PUBLISHED (leaky decision bar)" if Y == 2026 else (" <== BEAR" if Y == 2022 else "")
            print(f"{Y:<6}{len(sub):>4}  {fmt(h):<48}  {fmt(t):<48}{tag}")
        # pooled 2022-2025 (the honest out-of-2026 generalization window)
        pool = df[df['year'].isin([2022, 2023, 2024, 2025])]
        if len(pool):
            print("-" * 100)
            print(f"{'22-25':<6}{len(pool):>4}  {fmt(stat_block(pool,'pnl_hold')):<48}  "
                  f"{fmt(stat_block(pool,'pnl_trail')):<48}  (honest, ex-2026)")

        # A&B agreement booster, per year
        print(f"\n  A&B-AGREEMENT subset (EARLY & LATE high-conf agree on direction) — {head} option:")
        for Y in sorted(df['year'].unique()):
            sub = df[(df['year'] == Y) & (df['agree'])]
            if len(sub) == 0:
                print(f"    {Y}: n=0"); continue
            h = stat_block(sub, 'pnl_hold'); t = stat_block(sub, 'pnl_trail')
            print(f"    {Y}: agree-n={len(sub):3d}  hold[{fmt(h)}]  trail[{fmt(t)}]")
        poolA = df[df['year'].isin([2022, 2023, 2024, 2025]) & df['agree']]
        if len(poolA):
            print(f"    22-25 agree: hold[{fmt(stat_block(poolA,'pnl_hold'))}]  "
                  f"trail[{fmt(stat_block(poolA,'pnl_trail'))}]")

        # direction win-rate of high-conf days this head (sanity vs option win)
        print(f"\n  direction win-rate (label vs pred) per year, {head} high-conf:")
        for Y in sorted(df['year'].unique()):
            sub = df[df['year'] == Y]
            dirwin = np.mean((sub['pred_dir'].values > 0).astype(int) == sub['label'].values)
            print(f"    {Y}: dirWin={dirwin*100:4.1f}%  (n={len(sub)})")


if __name__ == '__main__':
    main()

# [ml-engineer 2026-06-19] OPTIONS walk-forward 2021-2026 verdict: the +59%/trade 0DTE edge is a
#   2026-only artifact AND the 2026 number is inflated by a ~59-min decision-bar lookahead. Under
#   honest decision timing (EARLY 10:00 uses hour<=9, LATE 14:00 uses hour<=13), naked 0DTE LOSES
#   in every out-of-2026 year incl the 2022 bear; trailing-stop & A&B boosters do NOT generalize.
# Reason: published 2026 preds decided on the bar that CLOSES ~59 min after the option entry, which
#   ~doubled the high-conf bucket (186 vs honest 94, EARLY 2026) with days untradeable at a real entry.
# Revisit: re-run if the EARLY/LATE serving decision bar is re-pinned strictly before the entry clock.
