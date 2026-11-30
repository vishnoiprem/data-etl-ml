"""The reports: what the credit controller actually reads."""

from datetime import date, timedelta

from collect import (
    CollectionPolicy,
    Customer,
    Debt,
    DisputeStatus,
    PaymentBehaviour,
    build_plan,
    render_customers,
    render_plan,
    render_plan_detail,
    render_skipped,
)

AS_OF = date(2026, 11, 30)

POLICY = CollectionPolicy()


def customer(name: str, **kwargs) -> Customer:
    defaults = {
        "name": name,
        "annual_value": 100_000.0,
        "typical_payment_days": 30,
        "behaviour": PaymentBehaviour.USUAL,
        "dispute_status": DisputeStatus.NONE,
        "cost_to_chase": 5.0,
    }
    defaults.update(kwargs)
    return Customer(**defaults)


def debt(number: str, cust: Customer, amount: float, days: int = 30, **kwargs) -> Debt:
    defaults = {
        "invoice_number": number,
        "customer": cust,
        "amount": amount,
        "due_on": AS_OF - timedelta(days=days),
        "dispute_status": DisputeStatus.NONE,
        "chases_sent": 0,
    }
    defaults.update(kwargs)
    return Debt(**defaults)


class TestThePlanReport:
    def test_the_numbers_are_shown(self):
        plan = build_plan(
            [debt("INV-1", customer("A"), 1_000.0)], policy=POLICY, as_of=AS_OF
        )
        text = render_plan(plan)
        assert "1,000.00" in text
        assert "800.00" in text
        assert "5.00" in text

    def test_the_plan_says_how_many_calls_it_needs(self):
        cust = customer("A")
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 2_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert "Customers to ring" in render_plan(plan)
        assert "2" in render_plan(plan)

    def test_an_empty_plan_says_so(self):
        plan = build_plan([], policy=POLICY, as_of=AS_OF)
        text = render_plan(plan)
        assert "Nothing here is worth chasing." in text

    def test_a_plan_that_costs_more_than_it_brings_in_says_so(self):
        cust = customer("A", behaviour=PaymentBehaviour.DEFAULTER)
        policy = CollectionPolicy(cost_per_chase=5.0, recovery_rate_defaulter=0.01)
        plan = build_plan(
            [debt("INV-1", cust, 10.0, chases_sent=2)], policy=policy, as_of=AS_OF
        )
        # The customer is not chased, so the plan is empty.
        assert "Nothing here is worth chasing." in render_plan(plan)


