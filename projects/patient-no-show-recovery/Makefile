.PHONY: test demo check check-readme

test:
	python3 -m pytest -p no:cacheprovider

demo:
	python3 scripts/run_demo.py

check:
	python3 check_nsr_regressions.py

check-readme:
	python3 check_nsr_readme.py
