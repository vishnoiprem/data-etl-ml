#!/usr/bin/env python3
"""The demo.

One marketplace settlement period and the report on the money that did
not add up. The README quotes this output word for word.

The clock is pinned to a fixed date and never read from the system: a
demo that changes with the day it is run is a demo nobody can quote.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from msc import (  # noqa: E402
    Book,
    LineKind,
    Order,
    OrderStatus,
    Policy,
    Seller,
    SettlementLine,
    TierReassessment,
    assess,
    render_report,
)

#: The marketplace reviews its settlement book as at this date.
AS_AT = date(2025, 12, 1)

#: The settlement period under review.
PERIOD = "2025-11"


def build_book() -> Book:
    """The marketplace's settlement book for the period."""
    policy = Policy(
        commission_tiers=(
            (0.0, 0.15),
            (10_000.0, 0.12),
            (25_000.0, 0.09),
        ),
        tier_reassessment=TierReassessment.PERIOD_END,
        payout_delay_days=7,
        late_payout_grace_days=2,
        late_payout_fee_pct=0.005,
        processing_fee_pct=0.03,
        processing_fee_flat=0.30,
        dispute_window_days=30,
        evidence_pack_cost=35.0,
        clawback_cost=60.0,
        smallest_clawback_worth_raising=25.0,
        critical_value=500.0,
        high_value=200.0,
        medium_value=75.0,
        as_at=AS_AT,
    )

    sellers = (
        Seller(
            seller_id="SLR-001",
            name="Halden Wools",
            stated_tier="standard",
            joined_on=date(2021, 3, 4),
            payout_method="bank_transfer",
            relationship_notes="Long-standing seller, pays on time.",
        ),
        Seller(
            seller_id="SLR-002",
            name="Copperfield Press",
            stated_tier="standard",
            joined_on=date(2022, 9, 12),
            payout_method="bank_transfer",
            relationship_notes="Grew fast in the period.",
        ),
        Seller(
            seller_id="SLR-003",
            name="Ivy Rope Studio",
            stated_tier="standard",
            joined_on=date(2023, 1, 20),
            payout_method="paypal",
            relationship_notes="Small seller, occasional queries.",
        ),
        Seller(
            seller_id="SLR-004",
            name="Saltmarsh Ceramics",
            stated_tier="standard",
            joined_on=date(2020, 6, 1),
            payout_method="bank_transfer",
            relationship_notes="Has queried the last settlement.",
            has_open_dispute=True,
        ),
        Seller(
            seller_id="SLR-005",
            name="Winterfold Leather",
            stated_tier="standard",
            joined_on=date(2024, 5, 9),
            payout_method="bank_transfer",
            relationship_notes="Refund was already credited last period.",
            refund_already_credited=True,
        ),
        Seller(
            seller_id="SLR-006",
            name="Pellworth Bindings",
            stated_tier="standard",
            joined_on=date(2023, 8, 2),
            payout_method="bank_transfer",
            relationship_notes="Quiet seller.",
        ),
        Seller(
            seller_id="SLR-007",
            name="Tarnbrook Weaving",
            stated_tier="standard",
            joined_on=date(2022, 2, 14),
            payout_method="bank_transfer",
            relationship_notes="Exactly on the band floor this period.",
        ),
    )

    orders = (
        # A plain, correct commission. Nothing wrong with it at all.
        Order(
            order_id="ORD-1001",
            seller_id="SLR-001",
            buyer_id="BYR-501",
            order_date=date(2025, 11, 3),
            gross_amount=320.00,
            status=OrderStatus.SETTLED,
        ),
        # Copperfield's two big orders. Together with nothing else they
        # put the seller's settled revenue at 11,600, which is the 12%
        # band. The platform charged 9%, because it counted a refunded
        # order towards the band as well.
        Order(
            order_id="ORD-1002",
            seller_id="SLR-002",
            buyer_id="BYR-502",
            order_date=date(2025, 11, 4),
            gross_amount=6_400.00,
            status=OrderStatus.SETTLED,
        ),
        Order(
            order_id="ORD-1003",
            seller_id="SLR-002",
            buyer_id="BYR-503",
            order_date=date(2025, 11, 6),
            gross_amount=5_200.00,
            status=OrderStatus.SETTLED,
        ),
        # The refunded order that must NOT be in the band. With it the
        # seller's revenue looks like 31,600 and the 9% band, and the
        # platform under-charged commission on every other order.
        Order(
            order_id="ORD-1004",
            seller_id="SLR-002",
            buyer_id="BYR-504",
            order_date=date(2025, 11, 7),
            gross_amount=20_000.00,
            status=OrderStatus.REFUNDED,
            refunded_amount=20_000.00,
        ),
        # A part-refunded order. The commission has to be net of the
        # refund, not charged on the gross.
        Order(
            order_id="ORD-1005",
            seller_id="SLR-001",
            buyer_id="BYR-505",
            order_date=date(2025, 11, 8),
            gross_amount=500.00,
            status=OrderStatus.PARTIALLY_REFUNDED,
            refunded_amount=200.00,
        ),
        # A clean order on the small seller. The right commission, the
        # right fee, and nothing wrong anywhere.
        Order(
            order_id="ORD-1006",
            seller_id="SLR-003",
            buyer_id="BYR-506",
            order_date=date(2025, 11, 9),
            gross_amount=240.00,
            status=OrderStatus.SETTLED,
        ),
        # A refunded order with a processing fee and a correct clawback.
        Order(
            order_id="ORD-1007",
            seller_id="SLR-003",
            buyer_id="BYR-507",
            order_date=date(2025, 11, 10),
            gross_amount=180.00,
            status=OrderStatus.REFUNDED,
            refunded_amount=180.00,
        ),
        # A refunded order with NO processing fee. There is nothing to
        # claw back, so nothing may be clawed back.
        Order(
            order_id="ORD-1008",
            seller_id="SLR-001",
            buyer_id="BYR-508",
            order_date=date(2025, 11, 11),
            gross_amount=150.00,
            status=OrderStatus.REFUNDED,
            refunded_amount=150.00,
        ),
        # The seller who has already had the refund credited. A clawback
        # here would take the money back twice.
        Order(
            order_id="ORD-1009",
            seller_id="SLR-005",
            buyer_id="BYR-509",
            order_date=date(2025, 11, 12),
            gross_amount=260.00,
            status=OrderStatus.REFUNDED,
            refunded_amount=260.00,
        ),
        # A payout the platform held, so it was late for the platform's
        # own reasons. No late-payout fee may be charged.
        Order(
            order_id="ORD-1010",
            seller_id="SLR-003",
            buyer_id="BYR-510",
            order_date=date(2025, 11, 13),
            gross_amount=150.00,
            status=OrderStatus.SETTLED,
            platform_hold=True,
            hold_reason="a fraud review the platform opened",
        ),
        # A plain late payout. The fee applies and was never charged.
        Order(
            order_id="ORD-1011",
            seller_id="SLR-001",
            buyer_id="BYR-511",
            order_date=date(2025, 11, 3),
            gross_amount=300.00,
            status=OrderStatus.SETTLED,
        ),
        # A disputed order. Anything against this seller is settled
        # with evidence, not with a clawback.
        Order(
            order_id="ORD-1012",
            seller_id="SLR-004",
            buyer_id="BYR-512",
            order_date=date(2025, 11, 14),
            gross_amount=800.00,
            status=OrderStatus.DISPUTED,
        ),
        # A late payout on the disputed seller. The fee is owed but the
        # seller is already disputing, so it is settled with evidence.
        Order(
            order_id="ORD-1013",
            seller_id="SLR-004",
            buyer_id="BYR-513",
            order_date=date(2025, 11, 3),
            gross_amount=400.00,
            status=OrderStatus.SETTLED,
        ),
        # A settled order the platform never charged commission on. The
        # commission is big enough to be worth a clawback.
        Order(
            order_id="ORD-1014",
            seller_id="SLR-006",
            buyer_id="BYR-514",
            order_date=date(2025, 11, 15),
            gross_amount=2_600.00,
            status=OrderStatus.SETTLED,
        ),
        # A seller whose settled revenue lands exactly on the 10,000
        # band floor. The band is inclusive, so this seller is on the
        # 12% rate, not the 15% one.
        Order(
            order_id="ORD-1018",
            seller_id="SLR-007",
            buyer_id="BYR-518",
            order_date=date(2025, 11, 18),
            gross_amount=10_000.00,
            status=OrderStatus.SETTLED,
        ),
        # A late payout so old the dispute window has shut. The fee was
        # earned and cannot be clawed back.
        Order(
            order_id="ORD-1015",
            seller_id="SLR-006",
            buyer_id="BYR-515",
            order_date=date(2025, 10, 1),
            gross_amount=600.00,
            status=OrderStatus.SETTLED,
        ),
        # A refunded order with a processing fee and no clawback at
        # all. The platform kept the fee on a sale it gave back.
        Order(
            order_id="ORD-1016",
            seller_id="SLR-002",
            buyer_id="BYR-516",
            order_date=date(2025, 11, 16),
            gross_amount=900.00,
            status=OrderStatus.REFUNDED,
            refunded_amount=900.00,
        ),
        # A settled order with a small commission the platform never
        # charged. Worth a clawback on paper, but the clawback costs
        # more than the leak, so it is left alone.
        Order(
            order_id="ORD-1017",
            seller_id="SLR-006",
            buyer_id="BYR-517",
            order_date=date(2025, 11, 17),
            gross_amount=250.00,
            status=OrderStatus.SETTLED,
        ),
        # A cancelled order. The sale never happened at all, so this is
        # not a refund -- there is nothing to give back, because nothing
        # was ever taken. The platform charged a processing fee on it
        # anyway, and kept it.
        Order(
            order_id="ORD-1019",
            seller_id="SLR-001",
            buyer_id="BYR-519",
            order_date=date(2025, 11, 19),
            gross_amount=3_600.00,
            status=OrderStatus.CANCELLED,
        ),
        # A very old order from a period that closed in September. It
        # must not appear in this period's report.
        Order(
            order_id="ORD-0901",
            seller_id="SLR-001",
            buyer_id="BYR-590",
            order_date=date(2025, 9, 2),
            gross_amount=900.00,
            status=OrderStatus.SETTLED,
            period="2025-09",
        ),
    )

    lines = (
        # The plain, correct commission on ORD-1001.
        SettlementLine(
            line_id="SL-0001",
            kind=LineKind.COMMISSION,
            seller_id="SLR-001",
            amount=48.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1001",
            tier_applied=0.15,
            commission_base=320.00,
        ),
        # Copperfield's two commissions, charged at 9% when the seller's
        # settled revenue of 11,600 puts them on 12%. Both are
        # under-charged, and together they are the big one.
        SettlementLine(
            line_id="SL-0002",
            kind=LineKind.COMMISSION,
            seller_id="SLR-002",
            amount=576.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1002",
            tier_applied=0.09,
            commission_base=6_400.00,
        ),
        SettlementLine(
            line_id="SL-0003",
            kind=LineKind.COMMISSION,
            seller_id="SLR-002",
            amount=468.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1003",
            tier_applied=0.09,
            commission_base=5_200.00,
        ),
        # The commission charged on the refunded order. The order settled
        # for nothing, so no commission was due on it at all.
        SettlementLine(
            line_id="SL-0004",
            kind=LineKind.COMMISSION,
            seller_id="SLR-002",
            amount=1_800.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1004",
            tier_applied=0.09,
            commission_base=20_000.00,
        ),
        # The part-refunded order. The commission was charged on the
        # gross of 500 rather than the net of 300.
        SettlementLine(
            line_id="SL-0005",
            kind=LineKind.COMMISSION,
            seller_id="SLR-001",
            amount=75.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1005",
            tier_applied=0.15,
            commission_base=500.00,
        ),
        # The clean commission on the small seller.
        SettlementLine(
            line_id="SL-0006",
            kind=LineKind.COMMISSION,
            seller_id="SLR-003",
            amount=36.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1006",
            tier_applied=0.15,
            commission_base=240.00,
        ),
        # The processing fee on the fully refunded order. The platform
        # kept it on a sale it gave back.
        SettlementLine(
            line_id="SL-0007",
            kind=LineKind.PROCESSING_FEE,
            seller_id="SLR-003",
            amount=5.70,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1007",
            fee_basis=180.00,
        ),
        # ...and the clawback that goes with it. This one is correct: the
        # platform did take a fee, so it may claw it back.
        SettlementLine(
            line_id="SL-0008",
            kind=LineKind.REFUND_CLAWBACK,
            seller_id="SLR-003",
            amount=5.70,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1007",
        ),
        # The refunded order with no processing fee. There is nothing to
        # claw back, so nothing is clawed back.
        # A processing fee charged on the gross of the part-refunded
        # order rather than the net.
        SettlementLine(
            line_id="SL-0009",
            kind=LineKind.PROCESSING_FEE,
            seller_id="SLR-001",
            amount=15.30,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1005",
            fee_basis=500.00,
        ),
        # The same processing fee charged twice on one order. The second
        # charge is money taken twice, and it is reversed for nothing.
        SettlementLine(
            line_id="SL-0010",
            kind=LineKind.PROCESSING_FEE,
            seller_id="SLR-003",
            amount=7.50,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1006",
            fee_basis=240.00,
        ),
        SettlementLine(
            line_id="SL-0011",
            kind=LineKind.PROCESSING_FEE,
            seller_id="SLR-003",
            amount=7.50,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1006",
            fee_basis=240.00,
        ),
        # The processing fee on the refunded order of the seller who has
        # already been credited the refund.
        SettlementLine(
            line_id="SL-0012",
            kind=LineKind.PROCESSING_FEE,
            seller_id="SLR-005",
            amount=8.10,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1009",
            fee_basis=260.00,
        ),
        # The payout the platform held. It was late, but for the
        # platform's own reasons, so no fee may be charged. The platform
        # charged one anyway.
        SettlementLine(
            line_id="SL-0013",
            kind=LineKind.SELLER_PAYOUT,
            seller_id="SLR-003",
            amount=-141.30,
            posted_on=date(2025, 11, 25),
            period=PERIOD,
            order_id="ORD-1010",
            days_late=8,
        ),
        SettlementLine(
            line_id="SL-0014",
            kind=LineKind.LATE_PAYOUT_FEE,
            seller_id="SLR-003",
            amount=4.20,
            posted_on=date(2025, 11, 25),
            period=PERIOD,
            order_id="ORD-1010",
            fee_days=8,
        ),
        # The plain late payout. The fee applies and was never charged.
        SettlementLine(
            line_id="SL-0015",
            kind=LineKind.SELLER_PAYOUT,
            seller_id="SLR-001",
            amount=-252.00,
            posted_on=date(2025, 11, 22),
            period=PERIOD,
            order_id="ORD-1011",
            days_late=12,
        ),
        # The commission on the disputed order. The seller's settled
        # revenue is 1,200, so 15% was right and nothing is wrong with
        # the charge itself.
        SettlementLine(
            line_id="SL-0016",
            kind=LineKind.COMMISSION,
            seller_id="SLR-004",
            amount=120.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1012",
            tier_applied=0.15,
            commission_base=800.00,
        ),
        # The commission on the disputed seller's late payout. Rightly
        # charged, so it is not a leak -- but the late fee below is.
        SettlementLine(
            line_id="SL-0017",
            kind=LineKind.COMMISSION,
            seller_id="SLR-004",
            amount=60.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1013",
            tier_applied=0.15,
            commission_base=400.00,
        ),
        # The late payout on the disputed seller. The fee is owed.
        SettlementLine(
            line_id="SL-0018",
            kind=LineKind.SELLER_PAYOUT,
            seller_id="SLR-004",
            amount=-336.00,
            posted_on=date(2025, 11, 24),
            period=PERIOD,
            order_id="ORD-1013",
            days_late=14,
        ),
        # The commission on the held payout. Rightly charged.
        SettlementLine(
            line_id="SL-0019",
            kind=LineKind.COMMISSION,
            seller_id="SLR-003",
            amount=22.50,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1010",
            tier_applied=0.15,
            commission_base=150.00,
        ),
        # The commission on the plain late payout. Rightly charged.
        SettlementLine(
            line_id="SL-0020",
            kind=LineKind.COMMISSION,
            seller_id="SLR-001",
            amount=45.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1011",
            tier_applied=0.15,
            commission_base=300.00,
        ),
        # The commission on the order the platform never charged on.
        # Deliberately absent: that is the leak.
        # The commission on the order whose payout is outside the
        # dispute window. Rightly charged.
        SettlementLine(
            line_id="SL-0021",
            kind=LineKind.COMMISSION,
            seller_id="SLR-006",
            amount=90.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1015",
            tier_applied=0.15,
            commission_base=600.00,
        ),
        # The payout on the order whose late fee is outside the dispute
        # window. It posted more than thirty days before the review.
        SettlementLine(
            line_id="SL-0023",
            kind=LineKind.SELLER_PAYOUT,
            seller_id="SLR-006",
            amount=-504.00,
            posted_on=date(2025, 10, 12),
            period=PERIOD,
            order_id="ORD-1015",
            days_late=4,
        ),
        # The orphan debit. No order behind it at all.
        SettlementLine(
            line_id="SL-0022",
            kind=LineKind.ORPHAN_DEBIT,
            seller_id="SLR-002",
            amount=640.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id=None,
        ),
        # The processing fee on the refunded order that was never
        # clawed back. The platform kept the fee on a sale it gave
        # back.
        SettlementLine(
            line_id="SL-0024",
            kind=LineKind.PROCESSING_FEE,
            seller_id="SLR-002",
            amount=27.30,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1016",
            fee_basis=900.00,
        ),
        # The commission on the seller who is exactly on the band
        # floor. The band is inclusive, so 12% is the right rate and
        # this is not a finding.
        SettlementLine(
            line_id="SL-0025",
            kind=LineKind.COMMISSION,
            seller_id="SLR-007",
            amount=1_200.00,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1018",
            tier_applied=0.12,
            commission_base=10_000.00,
        ),
        # The processing fee on the cancelled order. The sale never
        # happened at all, so the platform collected a fee on nothing
        # and kept it. Nothing was ever credited back to the seller.
        SettlementLine(
            line_id="SL-0026",
            kind=LineKind.PROCESSING_FEE,
            seller_id="SLR-001",
            amount=108.30,
            posted_on=date(2025, 11, 28),
            period=PERIOD,
            order_id="ORD-1019",
            fee_basis=3_600.00,
        ),
        # A line from the period that closed in September. It must not
        # appear in this period's report.
        SettlementLine(
            line_id="SL-0901",
            kind=LineKind.COMMISSION,
            seller_id="SLR-001",
            amount=135.00,
            posted_on=date(2025, 9, 30),
            period="2025-09",
            order_id="ORD-0901",
            tier_applied=0.15,
            commission_base=900.00,
        ),
    )

    return Book(
        period=PERIOD,
        sellers=sellers,
        orders=orders,
        lines=lines,
        policy=policy,
    )


def main_output() -> str:
    """The report the demo prints."""
    book = build_book()
    leaks = assess(book)
    return render_report(leaks, book.policy)


def main() -> int:
    """Print the report."""
    print(main_output())
    return 0


if __name__ == "__main__":
    sys.exit(main())
