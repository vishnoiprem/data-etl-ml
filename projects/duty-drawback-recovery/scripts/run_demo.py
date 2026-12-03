#!/usr/bin/env python3
"""The demo: a book of exports, and what is worth drawing back.

Every status the tool can report appears in this book, along with the
cases that make the numbers hard: an export that used only part of an
import, two exports drawing back the same import, an export with no
import behind it, an import on which no duty was paid, a claim filed
too late, and a refusal that has been appealed.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from ddr import (  # noqa: E402
    Claim,
    DrawbackBasis,
    Export,
    Import,
    Policy,
    assess,
    render_book,
    render_exposures,
)


def build_exports() -> tuple[Export, ...]:
    """The book of exports."""
    textiles = Import(
        description="cotton fabric, greige",
        tariff_code="5208.32",
        origin="India",
        value=50_000.0,
        duty_paid=5_000.0,
        imported_on=date(2025, 1, 15),
    )
    electronics = Import(
        description="circuit boards, unpopulated",
        tariff_code="8534.00",
        origin="Taiwan",
        value=200_000.0,
        duty_paid=16_000.0,
        imported_on=date(2025, 2, 3),
    )
    machinery = Import(
        description="industrial press, 200 tonne",
        tariff_code="8462.30",
        origin="Germany",
        value=300_000.0,
        duty_paid=21_000.0,
        imported_on=date(2025, 3, 20),
    )
    packaging = Import(
        description="aluminium cans",
        tariff_code="7612.10",
        origin="Malaysia",
        value=80_000.0,
        duty_paid=8_000.0,
        imported_on=date(2025, 4, 1),
    )
    chemicals = Import(
        description="isopropyl alcohol, 99.8%",
        tariff_code="2905.11",
        origin="Germany",
        value=40_000.0,
        duty_paid=4_400.0,
        imported_on=date(2025, 5, 10),
    )
    recycled = Import(
        description="recycled aluminium ingot",
        tariff_code="7601.10",
        origin="Indonesia",
        value=120_000.0,
        duty_paid=0.0,
        imported_on=date(2025, 6, 5),
    )
    bearings = Import(
        description="tapered roller bearings",
        tariff_code="8482.10",
        origin="Japan",
        value=90_000.0,
        duty_paid=6_300.0,
        imported_on=date(2025, 7, 8),
    )

    return (
        Export(
            export_id="DDR-1",
            description="cotton shirts, 4,000 units",
            destination="United States",
            value=180_000.0,
            basis=DrawbackBasis.UNUSED_MERCHANDISE,
            source_import=textiles,
            share_used=0.4,
            exported_on=date(2025, 3, 1),
        ),
        Export(
            export_id="DDR-2",
            description="assembled control boards",
            destination="Germany",
            value=420_000.0,
            basis=DrawbackBasis.MANUFACTURING,
            source_import=electronics,
            share_used=1.0,
            exported_on=date(2025, 4, 10),
        ),
        Export(
            export_id="DDR-3",
            description="stamped steel brackets",
            destination="Vietnam",
            value=95_000.0,
            basis=DrawbackBasis.MANUFACTURING,
            source_import=machinery,
            share_used=0.25,
            exported_on=date(2025, 6, 2),
        ),
        Export(
            export_id="DDR-4",
            description="filled beverage cans",
            destination="Philippines",
            value=64_000.0,
            basis=DrawbackBasis.UNUSED_MERCHANDISE,
            source_import=packaging,
            share_used=1.0,
            exported_on=date(2025, 7, 18),
        ),
        Export(
            export_id="DDR-5",
            description="hand sanitiser, 12,000 bottles",
            destination="Singapore",
            value=72_000.0,
            basis=DrawbackBasis.SUBSTITUTION,
            source_import=chemicals,
            share_used=1.0,
            exported_on=date(2025, 8, 22),
        ),
        Export(
            export_id="DDR-6",
            description="remelted aluminium billet",
            destination="Vietnam",
            value=118_000.0,
            basis=DrawbackBasis.MANUFACTURING,
            source_import=recycled,
            share_used=1.0,
            exported_on=date(2025, 9, 12),
        ),
        Export(
            export_id="DDR-7",
            description="household furniture, flat packed",
            destination="United Kingdom",
            value=210_000.0,
            basis=DrawbackBasis.UNUSED_MERCHANDISE,
            source_import=None,
            share_used=1.0,
            exported_on=date(2025, 10, 4),
        ),
        Export(
            export_id="DDR-8",
            description="gearbox housings, cast iron",
            destination="Poland",
            value=140_000.0,
            basis=DrawbackBasis.MANUFACTURING,
            source_import=bearings,
            share_used=1.0,
            exported_on=date(2025, 11, 20),
        ),
        Export(
            export_id="DDR-9",
            description="cotton shirts, 6,000 units",
            destination="Canada",
            value=270_000.0,
            basis=DrawbackBasis.UNUSED_MERCHANDISE,
            source_import=textiles,
            share_used=0.9,
            exported_on=date(2024, 11, 30),
        ),
    )


def build_claims() -> dict[str, Claim]:
    """The claims that have been filed."""
    return {
        "DDR-2": Claim(
            filed_on=date(2025, 5, 2),
            allowed=True,
        ),
        "DDR-4": Claim(
            filed_on=date(2025, 8, 1),
            allowed=False,
            refusal_reason="the export entry did not reference the import entry",
        ),
        "DDR-5": Claim(
            filed_on=date(2025, 9, 30),
            allowed=False,
            refusal_reason="the substituted input was not recorded at import",
            appealed=True,
        ),
        "DDR-8": Claim(
            filed_on=date(2026, 3, 15),
            allowed=False,
            refusal_reason="the export entry was not linked to the import entry",
        ),
    }


def build_policy() -> Policy:
    """The business's own assumptions."""
    return Policy(
        as_at=date(2025, 12, 1),
        unused_merchandise_rate=0.99,
        manufacturing_rate=1.0,
        claim_window_days=365,
        minimum_recovery_value=1_000.0,
        recovery_cost=500.0,
        recovery_rate=0.80,
        critical_recovery_value=10_000.0,
        high_recovery_value=5_000.0,
        medium_recovery_value=2_000.0,
    )


def main() -> int:
    """Run the demo."""
    exports = build_exports()
    claims = build_claims()
    policy = build_policy()

    recoveries = assess(exports, policy, claims)

    print(render_book(recoveries))
    print()
    print("THE EXPORTS")
    print()
    print(render_exposures(recoveries))
    return 0


if __name__ == "__main__":
    sys.exit(main())
