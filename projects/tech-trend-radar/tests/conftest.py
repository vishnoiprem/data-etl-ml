"""Shared fixtures.

Every test in this suite is hermetic: no network, no API key, no Docker.
The fixtures build synthetic corpora rather than reading the live snapshot,
so the tests are deterministic and do not depend on what happened to be
trending on the day they run.
"""

from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta, timezone

import pytest

from tech_trend_radar.config import Settings
from tech_trend_radar.models import FetchResult, Post


#: The reference time every test that needs "now" uses.
#:
#: This used to be a hardcoded date. That was a trap: the fixtures
#: build posts relative to this time, but the code under test falls
#: back to the real clock when no reference is passed. The two
#: drifted apart, and once real time moved past the recent window
#: the fixtures were built in, every post fell outside both windows
#: and every trend scored zero. The suite passed on the day it was
#: written and broke two weeks later.
#:
#: Deriving it from the real clock, truncated to the hour, keeps it
#: deterministic within a run and always inside the window.
#:
#: It is read lazily, through the module's `__getattr__` below, rather
#: than being worked out once when this file is imported. A constant
#: worked out at import time is frozen at import time, and the import
#: happens before anything has had the chance to move the clock. The
#: clock guard in the repo root moves it precisely so that a suite
#: which reads the wall clock is caught; a fixture frozen at import
#: would keep the old clock and the guard would report a failure that
#: has nothing to do with the code.
#:
#: It is not cached either. A cache is the same trap as an import-time
#: constant: the first reader fills it in and every later reader gets
#: the old value, so the clock can be moved and the fixtures would not
#: notice. The value is truncated to the hour, so it does not move
#: during a run.
def _now() -> datetime:
    """The reference time, read from the clock at the moment it is asked for."""
    return datetime.now(timezone.utc).replace(
        minute=0, second=0, microsecond=0
    )


def __getattr__(name: str):
    """Give `NOW` the same name and the same behaviour, but read it late.

    `from conftest import NOW` still works, and `NOW` is still a
    datetime, but it is worked out when it is first used rather than
    when this file is imported.
    """
    if name == "NOW":
        return _now()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


@pytest.fixture
def now() -> datetime:
    return _now()


@pytest.fixture
def settings() -> Settings:
    """Settings with the default windows."""
    return Settings()


def make_post(
    native_id: str,
    title: str,
    platform: str = "hackernews",
    hours_ago: float = 1.0,
    weight: float = 1.0,
    tags: tuple[str, ...] = (),
    url: str = "",
    reference: datetime | None = None,
) -> Post:
    """A synthetic post."""
    base = reference or _now()
    return Post(
        platform=platform,
        native_id=native_id,
        title=title,
        published=base - timedelta(hours=hours_ago),
        weight=weight,
        raw_engagement=100.0,
        url=url or f"https://example.invalid/{native_id}",
        tags=tags,
    )


@pytest.fixture
def post_factory():
    """A factory for synthetic posts."""
    return make_post


@pytest.fixture
def accelerating_corpus(post_factory):
    """A corpus with two accelerating topics and two steady ones.

    The accelerating topics get 9 recent mentions and 1 in the baseline.
    The steady topics get 4 recent and 4 in the baseline — the same rate,
    so no acceleration.

    The baseline posts are placed four days back, not three. Three days
    is exactly the recent window, and a post sitting on the edge of a
    window falls inside it or outside it depending on how much of the
    hour has ticked over. That made the corpus mean one thing in the
    morning and another at night, and it made the suite fail when the
    clock was moved. Four days is clear of the boundary on every run.
    """
    posts = []
    platforms = ("hackernews", "devto", "stackoverflow")

    for topic in ("rust", "kubernetes"):
        for n in range(9):
            posts.append(
                post_factory(
                    f"acc-{topic}-{n}",
                    f"Everything about {topic} you need to know",
                    platform=platforms[n % 3],
                    hours_ago=2 + n,
                )
            )
        posts.append(
            post_factory(
                f"acc-{topic}-old",
                f"Older post about {topic}",
                hours_ago=24 * 5,
            )
        )

    for topic in ("python", "docker"):
        for n in range(4):
            posts.append(
                post_factory(
                    f"steady-{topic}-{n}",
                    f"Working with {topic} today",
                    platform=platforms[n % 3],
                    hours_ago=6 + n * 4,
                )
            )
            posts.append(
                post_factory(
                    f"steady-{topic}-old-{n}",
                    f"Older work with {topic}",
                    platform=platforms[n % 3],
                    hours_ago=24 * 4 + n,
                )
            )

    return posts


@pytest.fixture
def fetch_result() -> FetchResult:
    """A FetchResult with a couple of posts."""
    return FetchResult(
        platform="hackernews",
        posts=[
            make_post("1", "Rust 1.90 is out", hours_ago=1),
            make_post("2", "Postgres 18 released", hours_ago=2),
        ],
        ok=True,
    )


@pytest.fixture
def semantic_matcher():
    """A real semantic matcher, or None when the model is not installed.

    The tests that use it are skipped when it is None, so the suite still
    runs on a machine without `sentence-transformers`.
    """
    from tech_trend_radar.semantic import SemanticMatcher

    if not _model_installed():
        return None
    matcher = SemanticMatcher()
    return matcher if matcher.available else None


def _model_installed() -> bool:
    """Whether `sentence-transformers` can be imported.

    The check is defensive: a broken install raises rather than returning
    None, and a broken install must not stop the suite from collecting.
    """
    try:
        return importlib.util.find_spec("sentence_transformers") is not None
    except (ImportError, ValueError):
        return False
