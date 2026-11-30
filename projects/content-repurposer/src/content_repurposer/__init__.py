"""
content_repurposer -- one source document into many channel-ready posts.

The pipeline:

    source -> outline -> per-channel writers -> coverage report

The coverage report is the important part. It says which key points
reached no output, so a piece that lost its argument says so instead
of looking finished.
"""

from .extract import Outline, build_outline, expand_points, find_stats
from .model import (
    DEFAULT_CHANNELS,
    Channel,
    ChannelSpec,
    ContentType,
    Output,
    PipelineResult,
    SourceContent,
    Voice,
)
from .pipeline import coverage_report, run
from .report import render_report, render_summary
from .write import write_all, write_output

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_CHANNELS",
    "Channel",
    "ChannelSpec",
    "ContentType",
    "Outline",
    "Output",
    "PipelineResult",
    "SourceContent",
    "Voice",
    "build_outline",
    "coverage_report",
    "expand_points",
    "find_stats",
    "render_report",
    "render_summary",
    "run",
    "write_all",
    "write_output",
]
