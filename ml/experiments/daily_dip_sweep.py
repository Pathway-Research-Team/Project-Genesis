# [ml-engineer 2026-06-20] GATE 6 parameter-neighborhood SWEEP for daily dip-in-uptrend.
# Reason: is the +0.8%/trade dip-timing edge a smooth robust island or a fragile overfit spike?
#         Sweep z x sma x hold x entry on SPY (spot-check QQQ/IWM), report surface + multiple-testing deflation.
# Revisit: stable; reuses the FROZEN signal/entry/exit defs from daily_dip_lib (no redefinition).
"""
GATE 6 -- parameter neighborhood. Reuses daily_dip_lib's exact signal/entry/exit/null mechanics.

Grid (per ticker):
    z    in {-1.5, -2, -2.5, -3}
    sma  in {100, 150, 200}
    hold in {5, 10, 15, 20}
    entry in {D_close (optimistic), D1_open (honest)}
    exit = open (honest), cost = 2bp primary (per-cell cost sensitivity not re-run; baseline showed cost-insensitive)

For each cell we record (per-trade table, overlaps allowed):
    n_trades, mean_ret_net, win_pct, AND the random-uptrend-day null p_mean (dip-TIMING significance vs drift),
    PLUS single-position-vs-B&H Sharpe/CAGR/maxDD (the real dollar judge).

Multiple-testing deflation:
    n_configs counted; Bonferroni alpha = 0.05/n_configs; also Benjamini-Hochberg FDR on the null p_mean column.
    A cell "survives timing" if its null p_mean < 0.05 raw; "survives deflated" if < Bonferroni and BH-FDR.

Usage:
    ml/venv/bin/python ml/experiments/daily_dip_sweep.py            # SPY full grid + QQQ/IWM honest spot-check
"""
import os, sys, json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import daily_dip_lib as L

COST = 2e-4   # 2bp primary (baseline JSON proved cost-insensitivity 1/2/5bp: win unchanged, mean shifts <3bp)
EXIT = 'open' # honest exit
Z_GRID    = [-1.5, -2.0, -2.5, -3.0]
SMA_GRID  = [100, 150, 200]
HOLD_GRID = [5, 10, 15, 20]
ENTRY_GRID = ['D_close', 'D1_open']

# null draws: smaller for the sweep (speed), still stable to ~0.01 on p
NULL_DRAWS = 2000


def one_cell(tk_frames, tk, z, sma, hold, entry):
    """Compute one grid cell. tk_frames caches the signal frame per (tk, z, sma)."""
    key = (tk, z, sma)
    if key not in tk_frames:
        tk_frames[key] = L.compute_signal_frame(L.load_daily(tk), z_thresh=z, sma_window=sma)
    sf = tk_frames[key]
    sig_pos = np.where(sf['signal'].values)[0]
    trades = L.all_signal_trades(sf, hold, entry, EXIT, COST)
    if trades is None or len(trades['ret_net']) == 0:
        return {'tk': tk, 'z': z, 'sma': sma, 'hold': hold, 'entry': entry,
                'n': 0, 'mean': float('nan'), 'win': float('nan'),
                'p_mean': float('nan'), 'sharpe': float('nan'), 'bh_sharpe': float('nan'),
                'cagr': float('nan'), 'bh_cagr': float('nan'), 'maxdd': float('nan'),
                'bh_maxdd': float('nan'), 'tim': float('nan'), 'rpde_ratio': float('nan')}
    r = trades['ret_net']
    null = L.random_uptrend_null(sf, sig_pos, hold, entry, EXIT, COST, n_draws=NULL_DRAWS)
    strat_eq, taken, exposed = L.single_position_curve(sf, hold, entry, EXIT, COST)
    bh_eq = L.buy_hold_curve(sf, cost=COST)
    sm = L.curve_metrics(strat_eq, exposed_mask=exposed)
    bm = L.curve_metrics(bh_eq, exposed_mask=None)
    return {
        'tk': tk, 'z': z, 'sma': sma, 'hold': hold, 'entry': entry,
        'n': int(len(r)), 'mean': float(np.mean(r)), 'win': float(np.mean(r > 0)),
        'p_mean': float(null['p_mean_ge_obs']), 'p_win': float(null['p_win_ge_obs']),
        'sharpe': float(sm['sharpe']), 'bh_sharpe': float(bm['sharpe']),
        'cagr': float(sm['cagr']), 'bh_cagr': float(bm['cagr']),
        'maxdd': float(sm['max_drawdown']), 'bh_maxdd': float(bm['max_drawdown']),
        'tim': float(sm['time_in_market_pct']),
        'rpde_ratio': float(sm['return_per_day_exposed'] / bm['return_per_day_exposed'])
        if bm['return_per_day_exposed'] else float('nan'),
        'n_taken': len(taken),
    }


