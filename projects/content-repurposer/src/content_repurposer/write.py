"""
write.py -- turn an outline into finished posts.

Each channel gets its own writer. The writer applies three things:

1. The **voice** -- a set of opening and connective phrases that make
   the same point sound like it came from a different person.
2. The **shape** -- a hook, a body, an optional closing call to
   action, and hashtags.
3. The **limits** -- the character budget. Content that does not fit
   is shortened by dropping whole sentences, never by cutting a word
   in half mid-sentence.
"""

from __future__ import annotations

import re

from .extract import Outline, expand_points
from .model import Channel, ChannelSpec, Output, SourceContent, Voice

#: Openers that give a piece its voice.
VOICE_OPENERS: dict[Voice, tuple[str, ...]] = {
    Voice.TECHNICAL: (
        "Under the hood:",
        "The mechanism matters here:",
        "Implementation detail worth knowing:",
        "Technically speaking,",
    ),
    Voice.CONVERSATIONAL: (
        "Here's the thing.",
        "Let me be direct.",
        "Quick story:",
        "I'll level with you:",
    ),
    Voice.AUTHORITATIVE: (
        "The evidence is clear:",
        "Here's what the data shows:",
        "Unambiguously:",
        "The uncomfortable truth:",
    ),
    Voice.PLAYFUL: (
        "Plot twist:",
        "Hot take:",
        "Nobody asked, but:",
        "Genuinely surprising:",
    ),
    Voice.PLAIN: (
        "In short:",
        "The point:",
        "The takeaway:",
    ),
}

#: Connectives used between points in a multi-point piece.
VOICE_CONNECTORS: dict[Voice, tuple[str, ...]] = {
    Voice.TECHNICAL: ("Technically,", "In practice,", "Under the hood,"),
    Voice.CONVERSATIONAL: ("And here's the thing:", "More importantly,", "And,"),
    Voice.AUTHORITATIVE: ("Critically,", "Emphasise this:", "Moreover,"),
    Voice.PLAYFUL: ("Also,", "And here's the weird bit:", "Oh, and"),
    Voice.PLAIN: ("Also,", "Additionally,", "Next:"),
}

#: Call to action, per voice, appended to long-form channels.
VOICE_CTA: dict[Voice, str] = {
    Voice.TECHNICAL: "The full write-up, with the code, is in the comments.",
    Voice.CONVERSATIONAL: "If that was useful, tell me what to cover next.",
    Voice.AUTHORITATIVE: "The evidence, and the method behind it, is linked below.",
    Voice.PLAYFUL: "Now go break something.",
    Voice.PLAIN: "More detail is on the blog.",
}

#: Hashtags drawn from the source's own tags, for channels that want them.
DEFAULT_TAG_HASHTAGS: tuple[str, ...] = ()


def _strip_hashtags(text: str) -> str:
    """Remove hashtags already present in the text."""
    return re.sub(r"#\w+", "", text).strip()


def _clean(text: str) -> str:
    """Collapse whitespace and tidy punctuation."""
    text = re.sub(r"[ \t]+", " ", text.strip())
    text = re.sub(r"\s+([.,!?;:])", r"\1", text)
    text = re.sub(r"([.!?])\1+", r"\1", text)
    text = re.sub(r"\.\s*\.", ".", text)
    return text.strip()


def _sentence_list(text: str) -> list[str]:
    """Split a block into sentences."""
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def _truncate_to_sentence(text: str, limit: int) -> str:
    """Cut text at a sentence boundary that fits the limit.

    Cutting mid-sentence is worse than cutting a whole sentence: a
    half-sentence reads as a mistake, not an edit.
    """
    if len(text) <= limit:
        return text
    kept: list[str] = []
    for sentence in _sentence_list(text):
        candidate = " ".join(kept + [sentence])
        if len(candidate) > limit:
            break
        kept.append(sentence)
    if kept:
        return " ".join(kept)
    # Even one sentence is too long. Cut on a word boundary and add
    # an ellipsis so the truncation is visible rather than silent.
    words = text.split()
    out: list[str] = []
    for word in words:
        candidate = " ".join(out + [word])
        if len(candidate) + 3 > limit:
            break
        out.append(word)
    return " ".join(out).rstrip(",;: ") + "..."


def make_hashtags(source: SourceContent, limit: int) -> tuple[str, ...]:
    """Hashtags for a piece, taken from the source's tags.

    Tags are the author's own words for what the piece is about, which
    makes them better hashtags than anything a keyword extractor
    invents.
    """
    if limit <= 0:
        return ()
    tags = [t.strip().lstrip("#") for t in source.tags if t.strip()]
    seen: list[str] = []
    for tag in tags:
        slug = re.sub(r"[^a-z0-9]+", "", tag.lower())
        if not slug or slug in seen:
            continue
        seen.append(slug)
        if len(seen) >= limit:
            break
    return tuple(f"#{s}" for s in seen)


