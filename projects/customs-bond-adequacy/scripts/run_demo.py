#!/usr/bin/env python3
"""Run the customs bond adequacy tool on a book and print the report."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cbd.engine import assess  # noqa: E402
from cbd.model import (  # noqa: E402
    Book,
    Bond,
    BondType,
    Facility,
    FacilityKind,
    Policy,
    StockLine,
)
from cbd.report import render_report  # noqa: E402

AS_AT = date(2026, 3, 31)


def build_book() -> Book:
    """A book of eight facilities, covering every way it can go."""
    return Book(
        facilities=(
            Facility(
                facility_id="BW-001",
                name="Melbourne Road Bonded Warehouse",
                kind=FacilityKind.BONDED_WAREHOUSE,
                stock=(
                    StockLine(
                        reference="INV-8801",
                        description="Kitchen cabinets, oak veneer",
                        duty_value=180_000.0,
                        duty_rate=0.05,
                        quantity=120,
                    ),
                    StockLine(
                        reference="INV-8802",
                        description="Cabinet hardware, brass",
                        duty_value=40_000.0,
                        duty_rate=0.05,
                        quantity=900,
                    ),
                ),
                bond=Bond(
                    bond_number="BND-2026-0117",
                    face_value=250_000.0,
                    expires_on=date(2027, 1, 31),
                    bond_type=BondType.CONTINUOUS,
                ),
                granted_on=date(2024, 2, 1),
            ),
            Facility(
                facility_id="FTZ-002",
                name="Wodonga Free Trade Zone",
                kind=FacilityKind.FOREIGN_TRADE_ZONE,
                stock=(
                    StockLine(
                        reference="INV-4410",
                        description="Solar panels, 450W mono",
                        duty_value=1_100_000.0,
                        duty_rate=0.05,
                        quantity=2_400,
                    ),
                ),
                bond=Bond(
                    bond_number="BND-2026-0204",
                    face_value=60_000.0,
                    expires_on=date(2027, 6, 30),
                    bond_type=BondType.CONTINUOUS,
                ),
                granted_on=date(2023, 7, 12),
            ),
            Facility(
                facility_id="DD-003",
                name="Altona Duty Deferral Store",
                kind=FacilityKind.DUTY_DEFERRAL,
                stock=(
                    StockLine(
                        reference="INV-2001",
                        description="Cotton shirting, woven",
                        duty_value=900_000.0,
                        duty_rate=0.10,
                        quantity=600,
                    ),
                ),
                bond=Bond(
                    bond_number="BND-2026-0311",
                    face_value=105_000.0,
                    expires_on=date(2027, 3, 31),
                    bond_type=BondType.CONTINUOUS,
                ),
                granted_on=date(2025, 1, 20),
            ),
            Facility(
                facility_id="BW-004",
                name="Albion Street Bonded Warehouse",
                kind=FacilityKind.BONDED_WAREHOUSE,
                stock=(
                    StockLine(
                        reference="INV-9012",
                        description="Ceramic tableware, glazed",
                        duty_value=55_000.0,
                        duty_rate=0.05,
                        quantity=3_100,
                    ),
                ),
                bond=Bond(
                    bond_number="BND-2025-0408",
                    face_value=60_000.0,
                    expires_on=date(2026, 3, 15),
                    bond_type=BondType.CONTINUOUS,
                ),
                granted_on=date(2024, 3, 15),
            ),
            Facility(
                facility_id="FTZ-005",
                name="Tullamarine Foreign Trade Zone",
                kind=FacilityKind.FOREIGN_TRADE_ZONE,
                stock=(
                    StockLine(
                        reference="INV-7710",
                        description="Espresso machines, commercial",
                        duty_value=260_000.0,
                        duty_rate=0.05,
                        quantity=380,
                    ),
                ),
                bond=Bond(
                    bond_number="BND-2026-0522",
                    face_value=300_000.0,
                    expires_on=date(2026, 5, 20),
                    bond_type=BondType.CONTINUOUS,
                    renewal_notice_days=60,
                ),
                granted_on=date(2025, 5, 20),
            ),
            Facility(
                facility_id="DD-006",
                name="Dandenong Duty Deferral Store",
                kind=FacilityKind.DUTY_DEFERRAL,
                stock=(
                    StockLine(
                        reference="INV-3320",
                        description="Work gloves, nitrile coated",
                        duty_value=18_000.0,
                        duty_rate=0.05,
                        quantity=5_000,
                    ),
                ),
                bond=None,
                granted_on=date(2026, 1, 5),
            ),
            Facility(
                facility_id="FTZ-007",
                name="Wodonga South Foreign Trade Zone",
                kind=FacilityKind.FOREIGN_TRADE_ZONE,
                stock=(
                    StockLine(
                        reference="INV-5150",
                        description="Lithium battery packs, 48V",
                        duty_value=12_000_000.0,
                        duty_rate=0.05,
                        quantity=800,
                    ),
                ),
                bond=Bond(
                    bond_number="BND-2026-0633",
                    face_value=180_000.0,
                    expires_on=date(2027, 9, 30),
                    bond_type=BondType.CONTINUOUS,
                ),
                granted_on=date(2026, 1, 8),
            ),
            Facility(
                facility_id="BW-008",
                name="Laverton North Bonded Warehouse",
                kind=FacilityKind.BONDED_WAREHOUSE,
                stock=(
                    StockLine(
                        reference="INV-6600",
                        description="Medical devices, sterile",
                        duty_value=2_000_000.0,
                        duty_rate=0.05,
                        quantity=400,
                    ),
                ),
                bond=Bond(
                    bond_number="BND-2025-0711",
                    face_value=150_000.0,
                    expires_on=date(2026, 4, 20),
                    bond_type=BondType.CONTINUOUS,
                    renewal_notice_days=90,
                ),
                granted_on=date(2024, 4, 20),
            ),
        ),
        policy=Policy(as_at=AS_AT),
    )


def main() -> int:
    """Print the report for the demo book."""
    book = build_book()
    assessments = assess(book)
    print(render_report(assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
