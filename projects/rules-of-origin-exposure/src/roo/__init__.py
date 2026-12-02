"""rules-of-origin exposure: whether a preferential origin claim will
hold, and what it is worth.

A business that imports under a trade agreement gets a lower duty rate
because of where the goods came from. The claim is worth the difference
between the two rates, and it is lost entirely if the claim fails.

This package works out, for each shipment, whether the claim will hold
on the facts, whether the evidence is on file, and how much duty is at
stake if it does not.
"""

from __future__ import annotations

from .engine import Book, assess
from .model import (
    SEVERITY_ORDER,
    Agreement,
    Exposure,
    Policy,
    Rule,
    RuleKind,
    Severity,
    Shipment,
    Status,
)

__all__ = [
    "SEVERITY_ORDER",
    "Agreement",
    "Book",
    "Exposure",
    "Policy",
    "Rule",
    "RuleKind",
    "Severity",
    "Shipment",
    "Status",
    "assess",
]