def bh_fdr(pvals, alpha=0.05):
    """Benjamini-Hochberg: return boolean mask of rejected (significant after FDR) and the threshold."""
    p = np.asarray(pvals, dtype=float)
    ok = ~np.isnan(p)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return np.zeros_like(p, dtype=bool), float('nan')
    order = idx[np.argsort(p[idx])]
    m = len(order)
    thresh = alpha * (np.arange(1, m + 1) / m)
    sorted_p = p[order]
    passed = sorted_p <= thresh
    rej = np.zeros_like(p, dtype=bool)
    if passed.any():
        kmax = np.max(np.where(passed)[0])
        rej[order[:kmax + 1]] = True
        crit = sorted_p[kmax]
    else:
        crit = float('nan')
    return rej, crit


def run_grid(tickers_entries):
    """tickers_entries: list of (ticker, [entries]) -> run full z/sma/hold grid for those entries."""
    tk_frames = {}
    rows = []
    for tk, entries in tickers_entries:
        for entry in entries:
            for z in Z_GRID:
                for sma in SMA_GRID:
                    for hold in HOLD_GRID:
                        rows.append(one_cell(tk_frames, tk, z, sma, hold, entry))
                        c = rows[-1]
                        print(f"  {tk} z<{z} SMA{sma} h{hold} {entry:8s}: "
                              f"n={c['n']:3d} mean={c['mean']*100:+.3f}% win={c['win']:.0%} "
                              f"p_mean={c['p_mean']:.3f} Sh={c['sharpe']:.2f}(bh{c['bh_sharpe']:.2f})",
                              flush=True)
    return pd.DataFrame(rows)


def surface_print(df, tk, entry):
    """Print mean-ret and p_mean surfaces (rows=z, cols=hold), one block per sma, for a ticker/entry."""
    sub = df[(df.tk == tk) & (df.entry == entry)]
    print(f"\n{'='*92}\nSURFACE  {tk}  entry={entry}  (cost 2bp, exit=open)\n{'='*92}")
    for sma in SMA_GRID:
        s = sub[sub.sma == sma]
        print(f"\n  --- SMA{sma} ---  mean_net%% / n / p_mean   (rows z, cols hold)")
        hdr = "    z\\hold " + "".join(f"{h:>16d}" for h in HOLD_GRID)
        print(hdr)
        for z in Z_GRID:
            cells = []
            for h in HOLD_GRID:
                c = s[(s.z == z) & (s.hold == h)]
                if len(c) == 0 or c.iloc[0]['n'] == 0:
                    cells.append(f"{'  --':>16}")
                else:
                    c = c.iloc[0]
                    flag = '*' if (c['p_mean'] < 0.05) else ' '
                    cells.append(f"{c['mean']*100:+5.2f}/{int(c['n']):3d}/{c['p_mean']:.2f}{flag}")
            print(f"    {z:>6} " + "".join(f"{x:>16}" for x in cells))


