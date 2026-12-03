"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a total that does not say what it covers,
a return labelled one way and told to do another, and a figure that
does not add up.
"""

from __future__ import annotations

from datetime import date

from ret import (
    Action,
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
    render_book,
    render_customers,
    render_report,
    render_return,
    render_returns,
)


def make_order(
    order_id: str,
    customer_id: str,
    sku: str = "SKU-1",
    unit_price: float = 100.00,
    cost_of_goods: float = 60.00,
    payment_card_last4: str = "4412",
    shipping_cost: float = 8.00,
    order_date: date = date(2026, 10, 1),
    is_replacement: bool = False,
) -> Order:
    """An order the tests can vary."""
    return Order(
        order_id=order_id,
        customer_id=customer_id,
        order_date=order_date,
        items=(
            OrderItem(
                sku=sku,
                quantity=1,
                unit_price=unit_price,
                cost_of_goods=cost_of_goods,
                payment_card_last4=payment_card_last4,
            ),
        ),
        shipping_cost=shipping_cost,
    )


def make_return(
    return_id: str,
    order_id: str,
    customer_id: str,
    return_date: date = date(2026, 10, 10),
    sku: str = "SKU-1",
    condition: ItemCondition = ItemCondition.OPENED,
    resale_value: float = 0.0,
    reason: ReturnReason = ReturnReason.CHANGED_MIND,
    refund_amount: float = 100.00,
    customer_paid_return_shipping: bool = False,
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
                quantity=1,
                condition=condition,
                resale_value=resale_value,
            ),
        ),
        reason=reason,
        refund_amount=refund_amount,
        customer_paid_return_shipping=customer_paid_return_shipping,
        refund_card_last4=refund_card_last4,
        goods_recovered=goods_recovered,
    )


def make_customer(
    customer_id: str,
    total_orders: int = 10,
    total_returns: int = 1,
    is_on_block_list: bool = False,
) -> Customer:
    """A customer the tests can vary."""
    return Customer(
        customer_id=customer_id,
        since=date(2024, 1, 1),
        total_orders=total_orders,
        total_returns=total_returns,
        lifetime_value=500.00,
        is_on_block_list=is_on_block_list,
    )


def build_book() -> Book:
    """A book with one of everything."""
    orders = (
        make_order("ORD-RPT-1", "CUST-RPT-1"),
        make_order("ORD-RPT-2", "CUST-RPT-2"),
        make_order("ORD-RPT-3", "CUST-RPT-3", unit_price=800.0, cost_of_goods=600.0),
        make_order("ORD-RPT-4", "CUST-RPT-4"),
    )
    returns = (
        # Ordinary.
        make_return(
            "RET-RPT-1",
            "ORD-RPT-1",
            "CUST-RPT-1",
            condition=ItemCondition.UNOPENED,
            reason=ReturnReason.CHANGED_MIND,
        ),
        # Empty box.
        make_return(
            "RET-RPT-2",
            "ORD-RPT-2",
            "CUST-RPT-2",
            condition=ItemCondition.MISSING,
            reason=ReturnReason.FAULTY,
        ),
        # Big and lost.
        make_return(
            "RET-RPT-3",
            "ORD-RPT-3",
            "CUST-RPT-3",
            condition=ItemCondition.MISSING,
            goods_recovered=False,
        ),
        # The customer paid the return shipping.
        make_return(
            "RET-RPT-4",
            "ORD-RPT-4",
            "CUST-RPT-4",
            condition=ItemCondition.USED,
            reason=ReturnReason.NOT_AS_DESCRIBED,
            customer_paid_return_shipping=True,
        ),
    )
    customers = (
        make_customer("CUST-RPT-1"),
        make_customer("CUST-RPT-2", total_orders=10, total_returns=8),
        make_customer("CUST-RPT-3", total_orders=10, total_returns=6),
        make_customer("CUST-RPT-4", total_orders=10, total_returns=3),
    )
    return Book(
        orders=orders,
        returns=returns,
        customers=customers,
        policy=Policy(
            critical_value=400.0,
            high_value=150.0,
            medium_value=50.0,
            minimum_orders_for_rate=5,
        ),
    )


def _assessments():
    book = build_book()
    return assess(book), assess_customers(book, assess(book))


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_returns(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        assert f"{len(assessments)} returns on the book" in text

    def test_it_counts_the_flagged_returns(self):
        assessments, customers = _assessments()
        flagged = sum(1 for a in assessments if a.is_suspicious)
        text = render_book(assessments, customers, Policy())
        assert f"{flagged} of them carry a finding" in text

    def test_it_counts_the_ordinary_returns(self):
        assessments, customers = _assessments()
        ordinary = sum(1 for a in assessments if not a.is_suspicious)
        text = render_book(assessments, customers, Policy())
        assert f"{ordinary} of them look ordinary" in text

    def test_the_totals_say_how_many_returns_they_cover(self):
        """A total without a population is a number the reader has to
        guess at.
        """
        assessments, customers = _assessments()
        flagged = sum(1 for a in assessments if a.is_suspicious)
        text = render_book(assessments, customers, Policy())
        assert f"the {flagged} flagged returns" in text
        assert f"the {len(customers)} customers on the book" in text

    def test_the_two_totals_cover_different_books_and_say_so(self):
        """The flagged total and the customer total are about
        different rows, and the report names both populations.

        A reader who compared them without that would be comparing two
        figures about two different sets of returns.
        """
        assessments, customers = _assessments()
        flagged = sum(1 for a in assessments if a.is_suspicious)
        text = render_book(assessments, customers, Policy())
        lines = [
            line
            for line in text.splitlines()
            if "flagged returns" in line or "customers on the book cost" in line
        ]
        assert len(lines) == 2
        assert f"the {flagged} flagged returns" in lines[0]
        assert f"the {len(customers)} customers on the book" in lines[1]

    def test_it_names_the_worst_severity(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        assert "the worst of them is critical" in text

    def test_it_lists_the_findings_it_found(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        assert "the findings on the book are:" in text

    def test_it_counts_the_repeat_offenders(self):
        assessments, customers = _assessments()
        offenders = sum(1 for c in customers if c.is_repeat_offender)
        text = render_book(assessments, customers, Policy())
        assert f"{offenders} of the customers are repeat offenders" in text

    def test_it_counts_the_blocked_customers(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        assert "0 of the customers are already on the block list" in text


class TestTheAttentionList:
    """The returns the reader should open."""

    def test_it_lists_the_flagged_returns(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "RET-RPT-2" in attention
        assert "RET-RPT-3" in attention

    def test_it_does_not_list_the_ordinary_returns(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "RET-RPT-1" not in attention
        assert "RET-RPT-4" not in attention

    def test_the_figure_beside_a_return_is_the_money_out_of_pocket(self):
        """One measure on every return.

        The refund is a different measure, and it is not available in
        the same way: the money out of pocket is what the business
        can actually lose.
        """
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        for assessment in assessments:
            if assessment.is_suspicious:
                assert f"{assessment.amount_at_stake:,.2f}" in attention

    def test_it_says_what_to_do_about_each_return(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        assert Action.REFUSE_REFUND.value in text

    def test_the_returns_are_in_the_worst_first(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        positions = [
            attention.index("RET-RPT-3"),
            attention.index("RET-RPT-2"),
        ]
        assert positions == sorted(positions)


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 2

    def test_it_explains_the_empty_box(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        assert "no goods in it is a refund with nothing behind it" in text

    def test_it_explains_the_goods_that_never_came_back(self):
        assessments, customers = _assessments()
        text = render_book(assessments, customers, Policy())
        assert "never received the items for" in text


class TestTheReturnBlock:
    """One return's own block."""

    def _block(self, return_id: str) -> list[str]:
        assessments, customers = _assessments()
        for assessment in assessments:
            if assessment.ret.return_id == return_id:
                return render_return(assessment, Policy())
        raise AssertionError(f"no return {return_id}")

    def test_it_shows_the_dates_and_the_customer(self):
        block = self._block("RET-RPT-1")
        text = "\n".join(block)
        assert "2026-10-01" in text
        assert "2026-10-10" in text
        assert "CUST-RPT-1" in text

    def test_the_parts_add_up_to_the_net_cost(self):
        """The lines in the block have to agree with the line below
        them.

        A reader who adds up the parts and gets a different number
        from the net cost is reading a report that does not add up.
        The profit forgone is on the block but it is not part of the
        cash, so it is not one of the lines that add up.
        """
        block = self._block("RET-RPT-3")
        amounts = {}
        for line in block:
            parts = line.strip().split()
            if len(parts) >= 2:
                label = " ".join(parts[:-1])
                if label in (
                    "goods lost",
                    "profit forgone",
                    "handling",
                    "shipping",
                    "recovered",
                    "net cost",
                ):
                    amounts[label] = float(parts[-1])
        assert "net cost" in amounts
        assert amounts["net cost"] == round(
            amounts["goods lost"]
            + amounts["handling"]
            + amounts["shipping"]
            - amounts["recovered"],
            2,
        )

    def test_the_profit_foregone_is_labelled_as_profit_and_not_as_cost(self):
        """The reader has to be able to tell the two apart.

        The profit the business gave up is a real loss, but it is not
        cash, and the block must not call it a cost. The cost of the
        goods is already in the loss on the goods, so calling this
        "margin missed" and adding it to the net cost counted the cost
        of the goods twice.
        """
        block = self._block("RET-RPT-3")
        text = "\n".join(block)
        assert "profit forgone" in text
        assert "margin missed" not in text

    def test_it_shows_no_shipping_where_the_customer_paid_it(self):
        """The retailer paid the shipping out, not the customer."""
        block = self._block("RET-RPT-4")
        text = "\n".join(block)
        assert "shipping         0.00" in text

    def test_it_says_what_to_do(self):
        block = self._block("RET-RPT-2")
        text = "\n".join(block)
        assert f"verdict          {Action.REFUSE_REFUND.value}" in text

    def test_an_ordinary_return_says_it_has_no_findings(self):
        block = self._block("RET-RPT-1")
        text = "\n".join(block)
        assert "finding            none" in text

    def test_a_flagged_return_lists_its_findings(self):
        block = self._block("RET-RPT-2")
        text = "\n".join(block)
        assert "finding            empty_return" in text


