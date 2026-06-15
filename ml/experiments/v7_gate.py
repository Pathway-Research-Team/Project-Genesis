"""
EXPERIMENT promotion-gate dry-run for the V7 4-feature intraday candidate
(branch experiment/intraday-v7-4features). NOT a promoter — never writes to
ml/v6_models/, never writes MANIFEST.json.

Honesty contract: the holdout is replayed through the REAL serving feature
builder ml/server/v6/features.py:build_v6_features (with peer/VIXY context wired
in, exactly as a productionized intraday route would supply it) and scored with
the SAME scaler/ensemble math as ml/server/v6/predictions.py:get_v6_prediction.
Metrics + gates are reused VERBATIM from ml/promote_models.py (compute_metrics,
apply_gates, EXTREME_HIGH/LOW, DECISION_HOURS) so the bar is identical to the
real gate.

Run:
    cd ml && POLYGON_API_KEY=... ./venv/bin/python experiments/v7_gate.py --models spy_intraday_v6
"""

import argparse
import os
import pickle
import sys
from datetime import timedelta

ML_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

import numpy as np
import pandas as pd

from config import TEST_START, TEST_END  # noqa: E402
from promote_models import (  # noqa: E402  (reuse the REAL gate math)
    EXTREME_HIGH, EXTREME_LOW, DECISION_HOURS,
    GATE_EXTREME_ACC, GATE_MIN_POPULATION_DAYS, GATE_CI_LOW,
    fetch_daily_bars, fetch_hourly_bars, _bar_date_et,
    compute_metrics, apply_gates,
)
from server.v6.features import build_v6_features  # noqa: E402

STAGING_DIR = os.path.join(ML_DIR, 'models')
PEERS = {'SPY': ['QQQ', 'IWM'], 'QQQ': ['SPY', 'IWM'], 'IWM': ['SPY', 'QQQ']}

# MANIFEST baseline (production V6) to compare against.
BASELINE = {
    'SPY': {'early': (0.8823529411764706, 51), 'late': (0.9347826086956522, 92)},
    'QQQ': {'early': (0.8970588235294118, 68), 'late': (0.9230769230769231, 104)},
    'IWM': {'early': (0.8636363636363636, 66), 'late': (0.93, 100)},
}


def _index_daily(bars):
    by_date, dates = {}, []
    for b in bars:
        d = _bar_date_et(b['t'])
        by_date[d] = b
        dates.append(d)
    return by_date, dates


def _index_hourly(bars):
    by_date = {}
    for b in bars:
        ts = pd.Timestamp(b['t'], unit='ms', tz='UTC').tz_convert('America/New_York')
        if 9 <= ts.hour <= 15:
            by_date.setdefault(ts.date(), []).append((ts.hour, b))
    for d in by_date:
        by_date[d] = sorted(by_date[d])
    return by_date


def _predict_with_context(candidate, ticker, bars, daily_asof, dec_hour,
                          peer_daily, peer_current, vixy_daily):
    """Replicate get_v6_prediction's scaler/ensemble math, but pass V7 context
    into the real serving build_v6_features. Returns prob_a or None."""
    feature_cols = candidate['feature_cols']
    today_open = daily_asof[-1]['o']
    result = build_v6_features(bars, daily_asof, today_open, dec_hour,
                              peer_daily=peer_daily, peer_current=peer_current,
                              vixy_daily=vixy_daily)
    if result is None:
        return None
    features, _ = result
    X = np.array([[features.get(col, 0) for col in feature_cols]])
    X = np.nan_to_num(X, nan=0, posinf=0, neginf=0)

    session = 'early' if dec_hour <= 11 else 'late'
    if session == 'early':
        X_scaled = candidate['scaler_early'].transform(X)
        models = candidate['models_early']
        weights = candidate['weights_early']
    else:
        X_scaled = candidate['scaler_late'].transform(X)
        models = candidate['models_late_a']
        weights = candidate['weights_late_a']
    return sum(m.predict_proba(X_scaled)[0][1] * weights[name] for name, m in models.items())


