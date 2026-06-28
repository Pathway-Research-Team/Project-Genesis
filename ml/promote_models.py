"""
Model Promotion Gate
====================
THE ONLY writer to ml/v6_models/ (the production serving dir that render.yaml ships).

Trainers write candidate pickles to STAGING (ml/models/). This script:
  1. Validates each candidate (embedded feature_cols, train/serve feature parity).
  2. Re-runs the holdout evaluation THROUGH THE SERVING FEATURE BUILDER over
     TEST_START..TEST_END from ml/config.py (one decision per (day, session/horizon),
     day-clustered — never per-hour-sample).
  3. Applies hard promotion gates per session/horizon:
       extreme-bucket accuracy >= 0.80
       AND bucket population >= 30 distinct trading days
       AND day-block bootstrap 95% CI lower bound >= 0.70
  4. On pass: copies the pickle into ml/v6_models/ and records verified holdout
     metrics in ml/v6_models/MANIFEST.json. On fail: records the deficit under
     "rejected" in the manifest. A full report table is always printed.

Usage:
    cd ml && ./venv/bin/python promote_models.py [--models spy_intraday_v6,qqq_swing_v6_1] [--dry-run]

POLYGON_API_KEY is read strictly from the environment (os.environ['POLYGON_API_KEY'])
and only when a holdout evaluation actually needs to fetch bars.

!!! BYPASS WARNING [ml-engineer 2026-06-12] !!!
CI enforcement of this gate (sha256 verification of ml/v6_models/ contents against
MANIFEST.json at build/deploy time) is PENDING — it lands with R11. Until then,
nothing mechanically prevents a manual `cp` into ml/v6_models/ that bypasses this
gate. Do not do that. Every pickle in serving must have a MANIFEST.json entry
produced by this script.

# [ml-engineer 2026-06-12] Promotion gate: staging -> holdout-verified serving.
# Reason: trainers used to write straight into ml/v6_models/; self-reported pickle
#         accuracies were never re-verified through the serving feature path.
# Revisit: R11 adds CI sha256 enforcement; roll TEST_* in ml/config.py per retrain.
"""

import argparse
import hashlib
import json
import os
import pickle
import shutil
import subprocess
import sys
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

ML_DIR = os.path.dirname(os.path.abspath(__file__))
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

from config import (  # noqa: E402
    TRAIN_START, TRAIN_END, TEST_START, TEST_END,
)

STAGING_DIR = os.path.join(ML_DIR, 'models')
SERVING_DIR = os.path.join(ML_DIR, 'v6_models')
MANIFEST_PATH = os.path.join(SERVING_DIR, 'MANIFEST.json')

# Traded-bucket definition (mirrors ml/server/config.py neutral zone 0.25..0.75)
EXTREME_HIGH = 0.75
EXTREME_LOW = 0.25

# Hard promotion gates (per session for intraday, per horizon for swing)
GATE_EXTREME_ACC = 0.80
GATE_MIN_POPULATION_DAYS = 30
GATE_CI_LOW = 0.70

BOOTSTRAP_ITERS = 1000
BOOTSTRAP_SEED = 42

# ONE decision per (day, session), day-clustered. Decision snapshots:
#   early  -> features built from bars through the 10:00 ET hourly bar (hour < 11)
#   late   -> features built from bars through the 14:00 ET hourly bar
DECISION_HOURS = {'early': 10, 'late': 14}

# Trading-day horizon per swing head
SWING_HORIZON_DAYS = {'1d': 1, '3d': 3, '5d': 5, '10d': 10}


# =============================================================================
# Candidate discovery / typing
# =============================================================================

def detect_model_type(filename: str):
    """Map a staging pickle filename to (model_type, ticker, heads)."""
    stem = filename[:-4] if filename.endswith('.pkl') else filename
    ticker = stem.split('_')[0].upper()
    if stem.endswith('_intraday_v6'):
        return 'intraday_v6', ticker, None
    if stem.endswith('_swing_v6_1'):
        return 'swing_v6_1', ticker, ['5d', '10d']
    if stem.endswith('_swing_v6'):
        return 'swing_v6', ticker, ['5d', '10d']
    if stem.endswith('_swing_3d'):
        return 'swing_3d', ticker, ['3d']
    if stem.endswith('_swing_1d'):
        return 'swing_1d', ticker, ['1d']
    return None, ticker, None


