"""Shared fixtures for the content repurposer tests."""

from __future__ import annotations

import datetime as dt

import pytest

from content_repurposer import SourceContent

BODY = """The problem with data pipelines is that they fail quietly.

The key thing is that most teams find out about a broken pipeline from a
customer, not from an alert. We surveyed 400 data teams and 42% of them have
no alerting at all.

The fix is unglamorous. You need three things: freshness checks, volume
checks, and a dead-letter queue.

But there is a catch. Adding checks without a runbook means someone gets
paged at 3am with no instructions.

Therefore the order matters: write the runbook first, then add the alert.
An alert you cannot act on is just noise with a pager attached.

Teams reverse this because the check looks like engineering and the runbook
looks like admin. We measured it: teams that wrote the runbook first had 6x
fewer 3am pages in the first quarter.
"""

KEY_POINTS = (
    "Most teams find out about a broken pipeline from a customer, not from an alert.",
    "42% of the 400 data teams we surveyed have no alerting at all.",
    "You need three things: freshness checks, volume checks, and a dead-letter queue.",
    "Adding checks without a runbook means someone gets paged at 3am with no instructions.",
    "Write the runbook first, then add the alert.",
    "Teams that wrote the runbook first had 6x fewer 3am pages in the first quarter.",
)


@pytest.fixture
def body() -> str:
    """The article body."""
    return BODY


@pytest.fixture
def source() -> SourceContent:
    """A source with author-supplied key points."""
    return SourceContent(
        title="Write the runbook before the alert",
        body=BODY,
        author="Priya Raman",
        published_on=dt.date(2026, 11, 18),
        key_points=KEY_POINTS,
        tags=("DataOps", "Alerting", "Python"),
    )


@pytest.fixture
def bare_source() -> SourceContent:
    """A source with no key points and no tags."""
    return SourceContent(title="Untitled notes", body=BODY)
