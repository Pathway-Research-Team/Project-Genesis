"""
Promotion-gate manifest reader.

Single source of gate-verified accuracy for the serving layer. The manifest
(ml/v6_models/MANIFEST.json) is written ONLY by ml/promote_models.py, which
re-runs each model's holdout through the SERVING feature builder and records the
extreme-bucket accuracy that survived the >=80% / >=30-day promotion gate.

Pickles carry self-reported acc_* fields that default to 0 and are NOT
gate-verified; this module is the trustworthy alternative the /models endpoint
reports so the frontend shows TRUE numbers, not pickle self-claims.

Top-level keys are promoted intraday pickles ("<ticker>_intraday_v6.pkl") each
with holdout_metrics.{early,late}.extreme_bucket_acc, data_range, sha256. A
"rejected" object holds every swing pickle that failed the gate — so swing
ALWAYS reports verified=false / accuracy=null; we never emit a swing number.
"""

# [ml-engineer 2026-06-13] Manifest reader exposing gate-verified extreme-bucket
# accuracy per ticker for the /models endpoint (council fix D3).
# Reason: /models reported pickle self-reported acc_* (defaulting to 0), not the
#   numbers the promotion gate actually verified; downstream fixes need real acc.
# Revisit: stable unless MANIFEST.json schema changes in ml/promote_models.py.

import json
import os

from ..config import MODELS_DIR


def _manifest_path():
    return os.path.join(MODELS_DIR, 'MANIFEST.json')


def load_manifest():
    """Load ml/v6_models/MANIFEST.json once, or {} if missing/unreadable."""
    path = _manifest_path()
    if os.path.exists(path):
        try:
            with open(path) as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _eval_window(entry):
    dr = entry.get('data_range') or {}
    start = dr.get('test_start')
    end = dr.get('test_end')
    if start and end:
        return f"{start}..{end}"
    return None


def intraday_accuracy(manifest, ticker):
    """Gate-verified intraday extreme-bucket accuracy block for a ticker.

    Returns a frontend-shaped dict:
      verified=True  -> {early, late, verified, source:'manifest', eval_window, sha256}
                        sourced from the top-level <ticker>_intraday_v6.pkl entry.
      verified=False -> {verified:False, source:'self-reported'} when the manifest
                        is missing or has no entry for this ticker; the caller then
                        falls back to the pickle's self-reported acc_*.
    """
    filename = f'{ticker.lower()}_intraday_v6.pkl'
    entry = manifest.get(filename)
    if not isinstance(entry, dict):
        return {'verified': False, 'source': 'self-reported'}

    metrics = entry.get('holdout_metrics')
    if not isinstance(metrics, dict):
        return {'verified': False, 'source': 'self-reported'}

    early = (metrics.get('early') or {}).get('extreme_bucket_acc')
    late = (metrics.get('late') or {}).get('extreme_bucket_acc')
    if early is None and late is None:
        return {'verified': False, 'source': 'self-reported'}

    return {
        'early': early,
        'late': late,
        'verified': True,
        'source': 'manifest',
        'eval_window': _eval_window(entry),
        'sha256': entry.get('sha256'),
    }


def swing_accuracy(manifest, ticker):
    """Swing accuracy block for a ticker.

    Every swing pickle lives under the manifest's "rejected" object (failed the
    promotion gate), so we NEVER emit a swing accuracy number. Always:
      {verified:False, accuracy:None, reason:'rejected by promotion gate'}
    """
    return {
        'verified': False,
        'accuracy': None,
        'reason': 'rejected by promotion gate',
    }


def metrics_line(manifest, filename):
    """One-line verified holdout summary for startup logging, or None."""
    entry = manifest.get(filename)
    if not isinstance(entry, dict):
        return None
    metrics = entry.get('holdout_metrics')
    if not isinstance(metrics, dict) or not metrics:
        return None
    parts = []
    for unit, m in metrics.items():
        if not isinstance(m, dict):
            continue
        acc = m.get('extreme_bucket_acc')
        pop = m.get('bucket_population_days')
        if acc is None:
            parts.append(f"{unit}: -- (pop {pop})")
        else:
            parts.append(f"{unit}: {acc:.1%} extreme-bucket (pop {pop}d)")
    if not parts:
        return None
    return "verified holdout — " + ", ".join(parts)
