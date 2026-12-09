"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.
"""

from __future__ import annotations

from datetime import date

import pytest

from msc import (
    Book,
    Direction,
    LeakKind,
    LineKind,
    Order,
    OrderStatus,
    Policy,
    Route,
    Seller,
    SettlementLine,
    Severity,
    TierReassessment,
    assess,
    expected_commission,
    expected_processing_fee,
    filed_count,
    leak_count,
    net_amount,
    settled_revenue,
    tier_rate_for,
    total_costs,
    total_gross_leak,
    total_owed_to_sellers,
    total_recoverable,
    worst_severity,
)

#: The date the marketplace reviews its settlement book.
AS_AT = date(2025, 12, 1)

#: The settlement period under review.
PERIOD = "2025-11"

#: The marketplace's own policy.
POLICY = Policy(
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


def make_order(
    order_id: str = "ORD-0001",
    seller_id: str = "SLR-001",
    gross: float = 1_000.00,
    status: OrderStatus = OrderStatus.SETTLED,
    refunded: float = 0.0,
    order_date: date = date(2025, 11, 3),
    period: str = PERIOD,
    platform_hold: bool = False,
    hold_reason: str = "",
) -> Order:
    """An order the tests can vary."""
    return Order(
        order_id=order_id,
        seller_id=seller_id,
        buyer_id="BYR-001",
        order_date=order_date,
        gross_amount=gross,
        status=status,
        period=period,
        refunded_amount=refunded,
        platform_hold=platform_hold,
        hold_reason=hold_reason,
    )


def make_line(
    line_id: str = "SL-0001",
    kind: LineKind = LineKind.COMMISSION,
    seller_id: str = "SLR-001",
    amount: float = 150.00,
    posted_on: date = date(2025, 11, 28),
    order_id: str | None = "ORD-0001",
    period: str = PERIOD,
    tier_applied: float | None = None,
    commission_base: float | None = None,
    fee_basis: float | None = None,
    days_late: int | None = None,
    fee_days: int | None = None,
) -> SettlementLine:
    """A settlement line the tests can vary."""
    return SettlementLine(
        line_id=line_id,
        kind=kind,
        seller_id=seller_id,
        amount=amount,
        posted_on=posted_on,
        period=period,
        order_id=order_id,
        tier_applied=tier_applied,
        commission_base=commission_base,
        fee_basis=fee_basis,
        days_late=days_late,
        fee_days=fee_days,
    )


def make_seller(
    seller_id: str = "SLR-001",
    refund_already_credited: bool = False,
    has_open_dispute: bool = False,
) -> Seller:
    """A seller the tests can vary."""
    return Seller(
        seller_id=seller_id,
        name="Test Seller",
        refund_already_credited=refund_already_credited,
        has_open_dispute=has_open_dispute,
    )


def make_book(
    orders: tuple[Order, ...] = (),
    lines: tuple[SettlementLine, ...] = (),
    sellers: tuple[Seller, ...] = (),
    book_policy: Policy | None = None,
    period: str = PERIOD,
) -> Book:
    """A book the tests can vary."""
    return Book(
        period=period,
        sellers=sellers,
        orders=orders,
        lines=lines,
        policy=book_policy if book_policy is not None else POLICY,
    )


def one_order_book(
    order: Order | None = None,
    lines: tuple[SettlementLine, ...] = (),
    sellers: tuple[Seller, ...] = (),
    book_policy: Policy | None = None,
) -> Book:
    """A book with one order and whatever lines on it."""
    the_order = order if order is not None else make_order()
    return make_book(
        orders=(the_order,),
        lines=lines,
        sellers=sellers,
        book_policy=book_policy,
    )


def by_kind(leaks, kind: LeakKind) -> list:
    """The leaks of one kind."""
    return [leak for leak in leaks if leak.kind is kind]


def commission_line(
    order: Order,
    line_id: str = "SL-C",
    rate: float = 0.15,
) -> SettlementLine:
    """A correct commission line for an order.

    Most of the rules in this file are about one kind of settlement
    line. A book that tests the processing fee and leaves out the
    commission has two leaks in it, not one, and the second one --
    commission earned and never charged -- hides the first. So every
    book that is about one rule carries the other lines too, correct,
    and the test then finds the one leak it went looking for and no
    other.
    """
    base = net_amount(order)
    return make_line(
        line_id,
        kind=LineKind.COMMISSION,
        seller_id=order.seller_id,
        amount=base * rate,
        order_id=order.order_id,
        tier_applied=rate,
        commission_base=base,
    )


class TestTheBand:
    """Which commission band a seller is in."""

    def test_a_seller_below_every_floor_is_on_the_first_band(self):
        assert tier_rate_for(0.0, POLICY) == pytest.approx(0.15)
        assert tier_rate_for(9_999.99, POLICY) == pytest.approx(0.15)

    def test_the_band_floor_is_inclusive(self):
        """A seller exactly on the threshold is in that band.

        The threshold is the bottom of the band, not a fence outside
        it. A seller whose settled revenue is exactly 10,000 has
        reached the 12% band, and charging them 15% is over-charging
        them by three points on every order.
        """
        assert tier_rate_for(10_000.0, POLICY) == pytest.approx(0.12)
        assert tier_rate_for(9_999.99, POLICY) == pytest.approx(0.15)

    def test_a_seller_just_over_the_floor_is_on_the_cheaper_band(self):
        assert tier_rate_for(10_000.01, POLICY) == pytest.approx(0.12)

    def test_the_second_band_floor_is_also_inclusive(self):
        assert tier_rate_for(25_000.0, POLICY) == pytest.approx(0.09)
        assert tier_rate_for(24_999.99, POLICY) == pytest.approx(0.12)

    def test_the_schedule_does_not_have_to_be_in_order(self):
        """The tiers are read in order and the best floor that fits
        wins, so the schedule can be given any way round.
        """
        shuffled = Policy(
            commission_tiers=(
                (25_000.0, 0.09),
                (0.0, 0.15),
                (10_000.0, 0.12),
            ),
            as_at=AS_AT,
        )
        assert tier_rate_for(30_000.0, shuffled) == pytest.approx(0.09)
        assert tier_rate_for(10_000.0, shuffled) == pytest.approx(0.12)
        assert tier_rate_for(5_000.0, shuffled) == pytest.approx(0.15)


class TestTheBandIsMeasuredOnSettledRevenue:
    """The band is measured on the same money the charge is measured on."""

    def test_a_refunded_order_is_not_settled_revenue(self):
        """A refunded order settled for nothing.

        Counting its gross would push the seller into a cheaper band
        and under-charge the platform's commission on every other order
        in the period.
        """
        book = make_book(
            orders=(
                make_order("ORD-A", gross=6_400.00),
                make_order("ORD-B", gross=5_200.00),
                make_order(
                    "ORD-C",
                    gross=20_000.00,
                    status=OrderStatus.REFUNDED,
                    refunded=20_000.00,
                ),
            ),
        )
        assert settled_revenue(book, "SLR-001") == pytest.approx(11_600.00)

    def test_a_cancelled_order_is_not_settled_revenue(self):
        book = make_book(
            orders=(
                make_order("ORD-A", gross=500.00),
                make_order("ORD-B", gross=900.00, status=OrderStatus.CANCELLED),
            ),
        )
        assert settled_revenue(book, "SLR-001") == pytest.approx(500.00)

    def test_a_refunded_order_counts_nothing_even_if_the_amount_was_not_recorded(self):
        """The status says the sale was given back.

        A refunded order whose refunded amount was never written down
        still settled for nothing. If the rule relied on the amount
        alone it would count the gross towards the band and push the
        seller into a cheaper tier than they are on.
        """
        book = make_book(
            orders=(
                make_order("ORD-A", gross=500.00),
                make_order(
                    "ORD-B",
                    gross=900.00,
                    status=OrderStatus.REFUNDED,
                    refunded=0.0,
                ),
            ),
        )
        assert settled_revenue(book, "SLR-001") == pytest.approx(500.00)

    def test_a_part_refunded_order_counts_only_the_net(self):
        book = make_book(
            orders=(
                make_order(
                    "ORD-A",
                    gross=500.00,
                    status=OrderStatus.PARTIALLY_REFUNDED,
                    refunded=200.00,
                ),
            ),
        )
        assert settled_revenue(book, "SLR-001") == pytest.approx(300.00)

    def test_a_refunded_order_in_the_band_changes_the_charge_on_other_orders(self):
        """This is the big one.

        The seller's settled revenue is 11,600, so they are on 12%. If
        the refunded order's 20,000 were counted the seller would look
        like 31,600 and be on 9%. The platform charged 9%, so it has
        under-charged commission on both of the seller's other orders.
        """
        order_a = make_order("ORD-A", gross=6_400.00)
        order_b = make_order("ORD-B", gross=5_200.00)
        order_c = make_order(
            "ORD-C",
            gross=20_000.00,
            status=OrderStatus.REFUNDED,
            refunded=20_000.00,
        )
        lines = (
            make_line(
                "SL-A",
                amount=576.00,
                order_id="ORD-A",
                tier_applied=0.09,
                commission_base=6_400.00,
            ),
            make_line(
                "SL-B",
                amount=468.00,
                order_id="ORD-B",
                tier_applied=0.09,
                commission_base=5_200.00,
            ),
        )
        book = make_book(orders=(order_a, order_b, order_c), lines=lines)
        leaks = assess(book)
        tier_leaks = by_kind(leaks, LeakKind.COMMISSION_TIER)
        assert len(tier_leaks) == 2
        assert tier_leaks[0].gross_leak == pytest.approx(192.00)
        assert tier_leaks[1].gross_leak == pytest.approx(156.00)
        assert all(leak.direction is Direction.PLATFORM_OWED for leak in tier_leaks)
        assert all(leak.route is Route.CLAWBACK for leak in tier_leaks)

    def test_the_band_is_not_measured_on_the_sellers_lifetime(self):
        """The band is measured on the period.

        A seller's lifetime revenue is not in the book at all, and a
        band worked out on one place and a charge worked out on
        another are two different numbers.
        """
        book = make_book(orders=(make_order("ORD-A", gross=4_000.00),))
        assert settled_revenue(book, "SLR-001") == pytest.approx(4_000.00)
        assert tier_rate_for(settled_revenue(book, "SLR-001"), POLICY) == pytest.approx(
            0.15
        )


class TestTheCommission:
    """What the commission on an order should have been."""

    def test_a_refunded_order_owes_no_commission(self):
        assert net_amount(
            make_order(gross=1_000.00, status=OrderStatus.REFUNDED, refunded=1_000.00)
        ) == 0.0
        assert expected_commission(
            make_order(gross=1_000.00, status=OrderStatus.REFUNDED, refunded=1_000.00),
            0.15,
        ) == 0.0

    def test_a_part_refunded_order_owes_commission_on_the_net(self):
        order = make_order(
            gross=500.00, status=OrderStatus.PARTIALLY_REFUNDED, refunded=200.00
        )
        assert net_amount(order) == pytest.approx(300.00)
        assert expected_commission(order, 0.15) == pytest.approx(45.00)

    def test_a_commission_on_the_gross_of_a_part_refunded_order_is_a_leak(self):
        order = make_order(
            gross=500.00, status=OrderStatus.PARTIALLY_REFUNDED, refunded=200.00
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    amount=75.00,
                    order_id="ORD-0001",
                    tier_applied=0.15,
                    commission_base=500.00,
                ),
            ),
        )
        leaks = assess(book)
        base_leaks = by_kind(leaks, LeakKind.COMMISSION_BASE)
        assert len(base_leaks) == 1
        assert base_leaks[0].gross_leak == pytest.approx(30.00)
        assert base_leaks[0].direction is Direction.SELLER_OWED
        assert base_leaks[0].route is Route.CREDIT

    def test_a_commission_on_a_refunded_order_is_a_leak(self):
        order = make_order(
            gross=1_000.00, status=OrderStatus.REFUNDED, refunded=1_000.00
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    amount=150.00,
                    order_id="ORD-0001",
                    tier_applied=0.15,
                    commission_base=1_000.00,
                ),
            ),
        )
        leaks = assess(book)
        refund_leaks = by_kind(leaks, LeakKind.COMMISSION_ON_REFUND)
        assert len(refund_leaks) == 1
        assert refund_leaks[0].gross_leak == pytest.approx(150.00)
        assert refund_leaks[0].route is Route.CREDIT

    def test_the_reason_on_a_cancelled_order_says_cancelled(self):
        """A cancelled order was never refunded.

        Nothing was charged and then given back, so saying "refunded
        in full" tells the reader something that never happened. The
        reason has to say what actually happened to the order.
        """
        order = make_order(
            gross=1_000.00, status=OrderStatus.CANCELLED, refunded=0.0
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    amount=150.00,
                    order_id="ORD-0001",
                    tier_applied=0.15,
                    commission_base=1_000.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.COMMISSION_ON_REFUND)[0]
        assert "was cancelled" in leak.reason_text
        assert "refunded" not in leak.reason_text

    def test_a_commission_that_was_never_charged_is_a_leak(self):
        book = one_order_book(make_order(gross=1_000.00))
        leaks = assess(book)
        missing = by_kind(leaks, LeakKind.COMMISSION_MISSING)
        assert len(missing) == 1
        assert missing[0].gross_leak == pytest.approx(150.00)
        assert missing[0].direction is Direction.PLATFORM_OWED
        assert missing[0].route is Route.CLAWBACK

    def test_a_correct_commission_is_not_a_leak(self):
        book = one_order_book(
            make_order(gross=1_000.00),
            lines=(
                make_line(
                    "SL-1",
                    amount=150.00,
                    order_id="ORD-0001",
                    tier_applied=0.15,
                    commission_base=1_000.00,
                ),
            ),
        )
        assert assess(book) == ()

    def test_an_order_that_settled_for_nothing_owes_no_commission(self):
        """A fee of zero must not be reported as a leak.

        An order that settled for nothing has no commission to have
        missed. A row that reports a recovery of zero and still
        counts in the totals is a row that makes the report lie.
        """
        order = make_order(
            gross=1_000.00, status=OrderStatus.PARTIALLY_REFUNDED, refunded=1_000.00
        )
        book = one_order_book(order)
        leaks = assess(book)
        assert by_kind(leaks, LeakKind.COMMISSION_MISSING) == []

    def test_a_refunded_order_with_no_commission_is_not_a_missing_commission(self):
        order = make_order(
            gross=1_000.00, status=OrderStatus.REFUNDED, refunded=1_000.00
        )
        book = one_order_book(order)
        assert by_kind(assess(book), LeakKind.COMMISSION_MISSING) == []


class TestTheTierReassessment:
    """When the band is re-checked."""

    def test_period_end_uses_one_band_for_the_whole_period(self):
        book = Policy(
            commission_tiers=((0.0, 0.15), (1_000.0, 0.10)),
            tier_reassessment=TierReassessment.PERIOD_END,
            as_at=AS_AT,
        )
        assert tier_rate_for(500.0, book) == pytest.approx(0.15)
        assert tier_rate_for(2_000.0, book) == pytest.approx(0.10)

    def test_order_by_order_re_checks_the_band_at_each_order(self):
        """A seller who crosses into a cheaper band mid-period pays the
        cheaper rate from the order they crossed on.
        """
        book = Policy(
            commission_tiers=((0.0, 0.15), (1_000.0, 0.10)),
            tier_reassessment=TierReassessment.ORDER_BY_ORDER,
            as_at=AS_AT,
        )
        first = make_order("ORD-A", gross=500.00, order_date=date(2025, 11, 3))
        second = make_order("ORD-B", gross=2_000.00, order_date=date(2025, 11, 10))
        lines = (
            make_line(
                "SL-A",
                amount=75.00,
                order_id="ORD-A",
                tier_applied=0.15,
                commission_base=500.00,
            ),
            make_line(
                "SL-B",
                amount=200.00,
                order_id="ORD-B",
                tier_applied=0.10,
                commission_base=2_000.00,
            ),
        )
        the_book = make_book(orders=(first, second), lines=lines, book_policy=book)
        assert assess(the_book) == ()

    def test_a_tier_change_is_not_retroactive(self):
        """An order that settled before the seller crossed keeps the
        old rate.

        This is the defect the reassessment rule exists to catch: a
        tier change applied to orders that were already settled at the
        old rate.
        """
        book = Policy(
            commission_tiers=((0.0, 0.15), (1_000.0, 0.10)),
            tier_reassessment=TierReassessment.ORDER_BY_ORDER,
            as_at=AS_AT,
        )
        first = make_order("ORD-A", gross=500.00, order_date=date(2025, 11, 3))
        second = make_order("ORD-B", gross=2_000.00, order_date=date(2025, 11, 10))
        lines = (
            make_line(
                "SL-A",
                amount=50.00,
                order_id="ORD-A",
                tier_applied=0.10,
                commission_base=500.00,
            ),
            make_line(
                "SL-B",
                amount=200.00,
                order_id="ORD-B",
                tier_applied=0.10,
                commission_base=2_000.00,
            ),
        )
        the_book = make_book(orders=(first, second), lines=lines, book_policy=book)
        leaks = assess(the_book)
        tier_leaks = by_kind(leaks, LeakKind.COMMISSION_TIER)
        assert len(tier_leaks) == 1
        assert tier_leaks[0].order_id == "ORD-A"
        assert tier_leaks[0].gross_leak == pytest.approx(25.00)

    def test_the_reassessment_rule_makes_a_difference(self):
        """The knob is not decorative.

        The same book under the two rules has to give different
        answers, or the setting is a lie to the reader.
        """
        first = make_order("ORD-A", gross=500.00, order_date=date(2025, 11, 3))
        second = make_order("ORD-B", gross=2_000.00, order_date=date(2025, 11, 10))
        lines = (
            make_line(
                "SL-A",
                amount=75.00,
                order_id="ORD-A",
                tier_applied=0.15,
                commission_base=500.00,
            ),
            make_line(
                "SL-B",
                amount=200.00,
                order_id="ORD-B",
                tier_applied=0.10,
                commission_base=2_000.00,
            ),
        )
        period_end = Policy(
            commission_tiers=((0.0, 0.15), (1_000.0, 0.10)),
            tier_reassessment=TierReassessment.PERIOD_END,
            as_at=AS_AT,
        )
        order_by_order = Policy(
            commission_tiers=((0.0, 0.15), (1_000.0, 0.10)),
            tier_reassessment=TierReassessment.ORDER_BY_ORDER,
            as_at=AS_AT,
        )
        under_period_end = assess(
            make_book(orders=(first, second), lines=lines, book_policy=period_end)
        )
        under_order = assess(
            make_book(orders=(first, second), lines=lines, book_policy=order_by_order)
        )
        assert len(by_kind(under_period_end, LeakKind.COMMISSION_TIER)) == 1
        assert by_kind(under_order, LeakKind.COMMISSION_TIER) == []


class TestTheProcessingFee:
    """What the processing fee on an order should have been."""

    def test_a_refunded_order_owes_no_processing_fee(self):
        order = make_order(
            gross=1_000.00, status=OrderStatus.REFUNDED, refunded=1_000.00
        )
        assert expected_processing_fee(order, POLICY) == pytest.approx(0.30)

    def test_a_part_refunded_order_owes_the_fee_on_the_net(self):
        order = make_order(
            gross=500.00, status=OrderStatus.PARTIALLY_REFUNDED, refunded=200.00
        )
        assert expected_processing_fee(order, POLICY) == pytest.approx(9.30)

    def test_the_same_fee_charged_twice_is_a_leak(self):
        book = one_order_book(
            make_order(gross=240.00),
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=7.50,
                    order_id="ORD-0001",
                    fee_basis=240.00,
                ),
                make_line(
                    "SL-2",
                    kind=LineKind.PROCESSING_FEE,
                    amount=7.50,
                    order_id="ORD-0001",
                    fee_basis=240.00,
                ),
            ),
        )
        leaks = assess(book)
        duplicates = by_kind(leaks, LeakKind.PROCESSING_FEE_DUPLICATE)
        assert len(duplicates) == 1
        assert duplicates[0].gross_leak == pytest.approx(7.50)
        assert duplicates[0].route is Route.CREDIT
        assert duplicates[0].cost == 0.0

    def test_a_fee_on_the_gross_of_a_part_refunded_order_is_a_leak(self):
        order = make_order(
            gross=500.00, status=OrderStatus.PARTIALLY_REFUNDED, refunded=200.00
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=15.30,
                    order_id="ORD-0001",
                    fee_basis=500.00,
                ),
            ),
        )
        leaks = assess(book)
        base_leaks = by_kind(leaks, LeakKind.PROCESSING_FEE_BASE)
        assert len(base_leaks) == 1
        assert base_leaks[0].gross_leak == pytest.approx(6.00)
        assert base_leaks[0].route is Route.CREDIT

    def test_a_correct_fee_is_not_a_leak(self):
        order = make_order(gross=240.00)
        book = one_order_book(
            order,
            lines=(
                commission_line(order),
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=7.50,
                    order_id="ORD-0001",
                    fee_basis=240.00,
                ),
            ),
        )
        assert assess(book) == ()


class TestTheRefundClawback:
    """The clawback on a refunded order."""

    def _refunded_order(self, gross: float = 900.00) -> Order:
        return make_order(
            gross=gross, status=OrderStatus.REFUNDED, refunded=gross
        )

    def test_a_fee_on_a_refunded_order_that_was_never_clawed_back_is_a_leak(self):
        order = self._refunded_order()
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=27.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
            ),
        )
        leaks = assess(book)
        fee_leaks = by_kind(leaks, LeakKind.PROCESSING_FEE_REFUNDED)
        assert len(fee_leaks) == 1
        assert fee_leaks[0].gross_leak == pytest.approx(27.30)
        assert fee_leaks[0].direction is Direction.PLATFORM_OWED
        # Twenty-seven pounds thirty is less than it costs to raise the
        # clawback, so it is left alone. The money is still missing; it
        # is just not worth the paperwork.
        assert fee_leaks[0].route is Route.LEAVE_ALONE

    def test_a_fee_big_enough_to_be_worth_clawing_back_is_clawed_back(self):
        """The same rule, on a fee worth the cost of recovering it.

        The fee was charged on the gross, before the refund, so the
        money the platform took is the fee on the gross -- not the fee
        on the net, which is nothing at all.
        """
        order = self._refunded_order(gross=4_000.00)
        fee = 4_000.00 * POLICY.processing_fee_pct + POLICY.processing_fee_flat
        assert fee > POLICY.clawback_cost
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=fee,
                    order_id="ORD-0001",
                    fee_basis=4_000.00,
                ),
            ),
        )
        fee_leaks = by_kind(assess(book), LeakKind.PROCESSING_FEE_REFUNDED)
        assert len(fee_leaks) == 1
        assert fee_leaks[0].route is Route.CLAWBACK
        assert fee_leaks[0].cost == pytest.approx(POLICY.clawback_cost)

    def test_a_correct_clawback_is_not_a_leak(self):
        order = self._refunded_order()
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=27.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
                make_line(
                    "SL-2",
                    kind=LineKind.REFUND_CLAWBACK,
                    amount=27.30,
                    order_id="ORD-0001",
                ),
            ),
        )
        assert assess(book) == ()

    def test_a_refunded_order_with_no_fee_has_nothing_to_claw_back(self):
        """There is nothing to claw back, so nothing may be clawed back.

        A rule that fired here would be raising a clawback against a
        seller for money the platform never took.
        """
        order = self._refunded_order()
        book = one_order_book(order)
        assert assess(book) == ()

    def test_a_clawback_with_no_fee_behind_it_is_a_leak(self):
        """The platform took money it had no claim to."""
        order = self._refunded_order()
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.REFUND_CLAWBACK,
                    amount=27.30,
                    order_id="ORD-0001",
                ),
            ),
        )
        leaks = assess(book)
        unbacked = by_kind(leaks, LeakKind.REFUND_CLAWBACK_UNBACKED)
        assert len(unbacked) == 1
        assert unbacked[0].gross_leak == pytest.approx(27.30)
        assert unbacked[0].direction is Direction.SELLER_OWED
        assert unbacked[0].route is Route.CREDIT

    def test_a_seller_who_has_already_been_credited_is_not_clawed_back_again(self):
        """Taking the money back twice is worse than not taking it."""
        order = self._refunded_order()
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=27.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
            ),
            sellers=(make_seller(refund_already_credited=True),),
        )
        assert assess(book) == ()

    def test_a_clawback_that_is_short_is_a_leak(self):
        order = self._refunded_order()
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=27.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
                make_line(
                    "SL-2",
                    kind=LineKind.REFUND_CLAWBACK,
                    amount=10.00,
                    order_id="ORD-0001",
                ),
            ),
        )
        leaks = assess(book)
        short = by_kind(leaks, LeakKind.REFUND_CLAWBACK_MISSING)
        assert len(short) == 1
        assert short[0].gross_leak == pytest.approx(17.30)

    def test_a_fee_kept_on_a_cancelled_order_is_a_leak(self):
        """A fee on a sale that never happened is money taken.

        The platform charged a processing fee on a cancelled order and
        kept it. The seller is out that fee exactly as they would be
        on a refunded order, and a rule that only looked at refunds
        would leave it unremarked.
        """
        order = make_order(
            gross=900.00, status=OrderStatus.CANCELLED, refunded=0.0
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=27.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
            ),
        )
        leaks = assess(book)
        fee_leaks = by_kind(leaks, LeakKind.PROCESSING_FEE_REFUNDED)
        assert len(fee_leaks) == 1
        assert fee_leaks[0].gross_leak == pytest.approx(27.30)
        assert fee_leaks[0].direction is Direction.PLATFORM_OWED

    def test_a_cancelled_order_with_no_fee_has_nothing_to_claw_back(self):
        """The other side of the same rule.

        A cancelled order where no fee was ever charged has nothing to
        claw back, and a rule that fired there would be raising a
        clawback against a seller for money the platform never took.
        """
        order = make_order(
            gross=900.00, status=OrderStatus.CANCELLED, refunded=0.0
        )
        book = one_order_book(order)
        assert assess(book) == ()

    def test_the_reason_says_cancelled_and_not_refunded(self):
        """The reason has to say what actually happened.

        A cancelled order was never refunded: nothing was charged and
        then given back. Saying "refunded in full" about one tells
        the reader something that never happened.
        """
        order = make_order(
            gross=900.00, status=OrderStatus.CANCELLED, refunded=0.0
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=27.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.PROCESSING_FEE_REFUNDED)[0]
        assert "was cancelled" in leak.reason_text
        assert "refunded" not in leak.reason_text

    def test_the_reason_on_a_cancelled_order_does_not_say_the_buyer_got_the_money_back(self):
        """The buyer never paid on a cancelled order.

        Saying "the buyer got the order amount back" about a cancelled
        order describes a refund that never happened.
        """
        order = make_order(
            gross=900.00, status=OrderStatus.CANCELLED, refunded=0.0
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=27.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.PROCESSING_FEE_REFUNDED)[0]
        assert "never happened at all" in leak.reason_text
        assert "got the order amount back" not in leak.reason_text

    def test_the_action_on_a_cancelled_order_does_not_say_the_refund(self):
        """The action has to say what is being clawed back.

        The reason text was checked, and so was the reason on the
        commission rule, but the action text was not. It is the one
        the reader acts on, and it said "for the refund on ORD-0001"
        about an order that was cancelled and never refunded at all.
        """
        order = make_order(
            gross=900.00, status=OrderStatus.CANCELLED, refunded=0.0
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=108.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.PROCESSING_FEE_REFUNDED)[0]
        assert "cancelled order" in leak.action_text
        assert "refund" not in leak.action_text

    def test_the_action_on_a_refunded_order_still_says_the_refund(self):
        """The other half of the rule, so the fix cannot be a blunt one.

        A cancelled order must not be called a refund, and a refunded
        order must still be. Replacing the word everywhere would pass
        the test above and be wrong here.
        """
        order = make_order(
            gross=900.00, status=OrderStatus.REFUNDED, refunded=900.00
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=108.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.PROCESSING_FEE_REFUNDED)[0]
        assert "the refund" in leak.action_text

    def test_the_label_on_a_cancelled_order_says_cancelled(self):
        """The block's "what is wrong" line follows the status.

        The kind is shared between a refunded order and a cancelled
        one, so the label is built from the kind's default wording --
        which says "refunded". On a cancelled order that is wrong, and
        the reader is left with a block that says the order was
        refunded and, two lines down, that it was cancelled.
        """
        order = make_order(
            gross=900.00, status=OrderStatus.CANCELLED, refunded=0.0
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=108.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.PROCESSING_FEE_REFUNDED)[0]
        assert leak.what_is_wrong == "processing fee charged on a cancelled order"

    def test_the_label_on_a_refunded_order_still_says_refunded(self):
        """The other half, so the label cannot have been blunted."""
        order = make_order(
            gross=900.00, status=OrderStatus.REFUNDED, refunded=900.00
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.PROCESSING_FEE,
                    amount=108.30,
                    order_id="ORD-0001",
                    fee_basis=900.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.PROCESSING_FEE_REFUNDED)[0]
        assert leak.what_is_wrong == "processing fee charged on a refunded order"


class TestTheLatePayout:
    """The late-payout fee."""

    def _late_order(self, **kwargs) -> Order:
        return make_order(gross=300.00, **kwargs)

    def _payout(self, amount: float = -252.00, days_late: int = 12) -> SettlementLine:
        return make_line(
            "SL-P",
            kind=LineKind.SELLER_PAYOUT,
            amount=amount,
            order_id="ORD-0001",
            days_late=days_late,
        )

    def test_a_late_payout_with_no_fee_charged_is_a_leak(self):
        book = one_order_book(self._late_order(), lines=(self._payout(),))
        leaks = assess(book)
        missing = by_kind(leaks, LeakKind.LATE_PAYOUT_FEE_MISSING)
        assert len(missing) == 1
        # Twelve days late, two of them grace, so ten billable days at
        # half a percent of 252.00.
        assert missing[0].gross_leak == pytest.approx(12.60)
        assert missing[0].direction is Direction.PLATFORM_OWED

    def test_the_fee_is_charged_on_the_billable_days_not_the_total(self):
        """The grace period is the platform's own allowance.

        Twelve days late with a two day grace is ten billable days. A
        fee worked out on all twelve is a different fee, and the row
        has to print the number the fee was worked out from.
        """
        book = one_order_book(self._late_order(), lines=(self._payout(),))
        leak = by_kind(assess(book), LeakKind.LATE_PAYOUT_FEE_MISSING)[0]
        details = dict(leak.detail)
        assert details["days late"] == pytest.approx(12.0)
        assert details["billable days"] == pytest.approx(10.0)
        assert details["due"] == pytest.approx(12.60)

    def test_a_payout_within_the_grace_period_is_not_late(self):
        book = one_order_book(
            self._late_order(), lines=(self._payout(days_late=2),)
        )
        assert by_kind(assess(book), LeakKind.LATE_PAYOUT_FEE_MISSING) == []

    def test_a_payout_that_is_on_time_is_not_late(self):
        book = one_order_book(
            self._late_order(), lines=(self._payout(days_late=0),)
        )
        assert by_kind(assess(book), LeakKind.LATE_PAYOUT_FEE_MISSING) == []

    def test_a_payout_the_platform_held_does_not_earn_a_fee(self):
        """The platform's own risk hold is the platform's problem."""
        order = self._late_order(platform_hold=True, hold_reason="a fraud review")
        book = one_order_book(order, lines=(self._payout(),))
        assert by_kind(assess(book), LeakKind.LATE_PAYOUT_FEE_MISSING) == []

    def test_a_fee_charged_on_a_held_payout_is_a_leak(self):
        """The platform may not charge the seller for its own delay."""
        order = self._late_order(platform_hold=True, hold_reason="a fraud review")
        book = one_order_book(
            order,
            lines=(
                self._payout(),
                make_line(
                    "SL-F",
                    kind=LineKind.LATE_PAYOUT_FEE,
                    amount=4.20,
                    order_id="ORD-0001",
                    fee_days=8,
                ),
            ),
        )
        leaks = assess(book)
        unworthy = by_kind(leaks, LeakKind.LATE_PAYOUT_FEE_UNWORTHY)
        assert len(unworthy) == 1
        assert unworthy[0].gross_leak == pytest.approx(4.20)
        assert unworthy[0].direction is Direction.SELLER_OWED
        assert unworthy[0].route is Route.CREDIT

    def test_a_fee_charged_for_more_days_than_were_billable_is_a_leak(self):
        book = one_order_book(
            self._late_order(),
            lines=(
                self._payout(days_late=12),
                make_line(
                    "SL-F",
                    kind=LineKind.LATE_PAYOUT_FEE,
                    amount=15.12,
                    order_id="ORD-0001",
                    fee_days=12,
                ),
            ),
        )
        leaks = assess(book)
        unworthy = by_kind(leaks, LeakKind.LATE_PAYOUT_FEE_UNWORTHY)
        assert len(unworthy) == 1
        assert unworthy[0].gross_leak == pytest.approx(2.52)

    def test_a_correct_late_fee_is_not_a_leak(self):
        order = self._late_order()
        book = one_order_book(
            order,
            lines=(
                commission_line(order),
                self._payout(days_late=12),
                make_line(
                    "SL-F",
                    kind=LineKind.LATE_PAYOUT_FEE,
                    amount=12.60,
                    order_id="ORD-0001",
                    fee_days=10,
                ),
            ),
        )
        assert assess(book) == ()


class TestTheOrphanDebit:
    """A debit with no order behind it."""

    def test_an_orphan_debit_is_investigated_not_clawed_back(self):
        book = make_book(
            orders=(make_order(),),
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.ORPHAN_DEBIT,
                    amount=640.00,
                    order_id=None,
                ),
            ),
        )
        leaks = assess(book)
        orphans = by_kind(leaks, LeakKind.ORPHAN_DEBIT)
        assert len(orphans) == 1
        assert orphans[0].gross_leak == pytest.approx(640.00)
        assert orphans[0].route is Route.INVESTIGATE
        assert orphans[0].direction is Direction.UNKNOWN
        assert orphans[0].cost == 0.0

    def test_an_orphan_debit_pointing_at_nothing_is_still_an_orphan(self):
        book = make_book(
            orders=(make_order(),),
            lines=(
                make_line(
                    "SL-1",
                    kind=LineKind.ORPHAN_DEBIT,
                    amount=640.00,
                    order_id="ORD-NOT-HERE",
                ),
            ),
        )
        assert len(by_kind(assess(book), LeakKind.ORPHAN_DEBIT)) == 1

    def test_an_orphan_debit_with_no_money_is_not_a_leak(self):
        order = make_order()
        book = make_book(
            orders=(order,),
            lines=(
                commission_line(order),
                make_line(
                    "SL-1",
                    kind=LineKind.ORPHAN_DEBIT,
                    amount=0.00,
                    order_id=None,
                ),
            ),
        )
        assert assess(book) == ()


class TestTheRoute:
    """The best way to recover each leak."""

    def test_a_clawback_costs_what_a_clawback_costs(self):
        book = one_order_book(make_order(gross=2_600.00))
        leak = by_kind(assess(book), LeakKind.COMMISSION_MISSING)[0]
        assert leak.route is Route.CLAWBACK
        assert leak.cost == pytest.approx(60.00)

    def test_a_leak_below_the_floor_is_left_alone(self):
        """The floor is the platform's own minimum ticket."""
        book = one_order_book(make_order(gross=100.00))
        leak = by_kind(assess(book), LeakKind.COMMISSION_MISSING)[0]
        assert leak.gross_leak == pytest.approx(15.00)
        assert leak.route is Route.LEAVE_ALONE
        assert leak.cost == 0.0
        assert "25.00" in leak.reason_text

    def test_a_leak_that_costs_more_to_file_than_it_is_worth_is_left_alone(self):
        """The floor and the economics are two different questions.

        Thirty seven fifty is above the floor, so the platform would
        raise the clawback on the floor rule alone. It is below the
        cost of raising one, so it is not worth doing.
        """
        book = one_order_book(make_order(gross=250.00))
        leak = by_kind(assess(book), LeakKind.COMMISSION_MISSING)[0]
        assert leak.gross_leak == pytest.approx(37.50)
        assert leak.route is Route.LEAVE_ALONE
        assert leak.cost == 0.0
        assert "60.00" in leak.reason_text

    def test_a_credit_costs_nothing(self):
        """Recovering by crediting the seller back needs no clawback,
        so it costs no clawback money.
        """
        order = make_order(
            gross=500.00, status=OrderStatus.PARTIALLY_REFUNDED, refunded=200.00
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    amount=75.00,
                    order_id="ORD-0001",
                    tier_applied=0.15,
                    commission_base=500.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.COMMISSION_BASE)[0]
        assert leak.route is Route.CREDIT
        assert leak.cost == 0.0

    def test_a_dispute_is_settled_with_evidence_and_not_with_a_clawback(self):
        """Exactly one cost is charged per leak.

        A seller who is already disputing cannot be sent a clawback;
        the dispute has to be settled. Charging for both would be
        charging twice for one leak.
        """
        order = make_order(gross=2_600.00, status=OrderStatus.DISPUTED)
        book = one_order_book(
            order, sellers=(make_seller(has_open_dispute=True),)
        )
        leak = by_kind(assess(book), LeakKind.COMMISSION_MISSING)[0]
        assert leak.route is Route.DISPUTE
        assert leak.cost == pytest.approx(35.00)
        assert leak.cost != pytest.approx(60.00)

    def test_a_leak_outside_the_dispute_window_cannot_be_clawed_back(self):
        """The window is measured from the day the money moved."""
        order = make_order(gross=2_600.00)
        book = one_order_book(
            order,
            lines=(
                commission_line(order),
                make_line(
                    "SL-1",
                    kind=LineKind.SELLER_PAYOUT,
                    amount=-6_400.00,
                    posted_on=date(2025, 10, 12),
                    order_id="ORD-0001",
                    days_late=4,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.LATE_PAYOUT_FEE_MISSING)[0]
        assert leak.route is Route.WRITE_OFF
        assert leak.cost == 0.0

    def test_a_leak_inside_the_dispute_window_is_clawed_back(self):
        """The same leak, inside the window, is clawed back.

        The payout is 6,400.00 and four days late, of which two are
        billable, so the fee is 64.00 -- more than the 60.00 it costs
        to raise the clawback, so the economics do not stop it. The
        only thing that separates this from the case above is the day
        the money moved.
        """
        order = make_order(gross=2_600.00)
        book = one_order_book(
            order,
            lines=(
                commission_line(order),
                make_line(
                    "SL-1",
                    kind=LineKind.SELLER_PAYOUT,
                    amount=-6_400.00,
                    posted_on=date(2025, 11, 20),
                    order_id="ORD-0001",
                    days_late=4,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.LATE_PAYOUT_FEE_MISSING)[0]
        assert leak.gross_leak == pytest.approx(64.00)
        assert leak.route is Route.CLAWBACK
        assert leak.cost == pytest.approx(POLICY.clawback_cost)


class TestTheScope:
    """One settlement period."""

    def test_a_line_from_another_period_does_not_appear(self):
        """A line from a closed period is not this period's money.

        The out-of-period line has to be a leak for this test to mean
        anything: a correct line from another period produces no
        finding whether it is reviewed or not, so a correct line
        proves nothing about the scope.
        """
        book = make_book(
            orders=(make_order("ORD-A", gross=1_000.00),),
            lines=(
                make_line(
                    "SL-A",
                    amount=150.00,
                    order_id="ORD-A",
                    tier_applied=0.15,
                    commission_base=1_000.00,
                ),
                make_line(
                    "SL-B",
                    amount=900.00,
                    order_id="ORD-A",
                    period="2025-09",
                    tier_applied=0.15,
                    commission_base=1_000.00,
                ),
            ),
        )
        assert assess(book) == ()

    def test_an_orphan_debit_from_another_period_is_not_looked_at(self):
        """The same for a debit with no order behind it.

        An orphan debit from a period that closed last quarter is not
        an investigation for this period. It is a different question,
        asked of a different book.
        """
        order = make_order("ORD-A", gross=1_000.00)
        book = make_book(
            orders=(order,),
            lines=(
                commission_line(order, "SL-A"),
                make_line(
                    "SL-X",
                    kind=LineKind.ORPHAN_DEBIT,
                    amount=640.00,
                    order_id=None,
                    period="2025-09",
                ),
            ),
        )
        assert assess(book) == ()

    def test_an_order_from_another_period_does_not_appear(self):
        book = make_book(
            orders=(make_order("ORD-A", gross=1_000.00, period="2025-09"),),
        )
        assert assess(book) == ()

    def test_a_book_with_no_as_at_date_cannot_be_assessed(self):
        book = make_book(
            orders=(make_order(),),
            book_policy=Policy(as_at=None),
        )
        with pytest.raises(ValueError):
            assess(book)


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> tuple:
        """A book with a clawback, a credit, and something left alone."""
        orders = (
            make_order("ORD-A", gross=2_600.00),
            make_order(
                "ORD-B",
                gross=500.00,
                status=OrderStatus.PARTIALLY_REFUNDED,
                refunded=200.00,
            ),
            make_order("ORD-C", gross=250.00),
        )
        lines = (
            make_line(
                "SL-A",
                amount=75.00,
                order_id="ORD-B",
                tier_applied=0.15,
                commission_base=500.00,
            ),
        )
        return assess(make_book(orders=orders, lines=lines))

    def test_the_gross_total_is_the_sum_of_the_printed_figures(self):
        """The headline has to add up to its own rows.

        The rows print the gross leak and the headline is the gross
        leak. A headline that is bigger than the sum of the rows is
        telling the reader the platform is worse off than the table
        says.
        """
        leaks = self._book()
        assert total_gross_leak(leaks) == pytest.approx(
            sum(leak.gross_leak for leak in leaks)
        )

    def test_the_recoverable_total_is_the_net_of_the_filings(self):
        leaks = self._book()
        assert total_recoverable(leaks) == pytest.approx(
            sum(
                leak.net_recoverable
                for leak in leaks
                if leak.route in (Route.CLAWBACK, Route.CREDIT, Route.DISPUTE)
            )
        )

    def test_the_recoverable_total_is_less_than_the_gross_total(self):
        """Filing costs money, so less comes back than is missing."""
        leaks = self._book()
        assert total_recoverable(leaks) < total_gross_leak(leaks)

    def test_the_costs_are_the_costs_of_the_filings_only(self):
        leaks = self._book()
        assert total_costs(leaks) == pytest.approx(
            sum(
                leak.cost
                for leak in leaks
                if leak.route in (Route.CLAWBACK, Route.CREDIT, Route.DISPUTE)
            )
        )

    def test_the_owed_total_is_only_the_money_the_sellers_are_owed(self):
        """The two directions of the money are not the same money.

        Counting the money the platform owes its sellers as money the
        platform is owed would tell the reader to claw back money the
        platform owes.
        """
        leaks = self._book()
        assert total_owed_to_sellers(leaks) == pytest.approx(
            sum(
                leak.gross_leak
                for leak in leaks
                if leak.direction is Direction.SELLER_OWED
            )
        )

    def test_the_counts_say_what_they_cover(self):
        leaks = self._book()
        assert leak_count(leaks) == len(leaks)
        assert filed_count(leaks) <= leak_count(leaks)

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        leaks = self._book()
        assert worst_severity(leaks) is not Severity.NONE

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE


class TestTheSeverity:
    """How much a leak is worth worrying about."""

    def test_the_severity_is_cut_on_the_gross_leak_not_the_net(self):
        """The band is about the size of the problem.

        The net is the gross less what it costs to fix. Band on that
        and a leak worth 210.00, which costs 60.00 to claw back, comes
        out at 150.00 and reads as a medium leak -- when it is really
        a high one, because 210.00 is what the platform is out.
        """
        book = one_order_book(make_order(gross=1_400.00))
        leak = by_kind(assess(book), LeakKind.COMMISSION_MISSING)[0]
        assert leak.gross_leak == pytest.approx(210.00)
        assert leak.net_recoverable == pytest.approx(150.00)
        assert leak.severity is Severity.HIGH

    def test_a_bigger_leak_that_costs_more_to_fix_is_still_banded_on_the_gross(self):
        """The cost does not move the band.

        A leak worth 390.00 that costs 60.00 to claw back nets 330.00.
        Both are in the high band, so that case cannot tell the two
        rules apart; the 210.00 one can, and it is the one that
        matters.
        """
        book = one_order_book(make_order(gross=2_600.00))
        leak = by_kind(assess(book), LeakKind.COMMISSION_MISSING)[0]
        assert leak.gross_leak == pytest.approx(390.00)
        assert leak.net_recoverable == pytest.approx(330.00)
        assert leak.severity is Severity.HIGH

    def test_a_big_leak_is_critical(self):
        order = make_order(
            gross=20_000.00, status=OrderStatus.REFUNDED, refunded=20_000.00
        )
        book = one_order_book(
            order,
            lines=(
                make_line(
                    "SL-1",
                    amount=1_800.00,
                    order_id="ORD-0001",
                    tier_applied=0.09,
                    commission_base=20_000.00,
                ),
            ),
        )
        leak = by_kind(assess(book), LeakKind.COMMISSION_ON_REFUND)[0]
        assert leak.severity is Severity.CRITICAL

    def test_a_small_leak_is_low(self):
        book = one_order_book(make_order(gross=100.00))
        leak = by_kind(assess(book), LeakKind.COMMISSION_MISSING)[0]
        assert leak.severity is Severity.LOW


class TestOrderIndependence:
    """The same book in a different order gives the same answers."""

    def test_the_book_can_be_shuffled(self):
        """A rule that reads "the first matching order" gives
        different answers for the same book depending on the order the
        book arrived in, and that is a defect even when every other
        check passes.
        """
        orders = (
            make_order("ORD-A", gross=6_400.00),
            make_order("ORD-B", gross=5_200.00),
            make_order(
                "ORD-C",
                gross=20_000.00,
                status=OrderStatus.REFUNDED,
                refunded=20_000.00,
            ),
        )
        lines = (
            make_line(
                "SL-A",
                amount=576.00,
                order_id="ORD-A",
                tier_applied=0.09,
                commission_base=6_400.00,
            ),
            make_line(
                "SL-B",
                amount=468.00,
                order_id="ORD-B",
                tier_applied=0.09,
                commission_base=5_200.00,
            ),
            make_line(
                "SL-C",
                kind=LineKind.PROCESSING_FEE,
                amount=7.50,
                order_id="ORD-A",
                fee_basis=240.00,
            ),
            make_line(
                "SL-D",
                kind=LineKind.PROCESSING_FEE,
                amount=7.50,
                order_id="ORD-A",
                fee_basis=240.00,
            ),
        )
        straight = assess(make_book(orders=orders, lines=lines))
        reversed_book = assess(
            make_book(orders=tuple(reversed(orders)), lines=tuple(reversed(lines)))
        )
        assert [(x.line_id, x.gross_leak, x.route) for x in straight] == [
            (x.line_id, x.gross_leak, x.route) for x in reversed_book
        ]

    def test_the_duplicate_fee_is_the_same_whichever_way_round(self):
        """Which of the two fees is the duplicate must not depend on
        the order the book arrived in.

        The two fees are different amounts and post on different days,
        so "the second one posted" is a fact about the book and not
        about the order the book arrived in. The duplicate is the one
        that posted second, and it is the one that is reversed.
        """
        lines = (
            make_line(
                "SL-A",
                kind=LineKind.PROCESSING_FEE,
                amount=7.50,
                posted_on=date(2025, 11, 20),
                order_id="ORD-0001",
                fee_basis=240.00,
            ),
            make_line(
                "SL-B",
                kind=LineKind.PROCESSING_FEE,
                amount=9.90,
                posted_on=date(2025, 11, 25),
                order_id="ORD-0001",
                fee_basis=240.00,
            ),
        )
        book = make_book(orders=(make_order(gross=240.00),), lines=lines)
        straight = by_kind(assess(book), LeakKind.PROCESSING_FEE_DUPLICATE)
        flipped = by_kind(
            assess(
                make_book(orders=(make_order(gross=240.00),), lines=tuple(reversed(lines)))
            ),
            LeakKind.PROCESSING_FEE_DUPLICATE,
        )
        assert [x.line_id for x in straight] == [x.line_id for x in flipped]
        assert [x.line_id for x in straight] == ["SL-B"]
        assert straight[0].gross_leak == pytest.approx(9.90)
