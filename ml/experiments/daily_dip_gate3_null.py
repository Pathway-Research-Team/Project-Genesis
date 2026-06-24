# [ml-engineer 2026-06-20] GATE 3 — random-uptrend-day null, DAY-BLOCK bootstrap, pooled SPY/QQQ/IWM.
# Reason: re-verify MEMORY p=0.0002 dip-TIMING edge under HONEST D+1-open entry. The frozen lib's null is
#         IID per-year (understates variance under 10d-overlap autocorrelation); GATE 3 needs a moving-block
#         bootstrap so the p-value respects serial correlation. SAME signal/entry/exit as daily_dip_lib.
# Revisit: stable; judge = dip-day fwd-10d net return vs random uptrend day, p<0.01 to PASS.
"""
GATE 3 — random-entry null.

Question: does the DIP timing (z20<-2 within Close>SMA200) add forward 10d return BEYOND the generic
drift of an uptrend? Null = random days drawn from uptrend-eligible days (Close>SMA200), SAME holding
period (10d) and SAME count, SAME honest D+1-open->D+11-open mechanics.

Why a DAY-BLOCK (moving-block) bootstrap and not IID:
  10d holds overlap, so consecutive trades' returns are serially correlated. An IID per-year resample
  treats each draw as independent and UNDERSTATES the null spread -> anti-conservative (too-small p).
  The moving-block bootstrap resamples contiguous blocks of the uptrend-day return series, preserving
  local autocorrelation, which is the honest variance for this gate.

We report two nulls so the reader sees both:
  (1) BLOCK bootstrap (primary, conservative) — pooled and per-ticker.
  (2) IID per-year (the frozen lib's method) for continuity with the prior p=0.0002.

DEFINITIONS are imported verbatim from daily_dip_lib (compute_signal_frame, _entry_price_idx,
_exit_price_offset). No re-definition of the signal, entry, or exit.
"""
import os, sys, json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import daily_dip_lib as L

TICKERS = ['SPY', 'QQQ', 'IWM']
Z_THRESH = -2.0
SMA = 200
HOLD = 10
ENTRY = 'D1_open'      # HONEST entry (the gate's required entry)
EXIT = 'open'          # exit at the open hold_days later (honest, anchored from entry bar)
COSTS = {'1bp': 1e-4, '2bp': 2e-4, '5bp': 5e-4}
PRIMARY_COST = COSTS['2bp']
N_BOOT = 20000
BLOCK = 10             # block length = holding period (captures the overlap autocorrelation scale)
SEED = 20260620


def full_eligible_returns(sf, hold_days, entry, exit_kind, cost):
    """Net fwd-return for EVERY tradeable position, plus boolean masks for signal & uptrend-eligible.
    Identical mechanics to daily_dip_lib.trade_returns_at / random_uptrend_null (same offsets/fields)."""
    e_off, _ = L._entry_price_idx(entry)
    x_off, _ = L._exit_price_offset(e_off, hold_days, exit_kind)
    O = sf['Open'].values
    C = sf['Close'].values
    n = len(sf)
    e_arr = O if entry == 'D1_open' else C
    x_arr = O if exit_kind == 'open' else C
    ret = np.full(n, np.nan)
    for t in range(n):
        ep = t + e_off
        xp = t + x_off
        if ep < n and xp < n and xp > ep and e_arr[ep] > 0 and x_arr[xp] > 0:
            ret[t] = (x_arr[xp] / e_arr[ep] - 1.0) - cost
    sig = sf['signal'].values
    elig = sf['uptrend_eligible'].values
    tradeable = ~np.isnan(ret)
    return ret, sig & tradeable, elig & tradeable


def moving_block_null(elig_ret, k, n_boot, block, rng):
    """Draw k uptrend-day returns via moving-block bootstrap from the per-day eligible-return series
    `elig_ret` (already filtered to uptrend-eligible, tradeable positions, in CHRONOLOGICAL order).
    Block bootstrap preserves local autocorrelation. Returns array of null means (len n_boot)."""
    m = len(elig_ret)
    if m == 0 or k == 0:
        return np.full(n_boot, np.nan)
    nblocks = int(np.ceil(k / block))
    out = np.empty(n_boot)
    max_start = m - block
    if max_start < 0:
        # series shorter than a block: fall back to IID draw of size k
        for b in range(n_boot):
            out[b] = np.mean(rng.choice(elig_ret, size=k, replace=True))
        return out
    for b in range(n_boot):
        starts = rng.integers(0, max_start + 1, size=nblocks)
        idx = (starts[:, None] + np.arange(block)[None, :]).ravel()[:k]
        out[b] = np.mean(elig_ret[idx])
    return out


