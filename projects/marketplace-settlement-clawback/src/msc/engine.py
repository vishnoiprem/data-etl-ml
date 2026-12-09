"""The judgement.

Which settlement lines leak money, how much each leak is worth, what
the best recovery route is, and what it costs to take it.
"""

from __future__ import annotations

from datetime import timedelta

from msc.model import (
    Book,
    Direction,
    Leak,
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
)

#: The smallest difference that is worth calling a money difference.
#: Below this the two figures are the same figure to the cent, and
#: calling it a leak would be inventing one.
_EPSILON = 0.005


# ----------------------------------------------------------------------
# The order facts: what the platform should have done
# ----------------------------------------------------------------------


def net_amount(order: Order) -> float:
    """What the order actually settled for.

    A refunded order settled for nothing. A partially refunded order
    settled for the gross less the refund. This is the number every
    commission and fee base has to be measured from, because it is the
    only figure the platform's own money moved by.
    """
    if order.status in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):
        return 0.0
    return order.gross_amount - order.refunded_amount


def settled_revenue(book: Book, seller_id: str) -> float:
    """What a seller settled for in the period.

    Only orders that actually settled count. A refunded order settled
    for nothing, and a cancelled order never settled at all. Counting
    a refunded order's gross here would push the seller into a cheaper
    commission tier and under-charge the platform's commission on every
    other order in the period -- a large, platform-caused loss that
    looks like a seller being let off.

    The band is measured here, on the period, because that is the
    same place the commission charge is measured from. A band worked
    out on lifetime revenue and a charge worked out on period revenue
    are two different numbers, and the second is the one that was
    charged.
    """
    total = 0.0
    for order in book.orders:
        if order.seller_id != seller_id:
            continue
        total += net_amount(order)
    return total


def tier_rate_for(revenue: float, policy: Policy) -> float:
    """The commission rate a seller with this revenue pays.

    The band whose floor the revenue reaches or passes. The test is
    inclusive: a seller whose revenue is exactly on a threshold is in
    the band that threshold starts, because the threshold is the
    bottom of the band and not a fence outside it. A seller one cent
    over it is in the same band.

    The tiers are read in order and the best floor that fits wins, so
    the schedule does not have to be given in any particular order.
    """
    best_floor: float | None = None
    best_rate = 0.0
    for floor, rate in policy.commission_tiers:
        if revenue >= floor and (best_floor is None or floor > best_floor):
            best_floor = floor
            best_rate = rate
    if best_floor is None:
        # Below every floor in the schedule. The cheapest tier applies.
        return max((rate for _, rate in policy.commission_tiers), default=0.0)
    return best_rate


def _expected_rate_for_order(
    book: Book,
    order: Order,
    policy: Policy,
) -> float:
    """The rate the platform should have charged on one order.

    Under ``PERIOD_END`` the band is worked out once, on the whole
    period's settled revenue, and every order in the period pays that
    rate.

    Under ``ORDER_BY_ORDER`` the band is re-checked at each order, on
    the revenue to date. That is what makes a seller who crosses into a
    cheaper tier mid-period pay the cheaper rate from the order they
    crossed on, and only from that order. Orders already settled at
    the old rate keep the old rate: a tier change is not retroactive.
    """
    if policy.tier_reassessment is TierReassessment.PERIOD_END:
        return tier_rate_for(settled_revenue(book, order.seller_id), policy)

    revenue = 0.0
    for other in _seller_orders_in_period(book, order.seller_id):
        if _orders_by_date(other, order) <= 0:
            revenue += net_amount(other)
    return tier_rate_for(revenue, policy)


def _orders_by_date(left: Order, right: Order) -> int:
    """How one order sorts against another.

    Sorted by date and then by id, so the order of the orders in the
    book does not decide the order they are worked out in. Two orders
    on the same day are worked out in id order, which is stable and
    does not depend on how the book arrived.
    """
    if left.order_date != right.order_date:
        return -1 if left.order_date < right.order_date else 1
    if left.order_id == right.order_id:
        return 0
    return -1 if left.order_id < right.order_id else 1


def _seller_orders_in_period(book: Book, seller_id: str) -> tuple[Order, ...]:
    """A seller's orders in the period, in a stable order."""
    orders = [order for order in book.orders if order.seller_id == seller_id]
    orders.sort(key=lambda order: (order.order_date, order.order_id))
    return tuple(orders)


def expected_commission(order: Order, rate: float) -> float:
    """What the commission on an order should have been.

    Measured on the net amount, not the gross. A partially refunded
    order did not settle for the gross, so a commission on the gross
    over-charges the seller by the refund times the rate.
    """
    return net_amount(order) * rate


