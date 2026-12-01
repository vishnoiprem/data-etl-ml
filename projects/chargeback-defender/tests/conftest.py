"""The clock, pinned.

The engine works out how much time is left on a dispute, so it reads
the current date. A test that lets it read the real clock is a test
that passes today and fails tomorrow, and a failing test tomorrow is
a test nobody trusts.

So the clock is pinned here, once, for every test in the project. The
tests build their dates around `BASE`, which is the same day the
engine thinks it is.

The seam is `_today` in `chargeback_defender.model`, which exists for
exactly this. `today()` calls it, so replacing it replaces the clock
everywhere without touching the code that reads the date.
"""

from __future__ import annotations

from datetime import date

import pytest

from chargeback_defender import model

#: The day the engine thinks it is. Every test builds its dates around
#: this one, so the tests do not move when the calendar does.
BASE = date(2026, 11, 30)


@pytest.fixture(autouse=True)
def pinned_clock(monkeypatch):
    """Hold the clock still for the length of every test."""
    monkeypatch.setattr(model, "_today", lambda: BASE)
    yield BASE
