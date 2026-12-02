#!/usr/bin/env python3
"""The demo: a book of import entries and what is wrong with them.

The book has one of every case the tool has to handle: an entry declared
correctly, one declared at a third of its value, one declared too high on
a duty-free line, one under the wrong tariff code, one already accepted,
one overdue, one where the quantity does not match the invoice, and one
where the invoice and the entry are on different bases.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from euv.engine import assess  # noqa: E402
from euv.model import Charge, Entry, EntryLine, Policy, ValuationBasis  # noqa: E402
from euv.report import render_report  # noqa: E402

AS_AT = date(2026, 3, 31)


def charge(
    reference: str,
    description: str,
    quantity: float,
    unit_price: float,
    tariff_code: str,
    duty_rate: float,
) -> Charge:
    """One line on an invoice."""
    return Charge(
        reference=reference,
        description=description,
        quantity=quantity,
        unit_price=unit_price,
        tariff_code=tariff_code,
        duty_rate=duty_rate,
    )


def declared(
    reference: str,
    quantity: float,
    value: float,
    tariff_code: str,
    duty_rate: float,
) -> EntryLine:
    """One line as it was declared."""
    return EntryLine(
        reference=reference,
        quantity=quantity,
        declared_value=value,
        tariff_code=tariff_code,
        declared_duty_rate=duty_rate,
    )


def entry(
    entry_number: str,
    charges: list[Charge],
    declared_lines: list[EntryLine],
    *,
    basis: ValuationBasis = ValuationBasis.CIF,
    invoice_basis: ValuationBasis = ValuationBasis.CIF,
    freight: float = 0.0,
    insurance: float = 0.0,
    accepted: bool = False,
    due_on: date | None = None,
    lodged: bool = True,
    lodged_on: date = date(2026, 3, 10),
) -> Entry:
    """One import entry."""
    return Entry(
        entry_number=entry_number,
        lodged_on=lodged_on if lodged else None,
        basis=basis,
        charges=tuple(charges),
        declared=tuple(declared_lines),
        due_on=due_on,
        accepted=accepted,
        invoice_basis=invoice_basis,
        freight=freight,
        insurance=insurance,
        lodged=lodged,
    )


def build_book() -> list[Entry]:
    """The book."""
    return [
        entry(
            "IMP-001",
            [charge("A-1", "Stainless fittings", 5_000.0, 40.0, "7307.21", 0.05)],
            [declared("A-1", 5_000.0, 200_000.0, "7307.21", 0.05)],
        ),
        entry(
            "IMP-002",
            [charge("B-1", "Cotton shirts", 10_000.0, 12.0, "6205.20", 0.12)],
            [declared("B-1", 10_000.0, 40_000.0, "6205.20", 0.12)],
        ),
        entry(
            "IMP-003",
            [charge("C-1", "Office chairs", 400.0, 180.0, "9401.31", 0.0)],
            [declared("C-1", 400.0, 90_000.0, "9401.31", 0.0)],
        ),
        entry(
            "IMP-004",
            [charge("D-1", "LED fittings", 2_000.0, 25.0, "9405.40", 0.03)],
            [declared("D-1", 2_000.0, 50_000.0, "8539.10", 0.0)],
        ),
        entry(
            "IMP-005",
            [charge("E-1", "Ceramic tiles", 20_000.0, 8.0, "6907.21", 0.07)],
            [declared("E-1", 20_000.0, 160_000.0, "6907.21", 0.07)],
            accepted=True,
        ),
        entry(
            "IMP-006",
            [charge("F-1", "Plastic fittings", 3_000.0, 15.0, "3917.10", 0.06)],
            [declared("F-1", 3_000.0, 45_000.0, "3917.10", 0.06)],
            due_on=date(2026, 3, 20),
            lodged=False,
        ),
        entry(
            "IMP-007",
            [charge("G-1", "Printers", 100.0, 900.0, "8443.32", 0.02)],
            [declared("G-1", 100.0, 90_000.0, "8443.32", 0.02)],
            invoice_basis=ValuationBasis.FOB,
            basis=ValuationBasis.CIF,
            freight=4_000.0,
            insurance=500.0,
        ),
        entry(
            "IMP-008",
            [charge("H-1", "Aluminium parts", 1_000.0, 60.0, "7616.99", 0.05)],
            [declared("H-1", 900.0, 60_000.0, "7616.99", 0.05)],
        ),
        entry(
            "IMP-009",
            [charge("I-1", "Woollen cloth", 3_000.0, 22.0, "5007.20", 0.08)],
            [declared("I-1", 3_000.0, 66_000.0, "5007.20", 0.08)],
        ),
        entry(
            "IMP-010",
            [charge("J-1", "Rubber belts", 800.0, 30.0, "4010.12", 0.09)],
            [declared("J-1", 800.0, 24_000.0, "4010.12", 0.09)],
            due_on=date(2026, 3, 25),
            lodged_on=date(2026, 3, 29),
        ),
    ]


def main() -> int:
    """Print the report."""
    book = build_book()
    policy = Policy(as_at=AS_AT, daily_cost=45.0)
    assessments = assess(tuple(book), policy)
    print(render_report(assessments, policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
