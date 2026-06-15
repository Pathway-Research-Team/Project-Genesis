"""
EXPERIMENT M2 — regime-gating dry-run (branch experiment/m2-regime-gating).

NOT a promoter, NOT a trainer. Never writes ml/v6_models/, never writes a
pickle, never writes MANIFEST.json. Pure backtest analysis over the EXISTING
production intraday models' holdout decisions.

# [ml-engineer 2026-06-14] M2 regime-gating backtest harness (experiment only).
# Reason: test the inventor's M2 hypothesis — suppressing extreme calls on
#         chop+fear days raises the win rate of the remaining extreme calls.
# Revisit: delete or productionize after the GO/KILL verdict is recorded.

HONESTY CONTRACT
  - Decision set = the production 29-feature pickle scored through the REAL
    serving path (server.v6.predictions.get_v6_prediction via
    promote_models.evaluate_intraday). That IS the control. The production
    pickle has no V7 feature_cols, so the regime indicators NEVER touch the
    model input — they are computed independently and used only to GATE
    (suppress) decisions after scoring.
  - Metrics + the gate bar are reused VERBATIM from ml/promote_models.py
    (compute_metrics, EXTREME_HIGH/LOW, DECISION_HOURS, day-block bootstrap CI).
  - Thresholds are tuned ONLY on a TRAIN window (strictly before TEST_START),
    then applied FIXED to the holdout. No holdout tuning (that would be leakage).
  - Regime indicators are leak-safe, lifted byte-for-byte from the V7 helper
    formulas (range_expansion: B1; vix_proxy_relative: A5):
      range_expansion    = range_so_far(@dec_hour) / mean(prev 5 completed daily ranges)
      vix_proxy_relative = VIXY_prev_close / mean(VIXY prev 20 completed closes)
    Both use ONLY completed prior daily bars + bars-seen-so-far-today. No today
    daily h/l/c, no future bars, no label info.

Run:
    cd ml && POLYGON_API_KEY=... ./venv/bin/python experiments/m2_regime_gate.py
"""

import argparse
import os
import sys
import warnings
from datetime import timedelta

# RobustScaler was fit with feature names; we feed plain arrays (identical to the
# serving path, which also feeds arrays). The warning is cosmetic and does not
# change the scaled values — silence it to keep the experiment report readable.
warnings.filterwarnings('ignore', message='X does not have valid feature names')

ML_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

import numpy as np
import pandas as pd

from config import TEST_START, TEST_END  # noqa: E402
from promote_models import (  # noqa: E402  (reuse the REAL gate math + fetchers)
    EXTREME_HIGH, EXTREME_LOW, DECISION_HOURS,
    GATE_MIN_POPULATION_DAYS,
    fetch_daily_bars, fetch_hourly_bars, _bar_date_et,
    compute_metrics,
)

SERVING_DIR = os.path.join(ML_DIR, 'v6_models')
TICKERS = ['SPY', 'QQQ', 'IWM']

# TRAIN tuning window — strictly before TEST_START (2026-01-01). Recent ~7 months
# of 2025 gives plenty of extreme decisions to tune two thresholds without
# touching the holdout. Warm-up of 40 calendar days for daily-history features.
TRAIN_TUNE_START = '2025-06-01'
TRAIN_TUNE_END = '2025-12-31'

# MANIFEST baseline (production V6) — control check must reproduce these.
BASELINE = {
    'SPY': {'early': (0.8823529411764706, 51), 'late': (0.9347826086956522, 92)},
    'QQQ': {'early': (0.8970588235294118, 68), 'late': (0.9230769230769231, 104)},
    'IWM': {'early': (0.8636363636363636, 66), 'late': (0.93, 100)},
}

# Neutral defaults — identical to V7_NEUTRAL_DEFAULTS (no-information values).
RE_NEUTRAL = 1.0
VIX_NEUTRAL = 1.0


# =============================================================================
# Leak-safe regime indicators (lifted from V7 helpers)
# =============================================================================

