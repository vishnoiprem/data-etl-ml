"""
pipeline.py -- run the whole repurposing job.

The pipeline is: extract the outline, write every channel, then check
what was left out. The last step is the one that matters most, because
a repurposing tool that silently drops half your argument is worse
than one that refuses to run.
"""

from __future__ import annotations

from .extract import Outline, build_outline, expand_points
from .model import Channel, ChannelSpec, Output, PipelineResult, SourceContent
from .write import write_all


def _point_reached(point: str, output: Output) -> bool:
    """Whether a key point appears in an output.

    Compared on content words: an output rephrases the point, adds an
    opener, and may change the case, so a raw substring check would
    report near-total miss.
    """
    from .extract import _content_words

    point_words = set(_content_words(point))
    if not point_words:
        return False
    output_words = set(_content_words(output.body))
    if not output_words:
        return False
    overlap = len(point_words & output_words) / len(point_words)
    return overlap >= 0.6


def coverage_report(
    source: SourceContent, outline: Outline, outputs: list[Output]
) -> tuple[float, list[str]]:
    """Which key points made it into at least one output.

    Returns the share of points covered and the list of points that
    reached nothing.
    """
    if not outline.key_points:
        return 1.0, []

    covered: list[str] = []
    missing: list[str] = []
    for point in outline.key_points:
        if any(_point_reached(point, o) for o in outputs):
            covered.append(point)
        else:
            missing.append(point)

    return len(covered) / len(outline.key_points), missing


def run(
    source: SourceContent,
    specs: tuple[ChannelSpec, ...] | None = None,
    max_points: int = 8,
) -> PipelineResult:
    """Repurpose a source into every requested channel.

    The pipeline reports what it dropped rather than quietly producing
    a shorter article than you asked for.
    """
    from .model import DEFAULT_CHANNELS

    if specs is None:
        specs = DEFAULT_CHANNELS

    issues: list[str] = []
    outline = build_outline(source, max_points=max_points)

    if outline.derived:
        issues.append(
            "no key points supplied by the author; the outline was derived from the prose"
        )
    if not outline.key_points:
        issues.append("no key points could be extracted; outputs will be thin")

    outputs = write_all(source, outline, specs)

    # Drop empty outputs -- a thread item with nothing to say should
    # not be counted as a produced post.
    empty = [o for o in outputs if not o.body]
    outputs = [o for o in outputs if o.body]
    for o in empty:
        issues.append(f"{o.channel.value} item {o.item_index} was dropped: {o.issues[0]}")

    # Per-channel completeness.
    for spec in specs:
        produced = [o for o in outputs if o.channel == spec.channel]
        if len(produced) < spec.max_items:
            issues.append(
                f"{spec.channel.value} produced {len(produced)} of {spec.max_items} expected items"
            )
        for o in produced:
            for problem in o.issues:
                issues.append(f"{spec.channel.value} item {o.item_index}: {problem}")

    coverage, missing = coverage_report(source, outline, outputs)
    for point in missing:
        issues.append(f"key point did not reach any output: {point}")

    if coverage < 0.6:
        issues.append(
            f"coverage is {coverage:.0%} -- most of the argument is missing from the output"
        )

    return PipelineResult(
        source=source,
        outputs=outputs,
        issues=issues,
        coverage=coverage,
        missing_points=missing,
    )


def channel_lengths(result: PipelineResult) -> dict[Channel, list[int]]:
    """Character counts per channel, for a quick sanity check."""
    lengths: dict[Channel, list[int]] = {}
    for o in result.outputs:
        lengths.setdefault(o.channel, []).append(o.char_count)
    return lengths
