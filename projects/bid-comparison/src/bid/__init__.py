"""Procurement bid comparison.

Compare supplier quotes for the same purchase and work out which
supplier to use. The quotes arrive as three different numbers, and
the job is to put them on a common basis before anything can be said
about them.
"""

from .engine import compare, normalise
from .model import (
    BidComparison,
    NormalisedQuote,
    PurchasePolicy,
    Quote,
    Requirement,
)

__all__ = [
    "BidComparison",
    "NormalisedQuote",
    "PurchasePolicy",
    "Quote",
    "Requirement",
    "compare",
    "normalise",
]
