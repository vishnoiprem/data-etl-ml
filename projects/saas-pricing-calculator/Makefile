.PHONY: help install test demo eval lint format clean

help:
	@echo "make install  install dev dependencies"
	@echo "make test    run the test suite"
	@echo "make demo    run the demo script"
	@echo "make eval    run the demo and print the numbers"
	@echo "make lint    check formatting and style"

install:
	../../.venv/bin/python -m pip install -e ".[dev]"

test:
	../../.venv/bin/python -m pytest

demo:
	../../.venv/bin/python scripts/run_demo.py

eval: demo

lint:
	@../../.venv/bin/python -c "import ruff" 2>/dev/null || \
		(echo "ruff not installed - skipping lint" && exit 0)
	../../.venv/bin/python -m ruff check src tests scripts
	../../.venv/bin/python -m ruff format --check src tests scripts

format:
	@../../.venv/bin/python -c "import ruff" 2>/dev/null || \
		(echo "ruff not installed - skipping format" && exit 0)
	../../.venv/bin/python -m ruff format src tests scripts

clean:
	rm -rf src/*.egg-info .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
