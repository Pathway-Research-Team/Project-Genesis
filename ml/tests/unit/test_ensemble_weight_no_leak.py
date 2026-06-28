"""
Regression test: intraday ensemble member weights must be HOLDOUT-HONEST.

# [ml-engineer 2026-06-16] Guards the Cycle-01 #1 STOP-THE-LINE fix.
# Reason: train_time_split.train_ensemble previously set each member's weight to its
#   accuracy on the holdout (X_test,y_test), fitting the ensemble to the holdout and
#   inflating the published MANIFEST baseline. The fix selects weights from out-of-fold
#   CV on TRAIN only; the holdout is used solely for final reporting.
# Revisit: stable — if members or weighting change, this contract must still hold.

The load-bearing property: the chosen weights are a function of the TRAINING data
ONLY. Swapping in a completely different holdout must leave the weights unchanged.
Under the old leaked code this test FAILS; under the fix it PASSES.

No network: synthetic data, imported via importlib so config.py's POLYGON_API_KEY
env requirement (import-time) is satisfied with a throwaway value.
"""

import importlib.util
import os
import sys

import numpy as np
import pytest

ML_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))


@pytest.fixture(scope='module')
def tts():
    """Import train_time_split.py without triggering any network call.

    config.py / train_time_split.py read POLYGON_API_KEY at import; set a dummy
    so the import succeeds. No fetch function is invoked by this test.
    """
    os.environ.setdefault('POLYGON_API_KEY', 'dummy_for_import_only')
    if ML_DIR not in sys.path:
        sys.path.insert(0, ML_DIR)
    spec = importlib.util.spec_from_file_location(
        'train_time_split_under_test', os.path.join(ML_DIR, 'train_time_split.py')
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_classification(n, n_features=29, seed=0):
    """Deterministic separable-ish binary data shaped like the V6 feature matrix."""
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, n_features))
    # A signal in the first few features so members have non-trivial, differing skill.
    signal = X[:, 0] * 1.2 + X[:, 1] * 0.8 - X[:, 2] * 0.5 + rng.normal(scale=0.7, size=n)
    y = (signal > np.median(signal)).astype(int)
    return X, y


def test_weights_form_contract(tts):
    """Weights are the exact dict the serving path expects: 4 named members, sum to 1."""
    X_tr, y_tr = _make_classification(300, seed=1)
    X_te, y_te = _make_classification(80, seed=99)
    _models, weights, _acc = tts.train_ensemble(X_tr, y_tr, X_te, y_te, "contract")

    assert set(weights.keys()) == {'xgb', 'rf', 'gb', 'et'}
    assert abs(sum(weights.values()) - 1.0) < 1e-9
    assert all(w >= 0 for w in weights.values())


def test_weights_are_independent_of_holdout(tts):
    """THE leak detector: identical train + DIFFERENT holdouts => identical weights.

    The old code keyed weights off accuracy_score(y_test, ...), so two different
    holdouts produced two different weight vectors. The fix keys weights off OOF CV
    on TRAIN, so the holdout cannot move them.
    """
    X_tr, y_tr = _make_classification(300, seed=1)

    X_te_a, y_te_a = _make_classification(80, seed=7)
    X_te_b, y_te_b = _make_classification(120, seed=4242)  # different size AND content

    _m1, w1, _a1 = tts.train_ensemble(X_tr, y_tr, X_te_a, y_te_a, "holdoutA")
    _m2, w2, _a2 = tts.train_ensemble(X_tr, y_tr, X_te_b, y_te_b, "holdoutB")

    for name in ('xgb', 'rf', 'gb', 'et'):
        assert w1[name] == pytest.approx(w2[name], abs=1e-12), (
            f"weight for {name} changed with the holdout: {w1[name]} vs {w2[name]} "
            "-> holdout is leaking into weight selection"
        )


def test_oof_path_produces_nonuniform_weights_when_members_differ(tts):
    """On data with real signal, OOF weighting should differentiate members
    (i.e. not silently collapse to the equal-weight fallback)."""
    X_tr, y_tr = _make_classification(400, seed=11)
    weights, source = tts._oof_member_weights(X_tr, y_tr)

    assert source.startswith('OOF-CV'), f"expected OOF path, got fallback: {source}"
    assert abs(sum(weights.values()) - 1.0) < 1e-9
    spread = max(weights.values()) - min(weights.values())
    assert spread > 0.0, "OOF weights should reflect differing member skill"


def test_equal_weight_fallback_on_single_class(tts):
    """Degenerate input (one class) cannot support OOF CV -> conservative equal weights."""
    X_tr = np.random.default_rng(3).normal(size=(50, 29))
    y_tr = np.zeros(50, dtype=int)  # single class
    weights, source = tts._oof_member_weights(X_tr, y_tr)

    assert source.startswith('equal'), f"expected equal fallback, got {source}"
    assert all(w == pytest.approx(0.25) for w in weights.values())
