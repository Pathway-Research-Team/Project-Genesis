"""[research-lab loop 2026-06-18] ICT / Smart-Money-Concepts family: Fair Value Gaps + Order Blocks +
Market Bias, AND the relationship between the three (the confluence is the actual ICT trade).

Definitions (3-bar, no lookahead):
  Bullish FVG at bar i: high[i-2] < low[i]  -> gap zone [high[i-2], low[i]] (displacement candle i-1).
  Bullish Order Block: candle i-2 is bearish (the last down candle before the up displacement); OB zone = [low[i-2], high[i-2]].
  Market bias (HTF proxy): price vs session VWAP at entry (bias_up = close>VWAP).
Entry = first later bar that RETRACES into the zone -> enter next-bar open, direction = setup direction.
  FVG-entry  = retrace into the gap   (shallow: low<=low[i] for bull)
  OB-entry   = retrace into the OB candle (deep: low<=high[i-2] for bull)
Exit = same-day RTH close (hold-to-EOD dollars net 5bp). Mirror for bearish.

Variants tested (to isolate the RELATIONSHIP): FVG alone | OB alone | +bias each | FULL confluence
(FVG with a true OB present AND bias-aligned, deep entry). Battery: exp, drift, random-null, day-block CI.
Reuses research_program (grade/boot/null) + ORB/VWAP loaders.
"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'confluence'))
import research_program as RP
import intraday_engine as IE
import orb_5m_20260617 as O
import vwap_20260617 as V

CORE = ['SPY', 'QQQ', 'IWM']
COST = RP.COST
RNG = np.random.default_rng(20260618)
ENTRY_START = pd.Timestamp('09:45').time(); ENTRY_END = pd.Timestamp('15:30').time()


def find_setups(d):
    """Return list of setups: dict(i, dir, fvg_lo, fvg_hi, ob_lo, ob_hi, has_ob)."""
    o = d['Open'].values; h = d['High'].values; l = d['Low'].values; c = d['Close'].values
    out = []
    for i in range(2, len(d)):
        if h[i-2] < l[i]:        # bullish FVG
            ob_bear = c[i-2] < o[i-2]
            out.append(dict(i=i, dir=1, fvg_lo=h[i-2], fvg_hi=l[i], ob_lo=l[i-2], ob_hi=h[i-2], has_ob=ob_bear))
        elif l[i-2] > h[i]:      # bearish FVG
            ob_bull = c[i-2] > o[i-2]
            out.append(dict(i=i, dir=-1, fvg_lo=h[i], fvg_hi=l[i-2], ob_lo=l[i-2], ob_hi=h[i-2], has_ob=ob_bull))
    return out


def trades(df, mode='fvg', bias=False, need_ob=False):
    """mode: 'fvg' (gap retrace) or 'ob' (deeper OB retrace). Returns signed net hold-to-EOD returns."""
    recs = []
    for k, d in O.day_groups(df):
        if len(d) < 12:
            continue
        vw = V.session_vwap(d)
        o = d['Open'].values; h = d['High'].values; l = d['Low'].values; c = d['Close'].values
        tt = d.index.time; n = len(d); eod = c[-1]
        for s in find_setups(d):
            if need_ob and not s['has_ob']:
                continue
            i = s['i']; dirn = s['dir']
            # zone to retrace into
            if mode == 'ob':
                zlo, zhi = s['ob_lo'], s['ob_hi']
            else:
                zlo, zhi = s['fvg_lo'], s['fvg_hi']
            entry_j = None
            for j in range(i + 1, n - 1):
                if not (ENTRY_START <= tt[j] <= ENTRY_END):
                    continue
                touched = (l[j] <= zhi) if dirn > 0 else (h[j] >= zlo)
                if touched:
                    entry_j = j; break
            if entry_j is None:
                continue
            if bias:
                if dirn > 0 and not (c[entry_j] > vw[entry_j]):
                    continue
                if dirn < 0 and not (c[entry_j] < vw[entry_j]):
                    continue
            e = o[entry_j + 1]
            if e <= 0:
                continue
            recs.append((k, dirn, dirn * (eod - e) / e - COST))
    return recs


def adjudicate(name, recs, pool):
    if len(recs) < 40:
        print(f"  {name:<26} n={len(recs)} (underpowered)"); return
    net = np.array([r[2] for r in recs])
    days = np.array([np.datetime64(pd.Timestamp(r[0]).date(), 'D').astype('int64') for r in recs])
    dirs = np.array([r[1] for r in recs]); frac_long = np.mean(dirs > 0)
    exp = net.mean(); win = np.mean(net > 0)
    boot = RP.block_boot_mean(net, days, reps=600); lo, hi = np.percentile(boot, [2.5, 97.5])
    # signed drift baseline + random null
    signed_pool = np.where(RNG.random(len(pool)) < frac_long, pool, -pool)
    nulls = np.array([signed_pool[RNG.integers(0, len(signed_pool), len(net))].mean() for _ in range(1500)])
    p_null = float((nulls >= exp).mean())
    drift = frac_long * RP.expc(pool) + (1 - frac_long) * (-RP.expc(pool))
    flag = ' *EDGE' if (lo > 0 and exp > drift and p_null < 0.05) else ''
    print(f"  {name:<26} n={len(net):4d} %lng={frac_long*100:3.0f} win={win*100:3.0f}% exp={exp*100:+.3f}% "
          f"drift={drift*100:+.3f}% CI[{lo*100:+.3f},{hi*100:+.3f}] nullP={p_null:.2f}{flag}")


def main():
    for tf, lbl in [(5, '5m'), (15, '15m')]:
        bars = {tk: V.to_nm_rth(IE._load_minute(tk), tf) for tk in CORE}
        # same-window long pool for drift/null (entry-window bar -> EOD)
        pool = np.concatenate([V.entry_window_long_pool(bars[tk]) for tk in CORE])
        print(f"\n================ {lbl} — ICT/SMC family (pooled SPY/QQQ/IWM, hold-to-EOD, net 5bp) ================")
        def allt(mode, bias, need_ob):
            r = []
            for tk in CORE:
                r += trades(bars[tk], mode=mode, bias=bias, need_ob=need_ob)
            return r
        adjudicate("FVG alone", allt('fvg', False, False), pool)
        adjudicate("FVG + bias", allt('fvg', True, False), pool)
        adjudicate("OrderBlock alone", allt('ob', False, True), pool)
        adjudicate("OrderBlock + bias", allt('ob', True, True), pool)
        adjudicate("FULL: FVG+OB+bias (deep)", allt('ob', True, True), pool)  # same as OB+bias (OB requires FVG+OB)
        adjudicate("bias-only baseline (FVG dir)", allt('fvg', True, False), pool)
    print("\n('*EDGE' = exp>0, beats drift, CI excludes 0, null p<0.05. Confluence beats parts only if FULL shows edge the parts don't.)")


if __name__ == '__main__':
    main()