def expected_processing_fee(order: Order, policy: Policy) -> float:
    """What the processing fee on an order should have been.

    Measured on the net amount, not the gross, for the same reason
    the commission is. A refunded order settled for nothing and owes
    no processing fee at all.
    """
    return net_amount(order) * policy.processing_fee_pct + policy.processing_fee_flat


# ----------------------------------------------------------------------
# The severity
# ----------------------------------------------------------------------


def _severity_for(gross_leak: float, policy: Policy) -> Severity:
    """How much a leak is worth worrying about.

    The band is cut on the **gross leak**, on the same figure the row
    prints. This is worth being explicit about, because the net is the
    more obvious thing to band on and it is the wrong one.

    The net is the gross less what it costs to recover. Band on that
    and a five hundred pound leak that costs two hundred fifty to fix
    comes out the same as a two hundred fifty pound leak that costs
    nothing to fix, and the reader is left asking which of the two the
    platform should be worried about. The reader's question is "how
    much money is this", so that is what the band has to be cut on.
    """
    if gross_leak >= policy.critical_value:
        return Severity.CRITICAL
    if gross_leak >= policy.high_value:
        return Severity.HIGH
    if gross_leak >= policy.medium_value:
        return Severity.MEDIUM
    if gross_leak > 0.0:
        return Severity.LOW
    return Severity.NONE


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------


def _days_late(order: Order, line: SettlementLine, policy: Policy) -> int:
    """How many days a payout was late.

    Measured from the day the payout was due, which is the order date
    plus the platform's own payout delay. Not from the settlement
    date: a payout posted on time is on time whatever else happened in
    the period.
    """
    if line.days_late is not None:
        return line.days_late
    due = order.order_date + timedelta(days=policy.payout_delay_days)
    return (line.posted_on - due).days


def _billable_days(days_late: int, grace_days: int) -> int:
    """How many days of lateness the platform may charge for.

    The grace period is the platform's own allowance and the fee is
    charged on the days past it. The two numbers have to be the same
    thing: a fee worked out on the total days late and a row that
    prints the billable days are two different fees, and the reader
    cannot tell which one they are looking at.
    """
    return max(0, days_late - grace_days)


def _in_dispute_window(line: SettlementLine, policy: Policy) -> bool:
    """Whether the platform can still claw this back.

    The window is measured from the date the money moved -- the day
    the line posted -- and not from the order date. The order date is
    when the sale happened; the window is about whether the seller can
    still be charged for it, and that starts when the money moved.
    """
    cutoff = policy.as_at - timedelta(days=policy.dispute_window_days)
    return line.posted_on >= cutoff


def _seller_of(book: Book, seller_id: str) -> Seller | None:
    """The seller with this id, if the marketplace has one."""
    return book.seller(seller_id)


# ----------------------------------------------------------------------
# The checks
# ----------------------------------------------------------------------