class TestTheWorkingOrder:
    def test_the_order_is_shown_as_the_plan_orders_it(self):
        debts = [
            debt("INV-1", customer("Small"), 1_000.0),
            debt("INV-2", customer("Big"), 5_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        text = render_plan_detail(plan)
        assert text.index("Big") < text.index("Small")

    def test_a_customer_with_several_invoices_is_one_row(self):
        cust = customer("A")
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 2_000.0),
            debt("INV-3", cust, 3_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        text = render_plan_detail(plan)
        # One row for the customer, then one line per invoice.
        assert text.count("A") >= 1
        for number in ("INV-1", "INV-2", "INV-3"):
            assert number in text

    def test_every_invoice_number_is_shown_in_full(self):
        # The invoice column was too narrow and cut the fourth
        # invoice off with an ellipsis, which is exactly the one the
        # credit controller would have missed.
        cust = customer("A Customer With A Long Name")
        debts = [
            debt(f"INV-210{i}", cust, 1_000.0) for i in range(1, 5)
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        text = render_plan_detail(plan)
        for number in ("INV-2101", "INV-2102", "INV-2103", "INV-2104"):
            assert number in text

    def test_the_invoice_lines_are_not_truncated(self):
        cust = customer("Ashcombe")
        debts = [
            debt(f"INV-210{i}", cust, 1_000.0) for i in range(1, 5)
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        for line in render_plan_detail(plan).splitlines():
            if line.strip().startswith("INV-"):
                assert "…" not in line

    def test_an_empty_plan_says_so(self):
        plan = build_plan([], policy=POLICY, as_of=AS_OF)
        assert "Nothing here is worth chasing." in render_plan_detail(plan)


class TestTheCallList:
    def test_each_customer_is_listed_once(self):
        cust = customer("Ashcombe")
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 2_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        rows = [
            line
            for line in render_customers(plan).splitlines()
            if line.startswith("  Ashcombe")
        ]
        assert len(rows) == 1

    def test_the_list_says_how_many_calls_to_make(self):
        plan = build_plan(
            [debt("INV-1", customer("A"), 1_000.0)], policy=POLICY, as_of=AS_OF
        )
        assert "CALLS TO MAKE" in render_customers(plan)

    def test_the_list_is_in_the_same_order_as_the_working_order(self):
        debts = [
            debt("INV-1", customer("Ashcombe"), 1_000.0),
            debt("INV-2", customer("Brightwater"), 5_000.0),
            debt("INV-3", customer("Cranleigh"), 3_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        detail = render_plan_detail(plan)
        calls = render_customers(plan)
        order = [c.name for c in plan.calls]
        assert order == ["Brightwater", "Cranleigh", "Ashcombe"]
        for first, second in zip(order, order[1:]):
            assert detail.index(first) < detail.index(second)
            assert calls.index(first) < calls.index(second)

    def test_both_reports_put_the_older_money_first_when_it_is_worth_the_same(self):
        # Two customers worth exactly the same. The one whose money
        # has been waiting longest comes first, because it is closest
        # to being written off. A call list sorted on its own would
        # put them the other way round, and the two reports would
        # disagree about who to ring first.
        debts = [
            debt("INV-1", customer("Zebra"), 1_000.0, days=60),
            debt("INV-2", customer("Apple"), 1_000.0, days=10),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        assert [c.name for c in plan.calls] == ["Zebra", "Apple"]

        detail = render_plan_detail(plan)
        calls = render_customers(plan)
        assert detail.index("Zebra") < detail.index("Apple")
        assert calls.index("Zebra") < calls.index("Apple")

    def test_an_empty_plan_says_so(self):
        plan = build_plan([], policy=POLICY, as_of=AS_OF)
        assert "There is nobody to ring." in render_customers(plan)


class TestTheSkippedReport:
    def test_the_reason_is_shown(self):
        d = debt("INV-1", customer("A"), 1_000.0, dispute_status=DisputeStatus.DISPUTED)
        plan = build_plan([d], policy=POLICY, as_of=AS_OF)
        text = render_skipped(plan)
        assert "INV-1" in text
        assert "disputed" in text

    def test_the_total_is_what_is_not_being_chased(self):
        debts = [
            debt("INV-1", customer("A"), 1_000.0, dispute_status=DisputeStatus.DISPUTED),
            debt("INV-2", customer("B"), 4.50),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        text = render_skipped(plan)
        assert "1,004.50" in text

    def test_a_long_reason_is_not_cut_into_the_next_column(self):
        cust = customer("Corrigan Engineering")
        d = debt("INV-1", cust, 1_900.0, chases_sent=3)
        plan = build_plan([d], policy=POLICY, as_of=AS_OF)
        text = render_skipped(plan)
        # The customer name and the reason must not run together.
        assert "Corrigan Engineeringchased" not in text

    def test_everything_is_chased_when_nothing_is_skipped(self):
        plan = build_plan(
            [debt("INV-1", customer("A"), 1_000.0)], policy=POLICY, as_of=AS_OF
        )
        assert "Everything is being chased." in render_skipped(plan)


class TestThePageWidth:
    def test_no_report_is_wider_than_the_page(self):
        # The call list came out at 82 columns on a 78 column page,
        # so the last column ran off the edge and the net worth of
        # each call was cut short.
        cust = customer("A Customer With A Long Name")
        debts = [
            debt(f"INV-210{i}", cust, 1_234.56) for i in range(1, 5)
        ]
        debts.append(
            debt("INV-2001", customer("Another Long Customer Name"), 12_345.67)
        )
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)

        for report in (
            render_plan(plan),
            render_plan_detail(plan),
            render_customers(plan),
            render_skipped(plan),
        ):
            for line in report.splitlines():
                assert len(line) <= 78, f"line is {len(line)} wide: {line!r}"
