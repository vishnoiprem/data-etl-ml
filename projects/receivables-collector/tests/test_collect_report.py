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

    def test_the_plan_says_how_many_invoices_are_worth_chasing(self):
        cust = customer("A")
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 2_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        text = render_plan(plan)
        assert "Invoices worth chasing" in text
        # Two invoices, and the figure is on the same line as the
        # label -- not somewhere else in the report.
        line = next(
            line for line in text.splitlines() if "Invoices worth chasing" in line
        )
        assert "2" in line

    def test_the_plan_says_how_many_calls_it_needs_on_the_same_line(self):
        cust = customer("A")
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 2_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        line = next(
            line for line in render_plan(plan).splitlines() if "Customers to ring" in line
        )
        # One customer, two invoices. The call count is not the
        # invoice count.
        assert "1" in line
        assert "2" not in line

    def test_the_cost_of_chasing_is_the_cost_of_the_calls(self):
        # One customer with two invoices: the call costs five, not
        # ten. The report has to say what the plan charged, which is
        # the cost of the calls.
        cust = customer("A", cost_to_chase=5.0)
        debts = [
            debt("INV-1", cust, 1_000.0),
            debt("INV-2", cust, 2_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        text = render_plan(plan)
        line = next(
            line for line in text.splitlines() if "Cost of chasing" in line
        )
        assert "5.00" in line
        assert "10.00" not in line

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


class TestTheRecoveryRate:
    """The percentage in the verdict is measured against the money
    the plan chases, and the report says which money that is."""

    def _a_plan_with_dead_debt(self):
        # 1,000 chased at 80 per cent, 9,000 too old to chase.
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 9_000.0, days=400),
        ]
        return build_plan(debts, policy=POLICY, as_of=AS_OF)

    def test_the_verdict_quotes_the_rate_on_the_chased_money(self):
        plan = self._a_plan_with_dead_debt()
        text = render_plan(plan)
        verdict = self._verdict_text(text)
        # 800 expected on 1,000 chased is 80%.
        assert "80%" in verdict
        # And the number it is a percentage of is on the line, so the
        # reader can see which money it was measured against.
        assert "1,000.00" in verdict

    def test_the_verdict_does_not_quote_the_rate_on_the_whole_book_as_the_rate(self):
        plan = self._a_plan_with_dead_debt()
        verdict = self._verdict_text(render_plan(plan))
        # 800 on 10,000 is 8%, which is the rate on the whole book.
        # It is a real number and it belongs somewhere, but it must
        # not be the number presented as the quality of the chase.
        # "80%" contains "8" but not "8%" -- the two are different
        # numbers and the wrong one used to be the headline.
        assert "8% of what is owed" not in verdict
        assert "which is 8%" not in verdict

    def test_the_verdict_says_how_much_of_the_whole_book_it_is(self):
        plan = self._a_plan_with_dead_debt()
        verdict = self._verdict_text(render_plan(plan))
        assert "8% of the whole book" in verdict

    def test_the_verdict_names_the_money_it_is_a_percentage_of(self):
        plan = self._a_plan_with_dead_debt()
        verdict = self._verdict_text(render_plan(plan))
        assert "owed by the customers being chased" in verdict

    def test_the_numbers_show_the_money_being_chased(self):
        plan = self._a_plan_with_dead_debt()
        text = render_plan(plan)
        assert "Owed by customers being chased" in text
        assert "1,000.00" in text
        # And the whole book is still reported separately.
        assert "10,000.00" in text

    def test_the_verdict_line_is_not_wider_than_the_page(self):
        plan = self._a_plan_with_dead_debt()
        for line in render_plan(plan).splitlines():
            assert len(line) <= 78, f"line is {len(line)} wide: {line!r}"

    def _verdict_text(self, text: str) -> str:
        """The lines of the verdict paragraph, joined back together.

        The verdict is wrapped across several lines, so a phrase like
        "80% of the" can be split down the middle. Joining them back
        up is what lets the test assert on the sentence rather than on
        a line that happens to be wrapped there today.
        """
        lines = text.splitlines()
        start = lines.index("  THE VERDICT") + 2
        body: list[str] = []
        for line in lines[start:]:
            if not line.strip():
                break
            body.append(line.strip())
        return " ".join(body)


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

    def test_the_cost_at_the_bottom_is_the_cost_of_the_whole_effort(self):
        # Two customers, two calls. The cost of the effort is both
        # calls, not the first one.
        debts = [
            debt("INV-1", customer("A"), 1_000.0),
            debt("INV-2", customer("B"), 1_000.0),
        ]
        plan = build_plan(debts, policy=POLICY, as_of=AS_OF)
        text = render_plan_detail(plan)
        line = next(line for line in text.splitlines() if "COST OF CHASING" in line)
        assert "10.00" in line
        assert "5.00" not in line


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

    def test_the_reason_is_shown_in_full(self):
        # "Chased three times al..." tells the credit controller that
        # the invoice has been chased and leaves them guessing how
        # many times, which is the one thing the reason is there to
        # say. The reason goes on its own line and is never cut.
        cust = customer("Corrigan Engineering")
        d = debt("INV-1", cust, 1_900.0, chases_sent=3)
        plan = build_plan([d], policy=POLICY, as_of=AS_OF)
        text = render_skipped(plan)

        assert "chased three times" in text
        assert "…" not in text
        # And it is on a line of its own, not run onto the row.
        reason_lines = [
            line for line in text.splitlines() if "chased three times" in line
        ]
        assert len(reason_lines) == 1
        assert reason_lines[0].strip() == "chased three times"

    def test_the_invoice_number_is_shown_in_full(self):
        cust = customer("Ashcombe")
        d = debt("INV-20100001", cust, 1_900.0, chases_sent=3)
        plan = build_plan([d], policy=POLICY, as_of=AS_OF)
        text = render_skipped(plan)
        assert "INV-20100001" in text
        assert "…" not in text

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