def gate3():
    rng = np.random.default_rng(SEED)
    cost = PRIMARY_COST

    per_ticker = {}
    pooled_obs = []          # all dip net returns across tickers
    pooled_elig_series = []   # list of (chronological eligible-return arrays) per ticker
    pooled_k = 0

    print("=" * 100)
    print(f"GATE 3 — RANDOM-UPTREND-DAY NULL (moving-block bootstrap)  hold={HOLD}d  entry={ENTRY} "
          f"exit={EXIT}  cost={cost*1e4:.0f}bp  block={BLOCK}  n_boot={N_BOOT}")
    print("=" * 100)

    for tk in TICKERS:
        sf = L.compute_signal_frame(L.load_daily(tk), z_thresh=Z_THRESH, sma_window=SMA)
        ret, sig_mask, elig_mask = full_eligible_returns(sf, HOLD, ENTRY, EXIT, cost)
        obs = ret[sig_mask]
        elig_ret = ret[elig_mask]   # chronological (sf is sorted by date)
        k = len(obs)

        obs_mean = float(np.mean(obs))
        obs_win = float(np.mean(obs > 0))

        # primary: moving-block bootstrap null for THIS ticker
        nb = moving_block_null(elig_ret, k, N_BOOT, BLOCK, rng)
        p_block = (np.sum(nb >= obs_mean) + 1) / (N_BOOT + 1)

        # secondary: IID draw (no blocks) for contrast
        ni = np.array([np.mean(rng.choice(elig_ret, size=k, replace=True)) for _ in range(N_BOOT)])
        p_iid = (np.sum(ni >= obs_mean) + 1) / (N_BOOT + 1)

        eff = obs_mean - float(np.mean(elig_ret))   # excess vs the average uptrend day
        per_ticker[tk] = {
            'n_dip': k, 'obs_mean_ret': obs_mean, 'obs_win_pct': obs_win,
            'uptrend_day_mean_ret': float(np.mean(elig_ret)),
            'n_eligible_uptrend_days': int(len(elig_ret)),
            'effect_excess_ret': eff,
            'null_block_mean': float(np.mean(nb)), 'null_block_p97_5': float(np.percentile(nb, 97.5)),
            'p_block_mean_ge_obs': float(p_block),
            'null_iid_mean': float(np.mean(ni)), 'p_iid_mean_ge_obs': float(p_iid),
            'span': (str(sf.index[0].date()), str(sf.index[-1].date())),
        }
        pooled_obs.append(obs)
        pooled_elig_series.append(elig_ret)
        pooled_k += k

        print(f"\n  {tk}: dip n={k}  obs_mean={obs_mean*100:+.4f}%  uptrend-day_mean={np.mean(elig_ret)*100:+.4f}%  "
              f"excess={eff*100:+.4f}%  win={obs_win:.1%}")
        print(f"       BLOCK-bootstrap null: mean={np.mean(nb)*100:+.4f}%  p97.5={np.percentile(nb,97.5)*100:+.4f}%  "
              f"p(null>=obs)={p_block:.4f}")
        print(f"       IID null:             mean={np.mean(ni)*100:+.4f}%  p(null>=obs)={p_iid:.4f}")

    # ---- POOLED across SPY/QQQ/IWM ----
    pooled_obs_arr = np.concatenate(pooled_obs)
    pooled_obs_mean = float(np.mean(pooled_obs_arr))
    pooled_obs_win = float(np.mean(pooled_obs_arr > 0))
    pooled_uptrend_mean = float(np.mean(np.concatenate(pooled_elig_series)))

    # pooled block bootstrap: each bootstrap iter draws the SAME per-ticker dip count from THAT ticker's
    # eligible series (block bootstrap) and pools, so the null preserves per-ticker structure & overlap.
    per_tk_k = [len(o) for o in pooled_obs]
    null_pooled = np.empty(N_BOOT)
    for b in range(N_BOOT):
        parts = []
        for elig_ret, k in zip(pooled_elig_series, per_tk_k):
            m = len(elig_ret)
            if m == 0 or k == 0:
                continue
            nblocks = int(np.ceil(k / BLOCK))
            max_start = m - BLOCK
            if max_start < 0:
                parts.append(rng.choice(elig_ret, size=k, replace=True))
                continue
            starts = rng.integers(0, max_start + 1, size=nblocks)
            idx = (starts[:, None] + np.arange(BLOCK)[None, :]).ravel()[:k]
            parts.append(elig_ret[idx])
        null_pooled[b] = np.mean(np.concatenate(parts))
    p_pooled_block = (np.sum(null_pooled >= pooled_obs_mean) + 1) / (N_BOOT + 1)
    pooled_excess = pooled_obs_mean - pooled_uptrend_mean

    # cost sensitivity on the POOLED effect (recompute obs & null mean shift is just -delta cost,
    # but recompute properly per cost to be exact)
    cost_sens = {}
    for lbl, c in COSTS.items():
        obs_c, up_c = [], []
        for tk in TICKERS:
            sf = L.compute_signal_frame(L.load_daily(tk), z_thresh=Z_THRESH, sma_window=SMA)
            ret_c, sig_c, elig_c = full_eligible_returns(sf, HOLD, ENTRY, EXIT, c)
            obs_c.append(ret_c[sig_c]); up_c.append(ret_c[elig_c])
        oc = np.concatenate(obs_c); uc = np.concatenate(up_c)
        cost_sens[lbl] = {'obs_mean': float(np.mean(oc)), 'uptrend_mean': float(np.mean(uc)),
                          'excess': float(np.mean(oc) - np.mean(uc)), 'win': float(np.mean(oc > 0)),
                          'n': len(oc)}

    print("\n" + "-" * 100)
    print(f"  POOLED SPY+QQQ+IWM:  dip n={pooled_k}  obs_mean={pooled_obs_mean*100:+.4f}%  "
          f"uptrend-day_mean={pooled_uptrend_mean*100:+.4f}%  excess={pooled_excess*100:+.4f}%  win={pooled_obs_win:.1%}")
    print(f"       BLOCK-bootstrap pooled null: mean={np.mean(null_pooled)*100:+.4f}%  "
          f"p97.5={np.percentile(null_pooled,97.5)*100:+.4f}%  p(null>=obs)={p_pooled_block:.5f}")
    print("\n  COST SENSITIVITY (pooled excess vs uptrend day; excess is cost-invariant by construction):")
    for lbl in ['1bp', '2bp', '5bp']:
        cs = cost_sens[lbl]
        print(f"       {lbl}: obs_mean={cs['obs_mean']*100:+.4f}%  excess={cs['excess']*100:+.4f}%  win={cs['win']:.1%}  n={cs['n']}")

    verdict = 'PASS' if p_pooled_block < 0.01 else ('MIXED' if p_pooled_block < 0.05 else 'FAIL')
    print("\n" + "=" * 100)
    print(f"  GATE 3 VERDICT (pooled block-bootstrap p<0.01): {verdict}  (p={p_pooled_block:.5f})")
    print("=" * 100)

    out = {
        'gate': 'random-null',
        'config': {'tickers': TICKERS, 'z_thresh': Z_THRESH, 'sma': SMA, 'hold': HOLD,
                   'entry': ENTRY, 'exit': EXIT, 'primary_cost_bp': PRIMARY_COST * 1e4,
                   'block': BLOCK, 'n_boot': N_BOOT, 'seed': SEED},
        'per_ticker': per_ticker,
        'pooled': {'n_dip': pooled_k, 'obs_mean_ret': pooled_obs_mean, 'obs_win_pct': pooled_obs_win,
                   'uptrend_day_mean_ret': pooled_uptrend_mean, 'excess_ret': pooled_excess,
                   'null_block_mean': float(np.mean(null_pooled)),
                   'null_block_p97_5': float(np.percentile(null_pooled, 97.5)),
                   'p_pooled_block_mean_ge_obs': float(p_pooled_block)},
        'cost_sensitivity': cost_sens,
        'verdict': verdict,
    }
    fn = os.path.join(L.CACHE, 'dipdaily_GATE3_random_null_pooled.json')
    with open(fn, 'w') as f:
        json.dump(out, f, indent=2, default=float)
    print(f"  wrote {fn}")
    return out


if __name__ == '__main__':
    gate3()