def _commission_leaks(
    book: Book,
    order: Order,
    policy: Policy,
) -> list[Leak]:
    """What is wrong with the commission on one order.

    Four things can be wrong, and they are checked in the order that
    matters: the order was refunded, so no commission is due at all; a
    commission is due and none was charged; the tier is wrong; or the
    base is wrong.
    """
    leaks: list[Leak] = []
    commission_lines = [
        line
        for line in book.lines_for_order(order.order_id)
        if line.kind is LineKind.COMMISSION
    ]
    rate = _expected_rate_for_order(book, order, policy)
    expected = expected_commission(order, rate)
    net = net_amount(order)

    if order.status in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):
        # Nothing settled, so no commission was due. Any commission
        # charged is money the platform took on a sale it gave back.
        #
        # The two statuses are not the same thing and the reason has
        # to say which one it is: a refunded order was charged and
        # then given back, and a cancelled order was never charged at
        # all. Saying "refunded in full" about a cancelled order tells
        # the reader something that never happened.
        what_happened = (
            "was refunded in full"
            if order.status is OrderStatus.REFUNDED
            else "was cancelled"
        )
        for line in commission_lines:
            if line.amount <= _EPSILON:
                continue
            leaks.append(
                Leak(
                    line_id=line.line_id,
                    kind=LeakKind.COMMISSION_ON_REFUND,
                    order_id=order.order_id,
                    seller_id=order.seller_id,
                    period=book.period,
                    gross_leak=line.amount,
                    cost=0.0,
                    route=Route.CREDIT,
                    direction=Direction.SELLER_OWED,
                    status=order.status,
                    detail=(
                        ("charged", line.amount),
                        ("due", 0.0),
                    ),
                    reason_text=(
                        f"{order.order_id} {what_happened}, so no "
                        f"commission was due on it. The platform charged "
                        f"{line.amount:,.2f} anyway."
                    ),
                    action_text=(
                        f"Credit the commission of {line.amount:,.2f} back "
                        f"to {order.seller_id} and take it out of the next "
                        f"settlement."
                    ),
                )
            )
        return leaks

    if not commission_lines:
        # The order settled and the platform earned commission on it.
        # No commission line means the platform never charged it.
        if expected <= _EPSILON:
            # Nothing settled, so there is no commission to have
            # missed. A finding here would be a row that reports a
            # recovery of zero and still counts in the totals.
            return leaks
        leaks.append(
            Leak(
                line_id=f"MISSING-{order.order_id}",
                kind=LeakKind.COMMISSION_MISSING,
                order_id=order.order_id,
                seller_id=order.seller_id,
                period=book.period,
                gross_leak=expected,
                cost=0.0,
                route=Route.CLAWBACK,
                direction=Direction.PLATFORM_OWED,
                status=order.status,
                detail=(
                    ("due", expected),
                    ("charged", 0.0),
                ),
                reason_text=(
                    f"{order.order_id} settled for {net:,.2f} and the "
                    f"platform earned commission of {expected:,.2f} on it "
                    f"at {rate:.2%}, and never charged it."
                ),
                action_text=(
                    f"Raise a clawback of {expected:,.2f} against "
                    f"{order.seller_id} for the commission on "
                    f"{order.order_id}."
                ),
            )
        )
        return leaks

    for line in commission_lines:
        charged = line.amount
        if abs(charged - expected) <= _EPSILON:
            continue
        applied_rate = line.tier_applied if line.tier_applied is not None else rate
        applied_base = (
            line.commission_base if line.commission_base is not None else net
        )
        if abs(applied_rate - rate) > _EPSILON:
            # The tier is wrong. This is the big one: a band worked out
            # on the wrong base moves the rate on every order the
            # seller has, not just this one.
            kind = LeakKind.COMMISSION_TIER
            detail = (
                ("charged", charged),
                ("due", expected),
                ("tier charged", applied_rate),
                ("tier due", rate),
            )
            reason_text = (
                f"The platform charged {order.seller_id} commission at "
                f"{applied_rate:.2%} on {order.order_id}. The seller's "
                f"settled revenue in the period puts them on "
                f"{rate:.2%}. The difference on this order is "
                f"{abs(charged - expected):,.2f}."
            )
        elif abs(applied_base - net) > _EPSILON:
            kind = LeakKind.COMMISSION_BASE
            detail = (
                ("charged", charged),
                ("due", expected),
                ("base charged", applied_base),
                ("base due", net),
            )
            reason_text = (
                f"The platform charged commission on {applied_base:,.2f} "
                f"for {order.order_id}. The order settled for "
                f"{net:,.2f}, so the commission should have been "
                f"{expected:,.2f}."
            )
        else:
            kind = LeakKind.COMMISSION_BASE
            detail = (
                ("charged", charged),
                ("due", expected),
            )
            reason_text = (
                f"The platform charged {charged:,.2f} of commission on "
                f"{order.order_id} and {expected:,.2f} was due."
            )

        over_charged = charged > expected
        leaks.append(
            Leak(
                line_id=line.line_id,
                kind=kind,
                order_id=order.order_id,
                seller_id=order.seller_id,
                period=book.period,
                gross_leak=abs(charged - expected),
                cost=0.0,
                route=Route.CREDIT if over_charged else Route.CLAWBACK,
                direction=(
                    Direction.SELLER_OWED if over_charged else Direction.PLATFORM_OWED
                ),
                status=order.status,
                detail=detail,
                reason_text=reason_text,
                action_text=(
                    f"Credit {abs(charged - expected):,.2f} back to "
                    f"{order.seller_id}."
                    if over_charged
                    else f"Raise a clawback of {abs(charged - expected):,.2f} "
                    f"against {order.seller_id}."
                ),
            )
        )
    return leaks


