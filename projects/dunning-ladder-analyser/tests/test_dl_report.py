"""The reports: what the collections manager actually reads.

A report that says the wrong thing is worse than no report. These
tests are mostly about what the report does **not** say: it must not
put a probability where the reader expects a sum of money, and it must
not show money for a step that is not going to be taken.
"""

from __future__ import annotations

from datetime import date

import pytest

from dunning_ladder import (
    Invoice,
    LadderStep,
    Outcome,
    Policy,
    StepKind,
    plan_for,
    plan_portfolio,
    render_ladder,
    render_plan,
    render_portfolio,
    render_summary,
)

LADDER = (
    LadderStep(kind=StepKind.EMAIL, name="email", cost=0.35, minutes=2.0, lift=0.30),
    LadderStep(kind=StepKind.CALL, name="call", cost=3.50, minutes=12.0, lift=0.20),
    LadderStep(
        kind=StepKind.COURT, name="court", cost=350.00, minutes=90.0, lift=0.05
    ),
)

POLICY = Policy(
    steps=LADDER,
    base_pay_off_rate=0.55,
    history_penalty=0.12,
    step_fatigue=0.08,
    hourly_cost=42.0,
    max_spend_per_invoice=180.0,
    max_minutes_per_invoice=60.0,
    min_amount_to_chase=250.0,
    refer_after_days=90,
    referral_recovery_rate=0.30,
)

#: A ladder whose last rung is far too expensive to take.
LADDER_WITH_COURT = (
    LadderStep(kind=StepKind.EMAIL, name="email", cost=0.35, minutes=2.0, lift=0.30),
    LadderStep(
        kind=StepKind.COURT, name="court", cost=5_000.00, minutes=60.0, lift=0.05
    ),
)


def invoice(**kwargs) -> Invoice:
    defaults = dict(
        invoice_id="INV-1",
        customer_id="C-1",
        customer_name="Northgate",
        amount=5_000.0,
        due_on=date(2026, 10, 1),
        days_overdue=30,
    )
    defaults.update(kwargs)
    return Invoice(**defaults)


def line_with(text: str, needle: str) -> str:
    """The one line that contains the needle.

    Reports say the same figure in more than one place, and a test
    that asserts against the whole report will pass whichever copy it
    happens to catch. A report is a set of lines; a test has to say
    which line it means.
    """
    for line in text.splitlines():
        if needle in line:
            return line
    raise AssertionError(f"no line contains {needle!r}:\n{text}")


class TestThePlanReport:
    def test_it_names_the_invoice(self):
        text = render_plan(plan_for(invoice(), POLICY))
        assert "INV-1" in text
        assert "Northgate" in text

    def test_it_says_how_much_is_owed(self):
        text = render_plan(plan_for(invoice(), POLICY))
        assert "5,000.00" in text

    def test_it_shows_the_odds_before_and_after(self):
        """The odds before chasing and the odds after the plan are two
        different numbers and a reader needs both."""
        plan = plan_for(invoice(), POLICY)
        text = render_plan(plan)
        before = line_with(text, "Odds before chasing")
        after = line_with(text, "Odds after the plan")
        assert f"{plan.starting_pay_off_rate * 100:.2f}%" in before
        assert f"{plan.pay_off_rate * 100:.2f}%" in after

    def test_the_odds_before_are_not_the_odds_after(self):
        """A report that shows one rate and calls it two things is
        hiding the effect of the plan."""
        plan = plan_for(invoice(), POLICY)
        assert plan.starting_pay_off_rate != pytest.approx(plan.pay_off_rate)

    def test_it_shows_the_money_still_at_risk(self):
        """The reader is managing money, so the report has to say how
        much money is still exposed."""
        plan = plan_for(invoice(), POLICY)
        text = render_plan(plan)
        row = line_with(text, "Still at risk")
        assert f"{plan.outstanding:,.2f}" in row

    def test_the_money_at_risk_is_not_the_odds(self):
        """The odds are a probability. The money at risk is a sum.

        A report that puts one where the other belongs will have a
        collections manager believe 21% of a 14,800 invoice is at risk
        when 11,622 of actual money is.
        """
        plan = plan_for(invoice(), POLICY)
        text = render_plan(plan)
        assert f"{plan.pay_off_rate * 100:.2f}% of it is still at risk" not in text

    def test_the_verdict_does_not_call_the_odds_a_share_of_the_money(self):
        plan = plan_for(invoice(), POLICY)
        text = render_plan(plan)
        assert "of the invoice still to come in" not in text

    def test_the_verdict_says_the_invoice_is_paid_in_full(self):
        plan = plan_for(invoice(), POLICY)
        text = render_plan(plan)
        verdict = line_with(text, "paid in full")
        assert f"{plan.pay_off_rate * 100:.2f}%" in verdict

    def test_a_settled_invoice_has_nothing_at_risk(self):
        plan = plan_for(invoice(paid=True), POLICY)
        assert plan.outstanding == 0.0

    def test_a_settled_invoice_says_so(self):
        text = render_plan(plan_for(invoice(paid=True), POLICY))
        assert "SETTLED" in text

    def test_a_referred_invoice_still_has_its_money_at_risk(self):
        """The money has not been paid. It is just somebody else's job
        now, and the report must not pretend otherwise."""
        plan = plan_for(invoice(referred=True), POLICY)
        assert plan.outstanding == invoice().amount


