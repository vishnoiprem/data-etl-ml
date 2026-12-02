"""A customs valuation exposure calculator.

A customs authority decides what an import is worth. Where the buyer
and the seller are related, the price is not taken on trust, and where
the authority finds a different value, the duty is charged on that
value instead. This tool works out what the shipment will cost, what
is still exposed, and what has to be done about it.

    >>> from add import *  # noqa: F403
"""

from __future__ import annotations

from .engine import Book, assess
from .model import (
    METHOD_ORDER,
    Adjustments,
    Exposure,
    Method,
    Policy,
    Severity,
    Status,
    Valuation,
)

__all__ = [
    "METHOD_ORDER",
    "Adjustments",
    "Book",
    "Exposure",
    "Method",
    "Policy",
    "Severity",
    "Status",
    "Valuation",
    "assess",
]