def _processing_fee_leaks(
    book: Book,
    order: Order,
    policy: Policy,
) -> list[Leak]:
    """What is wrong with the processing fee on one order.

    A fee on a refunded order is money taken for a sale that did not
    happen. The same fee charged twice is money taken twice. A fee
    charged on the gross of a part-refunded order is money taken on a
    sale that only partly happened.
    """
    leaks: list[Leak] = []
    fee_lines = [
        line
        for line in book.lines_for_order(order.order_id)
        if line.kind is LineKind.PROCESSING_FEE
    ]
    if not fee_lines:
        return leaks

    net = net_amount(order)

    if order.status in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):
        # The sale did not happen. The fee has to come back to the
        # seller, and that is the refund clawback rule's job -- it
        # knows whether the platform has already credited it back.
        # Reporting it here as well would count the same money twice.
        return leaks

    # The same fee charged twice. The second one is money taken twice,
    # and it is recovered by reversing it, which costs nothing.
    if len(fee_lines) > 1:
        # The fee due is charged once. Every fee after the first is a
        # duplicate. Which one is "after the first" is decided by the
        # line id, so the answer does not depend on the order the book
        # arrived in.
        ordered = sorted(fee_lines, key=lambda line: (line.posted_on, line.line_id))
        for line in ordered[1:]:
            leaks.append(
                Leak(
                    line_id=line.line_id,
                    kind=LeakKind.PROCESSING_FEE_DUPLICATE,
                    order_id=order.order_id,
                    seller_id=order.seller_id,
                    period=book.period,
                    gross_leak=line.amount,
                    cost=0.0,
                    route=Route.CREDIT,
                    direction=Direction.SELLER_OWED,
                    status=order.status,
                    detail=(
                        ("charged", line.amount),
                        ("due", 0.0),
                    ),
                    reason_text=(
                        f"The processing fee on {order.order_id} was "
                        f"charged twice. {line.line_id} is the second "
                        f"charge of {line.amount:,.2f} and there is only "
                        f"one sale to charge it on."
                    ),
                    action_text=(
                        f"Reverse the duplicate fee of {line.amount:,.2f} "
                        f"and credit it back to {order.seller_id}. This "
                        f"one costs nothing to fix."
                    ),
                )
            )
        return leaks

    line = fee_lines[0]
    basis = line.fee_basis if line.fee_basis is not None else net
    expected = expected_processing_fee(order, policy)
    if abs(basis - net) > _EPSILON and abs(line.amount - expected) > _EPSILON:
        leaks.append(
            Leak(
                line_id=line.line_id,
                kind=LeakKind.PROCESSING_FEE_BASE,
                order_id=order.order_id,
                seller_id=order.seller_id,
                period=book.period,
                gross_leak=abs(line.amount - expected),
                cost=0.0,
                route=Route.CREDIT,
                direction=Direction.SELLER_OWED,
                status=order.status,
                detail=(
                    ("charged", line.amount),
                    ("due", expected),
                    ("base charged", basis),
                    ("base due", net),
                ),
                reason_text=(
                    f"The platform charged the processing fee on "
                    f"{basis:,.2f} for {order.order_id}. The order settled "
                    f"for {net:,.2f}, so the fee should have been "
                    f"{expected:,.2f}."
                ),
                action_text=(
                    f"Credit the difference of "
                    f"{abs(line.amount - expected):,.2f} back to "
                    f"{order.seller_id}."
                ),
            )
        )
    return leaks


