#!/usr/bin/env bash
# [ml-engineer 2026-06-16] De-leaked intraday baseline remeasurement harness (DRY-RUN ONLY).
# Reason: the Cycle-01 #1 leak fix (OOF member weights in train_time_split.train_ensemble)
#   changes the weights baked into the pickle, which changes the MANIFEST extreme-bucket
#   numbers that promote_models.py derives. We must remeasure the HONEST baseline through
#   the real serving feature builder, but WITHOUT promoting.
# Revisit: stable; re-run on each leak-affecting trainer change.
#
# WHAT THIS DOES (and does NOT do):
#   1. Retrains intraday models with the de-leaked train_ensemble. Output goes to STAGING
#      (ml/models/), NEVER ml/v6_models/. A trainer cannot write to serving by design.
#   2. Runs promote_models.py --dry-run, which replays TEST_START..TEST_END through the
#      SERVING feature builder (ml/server/v6/features.py) and prints per-ticker/session
#      extreme-bucket accuracy, population, and day-clustered bootstrap CIs.
#      --dry-run => NO copy into ml/v6_models/, NO MANIFEST.json write.
#
# It does NOT promote, commit, push, or modify ml/v6_models/. Production keeps its
# currently-deployed (leaked-weight) pickles until a future, separately-authorized retrain.
#
# REQUIREMENTS:
#   - POLYGON_API_KEY exported in the environment (env-only; never hardcoded). Training
#     fetches ~26y of hourly+daily bars for SPY/QQQ/IWM; the dry-run re-fetches the holdout.
#     Expect this to take many minutes and substantial network I/O.
#
# USAGE:
#   cd ml && POLYGON_API_KEY=... bash experiments/remeasure_deleaked_intraday.sh
#
# The printed promotion-gate table IS the de-leaked baseline. Label it in any report:
#   "DE-LEAKED BASELINE — measured <date>, NOT promoted".

set -euo pipefail

ML_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ML_DIR"

if [[ -z "${POLYGON_API_KEY:-}" ]]; then
  echo "ERROR: POLYGON_API_KEY is not set. This harness needs it to fetch bars." >&2
  echo "       Export it (env-only) and re-run. No hardcoded fallback by design." >&2
  exit 1
fi

PY="./venv/bin/python"
[[ -x "$PY" ]] || PY="python3"

echo "============================================================"
echo " DE-LEAKED INTRADAY REMEASUREMENT (dry-run, NOT a promotion)"
echo " Date: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo " Trainer git SHA: $(git rev-parse --short HEAD 2>/dev/null || echo unknown)"
echo "============================================================"

# Snapshot existing staging intraday pkls so we don't silently clobber a prior run.
STAGE_BAK="models/_pre_deleak_backup_$(date -u +%Y%m%d%H%M%S)"
if ls models/*_intraday_v6.pkl >/dev/null 2>&1; then
  mkdir -p "$STAGE_BAK"
  cp -p models/*_intraday_v6.pkl "$STAGE_BAK"/ 2>/dev/null || true
  echo "Backed up existing staging intraday pkls -> $STAGE_BAK"
fi

echo
echo ">>> [1/2] Training intraday models with DE-LEAKED OOF weights -> ml/models/ (staging)"
"$PY" train_time_split.py

echo
echo ">>> [2/2] Promotion gate DRY-RUN (serving-builder replay; NO write to ml/v6_models/)"
"$PY" promote_models.py --models spy_intraday_v6,qqq_intraday_v6,iwm_intraday_v6 --dry-run

echo
echo "============================================================"
echo " DONE. The table above is the DE-LEAKED BASELINE."
echo " ml/v6_models/ was NOT modified (dry-run). Compare per"
echo " ticker/session against ml/v6_models/MANIFEST.json."
echo "============================================================"
