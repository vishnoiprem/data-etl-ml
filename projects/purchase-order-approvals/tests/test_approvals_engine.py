"""The engine: who has to approve it, and where it has got to."""

from datetime import date
from decimal import Decimal

import pytest

from approvals import ApprovalPolicy, PurchaseOrder, Supplier, assess, queue

AS_OF = date(2026, 11, 30)

POLICY = ApprovalPolicy(
    department_limit=Decimal("5000.00"),
    finance_limit=Decimal("50000.00"),
    director_limit=Decimal("200000.00"),
    chase_after_days=3,
    chase_value=Decimal("5000.00"),
    quote_threshold=Decimal("10000.00"),
)


def order(reference: str = "PO-1041", **kwargs) -> PurchaseOrder:
    defaults = {
        "description": "plasterboard, 200 boxes",
        "department": "building supplies",
        "amount": Decimal("8400.00"),
        "raised_by": "A. Fenwick",
        "raised_on": date(2026, 11, 24),
        "supplier": "Marchmont Contracts",
        "policy_breaches": (),
    }
    defaults.update(kwargs)
    return PurchaseOrder(reference=reference, **defaults)


def roles(assessment) -> list[str]:
    return [step.role for step in assessment.chain]


class TestTheChain:
    def test_a_small_order_goes_to_the_budget_holder_alone(self):
        result = assess(order(amount=Decimal("1200.00")), POLICY, AS_OF)
        assert roles(result) == ["budget holder"]

    def test_an_order_over_the_department_limit_needs_finance(self):
        result = assess(order(amount=Decimal("8400.00")), POLICY, AS_OF)
        assert roles(result) == ["budget holder", "finance"]

    def test_an_order_over_the_finance_limit_needs_the_director(self):
        result = assess(order(amount=Decimal("96000.00")), POLICY, AS_OF)
        assert roles(result) == ["budget holder", "finance", "director"]

    def test_an_order_over_the_director_limit_needs_the_board(self):
        result = assess(order(amount=Decimal("240000.00")), POLICY, AS_OF)
        assert roles(result) == ["budget holder", "finance", "director", "board"]

    def test_an_order_exactly_on_the_limit_does_not_need_the_next_approver(self):
        # The limit is the most the budget holder can approve, so an
        # order of exactly that amount is still within it.
        result = assess(order(amount=Decimal("5000.00")), POLICY, AS_OF)
        assert roles(result) == ["budget holder"]

    def test_the_budget_holder_is_always_first(self):
        result = assess(order(amount=Decimal("240000.00")), POLICY, AS_OF)
        assert roles(result)[0] == "budget holder"

    def test_a_risky_supplier_needs_somebody_senior_however_small_the_order(self):
        result = assess(
            order(amount=Decimal("1200.00")),
            POLICY,
            AS_OF,
            supplier=Supplier(name="Harbour Metals", risky=True),
        )
        assert "director" in roles(result)

    def test_a_risky_supplier_does_not_get_the_director_twice(self):
        result = assess(
            order(amount=Decimal("240000.00")),
            POLICY,
            AS_OF,
            supplier=Supplier(name="Harbour Metals", risky=True),
        )
        assert roles(result).count("director") == 1

    def test_an_unapproved_supplier_needs_vetting(self):
        result = assess(
            order(amount=Decimal("1200.00")),
            POLICY,
            AS_OF,
            supplier=Supplier(name="Brightwater Packaging", approved=False),
        )
        assert "supplier vetting" in roles(result)

    def test_the_vetting_comes_after_the_money_approvers(self):
        # The vetting is a reason to be careful, not a bigger amount.
        result = assess(
            order(amount=Decimal("8400.00")),
            POLICY,
            AS_OF,
            supplier=Supplier(name="Brightwater Packaging", approved=False),
        )
        assert roles(result) == ["budget holder", "finance", "supplier vetting"]


