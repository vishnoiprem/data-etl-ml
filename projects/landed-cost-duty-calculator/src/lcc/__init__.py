"""Landed-cost and import-duty calculator.

What a shipment really costs, and whether the quote adds up.

    >>> from lcc import Policy, Shipment, Tariff, analyse, book
    >>> shipment = Shipment(
    ...     reference="LC-001",
    ...     description="steel brackets",
    ...     quantity=100,
    ...     goods_value=4_000.0,
    ...     freight=350.0,
    ...     quoted_landed_cost=4_800.0,
    ...     tariff=Tariff(origin="CN", classification="steel", rate=0.05),
    ... )
    >>> verdict = analyse(shipment, Policy())
    >>> verdict.duty
    200.0
"""

from .engine import Book, analyse, book
from .model import (
    CostKind,
    Policy,
    Shipment,
    ShipmentVerdict,
    Tariff,
    Verdict,
)

__all__ = [
    "Book",
    "CostKind",
    "Policy",
    "Shipment",
    "ShipmentVerdict",
    "Tariff",
    "Verdict",
    "analyse",
    "book",
]
