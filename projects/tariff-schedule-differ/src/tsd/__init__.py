"""Tariff schedule differ.

What changed between two tariff schedules, and what the change is
worth to the business that has to pay it.

    >>> from tsd import Schedule, ScheduleLine, TradeLine, diff
    >>> old = Schedule(lines=(ScheduleLine(code="1234", description="widgets", rate=0.10),))
    >>> new = Schedule(lines=(ScheduleLine(code="1234", description="widgets", rate=0.15),))
    >>> trade = (TradeLine(code="1234", value=100_000.0, shipments=4),)
    >>> book = diff(old, new, trade)
    >>> book.total_cost
    5000.0
"""

from .engine import classify, diff
from .model import (
    Book,
    ChangeKind,
    Impact,
    LineChange,
    LineImpact,
    Policy,
    Schedule,
    ScheduleLine,
    TradeLine,
)

__all__ = [
    "Book",
    "ChangeKind",
    "Impact",
    "LineChange",
    "LineImpact",
    "Policy",
    "Schedule",
    "ScheduleLine",
    "TradeLine",
    "classify",
    "diff",
]
