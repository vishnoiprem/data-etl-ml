"""The reports: what the buyer reads, and what it has to say."""

from datetime import date
from decimal import Decimal

from approvals import (
    ApprovalPolicy,
    PurchaseOrder,
    Supplier,
    queue,
    render_by_role,
    render_detail,
    render_queue,
    render_stuck,
    render_summary,
)

AS_OF = date(2026, 11, 30)

POLICY = ApprovalPolicy(
    department_limit=Decimal("5000.00"),
    finance_limit=Decimal("50000.00"),
    director_limit=Decimal("200000.00"),
    chase_after_days=3,
    chase_value=Decimal("5000.00"),
    quote_threshold=Decimal("10000.00"),
)

WIDTH = 78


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


def flat(text: str) -> str:
    """A report as one line, so a sentence can be looked for in it."""
    return " ".join(text.split())


class TestThePage:
    def test_no_line_is_wider_than_the_page(self):
        the_queue = queue(
            [
                order("PO-1041", department="building supplies and joinery"),
                order("PO-1042", amount=Decimal("96000.00"), raised_on=date(2026, 1, 1)),
                order("PO-1043", amount=Decimal("120.00"), raised_on=date(2026, 1, 1)),
            ],
            POLICY,
            AS_OF,
            suppliers=[Supplier(name="Marchmont Contracts", risky=True)],
            approvals_given={"PO-1042": 2},
        )
        for text in (
            render_summary(the_queue),
            render_queue(the_queue),
            render_stuck(the_queue),
            render_by_role(the_queue),
            render_detail(the_queue, the_queue.orders[0]),
        ):
            for line in text.splitlines():
                assert len(line) <= WIDTH, f"{len(line)} characters: {line!r}"


class TestTheSummary:
    def test_the_counts_are_shown(self):
        the_queue = queue([order("A"), order("B")], POLICY, AS_OF)
        summary = render_summary(the_queue)
        assert "Orders raised" in summary
        assert "2" in summary

    def test_the_value_waiting_is_shown(self):
        the_queue = queue([order("A", amount=Decimal("8400.00"))], POLICY, AS_OF)
        assert "8,400.00" in render_summary(the_queue)

    def test_the_value_waiting_too_long_and_the_value_worth_chasing_are_kept_apart(self):
        # A big order and a small one, both waiting too long. Only one
        # of them is worth a chase, and the two figures must not be
        # the same number.
        the_queue = queue(
            [
                order("Big", amount=Decimal("20000.00"), raised_on=date(2026, 11, 1)),
                order("Small", amount=Decimal("100.00"), raised_on=date(2026, 11, 1)),
            ],
            POLICY,
            AS_OF,
        )
        summary = render_summary(the_queue)
        assert "20,100.00" in summary
        assert "20,000.00" in summary
        assert "Value waiting too long" in summary
        assert "Value worth chasing" in summary

    def test_the_verdict_names_the_orders_to_chase(self):
        the_queue = queue(
            [order("PO-1042", amount=Decimal("21500.00"), raised_on=date(2026, 11, 20))],
            POLICY,
            AS_OF,
        )
        verdict = flat(render_summary(the_queue))
        assert "PO-1042" in verdict
        assert "chasing" in verdict

    def test_the_verdict_does_not_name_the_orders_not_worth_chasing(self):
        the_queue = queue(
            [order("PO-1054", amount=Decimal("4100.00"), raised_on=date(2026, 11, 14))],
            POLICY,
            AS_OF,
        )
        verdict = flat(render_summary(the_queue))
        assert "PO-1054" not in verdict
        assert "Nothing is worth chasing" in verdict

    def test_the_verdict_uses_the_right_verb_for_one_order(self):
        the_queue = queue(
            [order("PO-1042", amount=Decimal("21500.00"), raised_on=date(2026, 11, 20))],
            POLICY,
            AS_OF,
        )
        assert "needs chasing" in flat(render_summary(the_queue))

    def test_the_verdict_uses_the_right_verb_for_several_orders(self):
        the_queue = queue(
            [
                order("PO-1042", amount=Decimal("21500.00"), raised_on=date(2026, 11, 20)),
                order("PO-1043", amount=Decimal("96000.00"), raised_on=date(2026, 11, 20)),
            ],
            POLICY,
            AS_OF,
        )
        assert "need chasing" in flat(render_summary(the_queue))

    def test_an_empty_queue_says_so(self):
        assert "no orders" in render_summary(queue([], POLICY, AS_OF))


class TestTheQueue:
    def test_the_orders_are_listed(self):
        the_queue = queue([order("PO-1042")], POLICY, AS_OF)
        assert "PO-1042" in render_queue(the_queue)

    def test_who_it_is_waiting_on_is_shown(self):
        the_queue = queue(
            [order("PO-1042", amount=Decimal("96000.00"))],
            POLICY,
            AS_OF,
            approvals_given={"PO-1042": 1},
        )
        # One signature, so the order is with finance.
        assert "finance" in render_queue(the_queue)

    def test_a_late_order_says_it_is_late(self):
        the_queue = queue(
            [order("PO-1042", raised_on=date(2026, 11, 20))], POLICY, AS_OF
        )
        assert "late" in render_queue(the_queue)

    def test_an_order_not_late_does_not_say_late(self):
        the_queue = queue(
            [order("PO-1042", raised_on=date(2026, 11, 29))], POLICY, AS_OF
        )
        assert "late" not in render_queue(the_queue)

    def test_the_total_waiting_is_shown(self):
        the_queue = queue([order("A", amount=Decimal("1000.00"))], POLICY, AS_OF)
        assert "WAITING TO BE APPROVED" in render_queue(the_queue)
        assert "1,000.00" in render_queue(the_queue)

    def test_an_approved_order_is_not_in_the_waiting_list(self):
        the_queue = queue(
            [order("PO-1042")], POLICY, AS_OF, approvals_given={"PO-1042": 2}
        )
        assert "PO-1042" not in render_queue(the_queue)

    def test_a_rejected_order_is_not_in_the_waiting_list(self):
        the_queue = queue([order("PO-1042")], POLICY, AS_OF, rejected={"PO-1042"})
        assert "PO-1042" not in render_queue(the_queue)

    def test_an_empty_queue_says_so(self):
        assert "no orders" in render_queue(queue([], POLICY, AS_OF))


