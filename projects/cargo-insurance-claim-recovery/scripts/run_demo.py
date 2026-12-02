#!/usr/bin/env python3
"""The demo: a book of cargo insurance claims, and what to do about them.

Run it with no arguments.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cic.engine import assess  # noqa: E402
from cic.model import (  # noqa: E402
    Cause,
    Claim,
    Document,
    Evidence,
    LossKind,
    Policy,
    Status,
)
from cic.report import render_report  # noqa: E402

AS_AT = date(2026, 3, 31)

POLICY = Policy(
    as_at=AS_AT,
    filing_days=30,
    lead_days=14,
    remedy_cost=800.0,
    critical_value=100_000.0,
    high_value=25_000.0,
    medium_value=5_000.0,
    required_documents=(
        (
            LossKind.THEFT,
            (
                Document.INVOICE,
                Document.PACKING_LIST,
                Document.BILL_OF_LADING,
                Document.POLICE_REPORT,
            ),
        ),
        (
            LossKind.DAMAGE,
            (
                Document.INVOICE,
                Document.PACKING_LIST,
                Document.BILL_OF_LADING,
                Document.SURVEY_REPORT,
                Document.PHOTOGRAPHS,
            ),
        ),
        (
            LossKind.TEMPERATURE,
            (
                Document.INVOICE,
                Document.PACKING_LIST,
                Document.BILL_OF_LADING,
                Document.SURVEY_REPORT,
                Document.PHOTOGRAPHS,
            ),
        ),
    ),
    excluded_causes=(Cause.INADVERTENT_LOSS,),
)

CLAIMS = (
    Claim(
        reference="CLM-2026-0114",
        kind=LossKind.DAMAGE,
        cause=Cause.STORM,
        loss_on=date(2026, 2, 12),
        filed_on=date(2026, 2, 20),
        status=Status.FILED,
        goods_value=185_000.0,
        claimed_amount=185_000.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
            Document.SURVEY_REPORT,
            Document.PHOTOGRAPHS,
        ),
        evidence=Evidence.STRONG,
        note="containers damaged in a storm off Singapore",
    ),
    Claim(
        reference="CLM-2026-0121",
        kind=LossKind.THEFT,
        cause=Cause.THEFT,
        loss_on=date(2026, 2, 24),
        filed_on=date(2026, 3, 26),
        status=Status.FILED,
        goods_value=92_000.0,
        claimed_amount=92_000.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
            Document.POLICE_REPORT,
        ),
        evidence=Evidence.STRONG,
        note="pallet stolen in the port yard",
    ),
    Claim(
        reference="CLM-2026-0133",
        kind=LossKind.DAMAGE,
        cause=Cause.CARRIER_FAULT,
        loss_on=date(2026, 3, 5),
        goods_value=64_000.0,
        claimed_amount=64_000.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
        ),
        evidence=Evidence.WEAK,
        note="crushed by the carrier's own handling",
    ),
    Claim(
        reference="CLM-2026-0140",
        kind=LossKind.TEMPERATURE,
        cause=Cause.ACCIDENT,
        loss_on=date(2026, 3, 18),
        goods_value=38_500.0,
        claimed_amount=38_500.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
            Document.SURVEY_REPORT,
        ),
        evidence=Evidence.PARTIAL,
        note="reefer lost power for nine hours",
    ),
    Claim(
        reference="CLM-2026-0144",
        kind=LossKind.LOSS,
        cause=Cause.INADVERTENT_LOSS,
        loss_on=date(2026, 3, 20),
        goods_value=120_000.0,
        claimed_amount=120_000.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
        ),
        evidence=Evidence.STRONG,
        note="left on the trailer at the depot",
    ),
    Claim(
        reference="CLM-2026-0147",
        kind=LossKind.DAMAGE,
        cause=Cause.PACKING_ERROR,
        loss_on=date(2026, 3, 22),
        goods_value=44_000.0,
        claimed_amount=44_000.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
            Document.SURVEY_REPORT,
            Document.PHOTOGRAPHS,
        ),
        evidence=Evidence.STRONG,
        note="cartons crushed because they were stacked wrong",
    ),
    Claim(
        reference="CLM-2025-0987",
        kind=LossKind.DAMAGE,
        cause=Cause.STORM,
        loss_on=date(2025, 12, 2),
        filed_on=date(2026, 1, 14),
        paid_on=date(2026, 2, 8),
        status=Status.PAID,
        goods_value=210_000.0,
        claimed_amount=210_000.0,
        paid_amount=198_500.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
            Document.SURVEY_REPORT,
            Document.PHOTOGRAPHS,
        ),
        evidence=Evidence.STRONG,
        note="storm damage, settled",
    ),
    Claim(
        reference="CLM-2026-0151",
        kind=LossKind.DELAY,
        cause=Cause.DELAY_IN_TRANSIT,
        loss_on=date(2026, 3, 26),
        goods_value=18_000.0,
        claimed_amount=18_000.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
        ),
        evidence=Evidence.NONE,
        note="delivery missed the contract date",
    ),
    Claim(
        reference="CLM-2026-0155",
        kind=LossKind.DAMAGE,
        cause=Cause.STORM,
        loss_on=date(2026, 1, 20),
        filed_on=date(2026, 3, 5),
        status=Status.FILED,
        goods_value=72_000.0,
        claimed_amount=72_000.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
            Document.SURVEY_REPORT,
            Document.PHOTOGRAPHS,
        ),
        evidence=Evidence.STRONG,
        note="storm damage, but the claim went in late",
    ),
    Claim(
        reference="CLM-2026-0158",
        kind=LossKind.THEFT,
        cause=Cause.THEFT,
        loss_on=date(2026, 2, 28),
        filed_on=date(2026, 3, 10),
        status=Status.FILED,
        goods_value=26_000.0,
        claimed_amount=26_000.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
        ),
        evidence=Evidence.WEAK,
        note="theft reported, but the police report has not come through",
    ),
    Claim(
        reference="CLM-2026-0162",
        kind=LossKind.DAMAGE,
        cause=Cause.CARRIER_FAULT,
        loss_on=date(2026, 3, 2),
        filed_on=date(2026, 3, 12),
        status=Status.DECLINED,
        goods_value=41_000.0,
        claimed_amount=41_000.0,
        documents=(
            Document.INVOICE,
            Document.PACKING_LIST,
            Document.BILL_OF_LADING,
            Document.SURVEY_REPORT,
            Document.PHOTOGRAPHS,
        ),
        evidence=Evidence.STRONG,
        note="the insurer declined it",
    ),
)


def main() -> int:
    """Print the report."""
    assessments = assess(CLAIMS, POLICY)
    print(render_report(assessments, POLICY))
    return 0


if __name__ == "__main__":
    sys.exit(main())
