"""Freight-bill auditor.

Whether a freight bill adds up, and what the difference is worth.

    >>> from fba import Charge, ChargeKind, Policy, Shipment, analyse
    >>> bill = Shipment(
    ...     reference="FB-001",
    ...     description="40ft container, electronics",
    ...     carrier="maersk",
    ...     route="Shanghai to Felixstowe",
    ...     base_freight=2_400.0,
    ...     charges=(
    ...         Charge(
    ...             reference="C-1",
    ...             kind=ChargeKind.DEMURRAGE,
    ...             description="demurrage",
    ...             amount=450.0,
    ...             units=3.0,
    ...             agreed_rate=100.0,
    ...             free_units=2.0,
    ...         ),
    ...     ),
    ... )
    >>> verdict = analyse(bill, Policy())
    >>> verdict.excess
    150.0
"""

from .engine import BillVerdict, analyse, analyse_charge, book
from .model import (
    ACCESSORIAL_KINDS,
    Book,
    Charge,
    ChargeKind,
    ChargeVerdict,
    Policy,
    Rate,
    Shipment,
    Verdict,
)

__all__ = [
    "ACCESSORIAL_KINDS",
    "BillVerdict",
    "Book",
    "Charge",
    "ChargeKind",
    "ChargeVerdict",
    "Policy",
    "Rate",
    "Shipment",
    "Verdict",
    "analyse",
    "analyse_charge",
    "book",
]
