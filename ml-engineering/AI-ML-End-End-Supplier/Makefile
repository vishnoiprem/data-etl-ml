.PHONY: help install test notebooks demo eval check lint format clean

PY := ../../.env/bin/python

help:
	@echo "make install      install dev dependencies"
	@echo "make test         run the test suite"
	@echo "make notebooks    execute every notebook end to end"
	@echo "make demo         run the pipeline and print the summary"
	@echo "make check        run every check"
	@echo "make lint         check formatting and style"

install:
	$(PY) -m pip install -e ".[dev]"

test:
	$(PY) -m pytest

notebooks:
	$(PY) execute_notebooks.py

demo:
	$(PY) -c "import sys; sys.path.insert(0, 'src'); \
		from supplier_ai import run_pipeline, summarise; \
		print(summarise(run_pipeline()))"

eval: demo

check: test notebooks

lint:
	@$(PY) -c "import ruff" 2>/dev/null || \
		(echo "ruff not installed - skipping lint" && exit 0)
	$(PY) -m ruff check src tests
	$(PY) -m ruff format --check src tests

format:
	@$(PY) -c "import ruff" 2>/dev/null || \
		(echo "ruff not installed - skipping format" && exit 0)
	$(PY) -m ruff format src tests

clean:
	rm -rf src/*.egg-info .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
