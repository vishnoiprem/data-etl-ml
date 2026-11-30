.PHONY: up test smoke smoke-alerts smoke-fixes run dashboard check lint clean

up:
	pip install -r requirements.txt

test:  ## Run the unit tests
	../../.venv/bin/python -m pytest

lint:  ## Check style (skipped if ruff is not installed)
	@command -v ruff >/dev/null 2>&1 && ruff check broker bot tests || (echo "ruff not installed - skipping" && exit 0)

clean:  ## Remove caches
	@rm -rf .pytest_cache .ruff_cache
	@find . -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null || true

smoke:
	python -m bot.smoke

smoke-alerts:
	python -m bot.alerts_smoke

smoke-fixes:
	python -m bot.fixes_smoke

run:
	python -m bot.main

dashboard:
	python -m bot.dashboard

check:
	python -m bot.dashboard --check