def vix_proxy_relative(vixy_daily_asof: list) -> float:
    """VIXY_prev_close / mean(VIXY prev 20 completed closes).
    vixy_daily_asof = completed prior VIXY daily bars (today bar NOT included —
    we never read today VIXY anything for this indicator; prev_close drives it).
    Mirrors _v7_vix_features' rel term exactly: prev_c = bars[-1]['c'] of the
    completed-history list, prev_20 = the 20 closes before it.
    """
    if not vixy_daily_asof or len(vixy_daily_asof) < 21:
        return VIX_NEUTRAL
    prev_c = vixy_daily_asof[-1]['c']
    prev_20 = [b['c'] for b in vixy_daily_asof[-21:-1]]  # 20 closes before prev_c
    mean_20 = float(np.mean(prev_20)) if prev_20 else 0.0
    return float(prev_c / mean_20) if mean_20 else VIX_NEUTRAL


def range_expansion(range_so_far: float, daily_hist: list) -> float:
    """range_so_far(@dec_hour) / mean(prev 5 completed daily ranges).
    daily_hist = completed prior daily bars (today NOT included). Mirrors the V7
    B1 block: prev5 = daily_bars[-6:-1] which, on a completed-history list, is
    the 5 most recent completed bars.
    """
    if len(daily_hist) < 5:
        return RE_NEUTRAL
    prev5 = [(b['h'] - b['l']) for b in daily_hist[-5:]]
    mean_prev5 = float(np.mean(prev5)) if prev5 else 0.0
    return float(range_so_far / mean_prev5) if mean_prev5 > 0 else RE_NEUTRAL


# =============================================================================
# Decision + regime extraction over a date window (control = production scoring)
# =============================================================================

def _index_daily(bars):
    by_date, dates = {}, []
    for b in bars:
        d = _bar_date_et(b['t'])
        by_date[d] = b
        dates.append(d)
    return by_date, dates


def extract(ticker: str, win_start: str, win_end: str):
    """Score the window through the production serving path and, for each
    (day, session) decision, also record the leak-safe regime indicators.

    Returns {session: [(day, prob, label, range_exp, vix_rel), ...]}.
    The (day, prob, label) triple is IDENTICAL to what promote_models.compute_metrics
    consumes — so dropping the regime columns reproduces the baseline exactly.
    """
    from server.models import store as serving_store
    from server.v6.predictions import get_v6_prediction

    warm_start = (pd.to_datetime(win_start) - timedelta(days=45)).strftime('%Y-%m-%d')
    # VIXY needs ~22 trading days of history -> warm further.
    vix_warm = (pd.to_datetime(win_start) - timedelta(days=60)).strftime('%Y-%m-%d')

    daily_bars = fetch_daily_bars(ticker, warm_start, win_end)
    hourly_bars = fetch_hourly_bars(ticker, win_start, win_end)
    vixy_bars = fetch_daily_bars('VIXY', vix_warm, win_end)
    if not daily_bars or not hourly_bars:
        return {s: [] for s in DECISION_HOURS}

    daily_by_date, daily_dates = _index_daily(daily_bars)
    vixy_by_date, vixy_dates = _index_daily(vixy_bars)

    hourly_by_date = {}
    for b in hourly_bars:
        ts = pd.Timestamp(b['t'], unit='ms', tz='UTC').tz_convert('America/New_York')
        if 9 <= ts.hour <= 15:
            hourly_by_date.setdefault(ts.date(), []).append((ts.hour, b))

    win_start_d = pd.to_datetime(win_start).date()
    win_end_d = pd.to_datetime(win_end).date()
    out = {s: [] for s in DECISION_HOURS}

    prev = serving_store.intraday_v6_models.get(ticker)
    # Load the PRODUCTION pickle into the serving store (control decision set).
    import pickle
    with open(os.path.join(SERVING_DIR, f'{ticker.lower()}_intraday_v6.pkl'), 'rb') as f:
        serving_store.intraday_v6_models[ticker] = pickle.load(f)
    try:
        for i, day in enumerate(daily_dates):
            if day < win_start_d or day > win_end_d:
                continue
            if i < 10:
                continue
            day_daily = daily_by_date[day]
            label = 1 if day_daily['c'] > day_daily['o'] else 0
            day_hours = sorted(hourly_by_date.get(day, []))
            if not day_hours:
                continue
            history = [daily_by_date[d] for d in daily_dates[:i]]  # completed prior bars

            # VIXY completed history strictly before `day`.
            vixy_hist = [vixy_by_date[d] for d in vixy_dates if d < day]
            vrel = vix_proxy_relative(vixy_hist)

            for session, dec_hour in DECISION_HOURS.items():
                bars = [b for h, b in day_hours if h <= dec_hour]
                if not bars:
                    continue
                cur_high = max(b['h'] for b in bars)
                cur_low = min(b['l'] for b in bars)
                rng_so_far = max(cur_high - cur_low, 0.0001)
                rexp = range_expansion(rng_so_far, history)

                today_partial = {
                    'o': day_daily['o'],
                    'h': max(day_daily['o'], cur_high),
                    'l': min(day_daily['o'], cur_low),
                    'c': bars[-1]['c'],
                    'v': sum(b.get('v', 0) for b in bars),
                    't': day_daily['t'],
                }
                daily_asof = history + [today_partial]
                prob_a, _pb, _s, _p11 = get_v6_prediction(ticker, bars, daily_asof, dec_hour)
                if prob_a is None:
                    continue
                out[session].append((day, float(prob_a), label, float(rexp), float(vrel)))
    finally:
        if prev is None:
            serving_store.intraday_v6_models.pop(ticker, None)
        else:
            serving_store.intraday_v6_models[ticker] = prev
    return out