def discover_candidates(models_filter):
    """List candidate pickles in staging, optionally filtered by --models stems."""
    if not os.path.isdir(STAGING_DIR):
        return []
    names = sorted(f for f in os.listdir(STAGING_DIR) if f.endswith('.pkl'))
    if models_filter:
        wanted = {m.strip().lower() for m in models_filter.split(',') if m.strip()}
        names = [n for n in names if n[:-4].lower() in wanted or n.lower() in wanted]
    return names


# =============================================================================
# Polygon fetch (minimal duplicates of train_time_split.py fetchers;
# key strictly from env, read lazily so `import promote_models` stays clean)
# =============================================================================

def _polygon_key():
    return os.environ['POLYGON_API_KEY']  # strict — no hardcoded fallback


def fetch_daily_bars(ticker: str, start_date: str, end_date: str) -> list:
    """Daily bars as list of dicts {o,h,l,c,v,t} sorted ascending."""
    import requests
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/day/{start_date}/{end_date}"
    params = {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': _polygon_key()}
    data = requests.get(url, params=params).json()
    return data.get('results', []) or []


def fetch_weekly_bars(ticker: str, start_date: str, end_date: str) -> list:
    import requests
    url = f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/week/{start_date}/{end_date}"
    params = {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': _polygon_key()}
    data = requests.get(url, params=params).json()
    return data.get('results', []) or []


def fetch_hourly_bars(ticker: str, start_date: str, end_date: str) -> list:
    """Hourly bars (chunked like train_time_split.fetch_hourly_data)."""
    import requests
    all_data = []
    current_start = pd.to_datetime(start_date)
    end = pd.to_datetime(end_date)
    while current_start < end:
        chunk_end = min(current_start + timedelta(days=60), end)
        url = (f"https://api.polygon.io/v2/aggs/ticker/{ticker}/range/1/hour/"
               f"{current_start.strftime('%Y-%m-%d')}/{chunk_end.strftime('%Y-%m-%d')}")
        params = {'adjusted': 'true', 'sort': 'asc', 'limit': 50000, 'apiKey': _polygon_key()}
        data = requests.get(url, params=params).json()
        if 'results' in data and data['results']:
            all_data.extend(data['results'])
        current_start = chunk_end + timedelta(days=1)
    return all_data


def _bar_date_et(t_ms: int):
    """Trading date (ET) for a Polygon bar timestamp."""
    return pd.Timestamp(t_ms, unit='ms', tz='UTC').tz_convert('America/New_York').date()


def _bars_to_daily_df(bars: list) -> pd.DataFrame:
    df = pd.DataFrame(bars)
    df['date'] = pd.to_datetime([_bar_date_et(t) for t in df['t']])
    df = df.rename(columns={'o': 'open', 'h': 'high', 'l': 'low', 'c': 'close', 'v': 'volume'})
    df = df.set_index('date')
    return df[['open', 'high', 'low', 'close', 'volume']]


# =============================================================================
# Validation (gate a): feature_cols present + train/serve feature parity
# =============================================================================

def _intraday_fixture():
    """Synthetic-but-valid bar fixture for build_v6_features (no network)."""
    def et_ms(day: str, hour: int) -> int:
        return int(pd.Timestamp(f'{day} {hour:02d}:00', tz='America/New_York').value // 10**6)

    days = ['2026-05-26', '2026-05-27', '2026-05-28', '2026-05-29', '2026-06-01',
            '2026-06-02', '2026-06-03', '2026-06-04', '2026-06-05', '2026-06-08']
    daily_bars = []
    px = 100.0
    for i, d in enumerate(days):
        o = px + 0.2 * i
        c = o + (0.4 if i % 2 == 0 else -0.3)
        daily_bars.append({'o': o, 'h': max(o, c) + 0.5, 'l': min(o, c) - 0.5,
                           'c': c, 'v': 1_000_000 + 1000 * i, 't': et_ms(d, 0)})
        px = c
    today = '2026-06-09'  # Tuesday
    today_open = px + 0.1
    hourly_bars = []
    hp = today_open
    for h in range(9, 15):  # bars through the 14:00 ET hour
        o = hp
        c = o + (0.15 if h % 2 else -0.1)
        hourly_bars.append({'o': o, 'h': max(o, c) + 0.2, 'l': min(o, c) - 0.2,
                            'c': c, 'v': 200_000, 't': et_ms(today, h)})
        hp = c
    daily_bars.append({'o': today_open, 'h': max(b['h'] for b in hourly_bars),
                       'l': min(b['l'] for b in hourly_bars), 'c': hourly_bars[-1]['c'],
                       'v': sum(b['v'] for b in hourly_bars), 't': et_ms(today, 0)})
    return hourly_bars, daily_bars, today_open, 14


def _swing_fixture():
    """Synthetic daily/weekly DataFrames for the serving swing feature builders."""
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    idx = pd.date_range('2026-01-02', periods=80, freq='B')
    close = 100 + np.cumsum(rng.normal(0, 0.5, len(idx)))
    open_ = close - rng.normal(0, 0.3, len(idx))
    daily = pd.DataFrame({
        'open': open_,
        'high': np.maximum(open_, close) + 0.4,
        'low': np.minimum(open_, close) - 0.4,
        'close': close,
        'volume': rng.integers(800_000, 1_200_000, len(idx)).astype(float),
    }, index=idx)
    widx = pd.date_range('2026-01-05', periods=14, freq='W-MON')
    wclose = 100 + np.cumsum(rng.normal(0, 1.0, len(widx)))
    wopen = wclose - rng.normal(0, 0.6, len(widx))
    weekly = pd.DataFrame({
        'open': wopen,
        'high': np.maximum(wopen, wclose) + 0.8,
        'low': np.minimum(wopen, wclose) - 0.8,
        'close': wclose,
        'volume': rng.integers(4_000_000, 6_000_000, len(widx)).astype(float),
    }, index=widx)
    return daily, weekly


def validate_candidate(candidate: dict, model_type: str):
    """Return list of validation failure strings (empty == valid)."""
    failures = []
    feature_cols = candidate.get('feature_cols')
    if not feature_cols:
        failures.append("embedded feature_cols missing or empty")
        return failures

    if model_type == 'intraday_v6':
        from server.v6.features import build_v6_features
        hourly, daily, today_open, hour = _intraday_fixture()
        result = build_v6_features(hourly, daily, today_open, hour)
        if result is None:
            failures.append("serving build_v6_features returned None on valid fixture")
            return failures
        features = result[0] if isinstance(result, tuple) else result
        built = sorted(features.keys())
        expected = sorted(feature_cols)
        if built != expected:
            missing = sorted(set(expected) - set(built))
            extra = sorted(set(built) - set(expected))
            failures.append(
                "train/serve feature mismatch vs server.v6.features.build_v6_features: "
                f"missing_from_serving={missing} extra_in_serving={extra}"
            )
    else:
        # Swing heads: serving silently zero-fills any feature_col it cannot build
        # (features.get(col, 0)). A missing column is a real parity break -> reject.
        from server.v6.swing_predictions import calculate_swing_features, calculate_1d_features
        daily, weekly = _swing_fixture()
        if model_type == 'swing_1d':
            daily = daily.copy()
            daily['date'] = daily.index
            features = calculate_1d_features(daily, weekly)
        else:
            features = calculate_swing_features(daily, weekly)
        if features is None:
            failures.append("serving swing feature builder returned None on valid fixture")
            return failures
        missing = sorted(set(feature_cols) - set(features.keys()))
        if missing:
            failures.append(
                "train/serve feature mismatch vs server.v6.swing_predictions: serving "
                f"builder does not produce {missing} (would be silently zero-filled)"
            )
    return failures


# =============================================================================
# Holdout evaluation THROUGH THE SERVING FEATURE BUILDER (gate b)
# =============================================================================

# [ml-engineer 2026-06-16] Gate now scores PER SESSION the target that SERVING TRADES.
# Reason: late session serves+trades+resolves Target B (prob_b, close-vs-11am —
#   ml/server/routes/signals.py:103-105, ml/server/v6/predictions.py:110-113), but this
#   gate scored prob_a vs Target A (close-vs-open) for BOTH sessions. The published "late"
#   extreme-bucket numbers (SPY 0.935 / QQQ 0.923 / IWM 0.930) described an UNTRADED signal;
#   the actually-traded late signal had never been gated against the 0.80 floor (architect
#   ruling, research-desk Cycle 01 #2). Train/serve-gate skew IS leakage for mission purposes.
# Now: EARLY -> prob_a vs (c>o); LATE -> prob_b vs (c>price_11am), where price_11am is the
#   _p11 the serving path returns; if price_11am is None we SKIP the row (fail closed, never
#   fall back to Target A). Runtime invariants unchanged (late=hour>=12, decision hour 14;
#   hour-11 emits prob_b=0.5; neutral [0.25,0.75]=NO_TRADE).
# Revisit: stable unless serving changes which target it trades per session.
def evaluate_intraday(candidate: dict, ticker: str) -> dict:
    """Replay TEST_START..TEST_END through the serving prediction path.

    One decision per (day, session), scoring exactly what serving TRADES:
      early -> prob_a vs Target-A label (daily close > daily open), at the 10:00 ET bar.
      late  -> prob_b vs Target-B label (daily close > price_11am), at the 14:00 ET bar,
               where price_11am is the value the serving path returns. If price_11am is
               None for a row, the row is skipped (fail closed) — never Target-A fallback.
    Returns {session: [(day, prob, label), ...]}.
    """
    from server.models import store as serving_store
    from server.v6.predictions import get_v6_prediction

    warm_start = (pd.to_datetime(TEST_START) - timedelta(days=40)).strftime('%Y-%m-%d')
    daily_bars = fetch_daily_bars(ticker, warm_start, TEST_END)
    hourly_bars = fetch_hourly_bars(ticker, TEST_START, TEST_END)
    if not daily_bars or not hourly_bars:
        return {s: [] for s in DECISION_HOURS}

    daily_by_date = {}
    daily_dates = []
    for b in daily_bars:
        d = _bar_date_et(b['t'])
        daily_by_date[d] = b
        daily_dates.append(d)

    hourly_by_date = {}
    for b in hourly_bars:
        ts = pd.Timestamp(b['t'], unit='ms', tz='UTC').tz_convert('America/New_York')
        if 9 <= ts.hour <= 15:  # regular session bars, matching training's window start
            hourly_by_date.setdefault(ts.date(), []).append((ts.hour, b))

    test_start_d = pd.to_datetime(TEST_START).date()
    test_end_d = pd.to_datetime(TEST_END).date()

    decisions = {s: [] for s in DECISION_HOURS}

    # Inject candidate into the serving store so the EXACT serving prediction
    # path (server.v6.predictions.get_v6_prediction) scores it.
    prev = serving_store.intraday_v6_models.get(ticker)
    serving_store.intraday_v6_models[ticker] = candidate
    try:
        for i, day in enumerate(daily_dates):
            if day < test_start_d or day > test_end_d:
                continue
            if i < 10:  # training required >= 10 prior daily bars
                continue
            day_daily = daily_by_date[day]
            # Target A: full-day close vs open (early session's traded/resolved target).
            label_a = 1 if day_daily['c'] > day_daily['o'] else 0
            day_hours = sorted(hourly_by_date.get(day, []))
            if not day_hours:
                continue
            history = [daily_by_date[d] for d in daily_dates[:i]]

            for session, dec_hour in DECISION_HOURS.items():
                bars = [b for h, b in day_hours if h <= dec_hour]
                if not bars:
                    continue
                # Today's daily bar as it would appear AT PREDICTION TIME:
                # official open, but high/low/close only from bars seen so far.
                today_partial = {
                    'o': day_daily['o'],
                    'h': max(day_daily['o'], max(b['h'] for b in bars)),
                    'l': min(day_daily['o'], min(b['l'] for b in bars)),
                    'c': bars[-1]['c'],
                    'v': sum(b.get('v', 0) for b in bars),
                    't': day_daily['t'],
                }
                daily_asof = history + [today_partial]
                prob_a, prob_b, _sess, price_11am = get_v6_prediction(
                    ticker, bars, daily_asof, dec_hour
                )
                if prob_a is None:
                    continue
                if session == 'early':
                    # Early trades Target A (prob_a, close-vs-open). prob_b is 0.5 here.
                    decisions[session].append((day, float(prob_a), label_a))
                else:
                    # Late trades Target B (prob_b, close-vs-11am). Fail closed if the
                    # serving path could not establish price_11am — never fall back to A.
                    if price_11am is None:
                        continue
                    label_b = 1 if day_daily['c'] > price_11am else 0
                    decisions[session].append((day, float(prob_b), label_b))
    finally:
        if prev is None:
            serving_store.intraday_v6_models.pop(ticker, None)
        else:
            serving_store.intraday_v6_models[ticker] = prev

    return decisions


def evaluate_swing(candidate: dict, ticker: str, heads: list, model_type: str) -> dict:
    """Replay TEST_START..TEST_END through the serving swing feature builder.

    One decision per (day, horizon) — swing predictions are end-of-day, so the
    full daily bar for the decision day is known at prediction time. Weekly bars
    are restricted to COMPLETED weeks (bar start <= day - 6 calendar days);
    using the in-progress week's full bar would leak intra-week future data.
    Label per horizon h: close(day + h trading days) > close(day).
    Returns {head: [(day, prob, label), ...]}.
    """
    from server.v6.swing_predictions import calculate_swing_features, calculate_1d_features

    warm_start = (pd.to_datetime(TEST_START) - timedelta(days=250)).strftime('%Y-%m-%d')
    daily_raw = fetch_daily_bars(ticker, warm_start, TEST_END)
    weekly_raw = fetch_weekly_bars(ticker, warm_start, TEST_END)
    if not daily_raw:
        return {h: [] for h in heads}

    daily_df = _bars_to_daily_df(daily_raw)
    weekly_df = _bars_to_daily_df(weekly_raw) if weekly_raw else None

    feature_cols = candidate['feature_cols']
    scaler = candidate['scaler']
    test_start_ts = pd.to_datetime(TEST_START)
    test_end_ts = pd.to_datetime(TEST_END)
    closes = daily_df['close'].values

    decisions = {h: [] for h in heads}

    for pos in range(len(daily_df)):
        day = daily_df.index[pos]
        if day < test_start_ts or day > test_end_ts:
            continue
        daily_so_far = daily_df.iloc[:pos + 1]
        if weekly_df is not None:
            weekly_so_far = weekly_df[weekly_df.index <= day - pd.Timedelta(days=6)]
            if len(weekly_so_far) == 0:
                weekly_so_far = None
        else:
            weekly_so_far = None

        if model_type == 'swing_1d':
            d1 = daily_so_far.copy()
            d1['date'] = d1.index
            features = calculate_1d_features(d1, weekly_so_far)
        else:
            features = calculate_swing_features(daily_so_far, weekly_so_far)
        if features is None:
            continue

        X = np.array([[features.get(col, 0) for col in feature_cols]])
        X = np.nan_to_num(X, nan=0, posinf=0, neginf=0)
        X_scaled = scaler.transform(X)

        for head in heads:
            horizon = SWING_HORIZON_DAYS[head]
            if pos + horizon >= len(daily_df):
                continue  # label window runs past available data — no decision
            models = candidate.get(f'models_{head}')
            weights = candidate.get(f'weights_{head}')
            if not models or not weights:
                continue
            prob = sum(m.predict_proba(X_scaled)[0][1] * weights[name]
                       for name, m in models.items())
            label = 1 if closes[pos + horizon] > closes[pos] else 0
            decisions[head].append((day.date(), float(prob), label))

    return decisions


# =============================================================================
# Metrics + gates (gate c)
# =============================================================================

def compute_metrics(decision_list: list) -> dict:
    """Metrics over one-decision-per-day records [(day, prob, label), ...]."""
    n = len(decision_list)
    if n == 0:
        return {
            'n_decision_days': 0, 'overall_acc': None, 'extreme_bucket_acc': None,
            'bucket_population_days': 0, 'ci95_low': None, 'ci95_high': None,
            'directional_balance': None, 'base_rate': None,
        }
    probs = np.array([p for _, p, _ in decision_list])
    labels = np.array([l for _, _, l in decision_list])
    preds = (probs > 0.5).astype(int)
    overall_acc = float((preds == labels).mean())
    base_rate = float(labels.mean())

    extreme_mask = (probs >= EXTREME_HIGH) | (probs <= EXTREME_LOW)
    extreme_days = {d for (d, p, _) in decision_list
                    if p >= EXTREME_HIGH or p <= EXTREME_LOW}
    population = len(extreme_days)  # distinct trading days (1 decision/day/unit)

    if population == 0:
        return {
            'n_decision_days': n, 'overall_acc': overall_acc, 'extreme_bucket_acc': None,
            'bucket_population_days': 0, 'ci95_low': None, 'ci95_high': None,
            'directional_balance': None, 'base_rate': base_rate,
        }

    e_probs = probs[extreme_mask]
    e_labels = labels[extreme_mask]
    e_preds = (e_probs >= EXTREME_HIGH).astype(int)  # >=0.75 UP call, <=0.25 DOWN call
    e_correct = (e_preds == e_labels).astype(int)
    extreme_acc = float(e_correct.mean())
    directional_balance = float(e_preds.mean())  # share of UP calls

    # Day-block bootstrap: units are per-day extreme-bucket decisions
    # (already day-clustered), resampled with replacement.
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    idx = rng.integers(0, len(e_correct), size=(BOOTSTRAP_ITERS, len(e_correct)))
    boot_accs = e_correct[idx].mean(axis=1)
    ci_low, ci_high = np.percentile(boot_accs, [2.5, 97.5])

    return {
        'n_decision_days': n,
        'overall_acc': overall_acc,
        'extreme_bucket_acc': extreme_acc,
        'bucket_population_days': population,
        'ci95_low': float(ci_low),
        'ci95_high': float(ci_high),
        'directional_balance': directional_balance,
        'base_rate': base_rate,
    }


def apply_gates(metrics_by_unit: dict) -> list:
    """Return list of deficit strings. Empty list == PROMOTE."""
    deficits = []
    if not metrics_by_unit:
        deficits.append("no evaluation units produced any decisions (insufficient evidence)")
        return deficits
    for unit, m in metrics_by_unit.items():
        pop = m['bucket_population_days']
        if pop < GATE_MIN_POPULATION_DAYS:
            deficits.append(
                f"{unit}: bucket population {pop} < {GATE_MIN_POPULATION_DAYS} "
                f"distinct trading days (insufficient evidence — NO-PROMOTE)"
            )
            continue
        if m['extreme_bucket_acc'] is None or m['extreme_bucket_acc'] < GATE_EXTREME_ACC:
            deficits.append(
                f"{unit}: extreme-bucket accuracy "
                f"{(m['extreme_bucket_acc'] or 0):.3f} < {GATE_EXTREME_ACC:.2f}"
            )
        if m['ci95_low'] is None or m['ci95_low'] < GATE_CI_LOW:
            deficits.append(
                f"{unit}: bootstrap CI lower bound "
                f"{(m['ci95_low'] or 0):.3f} < {GATE_CI_LOW:.2f}"
            )
    return deficits


# =============================================================================
# Manifest (gate d)
# =============================================================================

def load_manifest() -> dict:
    if os.path.exists(MANIFEST_PATH):
        try:
            with open(MANIFEST_PATH) as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            print(f"  WARNING: could not parse {MANIFEST_PATH}; starting fresh")
    return {}


def write_manifest(manifest: dict):
    os.makedirs(SERVING_DIR, exist_ok=True)
    with open(MANIFEST_PATH, 'w') as f:
        json.dump(manifest, f, indent=2, sort_keys=True, default=str)
        f.write('\n')


def sha256_of(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def trainer_git_sha() -> str:
    try:
        out = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ML_DIR,
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip() if out.returncode == 0 else 'unknown'
    except Exception:
        return 'unknown'


def build_manifest_entry(filename, candidate, model_type, ticker, metrics_by_unit, git_sha):
    path = os.path.join(STAGING_DIR, filename)
    trained_at = candidate.get('trained_at')
    if not trained_at:
        trained_at = datetime.fromtimestamp(os.path.getmtime(path)).isoformat()
    return {
        'ticker': ticker,
        'model_type': model_type,
        'trained_at': trained_at,
        'trainer_git_sha': git_sha,
        'data_range': {
            'train_start': TRAIN_START,
            'train_end': TRAIN_END,
            'test_start': TEST_START,
            'test_end': TEST_END,
        },
        'holdout_metrics': metrics_by_unit,
        'sha256': sha256_of(path),
    }


# =============================================================================
# Report
# =============================================================================

def _fmt(v, pct=True):
    if v is None:
        return '   --'
    return f"{v:5.1%}" if pct else f"{v:5d}"


def print_report(rows):
    print()
    print("=" * 112)
    print("  PROMOTION GATE REPORT"
          f"   (holdout {TEST_START}..{TEST_END}, one decision per day per unit; backtest, not live)")
    print("=" * 112)
    header = (f"  {'Model':<24} {'Unit':<8} {'Days':>5} {'Overall':>8} {'Extreme':>8} "
              f"{'Pop':>5} {'CI low':>7} {'CI high':>8} {'UP-share':>9} {'BaseRate':>9}  Gate")
    print(header)
    print("  " + "-" * 108)
    for r in rows:
        if r['unit'] is None:
            print(f"  {r['model']:<24} {'-':<8} {'':>5} {'':>8} {'':>8} {'':>5} {'':>7} {'':>8} "
                  f"{'':>9} {'':>9}  {r['gate']}")
            continue
        m = r['metrics']
        print(f"  {r['model']:<24} {r['unit']:<8} {m['n_decision_days']:>5} "
              f"{_fmt(m['overall_acc']):>8} {_fmt(m['extreme_bucket_acc']):>8} "
              f"{m['bucket_population_days']:>5} {_fmt(m['ci95_low']):>7} "
              f"{_fmt(m['ci95_high']):>8} {_fmt(m['directional_balance']):>9} "
              f"{_fmt(m['base_rate']):>9}  {r['gate']}")
    print("=" * 112)


# =============================================================================
# Main
# =============================================================================

def main(argv=None):
    parser = argparse.ArgumentParser(description="Promotion gate: ml/models/ (staging) -> ml/v6_models/ (serving)")
    parser.add_argument('--models', help="Comma-separated candidate stems, e.g. spy_intraday_v6,qqq_swing_v6_1")
    parser.add_argument('--dry-run', action='store_true',
                        help="Evaluate and report only — no copy, no MANIFEST.json write")
    args = parser.parse_args(argv)

    print(f"Promotion gate — staging: {STAGING_DIR}")
    print(f"                 serving: {SERVING_DIR}")
    print(f"Periods (ml/config.py): train {TRAIN_START}..{TRAIN_END} | test {TEST_START}..{TEST_END}")
    if args.dry_run:
        print("[DRY-RUN] No files will be copied and MANIFEST.json will not be written.")

    candidates = discover_candidates(args.models)
    recognized = []
    skipped = []
    for name in candidates:
        model_type, ticker, heads = detect_model_type(name)
        if model_type is None:
            skipped.append(name)
        else:
            recognized.append((name, model_type, ticker, heads))

    for name in skipped:
        print(f"  SKIPPED (unsupported model type — no serving-parity evaluator): {name}")

    if not recognized:
        print("\nNothing to promote: no recognized candidate pickles in staging "
              f"({STAGING_DIR}).")
        return 0

    git_sha = trainer_git_sha()
    manifest = load_manifest()
    report_rows = []
    promoted, rejected = [], []

    for filename, model_type, ticker, heads in recognized:
        path = os.path.join(STAGING_DIR, filename)
        print(f"\n--- Candidate: {filename} ({model_type}, {ticker}) ---")

        try:
            with open(path, 'rb') as f:
                candidate = pickle.load(f)
        except Exception as e:
            deficits = [f"failed to load pickle: {e}"]
            report_rows.append({'model': filename, 'unit': None, 'metrics': None,
                                'gate': f"REJECT — {deficits[0]}"})
            rejected.append((filename, model_type, ticker, {}, deficits, None))
            continue

        # (a) validation: embedded feature_cols + train/serve feature parity
        failures = validate_candidate(candidate, model_type)
        if failures:
            for msg in failures:
                print(f"  VALIDATION FAIL: {msg}")
            report_rows.append({'model': filename, 'unit': None, 'metrics': None,
                                'gate': f"REJECT — validation: {'; '.join(failures)}"})
            rejected.append((filename, model_type, ticker, {}, failures, candidate))
            continue
        print("  validation: feature_cols present; serving feature parity OK")

        # (b) holdout evaluation through the serving feature builder
        if model_type == 'intraday_v6':
            decisions = evaluate_intraday(candidate, ticker)
        else:
            decisions = evaluate_swing(candidate, ticker, heads, model_type)

        metrics_by_unit = {unit: compute_metrics(dlist) for unit, dlist in decisions.items()}

        # (c) hard gates
        deficits = apply_gates(metrics_by_unit)
        verdict = "PROMOTE" if not deficits else "REJECT"
        for unit, m in metrics_by_unit.items():
            unit_deficits = [d for d in deficits if d.startswith(f"{unit}:")]
            gate = "PASS" if not unit_deficits else "FAIL — " + "; ".join(
                d.split(': ', 1)[1] for d in unit_deficits)
            report_rows.append({'model': filename, 'unit': unit,
                                'metrics': m, 'gate': gate})

        entry = build_manifest_entry(filename, candidate, model_type, ticker,
                                     metrics_by_unit, git_sha)

        if verdict == "PROMOTE":
            promoted.append(filename)
            if args.dry_run:
                print(f"  [DRY-RUN] would promote {filename} -> {SERVING_DIR}")
            else:
                os.makedirs(SERVING_DIR, exist_ok=True)
                shutil.copy2(path, os.path.join(SERVING_DIR, filename))
                manifest[filename] = entry
                manifest.get('rejected', {}).pop(filename, None)
                print(f"  PROMOTED {filename} -> {SERVING_DIR}")
        else:
            rejected.append((filename, model_type, ticker, metrics_by_unit, deficits, candidate))
            for d in deficits:
                print(f"  GATE DEFICIT: {d}")
            if args.dry_run:
                print(f"  [DRY-RUN] would record rejection of {filename} in MANIFEST.json")
            else:
                entry['deficits'] = deficits
                entry['rejected_at'] = datetime.now().isoformat()
                manifest.setdefault('rejected', {})[filename] = entry
                print(f"  REJECTED {filename} — not copied to serving")

    # Rejections that never reached metrics (load/validation failures)
    if not args.dry_run:
        for filename, model_type, ticker, metrics_by_unit, deficits, candidate in rejected:
            if filename in manifest.get('rejected', {}):
                continue
            try:
                entry = build_manifest_entry(filename, candidate or {}, model_type,
                                             ticker, metrics_by_unit, git_sha)
            except Exception:
                entry = {'ticker': ticker, 'model_type': model_type,
                         'holdout_metrics': metrics_by_unit}
            entry['deficits'] = deficits
            entry['rejected_at'] = datetime.now().isoformat()
            manifest.setdefault('rejected', {})[filename] = entry
        write_manifest(manifest)
        print(f"\nMANIFEST written: {MANIFEST_PATH}")

    print_report(report_rows)
    print(f"\nSummary: {len(promoted)} promoted, {len(rejected)} rejected, "
          f"{len(skipped)} skipped (unsupported).")
    if args.dry_run:
        print("[DRY-RUN] No changes were made to ml/v6_models/.")
    return 0


if __name__ == '__main__':
    sys.exit(main())