def _refund_clawback_leaks(
    book: Book,
    order: Order,
    policy: Policy,
) -> list[Leak]:
    """What is wrong with the clawback on a refunded order.

    The platform charges the buyer a processing fee and charges it on
    to the seller's settlement: it comes out of what the seller is
    owed. When the order is refunded the buyer gets the fee back, so
    the platform has to credit the fee to the seller again -- which it
    does by posting a **clawback** against the seller's next payout.

    If it never claws the fee back, the platform is out the fee: it
    gave the buyer the money and never took it off the seller. If it
    claws back more than it charged, it has taken money it had no
    claim to, and the seller is owed that.

    A refunded order where no fee was ever charged has nothing to claw
    back. A rule that fired there would be raising a clawback against
    a seller for money the platform never took.

    A cancelled order is in the same place. The platform charged a
    processing fee on a sale that never happened and kept it, and the
    seller is out that fee just the same. A rule that only looked at
    refunds would leave that money unremarked.
    """
    leaks: list[Leak] = []
    if order.status not in (OrderStatus.REFUNDED, OrderStatus.CANCELLED):
        return leaks

    fee_lines = [
        line
        for line in book.lines_for_order(order.order_id)
        if line.kind is LineKind.PROCESSING_FEE
    ]
    clawback_lines = [
        line
        for line in book.lines_for_order(order.order_id)
        if line.kind is LineKind.REFUND_CLAWBACK
    ]
    fee = sum(line.amount for line in fee_lines if line.amount > 0.0)
    clawed = sum(line.amount for line in clawback_lines)

    if fee <= _EPSILON and clawed <= _EPSILON:
        # No fee was ever collected on this order, so there is nothing
        # to claw back and nothing to claw it back *from*. A rule that
        # fired here would be raising a clawback against a seller for
        # money the platform never took.
        return leaks

    if clawed > fee + _EPSILON:
        # The platform took back more than it took. It owes the seller
        # the difference.
        excess = clawed - fee
        leaks.append(
            Leak(
                line_id=clawback_lines[0].line_id,
                kind=LeakKind.REFUND_CLAWBACK_UNBACKED,
                order_id=order.order_id,
                seller_id=order.seller_id,
                period=book.period,
                gross_leak=excess,
                cost=0.0,
                route=Route.CREDIT,
                direction=Direction.SELLER_OWED,
                status=order.status,
                detail=(
                    ("fee charged", fee),
                    ("clawed back", clawed),
                ),
                reason_text=(
                    f"The platform clawed back {clawed:,.2f} on "
                    f"{order.order_id} but only {fee:,.2f} of it was ever "
                    f"charged. The seller is owed the difference."
                ),
                action_text=(
                    f"Credit {excess:,.2f} back to {order.seller_id}."
                ),
            )
        )
        return leaks

    if clawed >= fee - _EPSILON:
        # The fee has been clawed back in full. Nothing is missing.
        return leaks

    seller = _seller_of(book, order.seller_id)
    if seller is not None and seller.refund_already_credited:
        # The seller has already been credited the refund. A clawback
        # now would take the money back twice.
        return leaks

    shortfall = fee - clawed
    if shortfall <= _EPSILON:
        # There is nothing short. A row for a shortfall of nothing
        # would be a row that reports a recovery of zero and still
        # counts in the totals.
        return leaks

    kind = (
        LeakKind.REFUND_CLAWBACK_MISSING
        if clawed > _EPSILON
        else LeakKind.PROCESSING_FEE_REFUNDED
    )
    what_happened = (
        "was refunded"
        if order.status is OrderStatus.REFUNDED
        else "was cancelled"
    )
    # What the clawback is for. A refund and a cancellation are
    # different things, and the sentence has to say which one this is:
    # telling the reader to claw back "the refund" on a sale that never
    # happened describes something that did not occur, and the reader
    # cannot tell from the action alone whether the platform is doing
    # the right thing.
    what_it_is_for = (
        "the refund"
        if order.status is OrderStatus.REFUNDED
        else "the cancelled order"
    )
    if kind is LeakKind.PROCESSING_FEE_REFUNDED:
        if order.status is OrderStatus.REFUNDED:
            what_the_buyer_got = (
                "The buyer got the order amount back but the fee was never "
                "credited to the seller."
            )
        else:
            what_the_buyer_got = (
                "The sale never happened at all, but the fee was never "
                "credited to the seller."
            )
        reason_text = (
            f"{order.order_id} {what_happened} and the platform collected a "
            f"processing fee of {fee:,.2f} on it, and kept the fee. "
            f"{what_the_buyer_got}"
        )
    else:
        reason_text = (
            f"{order.order_id} {what_happened} and {fee:,.2f} of processing "
            f"fee had to come back to the seller, but only {clawed:,.2f} "
            f"was clawed back."
        )
    leaks.append(
        Leak(
            line_id=(
                clawback_lines[0].line_id
                if clawback_lines
                else f"MISSING-{order.order_id}"
            ),
            kind=kind,
            order_id=order.order_id,
            seller_id=order.seller_id,
            period=book.period,
            gross_leak=shortfall,
            cost=0.0,
            route=Route.CLAWBACK,
            direction=Direction.PLATFORM_OWED,
            status=order.status,
            detail=(
                ("fee charged", fee),
                ("clawed back", clawed),
            ),
            reason_text=reason_text,
            action_text=(
                f"Raise a clawback of {shortfall:,.2f} against "
                f"{order.seller_id} for {what_it_is_for} on {order.order_id}."
            ),
        )
    )
    return leaks


