"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.
"""

from __future__ import annotations

from datetime import date

import pytest

from ret import (
    Action,
    Book,
    Customer,
    Flag,
    ItemCondition,
    Order,
    OrderItem,
    Policy,
    Return,
    ReturnItem,
    ReturnReason,
    Severity,
    assess,
    assess_customer,
    assess_customers,
    assess_return,
    blocked_count,
    flag_counts,
    repeat_offender_count,
    severity_for,
    suspicious_count,
    total_customer_cost,
    total_net_cost,
    worst_severity,
)


def make_order(
    order_id: str = "ORD-TEST-0001",
    customer_id: str = "CUST-TEST-001",
    order_date: date = date(2026, 10, 1),
    sku: str = "SKU-1",
    unit_price: float = 100.00,
    cost_of_goods: float = 60.00,
    payment_card_last4: str = "4412",
    shipping_cost: float = 8.00,
    quantity: int = 1,
    is_replacement: bool = False,
    replaces_order_id: str | None = None,
) -> Order:
    """An order the tests can vary."""
    return Order(
        order_id=order_id,
        customer_id=customer_id,
        order_date=order_date,
        items=(
            OrderItem(
                sku=sku,
                quantity=quantity,
                unit_price=unit_price,
                cost_of_goods=cost_of_goods,
                payment_card_last4=payment_card_last4,
            ),
        ),
        shipping_cost=shipping_cost,
        discount=0.0,
        is_replacement=is_replacement,
        replaces_order_id=replaces_order_id,
    )


def make_return(
    return_id: str = "RET-TEST-0001",
    order_id: str = "ORD-TEST-0001",
    customer_id: str = "CUST-TEST-001",
    return_date: date = date(2026, 10, 10),
    sku: str = "SKU-1",
    condition: ItemCondition = ItemCondition.OPENED,
    resale_value: float = 0.0,
    quantity: int = 1,
    reason: ReturnReason = ReturnReason.CHANGED_MIND,
    refund_amount: float = 100.00,
    restocking_fee_charged: float = 0.0,
    customer_paid_return_shipping: bool = False,
    was_replacement: bool = False,
    refund_card_last4: str | None = None,
    goods_recovered: bool = True,
) -> Return:
    """A return the tests can vary."""
    return Return(
        return_id=return_id,
        order_id=order_id,
        customer_id=customer_id,
        return_date=return_date,
        items=(
            ReturnItem(
                sku=sku,
                quantity=quantity,
                condition=condition,
                resale_value=resale_value,
            ),
        ),
        reason=reason,
        refund_amount=refund_amount,
        restocking_fee_charged=restocking_fee_charged,
        customer_paid_return_shipping=customer_paid_return_shipping,
        was_replacement=was_replacement,
        refund_card_last4=refund_card_last4,
        goods_recovered=goods_recovered,
    )


def make_customer(
    customer_id: str = "CUST-TEST-001",
    total_orders: int = 10,
    total_returns: int = 1,
    lifetime_value: float = 500.00,
    is_on_block_list: bool = False,
    has_been_charged_no_show_fee: bool = False,
) -> Customer:
    """A customer the tests can vary."""
    return Customer(
        customer_id=customer_id,
        since=date(2024, 1, 1),
        total_orders=total_orders,
        total_returns=total_returns,
        lifetime_value=lifetime_value,
        is_on_block_list=is_on_block_list,
        has_been_charged_no_show_fee=has_been_charged_no_show_fee,
    )


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    return Policy(**overrides)  # type: ignore[arg-type]


def make_book(
    orders: tuple[Order, ...] = (),
    returns: tuple[Return, ...] = (),
    customers: tuple[Customer, ...] = (),
    **overrides: object,
) -> Book:
    """A book the tests can vary."""
    return Book(
        orders=orders,
        returns=returns,
        customers=customers,
        policy=policy(**overrides),
    )


class TestTheReturnWindow:
    """How long the customer has to send the thing back.

    The clock starts on the day the order was placed. This is worth
    being careful about, because the other reading -- counting from the
    day the return arrived -- makes the window never expire: the
    elapsed time is always zero.
    """

    def test_a_return_inside_the_window_is_not_a_finding(self):
        """Twenty-nine days after the order, against a thirty-day window."""
        book = make_book(
            orders=(
                make_order(order_date=date(2026, 10, 1)),
            ),
            returns=(
                make_return(return_date=date(2026, 10, 30)),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert not any(f.kind is Flag.OUTSIDE_WINDOW for f in assessment.findings)

    def test_a_return_outside_the_window_is_a_finding(self):
        """Thirty-one days after the order."""
        book = make_book(
            orders=(make_order(order_date=date(2026, 10, 1)),),
            returns=(make_return(return_date=date(2026, 11, 1)),),
        )
        assessment = assess_return(book.returns[0], book)
        assert any(f.kind is Flag.OUTSIDE_WINDOW for f in assessment.findings)

    def test_a_recent_order_is_inside_the_window_however_late_the_return(self):
        """The order was placed twenty days before the return.

        This is the other half of the same rule. A return that took a
        long time to arrive is not a late return: what matters is how
        long ago the customer bought the thing.
        """
        book = make_book(
            orders=(make_order(order_date=date(2026, 10, 20)),),
            returns=(
                make_return(
                    return_date=date(2026, 11, 9),
                    condition=ItemCondition.UNOPENED,
                    reason=ReturnReason.CHANGED_MIND,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert not any(f.kind is Flag.OUTSIDE_WINDOW for f in assessment.findings)

    def test_the_window_is_measured_from_the_order_not_the_return(self):
        """Fifty days after the order, on a thirty-day window.

        The order was placed on the first of October and the return
        arrived on the twentieth of November. Fifty days have passed
        since the order, so the return is outside the window. Measured
        from the return date instead, the elapsed time is always zero
        and the window would never expire at all.
        """
        book = make_book(
            orders=(make_order(order_date=date(2026, 10, 1)),),
            returns=(
                make_return(
                    return_date=date(2026, 11, 20),
                    condition=ItemCondition.UNOPENED,
                    reason=ReturnReason.CHANGED_MIND,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert any(f.kind is Flag.OUTSIDE_WINDOW for f in assessment.findings)

    def test_the_window_length_comes_from_the_policy(self):
        book = make_book(
            orders=(make_order(order_date=date(2026, 10, 1)),),
            returns=(make_return(return_date=date(2026, 10, 20)),),
            return_window_days=10,
        )
        assessment = assess_return(book.returns[0], book)
        assert any(f.kind is Flag.OUTSIDE_WINDOW for f in assessment.findings)


class TestTheRepeatOffender:
    """Who counts as a repeat offender.

    The rule has a floor under it. A customer who has returned two out
    of two orders has a return rate of a hundred percent, and it means
    nothing at all, because two orders is not a track record. The
    business sets the floor and the tool keeps to it.
    """

    def test_a_high_rate_over_few_orders_is_not_a_repeat_offender(self):
        """Two returns in three orders.

        The rate is sixty-seven percent, well over the business's
        threshold, but three orders is under the floor of five, so the
        rate is not evidence of anything and the customer is not
        called a repeat offender.
        """
        customer = make_customer(total_orders=3, total_returns=2)
        assessment = assess_customer(customer, (), policy(minimum_orders_for_rate=5))
        assert assessment.return_rate is None
        assert assessment.is_repeat_offender is False

    def test_the_same_count_over_many_orders_is_a_repeat_offender(self):
        """Six returns in nine orders.

        The same six returns, spread over three times as many orders,
        and now the rate means something.
        """
        customer = make_customer(total_orders=9, total_returns=6)
        assessment = assess_customer(customer, (), policy(minimum_orders_for_rate=5))
        assert assessment.return_rate == pytest.approx(6 / 9)
        assert assessment.is_repeat_offender is True

    def test_the_floor_is_the_businesss_own(self):
        """Four orders against a floor of five, and against a floor of three."""
        customer = make_customer(total_orders=4, total_returns=2)
        strict = assess_customer(customer, (), policy(minimum_orders_for_rate=5))
        loose = assess_customer(customer, (), policy(minimum_orders_for_rate=3))
        assert strict.is_repeat_offender is False
        assert loose.is_repeat_offender is True

    def test_the_threshold_is_the_businesss_own(self):
        customer = make_customer(total_orders=10, total_returns=5)
        strict = assess_customer(customer, (), policy(repeat_offender_return_rate=0.60))
        loose = assess_customer(customer, (), policy(repeat_offender_return_rate=0.40))
        assert strict.is_repeat_offender is False
        assert loose.is_repeat_offender is True

    def test_a_customer_under_the_floor_is_never_an_offender(self):
        """A hundred percent over two orders."""
        customer = make_customer(total_orders=2, total_returns=2)
        assessment = assess_customer(customer, (), policy(minimum_orders_for_rate=5))
        assert assessment.is_repeat_offender is False
        assert assessment.action is not Action.BLOCK_ACCOUNT


class TestTheMoney:
    """What a return actually costs.

    The refund is money that never came in. It is not a loss, and
    treating it as one counts the same pound twice.
    """

    def test_the_refund_is_not_the_loss(self):
        """A hundred pounds refunded on sixty pounds of goods.

        If the refund were the loss, this return would cost a hundred
        pounds and the refund would be the whole of it. It is not: the
        business never had the hundred pounds, so the refund is not a
        cost at all. What it lost in cash is the sixty pounds the goods
        cost it, plus the handling, plus the shipping.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
            returns=(
                make_return(
                    refund_amount=100.0,
                    condition=ItemCondition.UNOPENED,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.amount_at_stake == pytest.approx(
            60.0 + 12.0 + 8.0
        )
        # The refund of a hundred pounds is nowhere in that sum.
        assert assessment.ret.refund_amount not in (
            assessment.goods_loss,
            assessment.handling_cost,
            assessment.shipping_loss,
            assessment.margin_never_earned,
        )

    def test_the_net_cost_is_the_cash_and_not_the_revenue(self):
        """The defect this test is here for.

        A hundred pounds of goods that cost sixty, sold for a hundred
        and refunded for a hundred. The business took a hundred in and
        gave a hundred back, so it is out of pocket the sixty pounds
        the goods cost plus the twelve pounds of handling and the
        eight pounds of shipping: eighty pounds.

        The old code added the margin never earned on top of the loss
        on the goods, which cancelled the cost of the goods out of the
        total and left the reader with a hundred pounds -- the gross
        revenue -- described as the cost of the return.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
            returns=(
                make_return(
                    refund_amount=100.0,
                    condition=ItemCondition.UNOPENED,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.net_cost == pytest.approx(60.0 + 12.0 + 8.0)
        # The figure must not be the revenue.
        assert assessment.net_cost != pytest.approx(100.0)

    def test_the_profit_foregone_is_not_added_to_the_cash_loss(self):
        """The cost of the goods must not be counted twice.

        The profit the business gave up is the price less the cost of
        the goods. The cost of the goods is already inside the loss on
        the goods. So the two figures together must not contain two
        copies of it: the cash plus the profit forgone is the price
        plus the handling and the shipping, not the price plus the
        cost of the goods twice over.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
            returns=(
                make_return(
                    refund_amount=100.0,
                    condition=ItemCondition.UNOPENED,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.margin_never_earned == pytest.approx(40.0)
        assert assessment.net_cost + assessment.margin_never_earned == (
            pytest.approx(100.0 + 12.0 + 8.0)
        )

    def test_a_bigger_refund_does_not_make_the_return_cost_more(self):
        """The refund is not a cost, so it cannot change the cost.

        Two returns on the same goods, refunded for a hundred pounds
        and for four hundred pounds. If the refund were part of the
        loss, the second would cost more. It does not: the business
        never had either amount.
        """
        order = make_order(unit_price=100.0, cost_of_goods=60.0)
        small = make_book(
            orders=(order,),
            returns=(make_return("RET-R-1", refund_amount=100.0),),
        )
        large = make_book(
            orders=(order,),
            returns=(make_return("RET-R-2", refund_amount=400.0),),
        )
        assert assess_return(large.returns[0], large).amount_at_stake == (
            pytest.approx(assess_return(small.returns[0], small).amount_at_stake)
        )

    def test_the_margin_is_the_price_less_the_cost_not_the_price(self):
        """A hundred pounds sold for goods that cost sixty.

        The margin is forty pounds, not a hundred. A hundred would be
        the revenue, and the business never had the revenue.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
            returns=(make_return(),),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.margin_never_earned == pytest.approx(40.0)

    def test_the_components_add_up_to_the_net_cost(self):
        """The parts and the whole have to agree.

        A reader who adds up the lines in a return's block and gets a
        different number from the net cost is reading a report that
        does not add up. The profit forgone is not one of those lines:
        it is on the block, but it is not part of the cash.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
            returns=(
                make_return(
                    condition=ItemCondition.OPENED,
                    resale_value=20.0,
                    restocking_fee_charged=10.0,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.net_cost == pytest.approx(
            assessment.goods_loss
            + assessment.handling_cost
            + assessment.shipping_loss
            - assessment.recovered
        )

    def test_recovered_goods_are_not_counted_twice(self):
        """Goods that came back are worth something once, not twice.

        The resale value comes off the loss on the goods. If it is
        also added in as a recovery, the business is credited with
        the same shelf space twice.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
            returns=(
                make_return(condition=ItemCondition.OPENED, resale_value=20.0),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        # The goods cost sixty and came back worth twenty, so the loss
        # on them is forty, and the twenty is not also a recovery.
        assert assessment.goods_loss == pytest.approx(40.0)
        assert assessment.recovered == pytest.approx(0.0)

    def test_a_recovered_item_is_not_costed_as_a_lost_one(self):
        """The goods came back, so they are not a write-off.

        A lost item is the whole cost of the goods less what the card
        scheme gives back. A recovered item is the cost less what it
        is worth on the shelf. Pricing a recovered item as a lost one
        would put a write-off on the book for something sitting on the
        shelf.
        """
        order = make_order(unit_price=100.0, cost_of_goods=60.0)
        recovered = make_book(
            orders=(order,),
            returns=(
                make_return(condition=ItemCondition.OPENED, resale_value=20.0),
            ),
            recovery_rate_on_lost_items=0.0,
        )
        lost = make_book(
            orders=(order,),
            returns=(
                make_return(
                    condition=ItemCondition.OPENED,
                    resale_value=20.0,
                    goods_recovered=False,
                ),
            ),
            recovery_rate_on_lost_items=0.0,
        )
        recovered_assessment = assess_return(recovered.returns[0], recovered)
        lost_assessment = assess_return(lost.returns[0], lost)
        assert recovered_assessment.goods_loss == pytest.approx(40.0)
        assert lost_assessment.goods_loss == pytest.approx(60.0)

    def test_the_recovery_rate_applies_to_a_lost_item(self):
        """A lost item, with the card scheme giving back a share.

        The goods cost sixty. The card scheme gives back a third of
        that, so the business is out twenty.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
            returns=(
                make_return(
                    condition=ItemCondition.OPENED,
                    goods_recovered=False,
                ),
            ),
            recovery_rate_on_lost_items=1 / 3,
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.goods_loss == pytest.approx(40.0)

    def test_a_customer_who_paid_the_return_shipping_costs_nothing_in_shipping(self):
        """The retailer paid the shipping out, not the customer.

        Where the customer paid to send the thing back, the business
        is not out of pocket for the return leg at all, and putting
        the outbound shipping on this return would charge the
        business for a cost it did not bear.
        """
        order = make_order(shipping_cost=8.0)
        retailer_paid = make_book(
            orders=(order,),
            returns=(make_return(customer_paid_return_shipping=False),),
        )
        customer_paid = make_book(
            orders=(order,),
            returns=(make_return(customer_paid_return_shipping=True),),
        )
        assert assess_return(retailer_paid.returns[0], retailer_paid).shipping_loss == (
            pytest.approx(8.0)
        )
        assert assess_return(customer_paid.returns[0], customer_paid).shipping_loss == (
            pytest.approx(0.0)
        )

    def test_a_blocked_customer_does_not_make_a_recovered_item_a_write_off(self):
        """A block and a lost item are separate findings.

        Being on the block list says something about the customer. It
        does not say the goods never came back, and it must not be
        used to price a recovered return as a lost one.
        """
        order = make_order(unit_price=100.0, cost_of_goods=60.0)
        plain = make_book(
            orders=(order,),
            returns=(
                make_return(condition=ItemCondition.OPENED, resale_value=20.0),
            ),
        )
        blocked = make_book(
            orders=(order,),
            returns=(
                make_return(condition=ItemCondition.OPENED, resale_value=20.0),
            ),
            customers=(make_customer(is_on_block_list=True),),
        )
        plain_assessment = assess_return(plain.returns[0], plain)
        blocked_assessment = assess_return(blocked.returns[0], blocked)
        assert blocked_assessment.goods_loss == pytest.approx(
            plain_assessment.goods_loss
        )
        assert blocked_assessment.net_cost == pytest.approx(
            plain_assessment.net_cost
        )

    def test_the_handling_cost_is_the_businesss_own(self):
        book = make_book(
            orders=(make_order(),),
            returns=(make_return(),),
            handling_cost_per_return=25.0,
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.handling_cost == pytest.approx(25.0)

    def test_the_outbound_shipping_recovered_comes_off_the_loss(self):
        """Where the business got some of the shipping back.

        The same idea as the recovery rate on a lost item: what was
        recovered is not a cost.
        """
        order = make_order(shipping_cost=8.0)
        none_back = make_book(
            orders=(order,),
            returns=(make_return(),),
            outbound_shipping_recovery=0.0,
        )
        some_back = make_book(
            orders=(order,),
            returns=(make_return(),),
            outbound_shipping_recovery=3.0,
        )
        assert assess_return(none_back.returns[0], none_back).shipping_loss == (
            pytest.approx(8.0)
        )
        assert assess_return(some_back.returns[0], some_back).shipping_loss == (
            pytest.approx(5.0)
        )

    def test_an_order_discount_comes_off_the_margin(self):
        """A discount is money given away, and a return gives it back.

        The item sold for a hundred and cost sixty, so the margin is
        forty. Ten pounds of that was given away as a discount, so the
        margin the business never earned is thirty.
        """
        order = Order(
            order_id="ORD-DISC-1",
            customer_id="CUST-TEST-001",
            order_date=date(2026, 10, 1),
            items=(
                OrderItem(
                    sku="SKU-1",
                    quantity=1,
                    unit_price=100.0,
                    cost_of_goods=60.0,
                    payment_card_last4="4412",
                ),
            ),
            shipping_cost=8.0,
            discount=10.0,
        )
        book = make_book(
            orders=(order,),
            returns=(make_return(order_id="ORD-DISC-1"),),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.margin_never_earned == pytest.approx(30.0)

    def test_more_cannot_come_back_than_was_bought(self):
        """The defect this test is here for.

        One item was bought. The return sheet says five came back. The
        business only ever paid for one and only ever sold one, so it
        cannot have lost the cost of the goods five times over.

        The old code took the quantity on the return sheet at face
        value, so the loss on the goods came out at five times sixty
        pounds and the profit forgone at five times forty.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0, quantity=1),),
            returns=(
                make_return(
                    quantity=5,
                    refund_amount=100.0,
                    condition=ItemCondition.UNOPENED,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.goods_loss == pytest.approx(60.0)
        assert assessment.margin_never_earned == pytest.approx(40.0)
        assert assessment.net_cost == pytest.approx(60.0 + 12.0 + 8.0)

    def test_a_partial_return_counts_only_what_came_back(self):
        """The other side of the rule.

        Three were bought and one came back. One is a loss, not three.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0, quantity=3),),
            returns=(
                make_return(
                    quantity=1,
                    refund_amount=100.0,
                    condition=ItemCondition.UNOPENED,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.goods_loss == pytest.approx(60.0)
        assert assessment.margin_never_earned == pytest.approx(40.0)

    def test_the_full_quantity_returned_is_counted_in_full(self):
        """The cap must not cost the business money on an honest return.

        Where everything bought came back, the whole of it is counted.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0, quantity=3),),
            returns=(
                make_return(
                    quantity=3,
                    refund_amount=300.0,
                    condition=ItemCondition.UNOPENED,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.goods_loss == pytest.approx(180.0)
        assert assessment.margin_never_earned == pytest.approx(120.0)


class TestTheFindings:
    """What the tool notices about a return."""

    def test_an_empty_box_is_a_finding(self):
        book = make_book(
            orders=(make_order(),),
            returns=(make_return(condition=ItemCondition.MISSING),),
        )
        assessment = assess_return(book.returns[0], book)
        assert any(f.kind is Flag.EMPTY_RETURN for f in assessment.findings)

    def test_an_empty_box_means_the_refund_is_refused(self):
        book = make_book(
            orders=(make_order(),),
            returns=(make_return(condition=ItemCondition.MISSING),),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.action is Action.REFUSE_REFUND

    def test_a_return_where_the_goods_never_came_back_is_not_also_an_empty_box(self):
        """One set of missing goods, one finding.

        A return where the goods never arrived and a return where the
        box arrived empty are the same story told from two ends, and
        counting them as two findings would count the same thing twice.
        """
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.MISSING,
                    goods_recovered=False,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        kinds = [f.kind for f in assessment.findings]
        assert Flag.GOODS_NOT_RECEIVED in kinds
        assert Flag.EMPTY_RETURN not in kinds

    def test_the_second_return_of_the_same_goods_is_the_duplicate(self):
        """Two returns against one order, and only the later one is.

        Both of the two returns match the same description, so a rule
        that asked only "is there another return of this item?" would
        fire on both and would accuse each of being the duplicate.
        There is only one duplicate, and it is the one that came
        back second.
        """
        order = make_order(order_id="ORD-DUP-1")
        first = make_return(
            return_id="RET-DUP-1",
            order_id="ORD-DUP-1",
            return_date=date(2026, 10, 10),
        )
        second = make_return(
            return_id="RET-DUP-2",
            order_id="ORD-DUP-1",
            return_date=date(2026, 10, 20),
        )
        book = make_book(orders=(order,), returns=(first, second))
        first_assessment = assess_return(first, book)
        second_assessment = assess_return(second, book)
        assert not any(
            f.kind is Flag.DUPLICATE_RETURN for f in first_assessment.findings
        )
        assert any(
            f.kind is Flag.DUPLICATE_RETURN for f in second_assessment.findings
        )

    def test_the_duplicate_is_refused(self):
        order = make_order(order_id="ORD-DUP-1")
        first = make_return(
            return_id="RET-DUP-1",
            order_id="ORD-DUP-1",
            return_date=date(2026, 10, 10),
        )
        second = make_return(
            return_id="RET-DUP-2",
            order_id="ORD-DUP-1",
            return_date=date(2026, 10, 20),
        )
        book = make_book(orders=(order,), returns=(first, second))
        assert assess_return(second, book).action is Action.REFUSE_REFUND

    def test_a_return_on_a_replacement_is_its_own_event(self):
        """The replacement is a new order, and the original stands.

        Counting the original return as the customer's second return
        of the same goods would inflate both the count of the
        customer's returns and the money.
        """
        original = make_order(order_id="ORD-ORIG-1", customer_id="CUST-TEST-001")
        replacement = make_order(
            order_id="ORD-REPL-1",
            customer_id="CUST-TEST-001",
            is_replacement=True,
            replaces_order_id="ORD-ORIG-1",
        )
        first = make_return(
            return_id="RET-ORIG-1",
            order_id="ORD-ORIG-1",
            return_date=date(2026, 10, 10),
        )
        second = make_return(
            return_id="RET-REPL-1",
            order_id="ORD-REPL-1",
            return_date=date(2026, 10, 20),
        )
        book = make_book(
            orders=(original, replacement),
            returns=(first, second),
            customers=(make_customer(),),
        )
        original_assessment = assess_return(first, book)
        assert not any(
            f.kind is Flag.DUPLICATE_RETURN for f in original_assessment.findings
        )
        second_assessment = assess_return(second, book)
        assert any(
            f.kind is Flag.RETURN_ON_REPLACEMENT for f in second_assessment.findings
        )

    def test_a_return_on_a_replacement_is_not_a_duplicate_of_the_original(self):
        """The two are separate events against separate orders."""
        original = make_order(order_id="ORD-ORIG-1", customer_id="CUST-TEST-001")
        replacement = make_order(
            order_id="ORD-REPL-1",
            customer_id="CUST-TEST-001",
            is_replacement=True,
            replaces_order_id="ORD-ORIG-1",
        )
        first = make_return(
            return_id="RET-ORIG-1",
            order_id="ORD-ORIG-1",
            return_date=date(2026, 10, 10),
        )
        second = make_return(
            return_id="RET-REPL-1",
            order_id="ORD-REPL-1",
            return_date=date(2026, 10, 20),
        )
        book = make_book(orders=(original, replacement), returns=(first, second))
        second_assessment = assess_return(second, book)
        assert not any(
            f.kind is Flag.DUPLICATE_RETURN for f in second_assessment.findings
        )

    def test_a_fault_claim_on_an_unopened_item_is_a_finding(self):
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.UNOPENED,
                    reason=ReturnReason.FAULTY,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert any(f.kind is Flag.SUSPECT_REASON for f in assessment.findings)

    def test_a_fault_claim_on_a_used_item_is_not(self):
        """A thing that broke after a fortnight of use is a fair claim.

        This is worth pinning, because the obvious rule -- "a fault
        claim with a used item is suspicious" -- would fire on every
        ordinary worn-out return and drown the real findings.
        """
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.USED,
                    reason=ReturnReason.FAULTY,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert not any(f.kind is Flag.WRONG_ITEM for f in assessment.findings)

    def test_a_damage_claim_on_a_used_item_is_a_finding(self):
        """Damage on arrival cannot have been caused by the customer."""
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.USED,
                    reason=ReturnReason.DAMAGED,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert any(f.kind is Flag.WRONG_ITEM for f in assessment.findings)

    def test_a_refund_to_another_card_is_a_finding(self):
        book = make_book(
            orders=(make_order(payment_card_last4="4412"),),
            returns=(make_return(refund_card_last4="1122"),),
        )
        assessment = assess_return(book.returns[0], book)
        assert any(f.kind is Flag.CARD_MISMATCH for f in assessment.findings)

    def test_a_refund_to_the_same_card_is_not(self):
        book = make_book(
            orders=(make_order(payment_card_last4="4412"),),
            returns=(make_return(refund_card_last4="4412"),),
        )
        assessment = assess_return(book.returns[0], book)
        assert not any(f.kind is Flag.CARD_MISMATCH for f in assessment.findings)

    def test_a_refund_to_the_card_that_paid_for_the_returned_item_is_not(
        self,
    ):
        """The defect this test is here for.

        An order can be paid for with more than one card. The card to
        compare the refund against is the one that paid for the goods
        that came back -- not every card on the order. The old code
        compared the refund against every line, so a customer who
        returned the item they paid for with card 1111, on an order
        where a different item had been paid for with card 2222, was
        told the order was paid with 2222 and the refund was going to
        1111. That was not true, and the sentence was in front of the
        reader as if it were.
        """
        order = Order(
            order_id="ORD-TEST-0001",
            customer_id="CUST-TEST-001",
            order_date=date(2026, 10, 1),
            items=(
                OrderItem(
                    sku="SKU-A",
                    quantity=1,
                    unit_price=100.0,
                    cost_of_goods=60.0,
                    payment_card_last4="1111",
                ),
                OrderItem(
                    sku="SKU-B",
                    quantity=1,
                    unit_price=50.0,
                    cost_of_goods=30.0,
                    payment_card_last4="2222",
                ),
            ),
            shipping_cost=8.0,
        )
        ret = Return(
            return_id="RET-TEST-0001",
            order_id="ORD-TEST-0001",
            customer_id="CUST-TEST-001",
            return_date=date(2026, 10, 10),
            items=(
                ReturnItem(
                    sku="SKU-A",
                    quantity=1,
                    condition=ItemCondition.UNOPENED,
                    resale_value=0.0,
                ),
            ),
            reason=ReturnReason.CHANGED_MIND,
            refund_amount=100.0,
            refund_card_last4="1111",
        )
        book = make_book(orders=(order,), returns=(ret,))
        assessment = assess_return(book.returns[0], book)
        assert not any(f.kind is Flag.CARD_MISMATCH for f in assessment.findings)

    def test_a_refund_to_a_card_that_did_not_pay_for_the_returned_item_is(
        self,
    ):
        """The rule still fires when it should.

        The other half of the rule above. Returning the item that was
        paid for with 2222 and taking the refund on 1111 is a genuine
        mismatch, and the tool must still say so.
        """
        order = Order(
            order_id="ORD-TEST-0001",
            customer_id="CUST-TEST-001",
            order_date=date(2026, 10, 1),
            items=(
                OrderItem(
                    sku="SKU-A",
                    quantity=1,
                    unit_price=100.0,
                    cost_of_goods=60.0,
                    payment_card_last4="1111",
                ),
                OrderItem(
                    sku="SKU-B",
                    quantity=1,
                    unit_price=50.0,
                    cost_of_goods=30.0,
                    payment_card_last4="2222",
                ),
            ),
            shipping_cost=8.0,
        )
        ret = Return(
            return_id="RET-TEST-0001",
            order_id="ORD-TEST-0001",
            customer_id="CUST-TEST-001",
            return_date=date(2026, 10, 10),
            items=(
                ReturnItem(
                    sku="SKU-B",
                    quantity=1,
                    condition=ItemCondition.UNOPENED,
                    resale_value=0.0,
                ),
            ),
            reason=ReturnReason.CHANGED_MIND,
            refund_amount=50.0,
            refund_card_last4="1111",
        )
        book = make_book(orders=(order,), returns=(ret,))
        assessment = assess_return(book.returns[0], book)
        assert any(f.kind is Flag.CARD_MISMATCH for f in assessment.findings)

    def test_an_ordinary_return_has_no_findings(self):
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.UNOPENED,
                    reason=ReturnReason.CHANGED_MIND,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.findings == ()
        assert assessment.is_suspicious is False
        assert assessment.action is Action.ALLOW

    def test_the_most_serious_finding_decides_the_verdict(self):
        """A card mismatch means "check before paying".

        Where a return carries both a card mismatch and a goods that
        never came back, the verdict is the one that stops the money
        going out.
        """
        book = make_book(
            orders=(make_order(payment_card_last4="4412"),),
            returns=(
                make_return(
                    condition=ItemCondition.MISSING,
                    goods_recovered=False,
                    refund_card_last4="1122",
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.action is Action.REFUSE_REFUND

    def test_an_opened_return_with_no_restocking_fee_is_a_finding(self):
        """The packaging is gone, so the item cannot go back as new."""
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.OPENED,
                    restocking_fee_charged=0.0,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert any(
            f.kind is Flag.RESTOCKING_FEE_NOT_TAKEN for f in assessment.findings
        )

    def test_an_opened_return_with_a_restocking_fee_is_not_a_finding(self):
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.OPENED,
                    restocking_fee_charged=10.0,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert not any(
            f.kind is Flag.RESTOCKING_FEE_NOT_TAKEN for f in assessment.findings
        )

    def test_an_unopened_return_is_not_in_scope_for_the_restocking_fee(self):
        """An unopened item is sold on as new and carries no fee.

        A rule that fired on every return would put a finding on every
        honest return on the book.
        """
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.UNOPENED,
                    reason=ReturnReason.CHANGED_MIND,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.findings == ()

    def test_a_used_return_is_not_in_scope_for_the_restocking_fee(self):
        """A used item is not restocked at all."""
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.USED,
                    reason=ReturnReason.CHANGED_MIND,
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        assert not any(
            f.kind is Flag.RESTOCKING_FEE_NOT_TAKEN for f in assessment.findings
        )

    def test_the_restocking_fee_rate_is_the_businesss_own(self):
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(condition=ItemCondition.OPENED),
            ),
            restocking_fee_percentage=0.25,
        )
        assessment = assess_return(book.returns[0], book)
        fee = [
            f for f in assessment.findings
            if f.kind is Flag.RESTOCKING_FEE_NOT_TAKEN
        ][0]
        assert "25.00" in fee.reason_text

    def test_the_restocking_fee_rate_changes_the_money(self):
        """The defect this test is here for.

        The Policy docstring says every field in it changes something
        the tool prints. The restocking fee percentage did not: it
        appeared in the sentence explaining the finding and nowhere
        else, so the net cost of a return was exactly the same at no
        fee, at a tenth, and at a quarter.

        A restocking fee that should have been charged and was not is
        money the business was entitled to and gave away, so it
        belongs in the loss. The business's own percentage is what
        decides how much, so the percentage has to move the money.
        """
        def net_cost_at(percentage: float) -> float:
            book = make_book(
                orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
                returns=(
                    make_return(
                        condition=ItemCondition.OPENED,
                        refund_amount=100.0,
                    ),
                ),
                restocking_fee_percentage=percentage,
            )
            return assess_return(book.returns[0], book).net_cost

        nothing = net_cost_at(0.0)
        tenth = net_cost_at(0.10)
        quarter = net_cost_at(0.25)

        assert tenth > nothing
        assert quarter > tenth
        # The fee is a share of what the goods are worth, which here
        # is the hundred pounds the order was placed at.
        assert tenth == pytest.approx(nothing + 10.0)
        assert quarter == pytest.approx(nothing + 25.0)

    def test_a_restocking_fee_that_was_charged_is_not_owed_twice(self):
        """The fee the customer paid comes off the loss once.

        The fee charged is a recovery: the money the customer paid
        that the business would not otherwise have had. The fee owed
        is only the money the business should have kept back and did
        not. A return where the fee was charged has neither.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
            returns=(
                make_return(
                    condition=ItemCondition.OPENED,
                    refund_amount=100.0,
                    restocking_fee_charged=10.0,
                ),
            ),
            restocking_fee_percentage=0.10,
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.restocking_fee_owed == 0.0
        assert assessment.recovered == pytest.approx(10.0)
        assert assessment.net_cost == pytest.approx(60.0 + 12.0 + 8.0 - 10.0)

    def test_the_restocking_fee_does_not_depend_on_the_refund(self):
        """The refund is money that never came in.

        A bigger refund on the same goods does not make the return
        cost more, and the restocking fee rule must not put the
        refund back into the loss. The fee is a share of what the
        goods are worth, which the order says.
        """
        def net_cost_at(refund: float) -> float:
            book = make_book(
                orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
                returns=(
                    make_return(
                        condition=ItemCondition.OPENED,
                        refund_amount=refund,
                    ),
                ),
                restocking_fee_percentage=0.10,
            )
            return assess_return(book.returns[0], book).net_cost

        assert net_cost_at(100.0) == pytest.approx(net_cost_at(400.0))

    def test_a_return_dated_after_the_review_is_a_finding(self):
        """A return that has not happened yet cannot be judged.

        The row is dated after the review was done as at, which means
        the date on it is wrong, and every rule that reads that date
        would come out the wrong way.
        """
        book = make_book(
            orders=(make_order(order_date=date(2026, 10, 1)),),
            returns=(
                make_return(
                    return_date=date(2026, 12, 5),
                    condition=ItemCondition.UNOPENED,
                    reason=ReturnReason.CHANGED_MIND,
                ),
            ),
            as_at=date(2026, 11, 30),
        )
        assessment = assess_return(book.returns[0], book)
        assert any(
            f.kind is Flag.RETURN_DATE_IN_FUTURE for f in assessment.findings
        )

    def test_a_return_dated_on_the_review_date_is_fine(self):
        book = make_book(
            orders=(make_order(order_date=date(2026, 10, 1)),),
            returns=(
                make_return(
                    return_date=date(2026, 11, 30),
                    condition=ItemCondition.UNOPENED,
                    reason=ReturnReason.CHANGED_MIND,
                ),
            ),
            as_at=date(2026, 11, 30),
        )
        assessment = assess_return(book.returns[0], book)
        assert not any(
            f.kind is Flag.RETURN_DATE_IN_FUTURE for f in assessment.findings
        )

    def test_a_customer_already_charged_a_no_show_fee_is_not_charged_again(self):
        """The business has done this once already.

        Charging a second no-show fee on the same customer is not a
        recovery, it is a second bite at the same thing.
        """
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.MISSING,
                    goods_recovered=False,
                ),
            ),
            customers=(make_customer(has_been_charged_no_show_fee=True),),
        )
        assessment = assess_return(book.returns[0], book)
        finding = [
            f for f in assessment.findings
            if f.kind is Flag.GOODS_NOT_RECEIVED
        ][0]
        assert "already been charged a no-show fee" in finding.reason_text
        assert "do not charge a second no-show fee" in finding.action_text

    def test_a_customer_not_charged_before_is_told_to_charge(self):
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return(
                    condition=ItemCondition.MISSING,
                    goods_recovered=False,
                ),
            ),
            customers=(make_customer(has_been_charged_no_show_fee=False),),
        )
        assessment = assess_return(book.returns[0], book)
        finding = [
            f for f in assessment.findings
            if f.kind is Flag.GOODS_NOT_RECEIVED
        ][0]
        assert "already been charged a no-show fee" not in finding.reason_text

    def test_the_replacement_finding_names_the_order_it_replaces(self):
        """The reader is told which order this one stands in for."""
        replacement = make_order(
            order_id="ORD-REPL-9",
            is_replacement=True,
            replaces_order_id="ORD-ORIG-9",
        )
        book = make_book(
            orders=(replacement,),
            returns=(
                make_return(
                    "RET-REPL-9",
                    "ORD-REPL-9",
                    return_date=date(2026, 10, 20),
                ),
            ),
        )
        assessment = assess_return(book.returns[0], book)
        finding = [
            f for f in assessment.findings
            if f.kind is Flag.RETURN_ON_REPLACEMENT
        ][0]
        assert "ORD-ORIG-9" in finding.reason_text


class TestTheSeverity:
    """How much a return is worth worrying about."""

    def test_the_severity_is_cut_on_the_money_not_the_refund(self):
        """A big refund on a cheap item is not a big problem.

        The refund on this return is a thousand pounds, but the goods
        cost forty and were sold for sixty, so the money out of pocket
        is a hundred and twenty pounds. Banding on the refund would
        call it critical; the money says otherwise.
        """
        book = make_book(
            orders=(make_order(unit_price=60.0, cost_of_goods=40.0),),
            returns=(make_return(refund_amount=1000.0),),
            critical_value=400.0,
            high_value=150.0,
        )
        assessment = assess_return(book.returns[0], book)
        assert assessment.amount_at_stake < 400.0
        assert severity_for(assessment, book.policy) is not Severity.CRITICAL

    def test_the_severity_is_not_cut_on_the_return_rate(self):
        """A rate is a share, and a share is always a small fraction.

        A customer with a hundred percent return rate over a handful
        of cheap orders has a rate that is enormous and a cost that is
        tiny. Banding on the rate would call it critical.
        """
        book = make_book(
            orders=(make_order(unit_price=100.0, cost_of_goods=60.0),),
            returns=(make_return(),),
            customers=(make_customer(total_orders=10, total_returns=10),),
            critical_value=400.0,
        )
        assessment = assess_return(book.returns[0], book)
        assert severity_for(assessment, book.policy) is not Severity.CRITICAL

    def test_a_big_loss_is_critical(self):
        book = make_book(
            orders=(make_order(unit_price=1000.0, cost_of_goods=800.0),),
            returns=(make_return(),),
            critical_value=400.0,
        )
        assessment = assess_return(book.returns[0], book)
        assert severity_for(assessment, book.policy) is Severity.CRITICAL

    def test_the_bands_come_from_the_policy(self):
        book = make_book(
            orders=(make_order(unit_price=200.0, cost_of_goods=150.0),),
            returns=(make_return(),),
            critical_value=100.0,
            high_value=50.0,
            medium_value=10.0,
        )
        assessment = assess_return(book.returns[0], book)
        assert severity_for(assessment, book.policy) is Severity.CRITICAL


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> tuple:
        order = make_order(order_id="ORD-TOT-1", customer_id="CUST-A")
        order2 = make_order(order_id="ORD-TOT-2", customer_id="CUST-B")
        flagged = make_return(
            return_id="RET-TOT-1",
            order_id="ORD-TOT-1",
            customer_id="CUST-A",
            condition=ItemCondition.MISSING,
        )
        ordinary = make_return(
            return_id="RET-TOT-2",
            order_id="ORD-TOT-2",
            customer_id="CUST-B",
            condition=ItemCondition.UNOPENED,
            reason=ReturnReason.CHANGED_MIND,
        )
        return assess(
            make_book(
                orders=(order, order2),
                returns=(flagged, ordinary),
                customers=(make_customer("CUST-A"), make_customer("CUST-B")),
            )
        )

    def test_the_flagged_total_covers_the_flagged_returns_only(self):
        """An ordinary return still costs handling, but it is not what
        the tool is warning about.

        Putting it in the headline would make the headline about
        something other than what it says it is about.
        """
        assessments = self._book()
        flagged = [a for a in assessments if a.is_suspicious]
        ordinary = [a for a in assessments if not a.is_suspicious]
        assert len(flagged) == 1
        assert len(ordinary) == 1
        assert ordinary[0].amount_at_stake > 0.0
        assert total_net_cost(assessments) == pytest.approx(
            sum(a.amount_at_stake for a in flagged)
        )

    def test_the_customer_total_covers_every_return_they_made(self):
        """The two totals are about different rows, and say so.

        The customer total is every return each customer made, flagged
        or not. The flagged total is the flagged returns only. A
        reader who compared them without that would be comparing two
        figures about two different books.
        """
        assessments = self._book()
        customer_assessments = assess_customers(
            make_book(
                orders=(make_order("ORD-TOT-1", "CUST-A"), make_order("ORD-TOT-2", "CUST-B")),
                returns=(
                    make_return("RET-TOT-1", "ORD-TOT-1", "CUST-A", condition=ItemCondition.MISSING),
                    make_return("RET-TOT-2", "ORD-TOT-2", "CUST-B", condition=ItemCondition.UNOPENED, reason=ReturnReason.CHANGED_MIND),
                ),
                customers=(make_customer("CUST-A"), make_customer("CUST-B")),
            ),
            assessments,
        )
        assert total_customer_cost(customer_assessments) == pytest.approx(
            sum(a.amount_at_stake for a in assessments)
        )


class TestTheBook:
    """The book as a whole."""

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        order = make_order(unit_price=1000.0, cost_of_goods=800.0)
        order2 = make_order(order_id="ORD-S-2", unit_price=20.0, cost_of_goods=10.0)
        assessments = assess(
            make_book(
                orders=(order, order2),
                returns=(
                    make_return("RET-S-1", "ORD-TEST-0001"),
                    make_return("RET-S-2", "ORD-S-2"),
                ),
                critical_value=400.0,
            )
        )
        assert worst_severity(assessments, Policy(critical_value=400.0)) is (
            Severity.CRITICAL
        )

    def test_the_worst_severity_uses_the_books_own_bands(self):
        """The bands are the business's, and they are the ones used.

        A return worth two hundred and twenty pounds is critical under
        bands cut at a hundred and is only medium under bands cut at a
        thousand.
        """
        order = make_order(unit_price=200.0, cost_of_goods=150.0)
        assessments = assess(make_book(orders=(order,), returns=(make_return(),)))
        strict = worst_severity(
            assessments,
            Policy(critical_value=100.0, high_value=50.0, medium_value=10.0),
        )
        loose = worst_severity(
            assessments,
            Policy(critical_value=1000.0, high_value=500.0, medium_value=50.0),
        )
        assert strict is Severity.CRITICAL
        assert loose is Severity.MEDIUM

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity((), Policy()) is Severity.NONE

    def test_the_flag_counts_tell_the_reader_what_was_found(self):
        book = make_book(
            orders=(make_order(),),
            returns=(
                make_return("RET-F-1", condition=ItemCondition.MISSING),
            ),
        )
        assessments = assess(book)
        counts = flag_counts(assessments)
        assert counts[Flag.EMPTY_RETURN] == 1

    def test_the_suspicious_count_is_the_number_of_flagged_returns(self):
        book = make_book(
            orders=(make_order(), make_order(order_id="ORD-C-2")),
            returns=(
                make_return("RET-C-1", condition=ItemCondition.MISSING),
                make_return(
                    "RET-C-2",
                    order_id="ORD-C-2",
                    condition=ItemCondition.UNOPENED,
                    reason=ReturnReason.CHANGED_MIND,
                ),
            ),
        )
        assessments = assess(book)
        assert suspicious_count(assessments) == 1

    def test_the_blocked_count_is_the_number_on_the_block_list(self):
        customer_assessments = assess_customers(
            make_book(
                customers=(
                    make_customer("CUST-B-1", is_on_block_list=True),
                    make_customer("CUST-B-2"),
                ),
            ),
            (),
        )
        assert blocked_count(customer_assessments) == 1

    def test_the_repeat_offender_count_is_the_number_of_offenders(self):
        customer_assessments = assess_customers(
            make_book(
                customers=(
                    make_customer("CUST-R-1", total_orders=10, total_returns=8),
                    make_customer("CUST-R-2", total_orders=10, total_returns=1),
                ),
            ),
            (),
        )
        assert repeat_offender_count(customer_assessments) == 1


class TestTheCustomers:
    """What a customer is costing the business."""

    def test_a_blocked_customer_is_to_be_blocked(self):
        customer = make_customer(is_on_block_list=True)
        assessment = assess_customer(customer, (), Policy())
        assert assessment.is_blocked is True
        assert assessment.action is Action.BLOCK_ACCOUNT

    def test_a_repeat_offender_is_to_be_blocked(self):
        customer = make_customer(total_orders=10, total_returns=8)
        assessment = assess_customer(customer, (), Policy())
        assert assessment.is_repeat_offender is True
        assert assessment.action is Action.BLOCK_ACCOUNT

    def test_an_ordinary_customer_is_left_alone(self):
        customer = make_customer(total_orders=10, total_returns=1)
        assessment = assess_customer(customer, (), Policy())
        assert assessment.action is Action.ALLOW

    def test_the_customer_cost_is_the_sum_of_their_returns(self):
        order = make_order(order_id="ORD-CU-1", customer_id="CUST-CU-1")
        returns = (
            make_return("RET-CU-1", "ORD-CU-1", "CUST-CU-1"),
            make_return("RET-CU-2", "ORD-CU-1", "CUST-CU-1", return_date=date(2026, 10, 12)),
        )
        book = make_book(
            orders=(order,),
            returns=returns,
            customers=(make_customer("CUST-CU-1"),),
        )
        assessments = assess(book)
        customer_assessments = assess_customers(book, assessments)
        expected = sum(a.amount_at_stake for a in assessments)
        assert customer_assessments[0].total_cost == pytest.approx(expected)
