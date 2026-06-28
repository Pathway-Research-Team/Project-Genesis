#!/usr/bin/env python3
# [ml-engineer 2026-06-17] Refresh ONLY the recorded numbers in ml/v6_models/MANIFEST.json.
# Reason: MANIFEST.json was written 2026-06-12, BEFORE the 2026-06-16 gate fix that scores the
#   target serving actually TRADES late (Target B = close>11am). Its recorded LATE
#   extreme-bucket accuracies are stale Target-A figures (SPY 0.935 / QQQ 0.923 / IWM 0.930) for
#   a signal NOT traded late. This re-evaluates the EXISTING promoted intraday pickles through
#   the CURRENT gate's serving path (promote_models.evaluate_intraday + compute_metrics) and
#   rewrites ONLY the intraday holdout_metrics blocks.
#
# HARD CONSTRAINTS (this script enforces them):
#   - NEVER copies/overwrites/moves any .pkl. Reads model pickles READ-ONLY.
#   - NEVER changes which models are promoted. Preserves trained_at, trainer_git_sha,
#     data_range, sha256, and the entire "rejected" block byte-for-byte.
#   - Only the numeric holdout_metrics of the three *_intraday_v6.pkl entries change,
#     plus an added provenance stamp (metrics_regenerated_at / metrics_regen_note).
#   - Asserts every recorded sha256 still matches the on-disk pickle; aborts on mismatch.
#
# Source of probabilities (in priority order):
#   1. LIVE replay of the existing serving pickles via promote_models (authoritative; needs
#      POLYGON_API_KEY + network).
#   2. FALLBACK: the dated traded-target artifact
#      ml/experiments/artifacts/calib_tradedtarget_20260617.json, scored through the SAME
#      compute_metrics so CI / population / balance stay consistent with the gate.
#
# Usage:
#   export POLYGON_API_KEY=...    (optional; only needed for live replay)
#   ml/venv/bin/python experiments/regen_manifest_metrics_20260617.py [--source live|artifact|auto]
# Revisit: disposable; supersede on the next holdout roll (a real `promote_models.py` run will
#   then rewrite the whole entry).

import argparse
import copy
import json
import os
import sys
from datetime import datetime

ML_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

import promote_models as pm  # noqa: E402

SERVING_DIR = os.path.join(ML_DIR, 'v6_models')
MANIFEST_PATH = os.path.join(SERVING_DIR, 'MANIFEST.json')
ARTIFACT = os.path.join(ML_DIR, 'experiments', 'artifacts', 'calib_tradedtarget_20260617.json')
INTRADAY_ENTRIES = {
    'spy_intraday_v6.pkl': 'SPY',
    'qqq_intraday_v6.pkl': 'QQQ',
    'iwm_intraday_v6.pkl': 'IWM',
}
REGEN_NOTE = (
    "holdout_metrics regenerated 2026-06-17: LATE session now scored vs Target B "
    "(close>price_11am, the served+traded+resolved late target) per the 2026-06-16 gate fix; "
    "the prior 2026-06-12 LATE figures were stale Target-A (close>open) values for an UNTRADED "
    "signal. Model pickles, sha256, trained_at and trainer_git_sha are UNCHANGED — this is a "
    "scorecard correction only, NOT a retrain or re-promotion."
)


def metrics_from_live(ticker: str) -> dict:
    import pickle
    path = os.path.join(SERVING_DIR, f'{ticker.lower()}_intraday_v6.pkl')
    with open(path, 'rb') as f:
        candidate = pickle.load(f)
    decisions = pm.evaluate_intraday(candidate, ticker)  # {'early': [...], 'late': [...]}
    return {sess: pm.compute_metrics(dlist) for sess, dlist in decisions.items()}


def metrics_from_artifact(ticker: str) -> dict:
    with open(ARTIFACT) as f:
        d = json.load(f)
    tk = d[ticker]
    # early -> early_A (prob_a vs Target A); late -> late_B (prob_b vs Target B, what's traded).
    early = [(day, p, l) for day, p, l in tk['early_A']]
    late = [(day, p, l) for day, p, l in tk['late_B']]
    return {'early': pm.compute_metrics(early), 'late': pm.compute_metrics(late)}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', choices=['live', 'artifact', 'auto'], default='auto')
    args = parser.parse_args(argv)

    if not os.path.exists(MANIFEST_PATH):
        print(f"ERROR: {MANIFEST_PATH} not found", file=sys.stderr)
        return 1

    with open(MANIFEST_PATH) as f:
        manifest = json.load(f)
    before = copy.deepcopy(manifest)

    # Guard: recorded sha256 must still match the on-disk pickle (models untouched).
    for fname in INTRADAY_ENTRIES:
        entry = manifest.get(fname)
        if not entry:
            print(f"ERROR: expected promoted entry {fname} missing from MANIFEST", file=sys.stderr)
            return 1
        on_disk = pm.sha256_of(os.path.join(SERVING_DIR, fname))
        if entry.get('sha256') != on_disk:
            print(f"ABORT: sha256 mismatch for {fname}\n  manifest={entry.get('sha256')}\n  on_disk ={on_disk}",
                  file=sys.stderr)
            return 2

    use_live = args.source == 'live'
    if args.source == 'auto':
        use_live = bool(os.environ.get('POLYGON_API_KEY'))
    source_used = None

    def compute(ticker):
        nonlocal source_used
        if use_live:
            try:
                m = metrics_from_live(ticker)
                source_used = 'live-replay (promote_models.evaluate_intraday)'
                return m
            except Exception as e:
                print(f"  live replay failed for {ticker} ({e}); falling back to artifact")
        m = metrics_from_artifact(ticker)
        source_used = f'artifact ({os.path.relpath(ARTIFACT, ML_DIR)})'
        return m

    print(f"Regenerating intraday holdout_metrics in {os.path.relpath(MANIFEST_PATH, ML_DIR)}")
    for fname, ticker in INTRADAY_ENTRIES.items():
        new_metrics = compute(ticker)
        entry = manifest[fname]
        old = entry.get('holdout_metrics', {})
        for sess in ('early', 'late'):
            o = (old.get(sess) or {}).get('extreme_bucket_acc')
            n = (new_metrics.get(sess) or {}).get('extreme_bucket_acc')
            print(f"  {ticker} {sess:5}: extreme_bucket_acc {o} -> {n}")
        entry['holdout_metrics'] = new_metrics
        entry['metrics_regenerated_at'] = datetime.now().isoformat()
        entry['metrics_regen_note'] = REGEN_NOTE

    # Sanity: nothing outside the three intraday entries' metrics/stamps changed.
    for key in before:
        if key in INTRADAY_ENTRIES:
            for sub in ('ticker', 'model_type', 'trained_at', 'trainer_git_sha',
                        'data_range', 'sha256'):
                assert before[key].get(sub) == manifest[key].get(sub), \
                    f"INVARIANT BROKEN: {key}.{sub} changed"
        else:
            assert before[key] == manifest[key], f"INVARIANT BROKEN: {key} block changed"

    pm.write_manifest(manifest)
    print(f"\nMANIFEST written: {MANIFEST_PATH}")
    print(f"Source of metrics: {source_used}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