def _late_payout_leaks(
    book: Book,
    order: Order,
    policy: Policy,
) -> list[Leak]:
    """What is wrong with the late-payout fee on one order.

    Three things can be wrong: the payout was late and the platform
    never charged the fee, the platform charged a fee it had no right
    to charge, or the platform charged a fee worked out on the wrong
    number of days.
    """
    leaks: list[Leak] = []
    payout_lines = [
        line
        for line in book.lines_for_order(order.order_id)
        if line.kind is LineKind.SELLER_PAYOUT
    ]
    if not payout_lines:
        return leaks

    fee_lines = [
        line
        for line in book.lines_for_order(order.order_id)
        if line.kind is LineKind.LATE_PAYOUT_FEE
    ]

    for payout in payout_lines:
        days_late = _days_late(order, payout, policy)
        grace = policy.late_payout_grace_days
        billable = _billable_days(days_late, grace)
        payout_amount = abs(payout.amount)
        expected = payout_amount * policy.late_payout_fee_pct * billable

        if order.platform_hold:
            # The payout is late because the platform held it. That is
            # the platform's own fault and the platform may not charge
            # the seller for it.
            expected = 0.0

        charged = sum(line.amount for line in fee_lines)
        if charged > expected + _EPSILON:
            excess = charged - expected
            if order.platform_hold:
                reason = (
                    f"The platform held {order.seller_id}'s payout on "
                    f"{order.order_id}"
                    + (f" ({order.hold_reason})" if order.hold_reason else "")
                    + f", so it was {days_late} days late for the "
                    f"platform's own reasons. The platform may not charge "
                    f"the seller for that."
                )
            else:
                reason = (
                    f"The platform charged {charged:,.2f} of late-payout "
                    f"fee on {order.order_id} but only {expected:,.2f} was "
                    f"due. The payout was {days_late} days late, of which "
                    f"{billable} days were billable after the "
                    f"{grace} day grace period."
                )
            leaks.append(
                Leak(
                    line_id=fee_lines[0].line_id if fee_lines else payout.line_id,
                    kind=LeakKind.LATE_PAYOUT_FEE_UNWORTHY,
                    order_id=order.order_id,
                    seller_id=order.seller_id,
                    period=book.period,
                    gross_leak=excess,
                    cost=0.0,
                    route=Route.CREDIT,
                    direction=Direction.SELLER_OWED,
                    status=order.status,
                    detail=(
                        ("days late", float(days_late)),
                        ("billable days", float(billable)),
                        ("charged", charged),
                        ("due", expected),
                    ),
                    reason_text=reason,
                    action_text=(
                        f"Credit {excess:,.2f} back to {order.seller_id}."
                    ),
                )
            )
        elif charged < expected - _EPSILON:
            missing = expected - charged
            leaks.append(
                Leak(
                    line_id=fee_lines[0].line_id if fee_lines else payout.line_id,
                    kind=LeakKind.LATE_PAYOUT_FEE_MISSING,
                    order_id=order.order_id,
                    seller_id=order.seller_id,
                    period=book.period,
                    gross_leak=missing,
                    cost=0.0,
                    route=Route.CLAWBACK,
                    direction=Direction.PLATFORM_OWED,
                    status=order.status,
                    detail=(
                        ("days late", float(days_late)),
                        ("billable days", float(billable)),
                        ("charged", charged),
                        ("due", expected),
                    ),
                    reason_text=(
                        f"The payout on {order.order_id} was {days_late} "
                        f"days late, of which {billable} days were billable "
                        f"after the {grace} day grace period. The platform "
                        f"earned {missing:,.2f} of late-payout fee and "
                        f"never charged it."
                    ),
                    action_text=(
                        f"Raise a clawback of {missing:,.2f} against "
                        f"{order.seller_id} for the late payout on "
                        f"{order.order_id}."
                    ),
                )
            )
    return leaks


def _orphan_leaks(book: Book, policy: Policy) -> list[Leak]:
    """What is wrong with a debit that has no order behind it.

    This must be looked at, not clawed back. The debit may be the
    platform's own error -- a line posted against the wrong reference,
    a payout run twice -- and clawing it back off a seller on the
    strength of a line that may be the platform's own mistake would
    make the platform's mistake the seller's problem.
    """
    leaks: list[Leak] = []
    for line in book.lines:
        if line.kind is not LineKind.ORPHAN_DEBIT:
            continue
        if line.order_id is not None and book.order(line.order_id) is not None:
            continue
        amount = abs(line.amount)
        if amount <= _EPSILON:
            continue
        leaks.append(
            Leak(
                line_id=line.line_id,
                kind=LeakKind.ORPHAN_DEBIT,
                order_id=line.order_id,
                seller_id=line.seller_id,
                period=book.period,
                gross_leak=amount,
                cost=0.0,
                route=Route.INVESTIGATE,
                direction=Direction.UNKNOWN,
                status=None,
                detail=(
                    ("debit", amount),
                ),
                reason_text=(
                    f"{line.line_id} is a debit of {amount:,.2f} against "
                    f"{line.seller_id} with no order behind it. It may be "
                    f"the platform's own error, so it must not be clawed "
                    f"back off the seller until somebody has looked at it."
                ),
                action_text=(
                    f"Investigate {line.line_id} before anything is "
                    f"clawed back against {line.seller_id}."
                ),
            )
        )
    return leaks


# ----------------------------------------------------------------------
# The route and the cost
# ----------------------------------------------------------------------