class TestWhereItIs:
    def test_a_new_order_is_at_the_first_step(self):
        result = assess(order(), POLICY, AS_OF)
        assert result.current_step == 0
        assert result.waiting_on_role == "budget holder"

    def test_one_approval_moves_it_to_the_second_step(self):
        result = assess(order(), POLICY, AS_OF, approvals_given=1)
        assert result.current_step == 1
        assert result.waiting_on_role == "finance"

    def test_an_order_is_approved_when_the_chain_is_done(self):
        result = assess(order(), POLICY, AS_OF, approvals_given=2)
        assert result.approved is True
        assert result.waiting_on == "nobody"

    def test_an_order_with_more_approvals_than_steps_is_still_approved(self):
        result = assess(order(), POLICY, AS_OF, approvals_given=9)
        assert result.approved is True

    def test_a_rejected_order_is_not_pending(self):
        result = assess(order(), POLICY, AS_OF, rejected=True)
        assert result.rejected is True
        assert result.approved is False
        assert result.waiting_on == "nobody"

    def test_a_rejected_order_is_not_stuck(self):
        result = assess(
            order(raised_on=date(2026, 1, 1)), POLICY, AS_OF, rejected=True
        )
        assert result.is_stuck is False


class TestHowLong:
    def test_the_days_are_counted_from_the_day_it_was_raised(self):
        result = assess(order(raised_on=date(2026, 11, 24)), POLICY, AS_OF)
        assert result.days_waiting == 6

    def test_an_order_raised_today_has_waited_no_days(self):
        result = assess(order(raised_on=AS_OF), POLICY, AS_OF)
        assert result.days_waiting == 0

    def test_the_days_are_never_negative(self):
        result = assess(order(raised_on=date(2026, 12, 20)), POLICY, AS_OF)
        assert result.days_waiting == 0
        assert result.days_waiting >= 0

    def test_the_day_asked_for_is_the_one_used(self):
        result = assess(order(raised_on=date(2026, 11, 24)), POLICY, date(2026, 12, 1))
        assert result.days_waiting == 7


class TestWhatCountsAsStuck:
    def test_an_order_waiting_within_the_limit_is_not_stuck(self):
        result = assess(order(raised_on=date(2026, 11, 29)), POLICY, AS_OF)
        assert result.is_stuck is False

    def test_an_order_waiting_past_the_limit_is_stuck(self):
        result = assess(order(raised_on=date(2026, 11, 20)), POLICY, AS_OF)
        assert result.is_stuck is True

    def test_an_order_waiting_exactly_the_limit_is_not_stuck(self):
        result = assess(order(raised_on=date(2026, 11, 27)), POLICY, AS_OF)
        assert result.days_waiting == 3
        assert result.is_stuck is False

    def test_a_small_order_waiting_a_long_time_is_stuck_but_not_worth_chasing(self):
        # It has been waiting too long. That is a fact about the clock.
        # Whether anybody should do anything about it is a different
        # question, and the answer here is no.
        result = assess(
            order(amount=Decimal("320.00"), raised_on=date(2026, 11, 1)),
            POLICY,
            AS_OF,
        )
        assert result.is_stuck is True
        assert result.is_worth_chasing is False

    def test_a_big_order_waiting_a_long_time_is_worth_chasing(self):
        result = assess(
            order(amount=Decimal("21500.00"), raised_on=date(2026, 11, 20)),
            POLICY,
            AS_OF,
        )
        assert result.is_worth_chasing is True

    def test_a_big_order_raised_today_is_not_worth_chasing(self):
        result = assess(order(amount=Decimal("21500.00"), raised_on=AS_OF), POLICY, AS_OF)
        assert result.is_worth_chasing is False