class TestTheOnesToChase:
    def test_the_worth_chasing_orders_are_listed(self):
        the_queue = queue(
            [order("PO-1042", amount=Decimal("21500.00"), raised_on=date(2026, 11, 20))],
            POLICY,
            AS_OF,
        )
        assert "PO-1042" in render_stuck(the_queue)

    def test_the_small_orders_are_said_to_be_not_worth_a_chase(self):
        the_queue = queue(
            [order("PO-1054", amount=Decimal("4100.00"), raised_on=date(2026, 11, 14))],
            POLICY,
            AS_OF,
        )
        text = flat(render_stuck(the_queue))
        assert "PO-1054" in text
        assert "not worth a chase" in text

    def test_the_small_orders_are_not_in_the_chase_list_itself(self):
        the_queue = queue(
            [order("PO-1054", amount=Decimal("4100.00"), raised_on=date(2026, 11, 14))],
            POLICY,
            AS_OF,
        )
        text = render_stuck(the_queue)
        # It is named in the line saying it is not worth chasing, but
        # not as an order to chase.
        assert "PO-1054 -" not in text

    def test_the_total_worth_chasing_is_shown(self):
        the_queue = queue(
            [order("PO-1042", amount=Decimal("21500.00"), raised_on=date(2026, 11, 20))],
            POLICY,
            AS_OF,
        )
        assert "21,500.00" in render_stuck(the_queue)

    def test_nothing_stuck_says_so(self):
        the_queue = queue([order("PO-1042", raised_on=AS_OF)], POLICY, AS_OF)
        assert "Nothing is stuck" in render_stuck(the_queue)


class TestWhoIsHoldingWhat:
    def test_the_roles_are_headings(self):
        the_queue = queue(
            [
                order("PO-1042", amount=Decimal("96000.00")),
                order("PO-1043", amount=Decimal("1200.00")),
            ],
            POLICY,
            AS_OF,
            approvals_given={"PO-1042": 1},
        )
        text = render_by_role(the_queue)
        assert "FINANCE" in text
        assert "BUDGET HOLDER" in text

    def test_the_orders_are_under_the_role_holding_them(self):
        the_queue = queue(
            [
                order("PO-1042", amount=Decimal("96000.00")),
                order("PO-1043", amount=Decimal("1200.00")),
            ],
            POLICY,
            AS_OF,
            approvals_given={"PO-1042": 1},
        )
        text = render_by_role(the_queue)
        # PO-1042 is with finance, PO-1043 is with the budget holder.
        assert text.index("FINANCE") < text.index("PO-1042")
        assert text.index("PO-1042") < text.index("BUDGET HOLDER")

    def test_the_total_held_is_shown(self):
        the_queue = queue(
            [order("PO-1042", amount=Decimal("96000.00"))],
            POLICY,
            AS_OF,
            approvals_given={"PO-1042": 1},
        )
        assert "96,000.00" in render_by_role(the_queue)

    def test_nothing_waiting_says_so(self):
        the_queue = queue(
            [order("PO-1042")], POLICY, AS_OF, approvals_given={"PO-1042": 2}
        )
        assert "Nothing is waiting" in render_by_role(the_queue)


class TestTheDetail:
    def test_the_order_is_shown(self):
        the_queue = queue([order("PO-1042")], POLICY, AS_OF)
        detail = render_detail(the_queue, the_queue.orders[0])
        assert "PO-1042" in detail
        assert "plasterboard, 200 boxes" in detail

    def test_the_numbers_are_shown(self):
        the_queue = queue([order("PO-1042", amount=Decimal("8400.00"))], POLICY, AS_OF)
        detail = render_detail(the_queue, the_queue.orders[0])
        assert "8,400.00" in detail
        assert "building supplies" in detail
        assert "Marchmont Contracts" in detail

    def test_the_chain_is_shown(self):
        the_queue = queue([order("PO-1042", amount=Decimal("96000.00"))], POLICY, AS_OF)
        detail = render_detail(the_queue, the_queue.orders[0])
        assert "budget holder" in detail
        assert "finance" in detail
        assert "director" in detail

    def test_the_step_waiting_on_is_marked(self):
        the_queue = queue(
            [order("PO-1042", amount=Decimal("96000.00"))],
            POLICY,
            AS_OF,
            approvals_given={"PO-1042": 1},
        )
        detail = render_detail(the_queue, the_queue.orders[0])
        assert "WAITING" in detail

    def test_the_steps_signed_off_are_marked(self):
        the_queue = queue(
            [order("PO-1042", amount=Decimal("96000.00"))],
            POLICY,
            AS_OF,
            approvals_given={"PO-1042": 1},
        )
        detail = render_detail(the_queue, the_queue.orders[0])
        assert "signed off" in detail

    def test_the_reasons_are_given(self):
        the_queue = queue([order("PO-1042", amount=Decimal("96000.00"))], POLICY, AS_OF)
        detail = render_detail(the_queue, the_queue.orders[0])
        assert "finance can approve" in flat(detail)