def _apply_route(
    leak: Leak,
    book: Book,
    policy: Policy,
) -> Leak:
    """Work out the real route and the real cost of a leak.

    A leak arrives with the route its kind implies. This is where the
    route gets tested against the money:

    - a clawback the seller would dispute costs more than a clawback
      the seller would not, and a disputed clawback is settled with
      evidence rather than with a clawback;
    - a clawback on a leak that is not worth raising is left alone;
    - a clawback outside the dispute window cannot be raised at all.

    Exactly one cost is charged per leak. A disputed leak is settled
    with an evidence pack, not with a clawback, so the platform never
    pays for both.
    """
    if leak.route is not Route.CLAWBACK:
        # A credit is free and a dispute on a credit still costs the
        # evidence pack. An investigation costs nothing until somebody
        # has looked at it.
        if leak.route is Route.DISPUTE:
            return _with_cost(leak, policy.evidence_pack_cost)
        return leak

    seller = _seller_of(book, leak.seller_id)
    if seller is not None and seller.has_open_dispute:
        # The seller has already disputed. Raising a clawback now
        # would be answered with a dispute, and a dispute is settled
        # with an evidence pack. The two costs never both apply.
        return _with_cost(
            _with_route(
                leak,
                Route.DISPUTE,
                Direction.PLATFORM_OWED,
                "The seller has already raised a dispute, so this has to "
                "be settled with evidence rather than raised as a "
                "clawback.",
            ),
            policy.evidence_pack_cost,
        )

    line = _line_for(book, leak.line_id)
    if line is not None and not _in_dispute_window(line, policy):
        return _with_route(
            leak,
            Route.WRITE_OFF,
            leak.direction,
            f"The dispute window is {policy.dispute_window_days} days "
            f"from the day the money moved and it has shut, so this "
            f"cannot be clawed back.",
        )

    if leak.gross_leak < policy.smallest_clawback_worth_raising:
        return _with_route(
            leak,
            Route.LEAVE_ALONE,
            leak.direction,
            f"A clawback is not worth raising for less than "
            f"{policy.smallest_clawback_worth_raising:,.2f}, and this is "
            f"{leak.gross_leak:,.2f}.",
        )

    if policy.clawback_cost >= leak.gross_leak:
        return _with_route(
            leak,
            Route.LEAVE_ALONE,
            leak.direction,
            f"Raising the clawback costs {policy.clawback_cost:,.2f} and "
            f"the leak is worth {leak.gross_leak:,.2f}, so it is not "
            f"worth doing.",
        )

    return _with_cost(leak, policy.clawback_cost)


def _banded(leak: Leak, policy: Policy) -> Leak:
    """The same leak, with its severity cut on the gross leak.

    The band is cut once, here, on the final leak and on the figure
    the row prints. It is done here rather than where the leak is
    built because the cost is not known until the route is, and the
    whole point of the rule is that the cost does not move the band.
    """
    return Leak(
        line_id=leak.line_id,
        kind=leak.kind,
        order_id=leak.order_id,
        seller_id=leak.seller_id,
        period=leak.period,
        gross_leak=leak.gross_leak,
        cost=leak.cost,
        route=leak.route,
        direction=leak.direction,
        severity=_severity_for(leak.gross_leak, policy),
        reason_text=leak.reason_text,
        action_text=leak.action_text,
        status=leak.status,
        detail=leak.detail,
    )


def _with_cost(leak: Leak, cost: float) -> Leak:
    """The same leak with a cost attached."""
    return Leak(
        line_id=leak.line_id,
        kind=leak.kind,
        order_id=leak.order_id,
        seller_id=leak.seller_id,
        period=leak.period,
        gross_leak=leak.gross_leak,
        cost=cost,
        route=leak.route,
        direction=leak.direction,
        severity=leak.severity,
        reason_text=leak.reason_text,
        action_text=leak.action_text,
        status=leak.status,
        detail=leak.detail,
    )


def _with_route(
    leak: Leak,
    route: Route,
    direction: Direction,
    reason: str,
) -> Leak:
    """The same leak with a different route and a different reason."""
    return Leak(
        line_id=leak.line_id,
        kind=leak.kind,
        order_id=leak.order_id,
        seller_id=leak.seller_id,
        period=leak.period,
        gross_leak=leak.gross_leak,
        cost=0.0,
        route=route,
        direction=direction,
        severity=leak.severity,
        reason_text=f"{leak.reason_text} {reason}",
        action_text=_action_for(route, leak),
        status=leak.status,
        detail=leak.detail,
    )