def evaluate(candidate, ticker):
    warm_start = (pd.to_datetime(TEST_START) - timedelta(days=40)).strftime('%Y-%m-%d')
    peer_syms = PEERS[ticker]

    daily_bars = fetch_daily_bars(ticker, warm_start, TEST_END)
    hourly_bars = fetch_hourly_bars(ticker, TEST_START, TEST_END)
    peer_daily_raw = {p: fetch_daily_bars(p, warm_start, TEST_END) for p in peer_syms}
    peer_hourly_raw = {p: fetch_hourly_bars(p, TEST_START, TEST_END) for p in peer_syms}
    vixy_daily_raw = fetch_daily_bars('VIXY', warm_start, TEST_END)

    daily_by_date, daily_dates = _index_daily(daily_bars)
    hourly_by_date = _index_hourly(hourly_bars)
    peer_daily_idx = {p: _index_daily(peer_daily_raw[p]) for p in peer_syms}
    peer_hourly_idx = {p: _index_hourly(peer_hourly_raw[p]) for p in peer_syms}
    vixy_by_date, vixy_dates = _index_daily(vixy_daily_raw)

    test_start_d = pd.to_datetime(TEST_START).date()
    test_end_d = pd.to_datetime(TEST_END).date()
    decisions = {s: [] for s in DECISION_HOURS}

    for i, day in enumerate(daily_dates):
        if day < test_start_d or day > test_end_d:
            continue
        if i < 10:
            continue
        day_daily = daily_by_date[day]
        label = 1 if day_daily['c'] > day_daily['o'] else 0
        day_hours = hourly_by_date.get(day, [])
        if not day_hours:
            continue
        history = [daily_by_date[d] for d in daily_dates[:i]]

        # --- peer daily as-of (history of peer + peer today bar's OPEN only) ---
        peer_daily_asof = {}
        peer_today_open = {}
        for p in peer_syms:
            p_by_date, p_dates = peer_daily_idx[p]
            if day not in p_by_date:
                continue
            pi = p_dates.index(day)
            if pi < 1:
                continue
            p_hist = [p_by_date[d] for d in p_dates[:pi]]
            p_today = p_by_date[day]
            # partial today bar: only open trustworthy at decision time
            peer_daily_asof[p] = p_hist + [{'o': p_today['o'], 'h': p_today['o'],
                                            'l': p_today['o'], 'c': p_today['o'],
                                            'v': 0, 't': p_today['t']}]
            peer_today_open[p] = p_today['o']

        # --- VIXY daily as-of (history + VIXY today OPEN only) ---
        vixy_asof = None
        if day in vixy_by_date:
            vi = vixy_dates.index(day)
            v_hist = [vixy_by_date[d] for d in vixy_dates[:vi]]
            v_today = vixy_by_date[day]
            vixy_asof = v_hist + [{'o': v_today['o'], 'h': v_today['o'],
                                   'l': v_today['o'], 'c': v_today['o'],
                                   'v': 0, 't': v_today['t']}]

        for session, dec_hour in DECISION_HOURS.items():
            bars = [b for h, b in day_hours if h <= dec_hour]
            if not bars:
                continue
            today_partial = {
                'o': day_daily['o'],
                'h': max(day_daily['o'], max(b['h'] for b in bars)),
                'l': min(day_daily['o'], min(b['l'] for b in bars)),
                'c': bars[-1]['c'],
                'v': sum(b.get('v', 0) for b in bars),
                't': day_daily['t'],
            }
            daily_asof = history + [today_partial]

            # peer current close at <= dec_hour (no future bars)
            peer_current = {}
            for p in peer_syms:
                if p not in peer_today_open:
                    continue
                p_hours = peer_hourly_idx[p].get(day, [])
                p_bars = [b for h, b in p_hours if h <= dec_hour]
                if not p_bars:
                    continue
                peer_current[p] = (peer_today_open[p], p_bars[-1]['c'])

            prob = _predict_with_context(
                candidate, ticker, bars, daily_asof, dec_hour,
                peer_daily=peer_daily_asof or None,
                peer_current=peer_current or None,
                vixy_daily=vixy_asof)
            if prob is None:
                continue
            decisions[session].append((day, float(prob), label))

    return decisions


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--models', default='spy_intraday_v6',
                        help='comma-separated staging stems')
    args = parser.parse_args(argv)

    stems = [s.strip() for s in args.models.split(',') if s.strip()]
    print("=" * 100)
    print(f"  V7 EXPERIMENT GATE DRY-RUN (holdout {TEST_START}..{TEST_END}, "
          f"through serving build_v6_features WITH peer/VIXY context)")
    print(f"  Gates: extreme-acc >= {GATE_EXTREME_ACC}, pop >= {GATE_MIN_POPULATION_DAYS} days, "
          f"CI-low >= {GATE_CI_LOW}  (backtest, not live)")
    print("=" * 100)

    for stem in stems:
        ticker = stem.split('_')[0].upper()
        path = os.path.join(STAGING_DIR, stem + '.pkl')
        if not os.path.exists(path):
            print(f"\n  MISSING staging pickle: {path}")
            continue
        with open(path, 'rb') as f:
            candidate = pickle.load(f)
        print(f"\n--- {stem} ({ticker}) | feature_cols={len(candidate['feature_cols'])} ---")
        decisions = evaluate(candidate, ticker)
        metrics = {s: compute_metrics(d) for s, d in decisions.items()}
        deficits = apply_gates(metrics)

        for session in ('early', 'late'):
            m = metrics[session]
            base_acc, base_pop = BASELINE.get(ticker, {}).get(session, (None, None))
            ea = m['extreme_bucket_acc']
            pop = m['bucket_population_days']
            ud = [d for d in deficits if d.startswith(f"{session}:")]
            gate = "PASS" if not ud else "FAIL — " + "; ".join(x.split(': ', 1)[1] for x in ud)
            dacc = f"{(ea - base_acc):+.3f}" if (ea is not None and base_acc is not None) else "  -- "
            dpop = f"{(pop - base_pop):+d}" if base_pop is not None else "  -- "
            print(f"  {session:5s}  V7 extreme-acc={ (ea if ea is not None else float('nan')):.4f} "
                  f"(base {base_acc:.4f}, Δ{dacc})  pop={pop} (base {base_pop}, Δ{dpop})  "
                  f"CIlow={(m['ci95_low'] if m['ci95_low'] is not None else float('nan')):.3f}  "
                  f"UPshare={(m['directional_balance'] if m['directional_balance'] is not None else float('nan')):.3f}  "
                  f"overall={(m['overall_acc'] if m['overall_acc'] is not None else float('nan')):.3f}  [{gate}]")

        verdict = "GATE-PASS" if not deficits else "GATE-FAIL"
        print(f"  => {verdict}")
        if deficits:
            for d in deficits:
                print(f"       deficit: {d}")
    print("\n(NO promotion, NO MANIFEST write — experiment dry-run only)")
    return 0


if __name__ == '__main__':
    sys.exit(main())
