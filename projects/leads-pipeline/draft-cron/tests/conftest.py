"""
tests/conftest.py — test-wide setup.

The important job here is making sure the tests never touch the LIVE
leads database.

`pytest.ini` used to ask for this with:

    env =
        AVILX_DB_NAME=avilx_test

but the `env` ini option is provided by the `pytest-env` plugin, which is
NOT installed in this venv. Pytest emitted an "Unknown config option: env"
warning and silently IGNORED the setting -- so every test run was writing
rows into the live `avilx_leads` database.

Setting the variable here instead works with no extra dependency and no
warning. It has to happen at import time, before any test module is
collected, because `db.lead_store._conn_params()` reads the environment
when it builds the connection.

If you would rather use the plugin, install it and the env line becomes a
harmless no-op:

    pip install pytest-env
"""

import os
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

# Must be set before db.lead_store is imported anywhere.
os.environ.setdefault("AVILX_DB_NAME", "avilx_test")


@pytest.fixture(autouse=True)
def _clean_test_leads():
    """Delete the rows a test inserted, so the test DB never grows.

    The dedup and bounce tests insert real rows (they have to -- dedup is a
    database question). Without this they accumulate forever, and the
    uniqueness suffixing in the company names stops hiding them.

    The guard below is the safety net: if the redirect to the test
    database ever stops working, this refuses to run rather than deleting
    rows from the live database.
    """
    from db.lead_store import get_cursor, _conn_params

    if _conn_params().get("dbname") != "avilx_test":
        pytest.fail(
            "Refusing to run: the tests are pointed at "
            f"{_conn_params().get('dbname')!r}, not 'avilx_test'. "
            "Cleaning up would delete rows from the live database."
        )

    yield

    with get_cursor() as cur:
        cur.execute(
            "DELETE FROM leads "
            "WHERE source = 'test_dedup' "
            "   OR contact_email LIKE '%@example.com'"
        )
