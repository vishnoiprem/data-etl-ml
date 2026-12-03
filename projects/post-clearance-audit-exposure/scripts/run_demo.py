#!/usr/bin/env python3
"""The demo.

A book of import entries, the problems behind them, and the report on
them. The README quotes this output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pac import Basis, Book, Entry, Policy, assess, render_report  # noqa: E402


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        audit_window_days=1095,
        audit_rate=0.10,
        penalty_rate=0.50,
        flat_penalty_rate=0.10,
        self_audit_cost_rate=0.08,
        critical_value=5_000.0,
        high_value=2_000.0,
        medium_value=500.0,
        as_at=date(2025, 12, 1),
    )

    entries = (
        # A big understatement of value: the worst thing in the book.
        Entry(
            entry_number="CE-2023-0114",
            released_on=date(2023, 4, 18),
            duty_paid=120_000.0,
            declared_value=1_200_000.0,
            correct_value=1_800_000.0,
            correct_duty=180_000.0,
        ),
        # A preference claimed without the right to it.
        Entry(
            entry_number="CE-2024-0207",
            released_on=date(2024, 2, 9),
            duty_paid=60_000.0,
            declared_value=900_000.0,
            correct_value=900_000.0,
            correct_duty=60_000.0,
            claimed_preference=True,
            preference_entitled=False,
        ),
        # A split shipment: the way it was made is the wrong.
        Entry(
            entry_number="CE-2024-0388",
            released_on=date(2024, 9, 30),
            duty_paid=45_000.0,
            declared_value=500_000.0,
            correct_value=500_000.0,
            correct_duty=45_000.0,
            part_of_split=True,
        ),
        # Overstated value: money owed back, not money owed on top.
        Entry(
            entry_number="CE-2023-0452",
            released_on=date(2023, 7, 21),
            duty_paid=88_000.0,
            declared_value=1_100_000.0,
            correct_value=900_000.0,
            correct_duty=72_000.0,
        ),
        # Understated, but small enough to be worth leaving alone.
        Entry(
            entry_number="CE-2025-0033",
            released_on=date(2025, 1, 22),
            duty_paid=9_000.0,
            declared_value=100_000.0,
            correct_value=104_000.0,
            correct_duty=9_360.0,
        ),
        # Out of time: the authority cannot look at it any more.
        Entry(
            entry_number="CE-2019-0288",
            released_on=date(2019, 3, 14),
            duty_paid=210_000.0,
            declared_value=2_100_000.0,
            correct_value=2_600_000.0,
            correct_duty=260_000.0,
        ),
        # Already audited: settled, whatever it found.
        Entry(
            entry_number="CE-2022-0166",
            released_on=date(2022, 6, 8),
            duty_paid=74_000.0,
            declared_value=800_000.0,
            correct_value=950_000.0,
            correct_duty=88_000.0,
            already_audited=True,
        ),
        # A first-sale valuation: the value is not the price paid, so
        # the authority assesses it on the price the goods were sold for.
        Entry(
            entry_number="CE-2024-0533",
            released_on=date(2024, 10, 2),
            duty_paid=52_000.0,
            declared_value=650_000.0,
            correct_value=650_000.0,
            correct_duty=52_000.0,
            basis=Basis.FIRST_SALE,
        ),
        # Clean: the authority would look and find nothing wrong.
        Entry(
            entry_number="CE-2024-0102",
            released_on=date(2024, 1, 25),
            duty_paid=38_000.0,
            declared_value=475_000.0,
            correct_value=475_000.0,
            correct_duty=38_000.0,
        ),
        # Clean and large: size alone must not make it a risk.
        Entry(
            entry_number="CE-2023-0661",
            released_on=date(2023, 11, 3),
            duty_paid=310_000.0,
            declared_value=3_800_000.0,
            correct_value=3_800_000.0,
            correct_duty=310_000.0,
        ),
        # Clean, and out of time as well.
        Entry(
            entry_number="CE-2018-0391",
            released_on=date(2018, 5, 6),
            duty_paid=145_000.0,
            declared_value=1_450_000.0,
            correct_value=1_450_000.0,
            correct_duty=145_000.0,
        ),
        # A small split, with nothing else wrong.
        Entry(
            entry_number="CE-2025-0201",
            released_on=date(2025, 5, 19),
            duty_paid=6_000.0,
            declared_value=60_000.0,
            correct_value=60_000.0,
            correct_duty=6_000.0,
            part_of_split=True,
        ),
        # Understated, with a preference also claimed wrongly.
        Entry(
            entry_number="CE-2024-0412",
            released_on=date(2024, 7, 11),
            duty_paid=95_000.0,
            declared_value=1_100_000.0,
            correct_value=1_350_000.0,
            correct_duty=117_000.0,
            claimed_preference=True,
            preference_entitled=False,
        ),
        # Clean, and still inside the window.
        Entry(
            entry_number="CE-2025-0417",
            released_on=date(2025, 8, 27),
            duty_paid=21_000.0,
            declared_value=260_000.0,
            correct_value=260_000.0,
            correct_duty=21_000.0,
        ),
    )

    return Book(entries=entries, policy=policy)


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    print(render_report(assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