class TestTheLadderTable:
    def _plan_with_a_rejected_step(self):
        policy = Policy(
            steps=LADDER_WITH_COURT,
            base_pay_off_rate=0.5,
            hourly_cost=0.0,
        )
        return plan_for(invoice(amount=100.0), policy)

    def test_it_marks_the_step_that_is_not_taken(self):
        plan = self._plan_with_a_rejected_step()
        text = render_plan(plan)
        assert "not taken" in text

    def test_a_step_that_is_not_taken_shows_no_money(self):
        """A step that is not going to be taken brings in nothing.

        Showing what it *would* have brought in, in the same column as
        the steps that really do, is how a reader ends up adding up
        money that is never going to arrive.
        """
        plan = self._plan_with_a_rejected_step()
        court = plan.steps[-1]
        assert court.worth_taking is False
        text = render_plan(plan)
        row = line_with(text, "court")
        assert f"{court.expected_recovery:,.2f}" not in row

    def test_the_step_the_plan_stops_at_is_named(self):
        plan = self._plan_with_a_rejected_step()
        text = render_plan(plan)
        assert "where the ladder stops" in text

    def test_it_shows_the_net_of_each_step(self):
        """The cost and the return side by side is not enough; the
        difference between them is the decision."""
        plan = plan_for(invoice(), POLICY)
        text = render_plan(plan)
        first = plan.steps[0]
        row = line_with(text, "email")
        assert f"{first.expected_recovery - first.cost:,.2f}" in row


class TestThePortfolioReport:
    def test_it_adds_up(self):
        invoices = [invoice(invoice_id=f"INV-{i}") for i in range(4)]
        plans = plan_portfolio(invoices, POLICY)
        text = render_portfolio(plans)
        row = line_with(text, "Invoices")
        assert "4" in row

    def test_it_shows_the_money_still_at_risk(self):
        invoices = [invoice(invoice_id=f"INV-{i}") for i in range(4)]
        plans = plan_portfolio(invoices, POLICY)
        text = render_portfolio(plans)
        row = line_with(text, "Still at risk")
        expected = sum(p.outstanding for p in plans)
        assert f"{expected:,.2f}" in row

    def test_it_separates_the_money_still_worth_chasing(self):
        """The book is not all chaseable. The paid invoices are money in
        the bank and the referred ones are somebody else's job."""
        invoices = [
            invoice(invoice_id="a"),
            invoice(invoice_id="b", paid=True),
            invoice(invoice_id="c", referred=True),
        ]
        plans = plan_portfolio(invoices, POLICY)
        text = render_portfolio(plans)
        row = line_with(text, "Still worth chasing")
        chaseable = sum(
            p.invoice.amount for p in plans if p.outcome is Outcome.ESCALATE
        )
        assert f"{chaseable:,.2f}" in row

    def test_the_money_still_worth_chasing_is_less_than_the_bill(self):
        """The two figures have to be different numbers, or the split
        is not happening at all."""
        invoices = [
            invoice(invoice_id="a"),
            invoice(invoice_id="b", paid=True),
            invoice(invoice_id="c", referred=True),
        ]
        plans = plan_portfolio(invoices, POLICY)
        text = render_portfolio(plans)
        chaseable_row = line_with(text, "Still worth chasing")
        billed_row = line_with(text, "Billed")
        chaseable = sum(
            p.invoice.amount for p in plans if p.outcome is Outcome.ESCALATE
        )
        billed = sum(p.invoice.amount for p in plans)
        assert chaseable < billed
        assert f"{chaseable:,.2f}" in chaseable_row
        assert f"{billed:,.2f}" in billed_row
        assert f"{billed:,.2f}" not in chaseable_row

    def test_the_billed_total_includes_every_invoice(self):
        invoices = [invoice(invoice_id="a"), invoice(invoice_id="b", paid=True)]
        plans = plan_portfolio(invoices, POLICY)
        text = render_portfolio(plans)
        row = line_with(text, "Billed")
        assert f"{sum(p.invoice.amount for p in plans):,.2f}" in row

    def test_it_says_the_money_is_only_what_the_dunning_is_responsible_for(self):
        invoices = [invoice(invoice_id=f"INV-{i}") for i in range(3)]
        text = render_portfolio(plan_portfolio(invoices, POLICY))
        assert "only what the dunning is responsible" in text

    def test_the_verdict_says_the_net(self):
        invoices = [invoice(invoice_id=f"INV-{i}") for i in range(3)]
        plans = plan_portfolio(invoices, POLICY)
        text = render_portfolio(plans)
        summary_line = line_with(text, "so it is worth")
        net = sum(p.expected_recovery for p in plans) - sum(p.cost for p in plans)
        assert f"{net:,.2f}" in summary_line