class TestTheCustomerBlock:
    """One customer's own block."""

    def test_a_customer_under_the_floor_is_told_the_rate_means_nothing(self):
        """Two orders and one return is not a track record."""
        book = Book(
            orders=(),
            returns=(),
            customers=(make_customer("CUST-LOW", total_orders=2, total_returns=1),),
            policy=Policy(minimum_orders_for_rate=5),
        )
        text = render_customers(assess_customers(book, ()))
        assert "not enough orders for the rate to mean anything" in text

    def test_a_customer_over_the_floor_is_given_their_rate(self):
        book = Book(
            orders=(),
            returns=(),
            customers=(make_customer("CUST-HIGH", total_orders=10, total_returns=4),),
            policy=Policy(minimum_orders_for_rate=5),
        )
        text = render_customers(assess_customers(book, ()))
        assert "return rate      40%" in text

    def test_a_blocked_customer_says_so(self):
        book = Book(
            orders=(),
            returns=(),
            customers=(make_customer("CUST-BLK", is_on_block_list=True),),
            policy=Policy(),
        )
        text = render_customers(assess_customers(book, ()))
        assert "on the block list yes" in text
        assert "verdict          block the account" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        assessments, customers = _assessments()
        text = render_report(assessments, customers, Policy())
        for heading in (
            "ECOMMERCE RETURN FRAUD SCANNER",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE FINDINGS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE RETURNS",
            "THE CUSTOMERS",
        ):
            assert heading in text

    def test_it_explains_every_finding_kind(self):
        assessments, customers = _assessments()
        text = render_report(assessments, customers, Policy())
        for kind in (
            "empty_return",
            "wrong_item",
            "duplicate_return",
            "suspect_reason",
            "outside_window",
            "return_on_replacement",
            "card_mismatch",
            "goods_not_received",
        ):
            assert kind in text

    def test_it_explains_every_severity(self):
        assessments, customers = _assessments()
        text = render_report(assessments, customers, Policy())
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_return_gets_a_block(self):
        assessments, customers = _assessments()
        text = render_report(assessments, customers, Policy())
        for number in ("RET-RPT-1", "RET-RPT-2", "RET-RPT-3", "RET-RPT-4"):
            assert number in text

    def test_every_customer_gets_a_block(self):
        assessments, customers = _assessments()
        text = render_report(assessments, customers, Policy())
        for number in ("CUST-RPT-1", "CUST-RPT-2", "CUST-RPT-3", "CUST-RPT-4"):
            assert number in text

    def test_an_empty_book_does_not_crash(self):
        book = Book(orders=(), returns=(), customers=(), policy=Policy())
        assessments = assess(book)
        customers = assess_customers(book, assessments)
        text = render_report(assessments, customers, book.policy)
        assert "0 returns on the book" in text
