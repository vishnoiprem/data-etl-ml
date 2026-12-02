#!/usr/bin/env python3
"""The demo: a calendar of trade compliance obligations and what is wrong with it.

The calendar has one of every case: a deferred duty statement paid on time,
one that was missed, one that was done late, a drawback claim that is
running out of time, a bonded return, a temporary admission that is about
to expire, a quota return that does not apply to this business, and one
that is not due for months.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from tco.engine import assess  # noqa: E402
from tco.model import (  # noqa: E402
    Consequence,
    Frequency,
    Obligation,
    ObligationKind,
    Policy,
    Status,
)
from tco.report import render_report  # noqa: E402

AS_AT = date(2026, 3, 31)


def build_book() -> list[Obligation]:
    """The calendar."""
    return [
        Obligation(
            reference="DEF-2026-03",
            kind=ObligationKind.DEFERRED_DUTY,
            due_on=date(2026, 3, 25),
            frequency=Frequency.MONTHLY,
            consequence=Consequence.AUTOMATIC_DUTY,
            amount_at_risk=48_000.0,
            status=Status.MET,
            completed_on=date(2026, 3, 20),
            note="March deferment account",
        ),
        Obligation(
            reference="DEF-2026-02",
            kind=ObligationKind.DEFERRED_DUTY,
            due_on=date(2026, 2, 25),
            frequency=Frequency.MONTHLY,
            consequence=Consequence.AUTOMATIC_DUTY,
            amount_at_risk=61_500.0,
            daily_cost=120.0,
            status=Status.OPEN,
            note="February deferment account, unpaid",
        ),
        Obligation(
            reference="DBK-2025-Q4",
            kind=ObligationKind.DRAWBACK_CLAIM,
            due_on=date(2026, 3, 31),
            frequency=Frequency.QUARTERLY,
            consequence=Consequence.LOSS_OF_CLAIM,
            amount_at_risk=18_750.0,
            status=Status.OPEN,
            note="Fourth quarter drawback, last day to file",
        ),
        Obligation(
            reference="BND-4471",
            kind=ObligationKind.BONDED_RETURN,
            due_on=date(2026, 3, 20),
            frequency=Frequency.ONE_OFF,
            consequence=Consequence.DEMAND_FOR_SECURITY,
            amount_at_risk=35_000.0,
            daily_cost=75.0,
            status=Status.OPEN,
            note="Bonded stock, warehouse 3",
        ),
        Obligation(
            reference="TAD-0092",
            kind=ObligationKind.TEMPORARY_ADMISSION,
            due_on=date(2026, 4, 10),
            frequency=Frequency.ANNUAL,
            consequence=Consequence.LOSS_OF_ADMISSION,
            amount_at_risk=12_400.0,
            status=Status.OPEN,
            note="Machinery on temporary admission",
        ),
        Obligation(
            reference="QTA-2025-19",
            kind=ObligationKind.QUOTA_RETURN,
            due_on=date(2026, 2, 28),
            frequency=Frequency.QUARTERLY,
            consequence=Consequence.PENALTY,
            amount_at_risk=4_200.0,
            daily_cost=30.0,
            status=Status.OPEN,
            note="Quota return, third quarter",
        ),
        Obligation(
            reference="DBK-2025-Q1",
            kind=ObligationKind.DRAWBACK_CLAIM,
            due_on=date(2025, 7, 31),
            frequency=Frequency.QUARTERLY,
            consequence=Consequence.LOSS_OF_CLAIM,
            amount_at_risk=9_300.0,
            status=Status.MET,
            completed_on=date(2025, 8, 14),
            note="First quarter drawback, filed late",
        ),
        Obligation(
            reference="LIC-2201",
            kind=ObligationKind.LICENCE_RENEWAL,
            due_on=date(2026, 8, 1),
            frequency=Frequency.ANNUAL,
            consequence=Consequence.LOSS_OF_ADMISSION,
            amount_at_risk=22_000.0,
            status=Status.OPEN,
            note="Import licence, annual renewal",
        ),
        Obligation(
            reference="ORG-8840",
            kind=ObligationKind.ORIGIN_DECLARATION,
            due_on=date(2026, 3, 1),
            frequency=Frequency.ONE_OFF,
            consequence=Consequence.NONE,
            amount_at_risk=0.0,
            status=Status.NOT_APPLICABLE,
            note="No preferential claim on this consignment",
        ),
        Obligation(
            reference="DEF-2026-04",
            kind=ObligationKind.DEFERRED_DUTY,
            due_on=date(2026, 4, 25),
            frequency=Frequency.MONTHLY,
            consequence=Consequence.AUTOMATIC_DUTY,
            amount_at_risk=52_000.0,
            status=Status.OPEN,
            note="April deferment account",
        ),
    ]


def main() -> int:
    """Print the report."""
    book = build_book()
    policy = Policy(as_at=AS_AT, remedy_cost=750.0)
    assessments = assess(tuple(book), policy)
    print(render_report(assessments, policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
