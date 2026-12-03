"""Tests for the extraction step."""

from __future__ import annotations

from content_repurposer import build_outline, expand_points, find_stats
from content_repurposer.extract import (
    _clean_point,
    _is_complete,
    _same_content,
    _strip_markers,
)


def test_author_key_points_win_over_derived(source):
    outline = build_outline(source)
    assert outline.derived is False
    assert outline.key_points[0] == source.key_points[0]


def test_derived_outline_is_flagged(bare_source):
    outline = build_outline(bare_source)
    assert outline.derived is True
    assert outline.key_points


def test_hook_is_one_of_the_key_points(source):
    outline = build_outline(source)
    assert outline.hook in outline.key_points


def test_hook_is_a_complete_sentence(source):
    outline = build_outline(source)
    assert _is_complete(outline.hook)


def test_no_point_is_repeated_in_the_blocks(source):
    outline = build_outline(source)
    blocks = expand_points(outline, source)
    assert len(blocks) == len(set(blocks))


def test_support_sentence_is_not_printed_twice(source):
    """The '42% of teams' fact appeared twice when support was
    attached to a point that already said it."""
    outline = build_outline(source)
    blocks = expand_points(outline, source)
    joined = " ".join(blocks).lower()
    assert joined.count("no alerting at all") == 1


def test_support_does_not_restate_another_point(source):
    outline = build_outline(source)
    blocks = expand_points(outline, source)
    joined = " ".join(blocks).lower()
    # "write the runbook first, then add the alert" restates the
    # "write the runbook first" point and must not be attached.
    assert joined.count("write the runbook first") == 1


def test_discourse_markers_are_stripped():
    """A marker before a proper sentence is removed, and the sentence
    after it is capitalised."""
    assert _strip_markers("Therefore we should ship it") == "We should ship it"
    assert _strip_markers("However, this is bad") == "This is bad"
    assert _strip_markers("Moreover, the cost is high") == "The cost is high"


def test_marker_is_kept_when_the_remainder_is_a_fragment():
    """Removing 'Therefore' from 'Therefore the order matters: ...'
    leaves a sentence with no subject."""
    text = "Therefore the order matters: write the runbook first."
    assert _strip_markers(text) == text


def test_clean_point_joins_sentences():
    assert _clean_point("One. Two.") == "One. Two."


def test_same_content_matches_reworded_sentences():
    a = "42% of the 400 data teams we surveyed have no alerting at all"
    b = "We surveyed 400 data teams and 42% of them have no alerting at all"
    assert _same_content(a, b)


def test_same_content_rejects_different_sentences():
    assert not _same_content("freshness checks and volume checks", "runbook first")


def test_stats_are_found_with_context(source):
    stats = find_stats(source.body)
    values = [v for v, _ in stats]
    assert "42%" in values
    assert any("alerting" in ctx.lower() for _, ctx in stats)


def test_stats_exclude_bare_single_digits(source):
    values = [v for v, _ in find_stats(source.body)]
    assert "3" not in values
