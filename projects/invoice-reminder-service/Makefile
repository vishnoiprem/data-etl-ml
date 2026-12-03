.PHONY: help up test demo eval lint clean

VENV := $(abspath ../../.venv/bin)
PY   := $(if $(wildcard $(VENV)/python),$(VENV)/python,python3)

export PYTHONPATH := $(CURDIR)/src:$(PYTHONPATH)

help:
	@echo "Invoice Reminder Service commands:"
	@echo "  make up     - Install dependencies into the shared venv"
	@echo "  make test   - Run the pytest suite"
	@echo "  make demo   - Run the end-to-end demo"
	@echo "  make eval   - Run the demo and print the numbers"
	@echo "  make lint   - ruff check src/ tests/ scripts/"

up:
	$(PY) -m pip install -r requirements.txt

test:
	$(PY) -m pytest tests/ -v

demo:
	$(PY) scripts/run_demo.py

eval: demo

lint:
	@command -v ruff >/dev/null 2>&1 || (echo "ruff not installed - skipping" && exit 0)
	ruff check src/ tests/ scripts/

clean:
	rm -rf .pytest_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
