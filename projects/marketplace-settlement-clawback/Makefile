.PHONY: test demo regressions readme check

test:
	python3 -m pytest

demo:
	python3 scripts/run_demo.py

regressions:
	python3 check_msc_regressions.py

readme:
	python3 check_msc_readme.py

check: test demo regressions readme