# =============================================================================
# Gate application + metric recompute
# =============================================================================

def is_suppressed(rexp: float, vrel: float, re_thr: float, vix_thr: float) -> bool:
    """chop+fear: range below threshold AND vix above threshold."""
    return (rexp < re_thr) and (vrel > vix_thr)


def baseline_triples(records):
    """Drop regime columns -> exactly what compute_metrics consumes."""
    return [(d, p, l) for (d, p, l, _re, _vx) in records]


def gated_triples(records, re_thr, vix_thr):
    """Suppress chop+fear extreme calls: remove them from the decision list so
    they fall out of the extreme bucket entirely (force to no-trade).

    We only suppress decisions that WOULD HAVE BEEN extreme; non-extreme
    decisions are unaffected (they are already no-trade). Removing a suppressed
    extreme decision from the list is equivalent to forcing it to neutral for
    the purpose of compute_metrics' extreme-bucket population/accuracy.
    """
    kept = []
    for (d, p, l, rexp, vrel) in records:
        is_extreme = (p >= EXTREME_HIGH) or (p <= EXTREME_LOW)
        if is_extreme and is_suppressed(rexp, vrel, re_thr, vix_thr):
            continue  # suppressed -> no-trade -> excluded from extreme bucket
        kept.append((d, p, l))
    return kept


def extreme_count(records):
    return sum(1 for (_d, p, _l, _re, _vx) in records
               if p >= EXTREME_HIGH or p <= EXTREME_LOW)


# =============================================================================
# Threshold tuning on TRAIN ONLY
# =============================================================================

