"""
report.py -- render the run for a human to read.

The report is deliberately honest about what went wrong. A repurposing
run that dropped half the argument and produced eight cheerful posts
is a failure that looks like a success, and the report is the last
place that can catch it.
"""

from __future__ import annotations

from .model import Channel, PipelineResult


def _rule(char: str = "=", width: int = 78) -> str:
    return char * width


def render_report(result: PipelineResult, show_bodies: bool = True) -> str:
    """Render the whole run as a text report."""
    lines: list[str] = []
    source = result.source

    lines.append(_rule())
    lines.append("CONTENT REPURPOSING REPORT")
    lines.append(_rule())
    lines.append(f"Source      : {source.title}")
    if source.author:
        lines.append(f"Author      : {source.author}")
    if source.published_on:
        lines.append(f"Published   : {source.published_on.isoformat()}")
    lines.append(f"Type        : {source.content_type.value}")
    lines.append(f"Length      : {source.word_count} words ({source.reading_minutes:.1f} min read)")
    lines.append(f"Outputs     : {len(result.outputs)}")
    lines.append(f"Coverage    : {result.coverage:.0%} of key points")
    lines.append("")

    grouped = result.by_channel()
    for channel in Channel:
        outputs = grouped.get(channel)
        if not outputs:
            continue
        title = outputs[0].title or channel.value.replace("_", " ").title()
        lines.append(_rule("-"))
        lines.append(f"{title.upper()}  ({len(outputs)} item{'s' if len(outputs) != 1 else ''})")
        lines.append(_rule("-"))
        for o in outputs:
            lines.append(f"voice: {o.voice.value}   length: {o.char_count} chars")
            if show_bodies:
                for para in o.body.split("\n"):
                    lines.append(f"  {para}")
                lines.append("")
        lines.append("")

    lines.append(_rule("-"))
    lines.append("ISSUES")
    lines.append(_rule("-"))
    if result.issues:
        for issue in result.issues:
            lines.append(f"  - {issue}")
    else:
        lines.append("  none")
    lines.append("")

    if result.missing_points:
        lines.append(_rule("-"))
        lines.append("MISSING KEY POINTS")
        lines.append(_rule("-"))
        for point in result.missing_points:
            lines.append(f"  - {point}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_summary(result: PipelineResult) -> str:
    """A one-line summary, for a log or a status endpoint."""
    grouped = result.by_channel()
    channels = ", ".join(f"{c.value}:{len(v)}" for c, v in grouped.items())
    return (
        f"{result.source.title}: {len(result.outputs)} outputs "
        f"({channels}), coverage {result.coverage:.0%}, {len(result.issues)} issue(s)"
    )
