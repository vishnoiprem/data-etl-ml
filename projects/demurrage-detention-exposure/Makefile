.PHONY: help test demo regressions readme check clean

help:
	@echo "make test        run the tests"
	@echo "make demo        print the book the tool reads"
	@echo "make regressions break each rule and check a test notices"
	@echo "make readme      check the README quotes the tool's own output"
	@echo "make check       everything"

test:
	python3 -m pytest

demo:
	python3 scripts/run_demo.py

regressions:
	python3 check_dmt_regressions.py

readme:
	python3 check_dmt_readme.py

check: test regressions readme

clean:
	find . -name "__pycache__" -type d -exec rm -rf {} +
	find . -name "*.pyc" -delete
