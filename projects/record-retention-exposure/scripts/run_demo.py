"""The demo: a book of import entries, and the report on them.

The book has fourteen entries with eleven different problems behind
their records -- some missing, some expiring, some gone, one still
open, one that relied on a ruling the business no longer holds.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from crw import (  # noqa: E402
    Book,
    DocumentKind,
    Entry,
    Policy,
    assess,
    render_report,
)

TODAY = date(2025, 12, 1)

FULL = frozenset(
    {
        DocumentKind.ENTRY,
        DocumentKind.INVOICE,
        DocumentKind.PACKING_LIST,
        DocumentKind.TRANSPORT,
    }
)


def an_entry(entry_number: str, entered_on: date, duty_paid: float, **overrides) -> Entry:
    """An entry the business made."""
    settings = {
        "entry_number": entry_number,
        "entered_on": entered_on,
        "duty_paid": duty_paid,
        "entry_value": duty_paid * 10.0,
        "held": FULL,
        "missing": frozenset(),
    }
    settings.update(overrides)
    return Entry(**settings)


ENTRIES = (
    an_entry(
        "CE-2019-0114",
        date(2019, 4, 11),
        184_500.0,
        held=frozenset({DocumentKind.ENTRY}),
        missing=frozenset(
            {DocumentKind.INVOICE, DocumentKind.PACKING_LIST, DocumentKind.TRANSPORT}
        ),
    ),
    an_entry(
        "CE-2020-0287",
        date(2020, 8, 3),
        61_200.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE}),
        missing=frozenset({DocumentKind.TRANSPORT}),
    ),
    an_entry(
        "CE-2021-0442",
        date(2021, 2, 19),
        246_800.0,
        held=frozenset(
            {
                DocumentKind.ENTRY,
                DocumentKind.INVOICE,
                DocumentKind.TRANSPORT,
                DocumentKind.ORIGIN,
            }
        ),
        missing=frozenset({DocumentKind.PACKING_LIST}),
    ),
    an_entry(
        "CE-2022-0611",
        date(2022, 7, 6),
        38_400.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}),
        missing=frozenset(),
    ),
    an_entry(
        "CE-2023-0098",
        date(2023, 1, 24),
        512_000.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}),
        missing=frozenset(),
    ),
    an_entry(
        "CE-2018-0233",
        date(2018, 5, 30),
        97_600.0,
        held=frozenset({DocumentKind.ENTRY}),
        missing=frozenset(
            {DocumentKind.INVOICE, DocumentKind.PACKING_LIST, DocumentKind.TRANSPORT}
        ),
    ),
    an_entry(
        "CE-2024-0155",
        date(2024, 3, 12),
        143_900.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}),
        missing=frozenset(),
    ),
    an_entry(
        "CE-2024-0402",
        date(2024, 9, 27),
        22_800.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}),
        missing=frozenset(),
    ),
    an_entry(
        "CE-2025-0071",
        date(2025, 2, 6),
        74_500.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}),
        missing=frozenset(),
        relied_on_ruling=True,
    ),
    an_entry(
        "CE-2025-0330",
        date(2025, 10, 14),
        31_200.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}),
        missing=frozenset(),
        closed=False,
    ),
    an_entry(
        "CE-2021-0192",
        date(2021, 11, 8),
        15_400.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}),
        missing=frozenset(),
    ),
    an_entry(
        "CE-2023-0555",
        date(2023, 5, 2),
        640_000.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.TRANSPORT}),
        missing=frozenset({DocumentKind.INVOICE}),
    ),
    an_entry(
        "CE-2024-0271",
        date(2024, 6, 17),
        128_500.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}),
        missing=frozenset({DocumentKind.PACKING_LIST}),
    ),
    an_entry(
        "CE-2024-0388",
        date(2024, 10, 9),
        46_200.0,
        held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE}),
        missing=frozenset({DocumentKind.TRANSPORT}),
    ),
)

POLICY = Policy(
    retention_days=1825,
    challenge_rate=0.10,
    reconstruction_cost_rate=0.05,
    penalty_rate=0.25,
    critical_value=1_000.0,
    high_value=250.0,
    medium_value=50.0,
    as_at=TODAY,
)


def main() -> int:
    """Print the book and the report on it."""
    book = Book(entries=ENTRIES, policy=POLICY)
    print(render_report(assess(book), POLICY))
    return 0


if __name__ == "__main__":
    sys.exit(main())
