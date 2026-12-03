#!/usr/bin/env python3
"""The demo.

A book of orders and returns, and the report on them. The README quotes
this output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from ret import (  # noqa: E402
    Book,
    Customer,
    ItemCondition,
    Order,
    OrderItem,
    Policy,
    Return,
    ReturnItem,
    ReturnReason,
    assess,
    assess_customers,
    render_report,
)


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        return_window_days=30,
        minimum_orders_for_rate=5,
        repeat_offender_return_rate=0.40,
        handling_cost_per_return=12.00,
        recovery_rate_on_lost_items=0.35,
        restocking_fee_percentage=0.10,
        critical_value=400.0,
        high_value=150.0,
        medium_value=50.0,
        as_at=date(2026, 11, 30),
    )

    orders = (
        # An honest customer. Bought a jacket, did not fit, sent it back
        # unopened within the window.
        Order(
            order_id="ORD-1001",
            customer_id="CUST-100",
            order_date=date(2026, 9, 10),
            items=(
                OrderItem(
                    sku="JKT-BLK-M",
                    quantity=1,
                    unit_price=120.00,
                    cost_of_goods=48.00,
                    payment_card_last4="4412",
                ),
            ),
            shipping_cost=6.50,
        ),
        # An empty box. The headphones were not in it.
        Order(
            order_id="ORD-1002",
            customer_id="CUST-101",
            order_date=date(2026, 9, 12),
            items=(
                OrderItem(
                    sku="HDP-ANC-1",
                    quantity=1,
                    unit_price=349.00,
                    cost_of_goods=186.00,
                    payment_card_last4="8823",
                ),
            ),
            shipping_cost=9.00,
        ),
        # A customer with a high return rate over plenty of orders.
        Order(
            order_id="ORD-1003",
            customer_id="CUST-102",
            order_date=date(2026, 9, 20),
            items=(
                OrderItem(
                    sku="SHO-RUN-42",
                    quantity=1,
                    unit_price=140.00,
                    cost_of_goods=62.00,
                    payment_card_last4="1177",
                ),
            ),
            shipping_cost=7.00,
        ),
        # A customer with a bad rate over very few orders. The rate is
        # a hundred percent and it means nothing, because they have
        # only placed three.
        Order(
            order_id="ORD-1004",
            customer_id="CUST-103",
            order_date=date(2026, 10, 2),
            items=(
                OrderItem(
                    sku="BLN-LMP-1",
                    quantity=1,
                    unit_price=45.00,
                    cost_of_goods=17.00,
                    payment_card_last4="9903",
                ),
            ),
            shipping_cost=4.50,
        ),
        # The original order a replacement was sent against.
        Order(
            order_id="ORD-1005",
            customer_id="CUST-104",
            order_date=date(2026, 9, 25),
            items=(
                OrderItem(
                    sku="TV-55-4K",
                    quantity=1,
                    unit_price=520.00,
                    cost_of_goods=395.00,
                    payment_card_last4="5520",
                ),
            ),
            shipping_cost=25.00,
        ),
        # The replacement for the order above. A new order in its own
        # right.
        Order(
            order_id="ORD-1006",
            customer_id="CUST-104",
            order_date=date(2026, 10, 8),
            items=(
                OrderItem(
                    sku="TV-55-4K",
                    quantity=1,
                    unit_price=520.00,
                    cost_of_goods=395.00,
                    payment_card_last4="5520",
                ),
            ),
            shipping_cost=25.00,
            is_replacement=True,
            replaces_order_id="ORD-1005",
        ),
        # A recovered item. The goods came back and can go on the shelf.
        Order(
            order_id="ORD-1007",
            customer_id="CUST-105",
            order_date=date(2026, 9, 28),
            items=(
                OrderItem(
                    sku="MUG-SET-4",
                    quantity=1,
                    unit_price=32.00,
                    cost_of_goods=11.00,
                    payment_card_last4="6614",
                ),
            ),
            shipping_cost=5.00,
        ),
        # The customer paid the return shipping on this one.
        Order(
            order_id="ORD-1008",
            customer_id="CUST-106",
            order_date=date(2026, 10, 6),
            items=(
                OrderItem(
                    sku="DUM-BELT-1",
                    quantity=1,
                    unit_price=58.00,
                    cost_of_goods=19.00,
                    payment_card_last4="7738",
                ),
            ),
            shipping_cost=5.50,
        ),
        # A blocklisted customer with a big order.
        Order(
            order_id="ORD-1009",
            customer_id="CUST-107",
            order_date=date(2026, 9, 14),
            items=(
                OrderItem(
                    sku="DRL-HAMMER-1",
                    quantity=1,
                    unit_price=189.00,
                    cost_of_goods=104.00,
                    payment_card_last4="2091",
                ),
            ),
            shipping_cost=12.00,
        ),
        # A blocklisted customer whose goods never came back. They have
        # already paid a no-show fee once.
        Order(
            order_id="ORD-1014",
            customer_id="CUST-107",
            order_date=date(2026, 10, 9),
            items=(
                OrderItem(
                    sku="ROB-VAC-1",
                    quantity=1,
                    unit_price=430.00,
                    cost_of_goods=268.00,
                    payment_card_last4="2091",
                ),
            ),
            shipping_cost=18.00,
        ),
        # A small, ordinary return. The order carried a discount, and a
        # discount given away comes straight back on a return.
        Order(
            order_id="ORD-1010",
            customer_id="CUST-108",
            order_date=date(2026, 10, 18),
            items=(
                OrderItem(
                    sku="PEN-BLU-3",
                    quantity=1,
                    unit_price=8.50,
                    cost_of_goods=2.00,
                    payment_card_last4="3345",
                ),
            ),
            shipping_cost=2.50,
            discount=3.00,
        ),
        # A high-value order from a customer who refunds to another card.
        Order(
            order_id="ORD-1011",
            customer_id="CUST-109",
            order_date=date(2026, 10, 1),
            items=(
                OrderItem(
                    sku="LAP-14-PRO",
                    quantity=1,
                    unit_price=1850.00,
                    cost_of_goods=1420.00,
                    payment_card_last4="8470",
                ),
            ),
            shipping_cost=0.00,
        ),
        # An order that has been returned twice. The customer handed
        # the same item back and was refunded for it twice.
        Order(
            order_id="ORD-1012",
            customer_id="CUST-102",
            order_date=date(2026, 10, 11),
            items=(
                OrderItem(
                    sku="CAB-PLY-1",
                    quantity=1,
                    unit_price=410.00,
                    cost_of_goods=245.00,
                    payment_card_last4="1177",
                ),
            ),
            shipping_cost=22.00,
        ),
        # An order where the customer says the item was faulty and the
        # item comes back unopened.
        Order(
            order_id="ORD-1013",
            customer_id="CUST-109",
            order_date=date(2026, 10, 21),
            items=(
                OrderItem(
                    sku="KTL-1.7L-1",
                    quantity=1,
                    unit_price=95.00,
                    cost_of_goods=41.00,
                    payment_card_last4="8470",
                ),
            ),
            shipping_cost=8.00,
        ),
    )

    returns = (
        # Honest. Unopened, inside the window, restocking fee taken.
        Return(
            return_id="RET-2001",
            order_id="ORD-1001",
            customer_id="CUST-100",
            return_date=date(2026, 9, 22),
            items=(
                ReturnItem(
                    sku="JKT-BLK-M",
                    quantity=1,
                    condition=ItemCondition.UNOPENED,
                    resale_value=30.00,
                ),
            ),
            reason=ReturnReason.CHANGED_MIND,
            refund_amount=120.00,
            restocking_fee_charged=12.00,
        ),
        # The box came back with nothing in it.
        Return(
            return_id="RET-2002",
            order_id="ORD-1002",
            customer_id="CUST-101",
            return_date=date(2026, 9, 26),
            items=(
                ReturnItem(
                    sku="HDP-ANC-1",
                    quantity=1,
                    condition=ItemCondition.MISSING,
                ),
            ),
            reason=ReturnReason.FAULTY,
            refund_amount=349.00,
        ),
        # The first return on the order that is returned twice.
        Return(
            return_id="RET-2013",
            order_id="ORD-1012",
            customer_id="CUST-102",
            return_date=date(2026, 10, 20),
            items=(
                ReturnItem(
                    sku="CAB-PLY-1",
                    quantity=1,
                    condition=ItemCondition.OPENED,
                    resale_value=150.00,
                ),
            ),
            reason=ReturnReason.CHANGED_MIND,
            refund_amount=410.00,
            restocking_fee_charged=41.00,
        ),
        # The repeated return from the customer with a high rate.
        Return(
            return_id="RET-2003",
            order_id="ORD-1003",
            customer_id="CUST-102",
            return_date=date(2026, 10, 1),
            items=(
                ReturnItem(
                    sku="SHO-RUN-42",
                    quantity=1,
                    condition=ItemCondition.USED,
                ),
            ),
            reason=ReturnReason.FAULTY,
            refund_amount=140.00,
        ),
        # The customer with three orders and two returns back. The rate
        # looks terrible and means nothing.
        Return(
            return_id="RET-2004",
            order_id="ORD-1004",
            customer_id="CUST-103",
            return_date=date(2026, 10, 15),
            items=(
                ReturnItem(
                    sku="BLN-LMP-1",
                    quantity=1,
                    condition=ItemCondition.OPENED,
                    resale_value=9.00,
                ),
            ),
            reason=ReturnReason.CHANGED_MIND,
            refund_amount=45.00,
            restocking_fee_charged=4.50,
        ),
        # The original television came back and was replaced.
        Return(
            return_id="RET-2005",
            order_id="ORD-1005",
            customer_id="CUST-104",
            return_date=date(2026, 10, 3),
            items=(
                ReturnItem(
                    sku="TV-55-4K",
                    quantity=1,
                    condition=ItemCondition.USED,
                    resale_value=180.00,
                ),
            ),
            reason=ReturnReason.FAULTY,
            refund_amount=520.00,
        ),
        # The replacement came straight back too. This is the return
        # against the replacement order, and it is a separate event
        # from the original.
        Return(
            return_id="RET-2006",
            order_id="ORD-1006",
            customer_id="CUST-104",
            return_date=date(2026, 10, 25),
            items=(
                ReturnItem(
                    sku="TV-55-4K",
                    quantity=1,
                    condition=ItemCondition.USED,
                ),
            ),
            reason=ReturnReason.FAULTY,
            refund_amount=520.00,
        ),
        # The goods came back and can go back on the shelf.
        Return(
            return_id="RET-2007",
            order_id="ORD-1007",
            customer_id="CUST-105",
            return_date=date(2026, 10, 9),
            items=(
                ReturnItem(
                    sku="MUG-SET-4",
                    quantity=1,
                    condition=ItemCondition.OPENED,
                    resale_value=7.00,
                ),
            ),
            reason=ReturnReason.CHANGED_MIND,
            refund_amount=32.00,
            restocking_fee_charged=3.20,
        ),
        # The customer paid the return shipping.
        Return(
            return_id="RET-2008",
            order_id="ORD-1008",
            customer_id="CUST-106",
            return_date=date(2026, 10, 20),
            items=(
                ReturnItem(
                    sku="DUM-BELT-1",
                    quantity=1,
                    condition=ItemCondition.USED,
                ),
            ),
            reason=ReturnReason.NOT_AS_DESCRIBED,
            refund_amount=58.00,
            customer_paid_return_shipping=True,
        ),
        # A blocklisted customer. The goods came back, so it is not a
        # lost item, whatever else is true of the customer.
        Return(
            return_id="RET-2009",
            order_id="ORD-1009",
            customer_id="CUST-107",
            return_date=date(2026, 9, 30),
            items=(
                ReturnItem(
                    sku="DRL-HAMMER-1",
                    quantity=1,
                    condition=ItemCondition.USED,
                    resale_value=40.00,
                ),
            ),
            reason=ReturnReason.NOT_AS_DESCRIBED,
            refund_amount=189.00,
        ),
        # Small, ordinary, inside the window.
        Return(
            return_id="RET-2010",
            order_id="ORD-1010",
            customer_id="CUST-108",
            return_date=date(2026, 10, 24),
            items=(
                ReturnItem(
                    sku="PEN-BLU-3",
                    quantity=1,
                    condition=ItemCondition.OPENED,
                    resale_value=0.50,
                ),
            ),
            reason=ReturnReason.CHANGED_MIND,
            refund_amount=8.50,
        ),
        # The goods never came back, and the refund is going to a
        # different card.
        Return(
            return_id="RET-2011",
            order_id="ORD-1011",
            customer_id="CUST-109",
            return_date=date(2026, 11, 20),
            items=(
                ReturnItem(
                    sku="LAP-14-PRO",
                    quantity=1,
                    condition=ItemCondition.MISSING,
                ),
            ),
            reason=ReturnReason.FAULTY,
            refund_amount=1850.00,
            goods_recovered=False,
            refund_card_last4="1122",
        ),
        # The second return on the same order. The goods have already
        # been given back and paid for.
        Return(
            return_id="RET-2014",
            order_id="ORD-1012",
            customer_id="CUST-102",
            return_date=date(2026, 10, 28),
            items=(
                ReturnItem(
                    sku="CAB-PLY-1",
                    quantity=1,
                    condition=ItemCondition.OPENED,
                    resale_value=150.00,
                ),
            ),
            reason=ReturnReason.CHANGED_MIND,
            refund_amount=410.00,
            restocking_fee_charged=41.00,
        ),
        # Says faulty, comes back unopened.
        Return(
            return_id="RET-2015",
            order_id="ORD-1013",
            customer_id="CUST-109",
            return_date=date(2026, 11, 2),
            items=(
                ReturnItem(
                    sku="KTL-1.7L-1",
                    quantity=1,
                    condition=ItemCondition.UNOPENED,
                    resale_value=25.00,
                ),
            ),
            reason=ReturnReason.FAULTY,
            refund_amount=95.00,
        ),
        # The goods never came back, from a customer who has already
        # been charged a no-show fee once. Charging it again would be a
        # second bite at the same thing.
        Return(
            return_id="RET-2016",
            order_id="ORD-1014",
            customer_id="CUST-107",
            return_date=date(2026, 11, 12),
            items=(
                ReturnItem(
                    sku="ROB-VAC-1",
                    quantity=1,
                    condition=ItemCondition.MISSING,
                ),
            ),
            reason=ReturnReason.FAULTY,
            refund_amount=430.00,
            goods_recovered=False,
        ),
    )

    customers = (
        # Honest. Twelve orders, one return.
        Customer(
            customer_id="CUST-100",
            since=date(2023, 4, 2),
            total_orders=12,
            total_returns=1,
            lifetime_value=2_450.00,
        ),
        # One return, the box was empty.
        Customer(
            customer_id="CUST-101",
            since=date(2025, 11, 8),
            total_orders=2,
            total_returns=1,
            lifetime_value=349.00,
        ),
        # A high rate over plenty of orders. Nine orders, six returns.
        Customer(
            customer_id="CUST-102",
            since=date(2024, 6, 14),
            total_orders=9,
            total_returns=6,
            lifetime_value=1_180.00,
        ),
        # Two returns in three orders. A hundred percent, and no
        # meaning at all.
        Customer(
            customer_id="CUST-103",
            since=date(2026, 9, 1),
            total_orders=3,
            total_returns=2,
            lifetime_value=150.00,
        ),
        # Two returns, both of the same item, one of them a replacement.
        Customer(
            customer_id="CUST-104",
            since=date(2024, 2, 19),
            total_orders=14,
            total_returns=2,
            lifetime_value=3_900.00,
        ),
        # One ordinary return.
        Customer(
            customer_id="CUST-105",
            since=date(2023, 12, 5),
            total_orders=21,
            total_returns=4,
            lifetime_value=4_100.00,
        ),
        # One return, and they paid the shipping.
        Customer(
            customer_id="CUST-106",
            since=date(2025, 3, 21),
            total_orders=7,
            total_returns=1,
            lifetime_value=890.00,
        ),
        # On the block list, and has already been charged a no-show fee.
        Customer(
            customer_id="CUST-107",
            since=date(2023, 8, 30),
            total_orders=31,
            total_returns=19,
            lifetime_value=6_700.00,
            is_on_block_list=True,
            has_been_charged_no_show_fee=True,
        ),
        # One small return.
        Customer(
            customer_id="CUST-108",
            since=date(2026, 8, 11),
            total_orders=4,
            total_returns=1,
            lifetime_value=120.00,
        ),
        # One return, and the money is going to the wrong card.
        Customer(
            customer_id="CUST-109",
            since=date(2024, 10, 3),
            total_orders=8,
            total_returns=3,
            lifetime_value=11_400.00,
        ),
    )

    return Book(
        orders=orders,
        returns=returns,
        customers=customers,
        policy=policy,
    )


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    customer_assessments = assess_customers(book, assessments)
    print(render_report(assessments, customer_assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
