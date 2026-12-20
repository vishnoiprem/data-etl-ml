"""Shared fixtures for the test suite.

The book is generated once per session, because generating it takes
about half a second and the tests do not need a fresh one each time.
The pipeline result is built once as well, for the same reason.

The tests that need a *different* book — a different seed, a
different as-of date — build their own, so that a test that depends
on a particular set of suppliers is explicit about it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from supplier_ai.features import build_supplier_features  # noqa: E402
from supplier_ai.generate import GeneratorConfig, generate_book  # noqa: E402
from supplier_ai.pipeline import run_pipeline  # noqa: E402


@pytest.fixture(scope="session")
def config() -> GeneratorConfig:
    return GeneratorConfig()


@pytest.fixture(scope="session")
def book(config: GeneratorConfig):
    return generate_book(config)


@pytest.fixture(scope="session")
def features(book, config):
    """The feature frame for the book, as of the book's date."""
    import pandas as pd

    return build_supplier_features(
        book.deliveries_df,
        book.suppliers_df,
        book.purchase_orders_df,
        pd.Timestamp(config.as_of),
    )


@pytest.fixture(scope="session")
def pipeline_result(config: GeneratorConfig):
    return run_pipeline(config)
