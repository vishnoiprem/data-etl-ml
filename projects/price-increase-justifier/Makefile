.PHONY: test demo regressions readme all

all: test demo regressions readme

test:
	python3 -m pytest

demo:
	python3 scripts/run_demo.py

regressions:
	python3 check_pxinc_regressions.py

readme:
	python3 check_pxinc_readme.py