class TestTheWorkList:
    def test_it_lists_every_invoice(self):
        invoices = [invoice(invoice_id=f"INV-{i}") for i in range(5)]
        text = render_ladder(plan_portfolio(invoices, POLICY))
        for inv in invoices:
            assert inv.invoice_id in text

    def test_it_explains_every_invoice_that_is_not_being_worked(self):
        """Not just the write-offs. A settled invoice and a referred
        invoice are also not being worked, and the reader is told why
        for all of them."""
        invoices = [
            invoice(invoice_id="escalate"),
            invoice(invoice_id="writeoff", amount=1.0),
            invoice(invoice_id="paid", paid=True),
            invoice(invoice_id="referred", referred=True),
        ]
        plans = plan_portfolio(invoices, POLICY)
        text = render_ladder(plans)
        section = text.split("AND WHY THE REST ARE NOT BEING WORKED")[1]
        for inv in invoices:
            if inv.invoice_id == "escalate":
                continue
            assert inv.invoice_id in section

    def test_it_shows_the_money_at_risk(self):
        invoices = [invoice(invoice_id=f"INV-{i}") for i in range(3)]
        plans = plan_portfolio(invoices, POLICY)
        text = render_ladder(plans)
        header = line_with(text, "INVOICE")
        assert "AT RISK" in header

    def test_each_row_carries_its_own_money_at_risk(self):
        """The column has to hold that invoice's own figure, not a
        total and not a zero."""
        invoices = [
            invoice(invoice_id="big", amount=10_000.0),
            invoice(invoice_id="small", amount=500.0),
        ]
        plans = plan_portfolio(invoices, POLICY)
        text = render_ladder(plans)
        for plan in plans:
            row = line_with(text, plan.invoice.invoice_id)
            assert f"{plan.outstanding:,.2f}" in row

    def test_the_money_at_risk_is_not_the_amount_owed(self):
        """An invoice where the plan worked is not fully at risk, and
        the column has to say so.

        The row carries both figures -- the amount owed and what is
        still exposed -- so this checks the two columns rather than
        the whole line.
        """
        plan = plan_for(invoice(amount=10_000.0), POLICY)
        assert plan.outstanding < plan.invoice.amount
        text = render_ladder([plan])
        row = line_with(text, plan.invoice.invoice_id)
        assert f"{plan.outstanding:,.2f}" in row
        # The at-risk figure is the last money column, just before the
        # action. Reading the row right to left, the money before the
        # action is the money at risk.
        cells = row.split()
        assert cells[-2] == f"{plan.outstanding:,.2f}"

    def test_an_empty_book_says_there_is_nothing_to_work(self):
        text = render_ladder([])
        assert "nothing to work" in text


class TestTheSummary:
    def test_it_is_one_line(self):
        invoices = [invoice(invoice_id=f"INV-{i}") for i in range(3)]
        text = render_summary(plan_portfolio(invoices, POLICY))
        assert len(text.strip().splitlines()) == 1

    def test_it_counts_the_outcomes(self):
        invoices = [
            invoice(invoice_id="a"),
            invoice(invoice_id="b", paid=True),
            invoice(invoice_id="c", amount=1.0),
        ]
        text = render_summary(plan_portfolio(invoices, POLICY))
        assert "3 invoice(s)" in text
        assert "1 to write off" in text
