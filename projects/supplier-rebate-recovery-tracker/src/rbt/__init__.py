"""Supplier rebate and volume-tier recovery tracker.

**Work out what the business has earned from its suppliers, what it can
still claim, and what it let go of.**

The exported names are the whole interface.
"""

from .engine import (
    analyse,
    book,
)
from .model import (
    Agreement,
    Band,
    Book,
    Period,
    PeriodVerdict,
    Policy,
    Tier,
    Verdict,
)
from .report import render_book, render_period, render_report

__all__ = [
    "Agreement",
    "Band",
    "Book",
    "Period",
    "PeriodVerdict",
    "Policy",
    "Tier",
    "Verdict",
    "analyse",
    "book",
    "render_book",
    "render_period",
    "render_report",
]
