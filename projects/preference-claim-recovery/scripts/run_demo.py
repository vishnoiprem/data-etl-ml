#!/usr/bin/env python3
"""A worked example of preference claim recovery.

Run it and read the output. The output is the point.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pcr import (  # noqa: E402
    Agreement,
    ClaimKind,
    Policy,
    Qualification,
    Shipment,
    assess,
    render_book,
    render_report,
)

EVFTA = Agreement(
    agreement_id="EVFTA",
    description="the free trade agreement between the EU and Vietnam",
    standard_rate=0.08,
    preferential_rate=0.00,
    expires_on=date(2030, 12, 31),
    effective_from=date(2020, 8, 1),
)

ATIGA = Agreement(
    agreement_id="ATIGA",
    description="the free trade agreement between ASEAN and Australia",
    standard_rate=0.05,
    preferential_rate=0.00,
    expires_on=date(2029, 12, 31),
)

PHASED = Agreement(
    agreement_id="PHASED",
    description="an agreement whose preference is phased down",
    standard_rate=0.08,
    preferential_rate=0.04,
    expires_on=date(2030, 12, 31),
    effective_from=date(2020, 1, 1),
)

POLICY = Policy(
    default_standard_rate=0.05,
    minimum_recovery_value=1_000.0,
    recovery_cost=500.0,
    recovery_rate=0.80,
    critical_recovery_value=10_000.0,
    high_recovery_value=5_000.0,
    medium_recovery_value=2_000.0,
)


def main() -> None:
    """Assess a book of shipments and print it."""
    shipments = (
        Shipment(
            shipment_id="PCR-1",
            description="frozen concentrated orange juice",
            tariff_code="2009.12",
            origin="Vietnam",
            value=120_000.0,
            duty_paid=9_600.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(
                qualifies=True,
                reason="meets the value tolerance in the agreement",
                established_on=date(2026, 3, 1),
            ),
            agreement=EVFTA,
            declared_on=date(2026, 3, 14),
        ),
        Shipment(
            shipment_id="PCR-2",
            description="stainless steel butt weld fittings",
            tariff_code="7307.29",
            origin="Vietnam",
            value=60_000.0,
            duty_paid=4_800.0,
            claim_kind=ClaimKind.CLAIMED_REFUSED,
            qualification=Qualification(
                qualifies=True,
                reason="meets the tariff change rule",
                established_on=date(2026, 2, 1),
            ),
            agreement=EVFTA,
            declared_on=date(2026, 2, 20),
        ),
        Shipment(
            shipment_id="PCR-3",
            description="woven polyester filtration cloth",
            tariff_code="5602.11",
            origin="Vietnam",
            value=30_000.0,
            duty_paid=2_400.0,
            claim_kind=ClaimKind.CLAIMED_ALLOWED,
            qualification=Qualification(
                qualifies=True,
                reason="wholly obtained",
                established_on=date(2026, 1, 1),
            ),
            agreement=EVFTA,
            declared_on=date(2026, 1, 15),
        ),
        Shipment(
            shipment_id="PCR-4",
            description="aluminium sheet coils",
            tariff_code="7606.11",
            origin="Vietnam",
            value=45_000.0,
            duty_paid=3_600.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(
                qualifies=False,
                reason="the goods were shipped through Malaysia, so direct transport fails",
                established_on=date(2026, 1, 1),
            ),
            agreement=EVFTA,
            declared_on=date(2026, 1, 15),
        ),
        Shipment(
            shipment_id="PCR-5",
            description="frozen shrimps",
            tariff_code="0306.17",
            origin="Vietnam",
            value=18_000.0,
            duty_paid=1_440.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(
                qualifies=True,
                reason="meets the value tolerance in the agreement",
                established_on=date(2026, 4, 1),
            ),
            agreement=EVFTA,
            declared_on=date(2026, 3, 14),
        ),
        Shipment(
            shipment_id="PCR-6",
            description="aluminium sheet coils",
            tariff_code="7606.11",
            origin="Thailand",
            value=200_000.0,
            duty_paid=16_000.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(
                qualifies=True,
                reason="wholly obtained in Thailand",
                established_on=date(2026, 1, 1),
            ),
            agreement=ATIGA,
            declared_on=date(2026, 1, 15),
        ),
        Shipment(
            shipment_id="PCR-7",
            description="a shipment with no agreement at all",
            tariff_code="3926.90",
            origin="China",
            value=12_000.0,
            duty_paid=1_200.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(qualifies=False, reason="no preference available"),
            agreement=None,
            declared_on=date(2026, 1, 15),
        ),
        Shipment(
            shipment_id="PCR-8",
            description="t-shirts knitted of cotton",
            tariff_code="6109.10",
            origin="Vietnam",
            value=9_000.0,
            duty_paid=720.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(
                qualifies=True,
                reason="meets the value tolerance in the agreement",
                established_on=date(2026, 1, 1),
            ),
            agreement=EVFTA,
            declared_on=date(2026, 1, 15),
        ),
        Shipment(
            shipment_id="PCR-9",
            description="leather bags",
            tariff_code="4202.11",
            origin="Vietnam",
            value=25_000.0,
            duty_paid=2_000.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(
                qualifies=True,
                reason="meets the value tolerance in the agreement",
                established_on=date(2026, 1, 1),
            ),
            agreement=EVFTA,
            declared_on=date(2026, 1, 15),
            note="a recovery has already been asked for on this one",
            claim_submitted=True,
        ),
        Shipment(
            shipment_id="PCR-10",
            description="rubber tyres",
            tariff_code="4011.20",
            origin="Vietnam",
            value=80_000.0,
            duty_paid=9_600.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(
                qualifies=True,
                reason="meets the value tolerance in the agreement",
                established_on=date(2026, 1, 1),
            ),
            agreement=EVFTA,
            declared_on=date(2026, 1, 15),
            note="duty was paid at twelve per cent, not the eight per cent the bill called for",
        ),
        Shipment(
            shipment_id="PCR-11",
            description="ceramic tableware",
            tariff_code="6912.00",
            origin="Vietnam",
            value=40_000.0,
            duty_paid=1_600.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(
                qualifies=True,
                reason="meets the value tolerance in the agreement",
                established_on=date(2026, 1, 1),
            ),
            agreement=EVFTA,
            declared_on=date(2026, 1, 15),
            note="only part of the duty was paid on the declaration",
        ),
        Shipment(
            shipment_id="PCR-12",
            description="office furniture",
            tariff_code="9403.60",
            origin="Vietnam",
            value=150_000.0,
            duty_paid=12_000.0,
            claim_kind=ClaimKind.NOT_CLAIMED,
            qualification=Qualification(
                qualifies=True,
                reason="meets the value tolerance in the agreement",
                established_on=date(2026, 1, 1),
            ),
            agreement=PHASED,
            declared_on=date(2026, 1, 15),
            note="the preference on this agreement is phased down to four per cent",
        ),
    )

    recoveries = assess(shipments, POLICY)
    print(render_book(recoveries))
    print()
    print(render_report(recoveries))


if __name__ == "__main__":
    main()
