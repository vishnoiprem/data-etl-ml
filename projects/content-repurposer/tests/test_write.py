"""Tests for the per-channel writers."""

from __future__ import annotations

from content_repurposer import Channel, ChannelSpec, Voice, build_outline, write_all, write_output
from content_repurposer.model import DEFAULT_CHANNELS
from content_repurposer.write import (
    _starts_with_hook,
    _truncate_to_sentence,
    make_hashtags,
)


def _spec(channel, **kwargs) -> ChannelSpec:
    base = dict(
        max_length=500,
        min_length=10,
        max_items=1,
        voice=Voice.PLAIN,
        requires_hook=False,
        max_hashtags=0,
        title=channel.value,
    )
    base.update(kwargs)
    return ChannelSpec(channel=channel, **base)


def test_every_output_is_within_its_channel_limit(source):
    result = write_all(source, build_outline(source), DEFAULT_CHANNELS)
    for output in result:
        spec = next(s for s in DEFAULT_CHANNELS if s.channel == output.channel)
        assert output.char_count <= spec.max_length
        assert output.within_limits


def test_hashtags_come_from_the_source_tags(source):
    tags = make_hashtags(source, 3)
    assert tags == ("#dataops", "#alerting", "#python")


def test_hashtag_count_respects_the_limit(source):
    assert len(make_hashtags(source, 1)) == 1
    assert make_hashtags(source, 0) == ()


def test_channels_without_hashtags_get_none(source):
    result = write_all(source, build_outline(source), DEFAULT_CHANNELS)
    blog = next(o for o in result if o.channel == Channel.BLOG_SUMMARY)
    assert blog.hashtags == ()


def test_truncation_happens_at_a_sentence_boundary():
    text = "First sentence here. Second sentence here. Third sentence here."
    out = _truncate_to_sentence(text, 40)
    assert len(out) <= 40
    assert out.endswith(".")


def test_truncation_marks_a_cut_word():
    text = "a" * 200
    out = _truncate_to_sentence(text, 50)
    assert out.endswith("...")


def test_thread_produces_one_item_per_point(source):
    outline = build_outline(source)
    spec = _spec(Channel.THREADS, max_items=4, requires_hook=True)
    outputs = write_all(source, outline, (spec,))
    assert len(outputs) == 4
    assert all(o.body for o in outputs)


def test_thread_item_zero_leads_with_the_hook(source):
    outline = build_outline(source)
    spec = _spec(Channel.THREADS, max_items=4, requires_hook=True)
    outputs = write_all(source, outline, (spec,))
    assert _starts_with_hook(outputs[0].body, outline.hook)


def test_later_thread_items_are_not_flagged_for_a_missing_hook(source):
    outline = build_outline(source)
    spec = _spec(Channel.THREADS, max_items=4, requires_hook=True)
    outputs = write_all(source, outline, (spec,))
    assert "no hook detected in the opening" not in outputs[1].issues


def test_voice_changes_the_opening(source):
    outline = build_outline(source)
    plain = write_output(source, outline, _spec(Channel.EMAIL, voice=Voice.PLAIN))
    authoritative = write_output(
        source, outline, _spec(Channel.EMAIL, voice=Voice.AUTHORITATIVE)
    )
    assert plain.body != authoritative.body
    assert authoritative.body.lower().startswith("the evidence is clear")


def test_opener_rotates_across_items(source):
    outline = build_outline(source)
    spec = _spec(Channel.THREADS, max_items=4)
    outputs = write_all(source, outline, (spec,))
    openers = {o.body.split(".")[0] for o in outputs}
    assert len(openers) > 1


def test_no_output_repeats_a_sentence(source):
    """Every output should not contain the same sentence twice."""
    outline = build_outline(source)
    for output in write_all(source, outline, DEFAULT_CHANNELS):
        sentences = [s.strip().lower() for s in output.body.split(". ") if s.strip()]
        assert len(sentences) == len(set(sentences)), output.body


def test_long_channels_get_a_call_to_action(source):
    """A long piece should close with a call to action, in the voice
    of the channel."""
    outline = build_outline(source)
    conversational = write_output(
        source,
        outline,
        _spec(Channel.NEWSLETTER, max_length=5000, voice=Voice.CONVERSATIONAL),
    )
    assert "tell me" in conversational.body

    technical = write_output(
        source,
        outline,
        _spec(Channel.NEWSLETTER, max_length=5000, voice=Voice.TECHNICAL),
    )
    assert "comments" in technical.body
