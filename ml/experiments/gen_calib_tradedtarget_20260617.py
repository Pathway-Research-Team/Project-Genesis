#!/usr/bin/env python3
# [ml-engineer 2026-06-17] Disposable generator for the traded-target calibration baseline.
# Reason: the artifact ml/experiments/artifacts/calib_tradedtarget_20260617.json existed on
#   disk but its generator was missing, so the traded-target (Target-B late) baseline was not
#   reproducible. This recreates it by replaying the EXISTING promoted intraday pickles through
#   the SERVING prediction path (server.v6.predictions.get_v6_prediction) over the config
#   holdout, recording one (day, prob, label) per (ticker, series). It reuses promote_models'
#   exact fetch + as-of construction so the numbers cannot drift from the promotion gate.
# Revisit: disposable; regenerate (new dated copy) on the next holdout roll. Reads the model
#   pickles READ-ONLY; writes nothing except the JSON artifact.
#
# Series emitted per ticker (mirrors the on-disk artifact schema):
#   early_A : prob_a at the 10:00 ET decision bar vs Target-A label (daily close > daily open)
#   late_A  : prob_a at the 14:00 ET decision bar vs Target-A label  (DIAGNOSTIC ONLY — the
#             stale figure the 2026-06-12 MANIFEST published; NOT what serving trades late)
#   late_B  : prob_b at the 14:00 ET decision bar vs Target-B label (daily close > price_11am)
#             — THE signal serving actually trades and resolves in the late session.
#
# Usage:
#   export POLYGON_API_KEY=...   (from .env.vercel.local)
#   ml/venv/bin/python experiments/gen_calib_tradedtarget_20260617.py
#
# POLYGON_API_KEY is read strictly from the environment (no hardcoded fallback).

import json
import os
import sys
from datetime import timedelta

import pandas as pd

ML_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

import promote_models as pm  # noqa: E402  (reuse the gate's fetch + as-of replay)
from config import TEST_START, TEST_END  # noqa: E402

SERVING_DIR = os.path.join(ML_DIR, 'v6_models')
ARTIFACT = os.path.join(ML_DIR, 'experiments', 'artifacts', 'calib_tradedtarget_20260617.json')
TICKERS = ['SPY', 'QQQ', 'IWM']
DECISION_HOURS = {'early': 10, 'late': 14}


def replay_ticker(ticker: str) -> dict:
    """Replay the EXISTING promoted pickle through the serving path; emit the 3 series."""
    import pickle
    path = os.path.join(SERVING_DIR, f'{ticker.lower()}_intraday_v6.pkl')
    with open(path, 'rb') as f:
        candidate = pickle.load(f)

    from server.models import store as serving_store
    from server.v6.predictions import get_v6_prediction

    warm_start = (pd.to_datetime(TEST_START) - timedelta(days=40)).strftime('%Y-%m-%d')
    daily_bars = pm.fetch_daily_bars(ticker, warm_start, TEST_END)
    hourly_bars = pm.fetch_hourly_bars(ticker, TEST_START, TEST_END)
    if not daily_bars or not hourly_bars:
        raise RuntimeError(f"{ticker}: empty Polygon fetch — cannot regenerate")

    daily_by_date, daily_dates = {}, []
    for b in daily_bars:
        d = pm._bar_date_et(b['t'])
        daily_by_date[d] = b
        daily_dates.append(d)

    hourly_by_date = {}
    for b in hourly_bars:
        ts = pd.Timestamp(b['t'], unit='ms', tz='UTC').tz_convert('America/New_York')
        if 9 <= ts.hour <= 15:
            hourly_by_date.setdefault(ts.date(), []).append((ts.hour, b))

    test_start_d = pd.to_datetime(TEST_START).date()
    test_end_d = pd.to_datetime(TEST_END).date()

    series = {'early_A': [], 'late_A': [], 'late_B': []}

    prev = serving_store.intraday_v6_models.get(ticker)
    serving_store.intraday_v6_models[ticker] = candidate
    try:
        for i, day in enumerate(daily_dates):
            if day < test_start_d or day > test_end_d:
                continue
            if i < 10:
                continue
            day_daily = daily_by_date[day]
            label_a = 1 if day_daily['c'] > day_daily['o'] else 0
            day_hours = sorted(hourly_by_date.get(day, []))
            if not day_hours:
                continue
            history = [daily_by_date[d] for d in daily_dates[:i]]
            iso = day.isoformat()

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
                prob_a, prob_b, _sess, price_11am = get_v6_prediction(
                    ticker, bars, daily_asof, dec_hour
                )
                if prob_a is None:
                    continue
                if session == 'early':
                    series['early_A'].append([iso, float(prob_a), label_a])
                else:
                    series['late_A'].append([iso, float(prob_a), label_a])  # diagnostic
                    if price_11am is None:
                        continue
                    label_b = 1 if day_daily['c'] > price_11am else 0
                    series['late_B'].append([iso, float(prob_b), label_b])
    finally:
        if prev is None:
            serving_store.intraday_v6_models.pop(ticker, None)
        else:
            serving_store.intraday_v6_models[ticker] = prev

    return series


def main():
    os.environ['POLYGON_API_KEY']  # fail fast if unset
    out = {tk: replay_ticker(tk) for tk in TICKERS}
    with open(ARTIFACT, 'w') as f:
        json.dump(out, f)
    EXTREME_HIGH, EXTREME_LOW = 0.75, 0.25
    print(f"wrote {ARTIFACT}")
    for tk in TICKERS:
        for s in ('early_A', 'late_A', 'late_B'):
            recs = out[tk][s]
            ex = [(p, l) for (_d, p, l) in recs if p >= EXTREME_HIGH or p <= EXTREME_LOW]
            acc = (sum(1 for p, l in ex if int(p >= EXTREME_HIGH) == l) / len(ex)) if ex else float('nan')
            print(f"  {tk:4} {s:8} n={len(recs):3} pop={len(ex):3} extreme_acc={acc:.4f}")


if __name__ == '__main__':
    sys.exit(main())
