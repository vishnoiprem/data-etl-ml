"""An anti-dumping duty exposure calculator.

An anti-dumping order is a percentage of the declared value of the
goods. That makes the base a number the business chooses, and it makes
the deposit and the final assessment two different numbers. This tool
works out what an order will cost, what is still exposed, and what has
to be done about it.

    >>> from datetime import date
    >>> from add import Order, Policy, Shipment, assess
    >>> order = Order(
    ...     order_id="AD-1",
    ...     description="stainless fasteners",
    ...     cash_deposit_rate=0.10,
    ...     final_rate=0.35,
    ...     authority_unit_value=4.00,
    ... )
    >>> shipment = Shipment(
    ...     order=order,
    ...     quantity=1000.0,
    ...     declared_unit_value=3.00,
    ...     deposit_paid=300.0,
    ... )
    >>> book = assess((shipment,), Policy())
    >>> book.exposures[0].final_duty
    1400.0

"""

from __future__ import annotations

from .engine import Book, assess
from .model import (
    Basis,
    Exposure,
    MeasureKind,
    Order,
    Policy,
    Severity,
    Shipment,
    Status,
)

__all__ = [
    "Basis",
    "Book",
    "Exposure",
    "MeasureKind",
    "Order",
    "Policy",
    "Severity",
    "Shipment",
    "Status",
    "assess",
]
