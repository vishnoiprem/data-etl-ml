.PHONY: help test demo check lint format clean

help:  ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

test:  ## Run the tests
	../../.venv/bin/python -m pytest -q

demo:  ## Run the demo
	../../.venv/bin/python scripts/run_demo.py

check:  ## Check that the tests guard the defects they are meant to
	../../.venv/bin/python check_bankfees_regressions.py
	../../.venv/bin/python check_bankfees_readme.py

lint:  ## Check style (skipped if ruff is not installed)
	@command -v ruff >/dev/null 2>&1 && ruff check src tests scripts || (echo "ruff not installed - skipping" && exit 0)

format:  ## Format the code (skipped if ruff is not installed)
	@command -v ruff >/dev/null 2>&1 && ruff format src tests scripts || (echo "ruff not installed - skipping" && exit 0)

clean:  ## Remove caches
	@rm -rf .pytest_cache .ruff_cache
	@find . -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true