def tune_thresholds(train_records_by_session):
    """Grid-search (re_thr, vix_thr) on the TRAIN window to MAXIMIZE post-gate
    extreme-bucket accuracy (pooled across early+late) subject to keeping a
    healthy post-gate population. Returns (re_thr, vix_thr, diagnostics).

    Objective is the mission metric. We require the gate to remain a MINORITY
    filter on train (suppress no more than ~40% of extreme calls) so it stays a
    targeted purge, not a wholesale shutdown that would obviously kill the floor.
    """
    # Candidate grids over the train distribution of the two indicators.
    all_re = [r for recs in train_records_by_session.values()
              for (_d, p, _l, r, _v) in recs if (p >= EXTREME_HIGH or p <= EXTREME_LOW)]
    all_vix = [v for recs in train_records_by_session.values()
               for (_d, p, _l, _r, v) in recs if (p >= EXTREME_HIGH or p <= EXTREME_LOW)]
    if not all_re:
        return RE_NEUTRAL, VIX_NEUTRAL, {'note': 'no train extreme decisions'}

    re_grid = np.quantile(all_re, np.linspace(0.10, 0.60, 11))
    vix_grid = np.quantile(all_vix, np.linspace(0.40, 0.90, 11))

    # Pool train extreme decisions across sessions for a stable tuning signal.
    pooled = [(d, p, l, r, v) for recs in train_records_by_session.values()
              for (d, p, l, r, v) in recs]
    base_extreme = extreme_count(pooled)
    base_acc = _extreme_acc(baseline_triples(pooled))

    best = None
    for re_thr in re_grid:
        for vix_thr in vix_grid:
            kept = gated_triples(pooled, re_thr, vix_thr)
            # how many extreme calls remain after suppression
            kept_extreme = sum(1 for (_d, p, _l) in kept
                               if p >= EXTREME_HIGH or p <= EXTREME_LOW)
            suppressed = base_extreme - kept_extreme
            if kept_extreme == 0:
                continue
            suppress_frac = suppressed / base_extreme if base_extreme else 0.0
            if suppress_frac > 0.40:   # keep it a targeted purge
                continue
            if suppressed == 0:
                continue                # no-op gate is uninteresting
            acc = _extreme_acc(kept)
            # Maximize accuracy, tie-break toward fewer suppressions (keep pop).
            key = (round(acc, 4), -suppress_frac)
            if best is None or key > best[0]:
                best = (key, float(re_thr), float(vix_thr), acc, suppressed,
                        kept_extreme, suppress_frac)

    if best is None:
        return RE_NEUTRAL, VIX_NEUTRAL, {
            'note': 'no gate beat the no-op under constraints',
            'train_base_extreme_acc': base_acc, 'train_base_extreme_n': base_extreme,
        }
    _key, re_thr, vix_thr, acc, suppressed, kept_extreme, sfrac = best
    return re_thr, vix_thr, {
        'train_base_extreme_acc': base_acc,
        'train_base_extreme_n': base_extreme,
        'train_gated_extreme_acc': acc,
        'train_gated_extreme_n': kept_extreme,
        'train_suppressed_n': suppressed,
        'train_suppress_frac': sfrac,
    }


def _extreme_acc(triples):
    """Extreme-bucket accuracy over (day, prob, label) triples (same rule as
    compute_metrics: >=0.75 => UP call, <=0.25 => DOWN call)."""
    e = [(p, l) for (_d, p, l) in triples if p >= EXTREME_HIGH or p <= EXTREME_LOW]
    if not e:
        return None
    correct = sum(1 for (p, l) in e if int(p >= EXTREME_HIGH) == l)
    return correct / len(e)


# =============================================================================
# FALSIFICATION CONTROLS — is the lift REGIME signal, or just "trade fewer days"?
# =============================================================================

def null_random_suppression_acc(records, n_suppress, iters=2000, seed=42):
    """NULL hypothesis: a regime-BLIND gate that suppresses the SAME number of
    extreme decisions, chosen uniformly at random. If the regime gate's accuracy
    lies inside this null distribution, the 'edge' is just population shrinkage,
    not regime information. Returns (mean, p2.5, p97.5, frac_runs_>=_regime).
    """
    extremes = [(p, l) for (_d, p, l, _r, _v) in records
                if p >= EXTREME_HIGH or p <= EXTREME_LOW]
    n_ext = len(extremes)
    if n_ext == 0 or n_suppress <= 0 or n_suppress >= n_ext:
        return None
    correct = np.array([1 if int(p >= EXTREME_HIGH) == l else 0 for (p, l) in extremes])
    rng = np.random.default_rng(seed)
    keep_n = n_ext - n_suppress
    accs = np.empty(iters)
    for k in range(iters):
        idx = rng.choice(n_ext, size=keep_n, replace=False)
        accs[k] = correct[idx].mean()
    return float(accs.mean()), float(np.percentile(accs, 2.5)), \
        float(np.percentile(accs, 97.5)), accs


