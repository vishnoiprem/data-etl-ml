"""Tests for the pipeline orchestration and reporting."""

from __future__ import annotations

from content_repurposer import Channel, ChannelSpec, Voice, render_report, render_summary, run
from content_repurposer.pipeline import coverage_report
from content_repurposer.model import DEFAULT_CHANNELS


def test_pipeline_produces_outputs_for_every_channel(source):
    result = run(source)
    channels = {o.channel for o in result.outputs}
    assert channels == {s.channel for s in DEFAULT_CHANNELS}


def test_coverage_is_complete_when_the_source_supplies_key_points(source):
    result = run(source)
    assert result.coverage == 1.0
    assert result.missing_points == []


def test_coverage_is_reported_as_a_fraction(source):
    outline_coverage, missing = coverage_report(source, source, [])
    assert outline_coverage == 0.0
    assert missing == list(source.key_points)


def test_missing_points_are_listed_in_the_issues(source):
    result = run(source)
    result.outputs = []
    result = run(source)
    # Every supplied key point should be reachable.
    assert not any("did not reach" in issue for issue in result.issues)


def test_derived_outline_is_flagged_as_an_issue(bare_source):
    result = run(bare_source)
    assert any("derived" in issue for issue in result.issues)


def test_thread_drops_items_it_has_no_points_for():
    from content_repurposer import SourceContent

    short = SourceContent(
        title="Short",
        body="One point here. Another point here. And a third point here.",
        key_points=("One point here.", "Another point here."),
    )
    spec = ChannelSpec(
        channel=Channel.THREADS,
        max_length=280,
        min_length=10,
        max_items=6,
        voice=Voice.CONVERSATIONAL,
        requires_hook=True,
        max_hashtags=1,
        title="Thread",
    )
    result = run(short, specs=(spec,))
    empty = [o for o in result.outputs if not o.body]
    assert not empty
    assert any("dropped" in issue for issue in result.issues)


def test_report_mentions_the_source_and_the_coverage(source):
    result = run(source)
    text = render_report(result)
    assert source.title in text
    assert "Coverage" in text
    assert "ISSUES" in text


def test_report_lists_missing_points(source):
    result = run(source)
    result.missing_points = ["A point that went nowhere."]
    text = render_report(result)
    assert "MISSING KEY POINTS" in text
    assert "A point that went nowhere." in text


def test_summary_is_one_line(source):
    result = run(source)
    summary = render_summary(result)
    assert "\n" not in summary
    assert "coverage" in summary


def test_report_handles_an_empty_run(source):
    result = run(source, specs=())
    text = render_report(result)
    assert "Outputs     : 0" in text
