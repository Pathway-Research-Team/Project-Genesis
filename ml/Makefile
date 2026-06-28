# ML Module Makefile
# Provides standard commands for testing, linting, and development

.PHONY: test test-unit test-integration lint format typecheck clean help

# Default target
help:
	@echo "ML Module Commands:"
	@echo ""
	@echo "  make test            Run all tests"
	@echo "  make test-unit       Run unit tests only"
	@echo "  make test-integration Run integration tests only"
	@echo "  make test-verbose    Run all tests with verbose output"
	@echo "  make test-cov        Run tests with coverage report"
	@echo ""
	@echo "  make lint            Run linter (ruff)"
	@echo "  make format          Auto-format code (ruff)"
	@echo "  make typecheck       Run type checker (mypy)"
	@echo ""
	@echo "  make clean           Remove cache files"
	@echo "  make server          Start prediction server"
	@echo ""

# =============================================================================
# TESTING
# =============================================================================

test:
	python3 -m pytest tests/ -q

test-unit:
	python3 -m pytest tests/unit/ -q

test-integration:
	python3 -m pytest tests/integration/ -q

test-verbose:
	python3 -m pytest tests/ -v

test-cov:
	python3 -m pytest tests/ --cov=server --cov-report=html --cov-report=term-missing
	@echo "Coverage report: htmlcov/index.html"

test-quick:
	python3 -m pytest tests/ -q -x --tb=short

# =============================================================================
# LINTING & FORMATTING
# =============================================================================

lint:
	@command -v ruff >/dev/null 2>&1 || pip3 install ruff --quiet
	ruff check server/ tests/

format:
	@command -v ruff >/dev/null 2>&1 || pip3 install ruff --quiet
	ruff format server/ tests/
	ruff check --fix server/ tests/

typecheck:
	@command -v mypy >/dev/null 2>&1 || pip3 install mypy --quiet
	mypy server/ --ignore-missing-imports

# =============================================================================
# DEVELOPMENT
# =============================================================================

# [ml-engineer 2026-06-17] `make server` now launches the PRODUCTION entrypoint.
# Reason: this used to launch the legacy ml/predict_server.py monolith, which is a
#   stale/divergent server (session boundary `<11` vs training/serving `<=11`, reads
#   today's forming bar) — local "win rate" reads there did NOT match the deployed
#   model. Production runs `gunicorn server.app:app` (ml/Procfile, render.yaml); dev
#   must too, or local numbers describe a system that isn't served.
# Revisit: stable unless the production entrypoint moves off server.app:app.
server:
	@command -v gunicorn >/dev/null 2>&1 || pip3 install gunicorn --quiet
	POLYGON_API_KEY=$(POLYGON_API_KEY) gunicorn server.app:app --bind 0.0.0.0:$${PORT:-5001} --timeout 120 --workers 2

server-dev:
	FLASK_ENV=development POLYGON_API_KEY=$(POLYGON_API_KEY) PORT=$${PORT:-5001} python3 -m flask --app server.app:app run --host 0.0.0.0 --port $${PORT:-5001} --debug

# =============================================================================
# CLEANUP
# =============================================================================

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type f -name ".coverage" -delete 2>/dev/null || true

# =============================================================================
# CI PIPELINE (all checks)
# =============================================================================

ci: lint test
	@echo "✅ CI checks passed"

ci-full: lint typecheck test-cov
	@echo "✅ Full CI checks passed"
