"""
model.py -- source content, channels, voices, and the outputs.

The data model for a repurposing pipeline: what came in, where it is
going, what shape each output takes, and how long it is allowed to be.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum


class Channel(str, Enum):
    """Where a piece of content goes."""

    LINKEDIN = "linkedin"
    X = "x"
    THREADS = "threads"
    NEWSLETTER = "newsletter"
    BLOG_SUMMARY = "blog_summary"
    PODCAST_NOTES = "podcast_notes"
    VIDEO_SCRIPT = "video_script"
    EMAIL = "email"


class Voice(str, Enum):
    """How a piece of content sounds."""

    TECHNICAL = "technical"
    CONVERSATIONAL = "conversational"
    AUTHORITATIVE = "authoritative"
    PLAYFUL = "playful"
    PLAIN = "plain"


class ContentType(str, Enum):
    """What kind of thing the source is."""

    ARTICLE = "article"
    TALK = "talk"
    RESEARCH = "research"
    INTERVIEW = "interview"
    TRANSCRIPT = "transcript"
    BLOG_POST = "blog_post"


@dataclass(frozen=True)
class ChannelSpec:
    """The rules for one output channel.

    Attributes:
        channel: Which channel this is.
        max_length: The hard character limit. Exceeding it is the
            single most common failure in a repurposing pipeline.
        min_length: The length below which the output is too thin to be
            worth posting.
        max_items: How many separate items this channel produces. A
            thread is five posts; a newsletter is one.
        voice: The default voice for this channel.
        requires_hook: Whether the output must open with a hook.
        max_hashtags: How many hashtags to include, if any.
        title: A human name for the channel.
    """

    channel: Channel
    max_length: int
    min_length: int = 40
    max_items: int = 1
    voice: Voice = Voice.PLAIN
    requires_hook: bool = False
    max_hashtags: int = 0
    title: str = ""


#: The default channel specifications.
DEFAULT_CHANNELS: tuple[ChannelSpec, ...] = (
    ChannelSpec(
        channel=Channel.LINKEDIN,
        max_length=2800,
        min_length=200,
        max_items=1,
        voice=Voice.AUTHORITATIVE,
        requires_hook=True,
        max_hashtags=4,
        title="LinkedIn post",
    ),
    ChannelSpec(
        channel=Channel.X,
        max_length=280,
        min_length=80,
        max_items=1,
        voice=Voice.PLAYFUL,
        requires_hook=True,
        max_hashtags=2,
        title="X post",
    ),
    ChannelSpec(
        channel=Channel.THREADS,
        max_length=280,
        min_length=120,
        max_items=6,
        voice=Voice.CONVERSATIONAL,
        requires_hook=True,
        max_hashtags=1,
        title="Thread",
    ),
    ChannelSpec(
        channel=Channel.NEWSLETTER,
        max_length=12000,
        min_length=1200,
        max_items=1,
        voice=Voice.CONVERSATIONAL,
        requires_hook=True,
        max_hashtags=0,
        title="Newsletter",
    ),
    ChannelSpec(
        channel=Channel.BLOG_SUMMARY,
        max_length=2500,
        min_length=400,
        max_items=1,
        voice=Voice.PLAIN,
        requires_hook=False,
        max_hashtags=0,
        title="Blog summary",
    ),
    ChannelSpec(
        channel=Channel.PODCAST_NOTES,
        max_length=6000,
        min_length=800,
        max_items=1,
        voice=Voice.CONVERSATIONAL,
        requires_hook=False,
        max_hashtags=0,
        title="Podcast notes",
    ),
    ChannelSpec(
        channel=Channel.VIDEO_SCRIPT,
        max_length=8000,
        min_length=600,
        max_items=1,
        voice=Voice.PLAIN,
        requires_hook=True,
        max_hashtags=0,
        title="Video script",
    ),
    ChannelSpec(
        channel=Channel.EMAIL,
        max_length=4000,
        min_length=300,
        max_items=1,
        voice=Voice.PLAIN,
        requires_hook=False,
        max_hashtags=0,
        title="Email",
    ),
)


@dataclass(frozen=True)
class SourceContent:
    """The thing being repurposed.

    Attributes:
        title: What it is called.
        body: The full text.
        content_type: What kind of thing it is.
        author: Who wrote it.
        published_on: When.
        key_points: The points the author considers central. When
            present, these are used as the source of truth for the
            outline, because a summary generated from the body alone
            tends to pick up the introduction and miss the point.
        tags: Topics the content covers.
    """

    title: str
    body: str
    content_type: ContentType = ContentType.ARTICLE
    author: str = ""
    published_on: dt.date | None = None
    key_points: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("title cannot be empty")
        if not self.body.strip():
            raise ValueError("body cannot be empty")

    @property
    def word_count(self) -> int:
        """How long the source is."""
        return len(self.body.split())

    @property
    def reading_minutes(self) -> float:
        """How long it takes to read, at 220 words a minute."""
        return self.word_count / 220.0

    def sentences(self) -> list[str]:
        """The source split into sentences.

        A deliberately simple split: the text is prose, and a regex
        handles the common cases without pulling in a dependency.
        """
        import re

        parts = re.split(r"(?<=[.!?])\s+", self.body.strip())
        return [p.strip() for p in parts if p.strip()]

    def paragraphs(self) -> list[str]:
        """The source split into paragraphs."""
        blocks = [p.strip() for p in self.body.split("\n\n")]
        return [p for p in blocks if p]


@dataclass(frozen=True)
class Output:
    """One piece of finished content.

    Attributes:
        channel: Where it goes.
        item_index: Which item it is, for channels that produce
            several. Zero-based.
        body: The text.
        voice: The voice it is written in.
        title: An optional title or subject line.
        hashtags: The hashtags included.
        char_count: How long it is.
        within_limits: Whether it fits the channel's limits.
        issues: Any problems found with it.
    """

    channel: Channel
    item_index: int
    body: str
    voice: Voice
    title: str = ""
    hashtags: tuple[str, ...] = ()
    char_count: int = 0
    within_limits: bool = True
    issues: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "channel": self.channel.value,
            "item_index": self.item_index,
            "body": self.body,
            "voice": self.voice.value,
            "title": self.title,
            "hashtags": list(self.hashtags),
            "char_count": self.char_count,
            "within_limits": self.within_limits,
            "issues": list(self.issues),
        }


@dataclass
class PipelineResult:
    """Everything the pipeline produced.

    Attributes:
        source: What was repurposed.
        outputs: Every output, by channel.
        issues: Problems found across the whole run.
        coverage: The share of key points that reached an output.
        missing_points: Key points that did not make it into anything.
    """

    source: SourceContent
    outputs: list[Output] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    coverage: float = 0.0
    missing_points: list[str] = field(default_factory=list)

    def by_channel(self) -> dict[Channel, list[Output]]:
        """Outputs grouped by channel."""
        grouped: dict[Channel, list[Output]] = {}
        for o in self.outputs:
            grouped.setdefault(o.channel, []).append(o)
        return grouped

    def total_words(self) -> int:
        """Total words across every output."""
        return sum(len(o.body.split()) for o in self.outputs)