def main():
    print("="*92)
    print("GATE 6 -- PARAMETER NEIGHBORHOOD SWEEP  (daily dip-in-uptrend)")
    print("  grid: z", Z_GRID, "x sma", SMA_GRID, "x hold", HOLD_GRID, "x entry", ENTRY_GRID)
    print("  SPY: full grid both entries; QQQ/IWM: honest D1_open spot-check")
    print("="*92)
    df_spy = run_grid([('SPY', ENTRY_GRID)])
    df_qqq = run_grid([('QQQ', ['D1_open'])])
    df_iwm = run_grid([('IWM', ['D1_open'])])
    df = pd.concat([df_spy, df_qqq, df_iwm], ignore_index=True)

    # surfaces
    surface_print(df, 'SPY', 'D1_open')
    surface_print(df, 'SPY', 'D_close')
    surface_print(df, 'QQQ', 'D1_open')
    surface_print(df, 'IWM', 'D1_open')

    # ---- multiple-testing deflation ----
    # Treat the SPY honest (D1_open) grid as the primary family being searched (48 cells).
    spy_h = df[(df.tk == 'SPY') & (df.entry == 'D1_open')].reset_index(drop=True)
    n_cfg = len(spy_h)
    bonf = 0.05 / n_cfg
    raw_sig = spy_h['p_mean'] < 0.05
    bonf_sig = spy_h['p_mean'] < bonf
    rej_fdr, crit = bh_fdr(spy_h['p_mean'].values, alpha=0.05)
    spy_h['raw_sig'] = raw_sig
    spy_h['bonf_sig'] = bonf_sig
    spy_h['fdr_sig'] = rej_fdr

    print("\n" + "="*92)
    print("MULTIPLE-TESTING DEFLATION  (SPY honest D1_open family)")
    print("="*92)
    print(f"  n_configs searched (SPY honest grid)        = {n_cfg}")
    print(f"  raw p<0.05 cells                            = {int(raw_sig.sum())}")
    print(f"  Bonferroni alpha = 0.05/{n_cfg}             = {bonf:.5f}")
    print(f"  Bonferroni-significant cells                = {int(bonf_sig.sum())}")
    print(f"  Benjamini-Hochberg FDR(0.05) rejections     = {int(rej_fdr.sum())}  (crit p<= {crit if crit==crit else float('nan'):.4f})")

    # ---- contiguity: is the positive/raw-sig region a connected island or a lone spike? ----
    # Define "positive cell" = mean>0 AND n>=20 (population floor). Then count raw-sig within.
    pos = spy_h[(spy_h['mean'] > 0) & (spy_h['n'] >= 20)]
    print(f"\n  positive cells (mean>0 & n>=20)             = {len(pos)} / {n_cfg}")
    print(f"  of those, raw p<0.05                         = {int((pos['p_mean']<0.05).sum())}")
    print(f"  of those, FDR-significant                    = {int(pos['fdr_sig'].sum())}")

    # neighbors of the baseline (z=-2, sma200, hold10): same-sma plane and adjacent z/hold
    base = spy_h[(spy_h.z==-2.0)&(spy_h.sma==200)&(spy_h.hold==10)]
    print("\n  BASELINE z=-2 SMA200 hold10 D1_open:")
    if len(base):
        b=base.iloc[0]
        print(f"    n={int(b['n'])} mean={b['mean']*100:+.3f}% win={b['win']:.0%} p_mean={b['p_mean']:.3f} "
              f"Sharpe={b['sharpe']:.2f}(bh{b['bh_sharpe']:.2f}) CAGR={b['cagr']*100:.1f}%(bh{b['bh_cagr']*100:.1f}%) "
              f"maxDD={b['maxdd']*100:.0f}%(bh{b['bh_maxdd']*100:.0f}%) TIM={b['tim']*100:.0f}%")

    # ---- B&H verdict across the whole honest grid: does ANY cell beat B&H on Sharpe? ----
    beat_sharpe = spy_h[(spy_h['n']>=20) & (spy_h['sharpe'] > spy_h['bh_sharpe'])]
    beat_cagr   = spy_h[(spy_h['n']>=20) & (spy_h['cagr']  > spy_h['bh_cagr'])]
    print(f"\n  SPY honest cells (n>=20) beating B&H on Sharpe = {len(beat_sharpe)} / {len(spy_h[spy_h['n']>=20])}")
    print(f"  SPY honest cells (n>=20) beating B&H on CAGR   = {len(beat_cagr)} / {len(spy_h[spy_h['n']>=20])}")

    out = {
        'grid': {'z': Z_GRID, 'sma': SMA_GRID, 'hold': HOLD_GRID, 'entry': ENTRY_GRID,
                 'exit': EXIT, 'cost_bp': COST*1e4, 'null_draws': NULL_DRAWS},
        'n_configs_spy_honest': int(n_cfg),
        'bonferroni_alpha': float(bonf),
        'raw_sig_cells': int(raw_sig.sum()),
        'bonf_sig_cells': int(bonf_sig.sum()),
        'fdr_sig_cells': int(rej_fdr.sum()),
        'fdr_crit_p': float(crit) if crit==crit else None,
        'positive_cells_n>=20': int(len(pos)),
        'positive_and_rawsig': int((pos['p_mean']<0.05).sum()),
        'positive_and_fdrsig': int(pos['fdr_sig'].sum()),
        'cells_beat_bh_sharpe': int(len(beat_sharpe)),
        'cells_beat_bh_cagr': int(len(beat_cagr)),
        'n_cells_n>=20': int(len(spy_h[spy_h['n']>=20])),
        'all_cells': df.to_dict(orient='records'),
    }
    fn = os.path.join(L.CACHE, 'dipdaily_GATE6_sweep.json')
    with open(fn, 'w') as f:
        json.dump(out, f, indent=2, default=float)
    print(f"\n  wrote {fn}")
    return df, spy_h


if __name__ == '__main__':
    main()
