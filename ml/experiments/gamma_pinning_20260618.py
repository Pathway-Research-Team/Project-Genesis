"""[calibration-regime-scientist 2026-06-18] GAMMA-PINNING test (distinct from the KILLED gamma-DIRECTION work).

Prior lab work tested: gamma sign -> FOLLOW/FADE morning move (a DIRECTION bet). Leaning KILL.
This tests a DIFFERENT, more mission-aligned claim: positive dealer-gamma -> dealers DAMPEN moves ->
the day's realized RANGE COMPRESSES and price PINS to a reference. If true, a small-target REVERSION
scalp (fade an intraday extension back toward VWAP/open) should clear cost CONDITIONALLY on hi-pos-gamma
days even though it fails unconditionally.

No-lookahead: classify day t by EOD GEX of day t-1 (known before t opens). SPY only (only ticker with history).
Equity-spread proxy cost 1bp round-trip (SPY is penny-wide); we ALSO report the raw mean-reversion size in bp
so options-economist can race it against the ~0.7% option spread.

Battery: (1) MECHANISM range/|drift| by gamma tercile; (2) reversion forward-edge by tercile w/ day-block CI;
(3) White-style: best-of-family vs the same family on a 2022-2024 IN-SAMPLE / 2025-2026 OOS split.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O

CACHE = os.path.join(HERE, '.cache')
EQ_COST = 1e-4   # 1bp round-trip equity (SPY penny-wide); option spread handled by options-economist
RNG = np.random.default_rng(20260618)


def load_gex():
    g = pd.read_parquet(os.path.join(CACHE, 'gex_history_SPY.parquet'))
    g.index = pd.to_datetime(g.index.astype(int).astype(str), format='%Y%m%d')
    return g.sort_index()


def day_metrics(df5):
    """For each RTH day: open, close, hi, lo, VWAP, and the 11:00 price + extension stats."""
    out = {}
    for k, d in O.day_groups(df5):
        if len(d) < 20:
            continue
        o = d['Open'].values[0]; c = d['Close'].values[-1]
        hi = d['High'].values.max(); lo = d['Low'].values.min()
        tp = (d['High'].values + d['Low'].values + d['Close'].values) / 3.0
        vwap = np.cumsum(tp * d['Volume'].values) / np.maximum(np.cumsum(d['Volume'].values), 1e-9)
        t = d.index.time
        # decision @ 11:00: price, VWAP, and the close
        ab = np.where(t <= pd.Timestamp('11:00').time())[0]
        if len(ab) == 0 or ab[-1] + 1 >= len(d):
            continue
        ti = ab[-1]
        p11 = d['Close'].values[ti]; vwap11 = vwap[ti]
        out[pd.Timestamp(k).date()] = dict(
            o=o, c=c, hi=hi, lo=lo,
            rng=(hi - lo) / o,                 # realized range %
            absdrift=abs(c - o) / o,           # net drift magnitude %
            p11=p11, vwap11=vwap11,
            ext11=(p11 - vwap11) / vwap11,     # 11:00 extension from VWAP
            rest=(c - p11) / p11,              # 11:00 -> close move
        )
    return out


def build():
    g = load_gex()
    dm = day_metrics(O.to_5m_rth(IE._load_minute('SPY')))
    gd = list(g.index); gx = g['gex'].values
    rows = []
    for i in range(1, len(gd)):
        day = gd[i].date()
        if day not in dm:
            continue
        r = dm[day]; rows.append(dict(date=day, year=gd[i].year, prev_gex=gx[i - 1], **r))
    return pd.DataFrame(rows)


def dk(sub):
    return np.array([np.datetime64(d, 'D').astype('int64') for d in sub['date'].values])


def report(net, days, label):
    net = np.asarray(net)
    if len(net) < 20:
        print(f"    {label:<32} n={len(net):3d} (underpowered)"); return None
    exp = net.mean(); win = np.mean(net > 0)
    boot = RP.block_boot_mean(net, days, reps=1500)
    lo, hi = np.percentile(boot, 2.5), np.percentile(boot, 97.5)
    flag = '  <== CI>0 EDGE' if lo > 0 else ''
    print(f"    {label:<32} n={len(net):3d}  exp={exp*100:+.4f}%  win={win:.0%}  "
          f"CI95[{lo*100:+.4f},{hi*100:+.4f}]{flag}")
    return dict(exp=exp, lo=lo, hi=hi)


def fade_scalp(sub):
    """Small-target reversion: at 11:00 fade the VWAP extension (dir = -sign(ext11)),
    target = revert to VWAP, captured as the 11:00->close move in the fade direction. Net 1bp equity."""
    d = -np.sign(sub['ext11'].values)
    net = d * sub['rest'].values - EQ_COST
    m = d != 0
    return net[m], dk(sub)[m]


def main():
    df = build()
    print(f"SPY pinning sample: n={len(df)} days  {df['date'].min()}..{df['date'].max()}")
    q1, q2 = np.percentile(df['prev_gex'], [33, 67])
    df['terc'] = np.where(df['prev_gex'] <= q1, 'T1neg', np.where(df['prev_gex'] <= q2, 'T2mid', 'T3pos'))
    print(f"terciles: T1<={q1/1e9:+.2f}bn  T3>{q2/1e9:+.2f}bn  (neg-gamma {np.mean(df['prev_gex']<0):.0%})\n")

    print("=== MECHANISM: realized range & net drift by prior-day gamma tercile ===")
    print("    (pinning predicts: T3pos has SMALLER range & SMALLER drift than T1neg)")
    for lab in ['T1neg', 'T2mid', 'T3pos']:
        s = df[df['terc'] == lab]
        print(f"    {lab:<7} n={len(s):3d}  range={s['rng'].mean()*100:.3f}%  "
              f"|drift|={s['absdrift'].mean()*100:.3f}%  |ext11|={s['ext11'].abs().mean()*100:.3f}%")

    print("\n=== REVERSION CORR: corr(11:00 extension, rest-of-day move) by tercile ===")
    print("    (pinning predicts: NEGATIVE corr in T3pos = extension reverts)")
    for lab in ['T1neg', 'T2mid', 'T3pos']:
        s = df[df['terc'] == lab]
        if len(s) > 5:
            cc = np.corrcoef(s['ext11'], s['rest'])[0, 1]
            print(f"    {lab:<7} n={len(s):3d}  corr(ext,rest)={cc:+.3f}")

    print("\n=== FADE-EXTENSION SCALP (net 1bp equity), by tercile — full sample ===")
    cells = {}
    for lab in ['T1neg', 'T2mid', 'T3pos', 'ALL']:
        s = df if lab == 'ALL' else df[df['terc'] == lab]
        net, days = fade_scalp(s)
        cells[lab] = report(net, days, f'fade-ext {lab}')

    print("\n=== WHITE-STYLE OOS DISCIPLINE: IS 2022-2024 picks the cell; OOS 2025-2026 confirms ===")
    IS = df[df['year'] <= 2024]; OOS = df[df['year'] >= 2025]
    best_lab, best_exp = None, -9
    print("  IN-SAMPLE (2022-2024):")
    for lab in ['T1neg', 'T2mid', 'T3pos']:
        s = IS[IS['terc'] == lab]
        net, days = fade_scalp(s)
        r = report(net, days, f'IS fade-ext {lab}')
        if r and r['exp'] > best_exp:
            best_exp, best_lab = r['exp'], lab
    print(f"  -> IS best cell: {best_lab} (exp={best_exp*100:+.4f}%). Now confirm OOS:")
    s = OOS[OOS['terc'] == best_lab]
    net, days = fade_scalp(s)
    report(net, days, f'OOS fade-ext {best_lab}')
    print("\n  RAW reversion size (bp) the options-economist must race vs ~0.7% option spread:")
    for lab in ['T1neg', 'T2mid', 'T3pos']:
        s = df[df['terc'] == lab]
        net, _ = fade_scalp(s)
        print(f"    {lab}: mean |captured reversion| = {np.mean(np.abs(s['rest']))*100:.3f}% "
              f"(gross, 11:00->close); fade-edge exp above is net 1bp")


if __name__ == '__main__':
    main()