def confidence_floor_suppression_acc(records, n_suppress):
    """ALTERNATIVE confound: suppress the n_suppress LEAST-confident extreme
    decisions (probs closest to the 0.75/0.25 boundary). If this matches the
    regime gate, the gate is just a proxy for 'drop borderline calls', which a
    higher prob threshold would do more directly (and without VIXY/range)."""
    extremes = [(abs(p - 0.5), p, l) for (_d, p, l, _r, _v) in records
                if p >= EXTREME_HIGH or p <= EXTREME_LOW]
    if not extremes or n_suppress <= 0 or n_suppress >= len(extremes):
        return None
    # sort by distance-from-0.5 ascending => least confident first
    extremes.sort(key=lambda x: x[0])
    kept = extremes[n_suppress:]
    correct = sum(1 for (_d, p, l) in kept if int(p >= EXTREME_HIGH) == l)
    return correct / len(kept)


# =============================================================================
# Main
# =============================================================================

def fmt(v, nd=4):
    return f"{v:.{nd}f}" if v is not None else "  -- "


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--tickers', default=','.join(TICKERS))
    args = parser.parse_args(argv)
    tickers = [t.strip().upper() for t in args.tickers.split(',') if t.strip()]

    print("=" * 104)
    print("  M2 REGIME-GATING EXPERIMENT  (backtest, not live — NO retrain, NO promote)")
    print(f"  Control + holdout: {TEST_START}..{TEST_END}  |  Threshold tuning: "
          f"{TRAIN_TUNE_START}..{TRAIN_TUNE_END} (TRAIN, never touches holdout)")
    print(f"  Gate: SUPPRESS extreme call when range_expansion < RE_thr AND "
          f"vix_proxy_relative > VIX_thr")
    print("=" * 104)

    overall_verdict_votes = {'rise': 0, 'tickers': []}

    for ticker in tickers:
        print(f"\n{'#' * 90}\n## {ticker}\n{'#' * 90}")

        # --- TRAIN: extract + tune ---
        print(f"  [train] extracting {TRAIN_TUNE_START}..{TRAIN_TUNE_END} ...")
        train_recs = extract(ticker, TRAIN_TUNE_START, TRAIN_TUNE_END)
        re_thr, vix_thr, diag = tune_thresholds(train_recs)
        print(f"  [train] tuned thresholds: RE_thr={re_thr:.4f}  VIX_thr={vix_thr:.4f}")
        for k, v in diag.items():
            print(f"          {k}: {v}")

        # --- HOLDOUT: extract (control) + apply fixed gate ---
        print(f"  [holdout] extracting {TEST_START}..{TEST_END} ...")
        hold_recs = extract(ticker, TEST_START, TEST_END)

        for session in ('early', 'late'):
            recs = hold_recs[session]

            # CONTROL: baseline triples -> compute_metrics (must match MANIFEST)
            base_m = compute_metrics(baseline_triples(recs))
            b_acc = base_m['extreme_bucket_acc']
            b_pop = base_m['bucket_population_days']
            b_ci_lo = base_m['ci95_low']
            b_ci_hi = base_m['ci95_high']
            man_acc, man_pop = BASELINE.get(ticker, {}).get(session, (None, None))

            # POST-GATE
            g_m = compute_metrics(gated_triples(recs, re_thr, vix_thr))
            g_acc = g_m['extreme_bucket_acc']
            g_pop = g_m['bucket_population_days']
            g_ci_lo = g_m['ci95_low']
            g_ci_hi = g_m['ci95_high']

            n_suppressed = b_pop - g_pop

            # control reproduction check
            ctrl_ok = (man_acc is not None
                       and abs((b_acc or -1) - man_acc) < 1e-9
                       and b_pop == man_pop)
            ctrl_flag = "CONTROL OK" if ctrl_ok else "CONTROL MISMATCH"

            dacc = (g_acc - b_acc) if (g_acc is not None and b_acc is not None) else None
            ci_overlap = (g_acc is not None and b_ci_hi is not None
                          and g_ci_lo is not None and b_acc is not None
                          and g_ci_lo <= b_ci_hi)  # crude overlap check

            print(f"\n  -- {ticker} {session} --   [{ctrl_flag}: MANIFEST acc={fmt(man_acc)} "
                  f"pop={man_pop} | reproduced acc={fmt(b_acc)} pop={b_pop}]")
            print(f"     baseline : extreme_acc={fmt(b_acc)}  pop={b_pop}  "
                  f"CI[{fmt(b_ci_lo,3)},{fmt(b_ci_hi,3)}]  UPshare={fmt(base_m['directional_balance'],3)}")
            print(f"     post-gate: extreme_acc={fmt(g_acc)}  pop={g_pop}  "
                  f"CI[{fmt(g_ci_lo,3)},{fmt(g_ci_hi,3)}]  UPshare={fmt(g_m['directional_balance'],3)}")
            print(f"     delta    : acc {('+' if (dacc or 0)>=0 else '')}{fmt(dacc)}  "
                  f"suppressed={n_suppressed} days  pop_floor(>=30)="
                  f"{'OK' if g_pop>=GATE_MIN_POPULATION_DAYS else 'BELOW'}  "
                  f"CI_overlap_w_base={'yes' if ci_overlap else 'no'}")

            # ---- FALSIFICATION CONTROLS ----
            null = null_random_suppression_acc(recs, n_suppressed)
            conf = confidence_floor_suppression_acc(recs, n_suppressed)
            if null is not None and g_acc is not None:
                n_mean, n_lo, n_hi, n_accs = null
                pctl = float((n_accs >= g_acc).mean())  # P(random >= regime)
                inside = (g_acc <= n_hi)  # regime acc within null 95% band?
                print(f"     NULL(random drop {n_suppressed}): "
                      f"mean={fmt(n_mean,3)} 95%[{fmt(n_lo,3)},{fmt(n_hi,3)}]  "
                      f"P(random>=regime)={pctl:.3f}  "
                      f"regime_inside_null={'YES (no edge beyond shrinkage)' if inside else 'no (beats shrinkage)'}")
            if conf is not None:
                dconf = (g_acc - conf) if g_acc is not None else None
                print(f"     CONF-FLOOR(drop {n_suppressed} least-confident): "
                      f"acc={fmt(conf,3)}  regime_vs_conffloor={('+' if (dconf or 0)>=0 else '')}{fmt(dconf,3)}")

            # Per-ticker GO contribution: count a meaningful rise (>=+0.01) with pop>=30
            if (dacc is not None and dacc >= 0.01 and g_pop >= GATE_MIN_POPULATION_DAYS):
                overall_verdict_votes['rise'] += 1

        overall_verdict_votes['tickers'].append(ticker)

    print("\n" + "=" * 104)
    print("  M2 SUMMARY")
    print("=" * 104)
    print(f"  session-units with meaningful rise (>=+0.01 acc, pop>=30): "
          f"{overall_verdict_votes['rise']}")
    print("  (GO criterion is per the pre-registered rule in the report; this script reports the")
    print("   raw numbers — the GO/KILL call is made in the writeup against those numbers.)")
    print("\n(NO promotion, NO MANIFEST write, NO model change — experiment dry-run only.)")
    return 0


if __name__ == '__main__':
    sys.exit(main())
