# automode Makefile
# Common development tasks

.PHONY: help install test lint format typecheck clean build run serve ingest eval docker-build docker-run

# Default target
help:
	@echo "automode - AI Agent Framework"
	@echo ""
	@echo "Available targets:"
	@echo "  install      Install package with dev dependencies"
	@echo "  test         Run test suite with coverage"
	@echo "  lint         Run ruff linter"
	@echo "  format       Format code with ruff"
	@echo "  typecheck    Run mypy type checker"
	@echo "  clean        Remove build artifacts"
	@echo "  build        Build package"
	@echo "  run          Run CLI chat"
	@echo "  serve        Start API server"
	@echo "  ingest       Ingest docs into RAG"
	@echo "  eval         Run evaluation suite"
	@echo "  docker-build Build Docker image"
	@echo "  docker-run   Run Docker container"
	@echo "  pre-commit   Install pre-commit hooks"

install:
	pip install -e ".[dev,api]"

test:
	pytest -v --tb=short --cov=automode --cov-report=term-missing

lint:
	ruff check .

format:
	ruff format .

typecheck:
	mypy src/

clean:
	rm -rf build/ dist/ *.egg-info .pytest_cache .mypy_cache .ruff_cache htmlcov coverage.xml
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete

build: clean
	pip install build
	python -m build

run:
	python -m automode chat

serve:
	python -m automode serve

ingest:
	python scripts/ingest_docs.py

eval:
	python -m automode eval tests/eval_cases.json

docker-build:
	docker build -t automode:latest .

docker-run:
	docker run --rm -p 8000:8000 --env-file .env automode:latest

pre-commit:
	pre-commit install
	pre-commit run --all-files

# Development shortcuts
dev: install pre-commit
	@echo "Development environment ready!"

check: lint typecheck test
	@echo "All checks passed!"