class TestTheReasons:
    def test_an_order_over_the_department_limit_says_so(self):
        result = assess(order(amount=Decimal("8400.00")), POLICY, AS_OF)
        assert any(
            "over the 5,000.00 the budget holder can approve" in r
            for r in result.reasons
        )

    def test_an_order_over_the_limit_is_not_said_to_be_within_it(self):
        # The fallback reason says an order is within the limit. That
        # must not be said about an order that is over it.
        result = assess(order(amount=Decimal("8400.00")), POLICY, AS_OF)
        assert not any("within the" in r for r in result.reasons)

    def test_an_order_over_the_finance_limit_says_so(self):
        result = assess(order(amount=Decimal("96000.00")), POLICY, AS_OF)
        assert any("finance can approve" in r for r in result.reasons)

    def test_an_order_over_the_director_limit_says_so(self):
        result = assess(order(amount=Decimal("240000.00")), POLICY, AS_OF)
        assert any("director can approve" in r for r in result.reasons)

    def test_a_small_order_says_it_is_within_the_limit(self):
        result = assess(order(amount=Decimal("1200.00")), POLICY, AS_OF)
        assert any("within the" in r for r in result.reasons)

    def test_a_risky_supplier_is_named_in_the_reason(self):
        result = assess(
            order(),
            POLICY,
            AS_OF,
            supplier=Supplier(name="Harbour Metals", risky=True),
        )
        assert any("Harbour Metals" in r and "difficult" in r for r in result.reasons)

    def test_an_unapproved_supplier_is_named_in_the_reason(self):
        result = assess(
            order(),
            POLICY,
            AS_OF,
            supplier=Supplier(name="Brightwater Packaging", approved=False),
        )
        assert any("approved list" in r for r in result.reasons)

    def test_a_split_purchase_says_so(self):
        result = assess(
            order(policy_breaches=("split purchase",)), POLICY, AS_OF
        )
        assert any("split" in r for r in result.reasons)

    def test_a_single_quote_says_so_only_over_the_threshold(self):
        result = assess(
            order(amount=Decimal("14200.00"), policy_breaches=("single quote",)),
            POLICY,
            AS_OF,
        )
        assert any("one quote" in r for r in result.reasons)

    def test_a_single_quote_under_the_threshold_is_not_raised(self):
        result = assess(
            order(amount=Decimal("900.00"), policy_breaches=("single quote",)),
            POLICY,
            AS_OF,
        )
        assert not any("one quote" in r for r in result.reasons)

    def test_a_rush_order_says_so(self):
        result = assess(order(policy_breaches=("rush order",)), POLICY, AS_OF)
        assert any("bought now" in r for r in result.reasons)


class TestTheWholeQueue:
    def test_the_queue_holds_every_order(self):
        orders = [order("A"), order("B")]
        result = queue(orders, POLICY, AS_OF)
        assert len(result.orders) == 2

    def test_the_pending_orders_are_the_ones_not_decided(self):
        orders = [order("A"), order("B"), order("C")]
        result = queue(
            orders,
            POLICY,
            AS_OF,
            approvals_given={"A": 2},
            rejected={"C"},
        )
        assert [a.reference for a in result.pending] == ["B"]

    def test_the_value_waiting_is_the_sum_over_the_pending_orders(self):
        orders = [
            order("A", amount=Decimal("1000.00")),
            order("B", amount=Decimal("2000.00")),
            order("C", amount=Decimal("9000.00")),
        ]
        result = queue(
            orders,
            POLICY,
            AS_OF,
            approvals_given={"A": 2},
        )
        assert result.total_pending_value == Decimal("2000.00") + Decimal("9000.00")

    def test_the_value_chasing_is_not_the_value_waiting(self):
        # A big order waiting, and a small one waiting. The small one
        # is waiting too long but is not worth chasing, so the two
        # totals are different figures.
        orders = [
            order(
                "Big",
                amount=Decimal("20000.00"),
                raised_on=date(2026, 11, 1),
            ),
            order(
                "Small",
                amount=Decimal("100.00"),
                raised_on=date(2026, 11, 1),
            ),
        ]
        result = queue(orders, POLICY, AS_OF)
        assert result.total_stuck_value == Decimal("20100.00")
        assert result.total_urgent_value == Decimal("20000.00")

    def test_the_orders_are_grouped_by_who_is_holding_them(self):
        orders = [
            order("A", amount=Decimal("8400.00")),
            order("B", amount=Decimal("96000.00")),
            order("C", amount=Decimal("1200.00")),
        ]
        # B has been through the budget holder, so it is finance's.
        result = queue(orders, POLICY, AS_OF, approvals_given={"B": 1})
        groups = result.by_role
        assert [a.reference for a in groups["budget holder"]] == ["A", "C"]
        assert [a.reference for a in groups["finance"]] == ["B"]

    def test_the_orders_are_grouped_by_department(self):
        orders = [
            order("A", department="plant"),
            order("B", department="plant"),
            order("C", department="property"),
        ]
        result = queue(orders, POLICY, AS_OF)
        groups = result.by_department
        assert len(groups["plant"]) == 2
        assert len(groups["property"]) == 1

    def test_an_empty_queue_is_not_a_problem(self):
        result = queue([], POLICY, AS_OF)
        assert result.orders == []
        assert result.total_pending_value == Decimal("0")
