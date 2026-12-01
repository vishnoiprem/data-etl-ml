.PHONY: demo test regressions readme check clean

PYTHON ?= python3

demo:
	$(PYTHON) scripts/run_demo.py

test:
	$(PYTHON) -m pytest

regressions:
	$(PYTHON) check_dl_regressions.py

readme:
	$(PYTHON) check_dl_readme.py

check: test regressions readme

clean:
	rm -rf .pytest_cache src/*.egg-info
	find . -name __pycache__ -type d -exec rm -rf {} +