def _apply_voice(text: str, voice: Voice, opener_index: int = 0) -> str:
    """Prefix the text with an opener in the given voice.

    The opener index rotates through the available openers so that
    repeated use of the same channel does not produce the same first
    line every time.
    """
    openers = VOICE_OPENERS[voice]
    opener = openers[opener_index % len(openers)]
    if text.lower().startswith(opener.lower()):
        return text
    return f"{opener} {text}"


def _connective(voice: Voice, index: int) -> str:
    """A connector for the n-th point in a multi-point piece."""
    connectors = VOICE_CONNECTORS[voice]
    return connectors[index % len(connectors)]


def _compose_blocks(
    blocks: list[str],
    voice: Voice,
    opener_index: int,
    lead: str = "",
) -> str:
    """Join point blocks into one piece with voice-appropriate joins.

    The lead is dropped when the first block already carries it. The
    hook is the single most valuable sentence in the piece, and
    printing it twice is the fastest way to make a reader leave.
    """
    parts: list[str] = []
    for i, block in enumerate(blocks):
        if i == 0:
            parts.append(block)
        else:
            connector = _connective(voice, i)
            parts.append(f"{connector} {_lower_first(block)}")
    body = " ".join(parts)
    if lead and not _contains_lead(body, lead):
        body = f"{lead} {body}"
    return _apply_voice(body, voice, opener_index)


def _starts_with_hook(body: str, hook: str) -> bool:
    """Whether the piece opens with the hook.

    The hook may have been reworded by the voice opener in front of
    it, so the check looks at the first few content words of the
    piece and asks whether the hook's content words are there.
    """
    hook_words = list(_content_words(hook))
    if not hook_words:
        return False
    body_words = list(_content_words(body))
    if not body_words:
        return False
    # The hook may be preceded by a voice opener and a connector, so
    # look for the hook's content words within the first stretch of
    # the piece rather than demanding an exact prefix.
    window = body_words[: len(hook_words) + 12]
    return all(word in window for word in hook_words)


#: Blocks that start with a continuation word. These are the tail of
#: the previous point, not a new sentence, so they must not be
#: lower-cased when a connector is put in front of them.
CONTINUATION_STARTERS: tuple[str, ...] = (
    "the order",
    "the reason",
    "the point",
    "the difference",
    "the problem",
    "the result",
    "the truth",
    "the key",
    "the best",
    "the worst",
)


def _lower_first(text: str) -> str:
    """Lower-case the first character of a block that starts a new
    sentence.

    A block that begins with a continuation word is the tail of the
    previous point -- "the order matters: write the runbook first" --
    and lower-casing its first letter turns a fragment into a
    sentence that starts oddly. Those blocks are left alone.
    """
    if not text:
        return text
    lowered = text.lower()
    for starter in CONTINUATION_STARTERS:
        if lowered.startswith(starter):
            return text
    return text[0].lower() + text[1:]


def _contains_lead(body: str, lead: str) -> bool:
    """Whether the lead already appears in the body.

    Compared on content words, not raw text: the lead may have been
    cleaned and lower-cased by the time it reaches here, and a raw
    substring check would miss it and print it twice.
    """
    lead_key = " ".join(_content_words(lead))
    if not lead_key:
        return False
    body_key = " ".join(_content_words(body))
    return lead_key in body_key


def _content_words(text: str) -> list[str]:
    """Lower-cased content words, with stopwords removed."""
    from .extract import _content_words as extract_content_words

    return extract_content_words(text)


