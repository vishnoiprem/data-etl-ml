.PHONY: test regressions readme check demo clean

test:
	python3 -m pytest

regressions:
	python3 check_bld_regressions.py

readme:
	python3 check_bld_readme.py

check: test regressions readme

demo:
	python3 scripts/run_demo.py

clean:
	find . -name "__pycache__" -type d -exec rm -rf {} +
	find . -name "*.pyc" -delete
