#!/usr/bin/env python3
"""Run the freight-bill auditor over a set of bills.

The bills below are chosen to exercise the rules that are easy to get
wrong: a demurrage charge that includes the free days, a tolerance
that has not been applied, a charge with no agreed rate at all, a
bill that is under the agreed rates, and a rate nobody else in the
book is paying.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fba import Charge, ChargeKind, Policy, Shipment, book  # noqa: E402
from fba.report import render_report  # noqa: E402

POLICY = Policy(
    material_amount=200.0,
    recovery_rate=0.60,
    rate_tolerance=0.20,
)

SHIPMENTS = (
    Shipment(
        reference="FB-9001",
        description="40ft container, electronics",
        carrier="maersk",
        route="Shanghai to Felixstowe",
        base_freight=2_400.0,
        charges=(
            Charge(
                reference="C-1",
                kind=ChargeKind.DEMURRAGE,
                description="demurrage at destination",
                amount=450.0,
                units=5.0,
                agreed_rate=90.0,
                free_units=3.0,
                tolerance_units=1.0,
            ),
            Charge(
                reference="C-2",
                kind=ChargeKind.PORT,
                description="terminal handling",
                amount=185.0,
                units=1.0,
                agreed_rate=185.0,
            ),
            Charge(
                reference="C-3",
                kind=ChargeKind.DOCUMENTATION,
                description="export documentation",
                amount=75.0,
                units=1.0,
                agreed_rate=75.0,
            ),
        ),
    ),
    Shipment(
        reference="FB-9002",
        description="20ft container, textiles",
        carrier="hapag",
        route="Nhava Sheva to Rotterdam",
        base_freight=1_850.0,
        charges=(
            Charge(
                reference="C-1",
                kind=ChargeKind.DETENTION,
                description="detention outside the port",
                amount=340.0,
                units=4.0,
                agreed_rate=85.0,
                free_units=2.0,
            ),
            Charge(
                reference="C-2",
                kind=ChargeKind.FUEL,
                description="fuel surcharge",
                amount=210.0,
                units=1.0,
                agreed_rate=210.0,
            ),
        ),
    ),
    Shipment(
        reference="FB-9003",
        description="40ft container, furniture",
        carrier="one",
        route="Ningbo to Long Beach",
        base_freight=2_100.0,
        charges=(
            Charge(
                reference="C-1",
                kind=ChargeKind.PORT,
                description="terminal handling",
                amount=190.0,
                units=1.0,
                agreed_rate=185.0,
            ),
            Charge(
                reference="C-2",
                kind=ChargeKind.SECURITY,
                description="security screening",
                amount=45.0,
                units=1.0,
                agreed_rate=45.0,
            ),
            Charge(
                reference="C-3",
                kind=ChargeKind.CUSTOMS,
                description="customs brokerage",
                amount=150.0,
                units=1.0,
                agreed_rate=150.0,
            ),
        ),
    ),
    Shipment(
        reference="FB-9004",
        description="40ft container, ceramics",
        carrier="cosco",
        route="Yantian to Felixstowe",
        base_freight=2_650.0,
        charges=(
            Charge(
                reference="C-1",
                kind=ChargeKind.DEMURRAGE,
                description="demurrage at origin",
                amount=1_180.0,
                units=11.0,
                agreed_rate=90.0,
                free_units=3.0,
                tolerance_units=1.0,
            ),
            Charge(
                reference="C-2",
                kind=ChargeKind.PORT,
                description="terminal handling",
                amount=185.0,
                units=1.0,
                agreed_rate=185.0,
            ),
        ),
    ),
    Shipment(
        reference="FB-9005",
        description="LCL shipment, machine parts",
        carrier="oocl",
        route="Busan to Seattle",
        base_freight=980.0,
        charges=(
            Charge(
                reference="C-1",
                kind=ChargeKind.OTHER,
                description="equipment surcharge",
                amount=320.0,
                units=1.0,
                agreed_rate=None,
            ),
            Charge(
                reference="C-2",
                kind=ChargeKind.DOCUMENTATION,
                description="export documentation",
                amount=75.0,
                units=1.0,
                agreed_rate=75.0,
            ),
            Charge(
                reference="C-3",
                kind=ChargeKind.FUEL,
                description="fuel surcharge, emergency rate",
                amount=310.0,
                units=1.0,
                agreed_rate=310.0,
            ),
        ),
    ),
    Shipment(
        reference="FB-9006",
        description="40ft container, automotive parts",
        carrier="maersk",
        route="Hamburg to Baltimore",
        base_freight=1_720.0,
        charges=(
            Charge(
                reference="C-1",
                kind=ChargeKind.PORT,
                description="terminal handling",
                amount=185.0,
                units=1.0,
                agreed_rate=185.0,
            ),
            Charge(
                reference="C-2",
                kind=ChargeKind.FUEL,
                description="fuel surcharge",
                amount=180.0,
                units=1.0,
                agreed_rate=210.0,
            ),
            Charge(
                reference="C-3",
                kind=ChargeKind.PORT,
                description="terminal handling",
                amount=320.0,
                units=1.0,
                agreed_rate=185.0,
            ),
        ),
    ),
    Shipment(
        reference="FB-9007",
        description="40ft container, wine",
        carrier="evergreen",
        route="Valparaiso to Houston",
        base_freight=2_300.0,
        charges=(
            Charge(
                reference="C-1",
                kind=ChargeKind.DEMURRAGE,
                description="demurrage at destination",
                amount=540.0,
                units=6.0,
                agreed_rate=90.0,
                free_units=3.0,
                tolerance_units=1.0,
            ),
            Charge(
                reference="C-2",
                kind=ChargeKind.PORT,
                description="terminal handling",
                amount=185.0,
                units=1.0,
                agreed_rate=185.0,
            ),
        ),
    ),
    Shipment(
        reference="FB-9008",
        description="40ft container, electronics",
        carrier="hapag",
        route="Singapore to Rotterdam",
        base_freight=2_500.0,
        charges=(
            Charge(
                reference="C-1",
                kind=ChargeKind.PORT,
                description="terminal handling",
                amount=185.0,
                units=1.0,
                agreed_rate=185.0,
            ),
        ),
    ),
)


def main() -> int:
    """Print the whole book."""
    the_book = book(SHIPMENTS, POLICY)
    print(render_report(the_book))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