def write_output(
    source: SourceContent,
    outline: Outline,
    spec: ChannelSpec,
    item_index: int = 0,
    opener_index: int = 0,
    blocks: list[str] | None = None,
) -> Output:
    """Write one output for one channel.

    The shape of the piece depends on how many items the channel has.
    A thread writes a different point per item; everything else writes
    a single piece drawn from the whole outline.
    """
    if blocks is None:
        blocks = expand_points(outline, source)
    voice = spec.voice
    issues: list[str] = []
    hashtags: tuple[str, ...] = ()
    title = ""

    if spec.max_items > 1:
        # A thread: one point per post, then a final post that ties
        # the thread together.
        #
        # A thread that runs out of points is padded with nothing.
        # Posts beyond the number of real points are dropped by the
        # pipeline rather than filled with repetition, because a
        # thread of six posts where four say the same thing is worse
        # than a thread of three.
        total = spec.max_items
        if item_index < total - 1:
            if item_index >= len(blocks):
                return Output(
                    channel=spec.channel,
                    item_index=item_index,
                    body="",
                    voice=voice,
                    title=title,
                    hashtags=(),
                    char_count=0,
                    within_limits=True,
                    issues=("no key point left for this thread item",),
                )
            point = blocks[item_index]
            # The first post of a thread opens with the hook, and the
            # hook's own point follows it. The hook and the point are
            # different things -- the hook is the line that makes you
            # stop scrolling, the point is what the post is about --
            # so the first post carries both.
            lead = outline.hook if item_index == 0 else ""
            body = _compose_blocks([point], voice, opener_index, lead=lead)
            if item_index == 0:
                body = f"{body}\n\nThread 🧵"
                hashtags = make_hashtags(source, spec.max_hashtags)
        else:
            summary = _summarise(outline, source)
            body = _compose_blocks([summary], voice, opener_index + 1)
            body = f"{body}\n\nThat's the short version. Full post: {source.title}"
    else:
        lead = ""
        if spec.requires_hook:
            lead = outline.hook
        body = _compose_blocks(blocks, voice, opener_index, lead=lead)
        if spec.channel in {Channel.NEWSLETTER, Channel.EMAIL}:
            body = f"{body}\n\n{VOICE_CTA[voice]}"
        hashtags = make_hashtags(source, spec.max_hashtags)

    body = _clean(body)
    if hashtags:
        body = f"{body}\n\n{' '.join(hashtags)}"

    # Fit to the channel.
    budget = spec.max_length
    if len(body) > budget:
        body = _truncate_to_sentence(body, budget)
        issues.append(f"trimmed to fit {spec.max_length} characters")

    # A piece cannot be longer than the source it came from, so the
    # minimum is only a problem when the source could have supplied
    # more. A 200-word article cannot fill a 1200-character
    # newsletter, and saying so every time is noise.
    # A thread's posts are slices of one document, so the document's
    # length is split across them rather than spent on each one.
    pieces = max(1, spec.max_items)
    available = min(spec.max_length, max(source.word_count * 6 // pieces, 40))
    if len(body) < spec.min_length and available >= spec.min_length:
        issues.append(
            f"shorter than the {spec.min_length}-character minimum for {spec.channel.value}"
        )

    # The hook check only applies to a piece that actually leads with
    # the hook. A thread's second and third posts each open with
    # their own point, and the global hook is not supposed to be in
    # them -- flagging them would report a fault that is not there.
    uses_hook = spec.requires_hook and outline.hook and (
        spec.max_items == 1 or item_index == 0
    )
    if uses_hook and not _starts_with_hook(body, outline.hook):
        issues.append("no hook detected in the opening")

    return Output(
        channel=spec.channel,
        item_index=item_index,
        body=body,
        voice=voice,
        title=title,
        hashtags=hashtags,
        char_count=len(body),
        within_limits=len(body) <= spec.max_length,
        issues=tuple(issues),
    )


def _summarise(outline: Outline, source: SourceContent) -> str:
    """A short wrap-up line for the end of a thread."""
    if outline.key_points:
        return f"if you take one thing away: {outline.key_points[0]}"
    return f"the short version of {source.title}"


def write_all(
    source: SourceContent,
    outline: Outline,
    specs: tuple[ChannelSpec, ...],
) -> list[Output]:
    """Write every output for every channel.

    The blocks are computed once and shared. A channel that needs a
    hook gets the hook as its lead and the hook's own block removed,
    so the hook appears exactly once in the finished piece -- as the
    opening, not as the opening *and* the first point.
    """
    all_blocks = expand_points(outline, source)

    outputs: list[Output] = []
    for spec in specs:
        for item_index in range(spec.max_items):
            blocks = list(all_blocks)
            # The hook is removed from the blocks only for the piece
            # that leads with it. A thread's later posts open with
            # their own point, so removing the hook from those would
            # silently drop a point from the thread.
            # A single-piece channel leads with the hook *instead of*
            # the hook's point, so the point is removed. A thread's
            # first post leads with the hook *and* the point, so the
            # point stays.
            leads_with_hook_instead = spec.requires_hook and outline.hook and spec.max_items == 1
            if leads_with_hook_instead:
                blocks = [b for b in blocks if not _same_point(b, outline.hook)]
            outputs.append(
                write_output(
                    source,
                    outline,
                    spec,
                    item_index,
                    opener_index=item_index,
                    blocks=blocks,
                )
            )
    return outputs


def _same_point(a: str, b: str) -> bool:
    """Whether two blocks say the same thing.

    Asymmetric: ``b`` counts as covered by ``a`` when ``a`` contains
    the hook's content words, even if ``a`` has extra words in front.
    The hook "The key thing is that most teams find out about a
    broken pipeline" and the block "The key thing is that most teams
    find out about a broken pipeline from a customer" are the same
    point; a symmetric overlap score would miss that, and the hook
    would be printed twice.
    """
    from .extract import _content_words

    a_words = set(_content_words(a))
    b_words = set(_content_words(b))
    if not a_words or not b_words:
        return False
    if b_words <= a_words:
        return True
    overlap = len(a_words & b_words) / len(a_words | b_words)
    return overlap > 0.6