def _action_for(route: Route, leak: Leak) -> str:
    """What to do about a leak, given the route."""
    if route is Route.CLAWBACK:
        return (
            f"Raise a clawback of {leak.gross_leak:,.2f} against "
            f"{leak.seller_id} in the next payout."
        )
    if route is Route.CREDIT:
        return (
            f"Credit {leak.gross_leak:,.2f} back to {leak.seller_id} in "
            f"the next payout."
        )
    if route is Route.DISPUTE:
        return (
            f"Settle the dispute with {leak.seller_id} for "
            f"{leak.gross_leak:,.2f}."
        )
    if route is Route.INVESTIGATE:
        return (
            f"Investigate {leak.line_id} before anything is clawed back "
            f"against {leak.seller_id}."
        )
    if route is Route.WRITE_OFF:
        return f"Write off {leak.gross_leak:,.2f} against {leak.seller_id}."
    return f"Leave {leak.gross_leak:,.2f} against {leak.seller_id} alone."


def _line_for(book: Book, line_id: str) -> SettlementLine | None:
    """The settlement line with this id, if the book has one."""
    for line in book.lines:
        if line.line_id == line_id:
            return line
    return None


# ----------------------------------------------------------------------
# The book
# ----------------------------------------------------------------------


def assess(book: Book) -> tuple[Leak, ...]:
    """Work out what every settlement line in the period leaked.

    The scope is one settlement period. A line from a period that
    closed last quarter is not in here, and neither is an order from
    another period: counting it would put money in the report that
    the platform cannot claw back and would say so wrongly.
    """
    policy = book.policy
    if policy.as_at is None:
        raise ValueError(
            "the book has no as-at date, so the tool cannot tell what is "
            "in the window; set one on the policy"
        )

    lines = tuple(line for line in book.lines if line.period == book.period)
    orders = tuple(
        order
        for order in book.orders
        if order.period in ("", book.period)
    )
    scoped = Book(
        period=book.period,
        sellers=book.sellers,
        orders=orders,
        lines=lines,
        policy=policy,
    )

    leaks: list[Leak] = []
    for order in orders:
        leaks.extend(_commission_leaks(scoped, order, policy))
        leaks.extend(_processing_fee_leaks(scoped, order, policy))
        leaks.extend(_refund_clawback_leaks(scoped, order, policy))
        leaks.extend(_late_payout_leaks(scoped, order, policy))
    leaks.extend(_orphan_leaks(scoped, policy))

    routed = [_apply_route(leak, scoped, policy) for leak in leaks]
    banded = [_banded(leak, policy) for leak in routed]
    banded.sort(key=lambda leak: (leak.line_id, leak.kind.value))
    return tuple(banded)


# ----------------------------------------------------------------------
# The totals
# ----------------------------------------------------------------------


def total_gross_leak(leaks: tuple[Leak, ...]) -> float:
    """What all the leaks in the period are worth.

    This is the sum of the figures the rows print. It is the gross
    leak, not the net, because the rows print the gross leak and a
    headline that does not add up to its own rows is worse than
    useless.
    """
    return sum(leak.gross_leak for leak in leaks)


def total_recoverable(leaks: tuple[Leak, ...]) -> float:
    """What filing the leaks worth filing brings back.

    Only the leaks the platform will actually do something about, and
    only after what the filing costs. A leak that is left alone or
    written off brings nothing back, and a leak recovered by a credit
    costs nothing to recover.
    """
    return sum(
        leak.net_recoverable
        for leak in leaks
        if leak.route in (Route.CLAWBACK, Route.CREDIT, Route.DISPUTE)
    )


def total_owed_to_sellers(leaks: tuple[Leak, ...]) -> float:
    """How much the platform owes its sellers.

    The other direction of the same money: leaks where the platform
    took money it had no right to take. These are not money the
    platform is owed, and counting them as such would tell the reader
    to claw money back that the platform owes.
    """
    return sum(
        leak.gross_leak for leak in leaks if leak.direction is Direction.SELLER_OWED
    )


def total_costs(leaks: tuple[Leak, ...]) -> float:
    """What it costs to file the leaks worth filing."""
    return sum(
        leak.cost
        for leak in leaks
        if leak.route in (Route.CLAWBACK, Route.CREDIT, Route.DISPUTE)
    )


def leak_count(leaks: tuple[Leak, ...]) -> int:
    """How many leaks there are."""
    return len(leaks)


def filed_count(leaks: tuple[Leak, ...]) -> int:
    """How many leaks are worth filing."""
    return sum(
        1
        for leak in leaks
        if leak.route in (Route.CLAWBACK, Route.CREDIT, Route.DISPUTE)
    )


def worst_severity(leaks: tuple[Leak, ...]) -> Severity:
    """The worst severity on the book."""
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    if not leaks:
        return Severity.NONE
    return min((leak.severity for leak in leaks), key=order.get)


def leak_counts(leaks: tuple[Leak, ...]) -> dict[str, int]:
    """How many of each kind of leak there are."""
    counts: dict[str, int] = {}
    for leak in leaks:
        counts[leak.kind.value] = counts.get(leak.kind.value, 0) + 1
    return counts
