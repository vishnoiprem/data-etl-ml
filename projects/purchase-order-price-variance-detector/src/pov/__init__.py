"""Supplier purchase-order price-variance and overpay detection.

The tool answers one question about each purchase order: **what did the
business agree to pay, what did it pay, and what is the difference
worth?**

- `model.py` -- the inputs and the policy. Facts about the business.
- `engine.py` -- the judgement. What was agreed, what was charged, and
  what the difference is worth.
- `report.py` -- what the reader sees.
"""

from .engine import Book, analyse, book
from .model import (
    ContractLine,
    OrderVerdict,
    Policy,
    PurchaseOrder,
    VarianceKind,
    Verdict,
)
from .report import render_book, render_order, render_report

__all__ = [
    "Book",
    "ContractLine",
    "OrderVerdict",
    "Policy",
    "PurchaseOrder",
    "VarianceKind",
    "Verdict",
    "analyse",
    "book",
    "render_book",
    "render_order",
    "render_report",
]
