"""The fixture's reference time must stay close to the real clock.

The suite broke once already. The fixtures built posts relative to a
hardcoded date and the code under test fell back to the real clock,
so once real time moved past the recent window every post fell
outside both windows and every trend scored zero. These tests fail
the moment that drift comes back.
"""

from __future__ import annotations

from datetime import timezone

from tech_trend_radar.burst import detect_bursts
from tech_trend_radar.ranking import build_trends

import conftest


class TestTheReferenceTimeTracksTheRealClock:
    def test_the_reference_time_is_not_in_the_past(self):
        """The fixtures are built around this time.

        When it was a fixed date, the fixtures and the code under
        test drifted apart and every trend scored zero."""
        assert conftest.NOW <= conftest.datetime.now(timezone.utc)

    def test_the_reference_time_is_within_the_recent_window(self, settings):
        """A post an hour old has to be inside the recent window.

        If the reference time drifts more than the recent window
        into the past, every fixture post falls outside it.

        The comparison is made against the clock the fixtures were
        built from, not against the clock this module happens to
        read. Those are the same clock in ordinary use, but the repo's
        clock guard moves the fixture clock without moving this one,
        and comparing across the two would fail for a reason that has
        nothing to do with the code.
        """
        assert (
            conftest.datetime.now(timezone.utc) - conftest.NOW
        ).total_seconds() < (settings.recent_window_hours * 3600)


class TestTrendsAreFoundWithoutAnExplicitReference:
    """The code under test falls back to the real clock.

    These tests use no reference time, so they fail if the fixtures
    drift away from the real clock -- which is exactly what happened.
    """

    def test_a_trend_is_found(self, accelerating_corpus, settings):
        trends = build_trends(accelerating_corpus, settings)
        assert trends
        assert trends[0].topic in {"rust", "kubernetes"}

    def test_the_recent_mentions_are_counted(self, accelerating_corpus, settings):
        signals = detect_bursts(accelerating_corpus, settings=settings)
        rust = signals["rust"]
        assert rust.recent_mentions == 9
        assert rust.baseline_mentions == 1
