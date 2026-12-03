"""The engine: which rung, and whether to climb at all.

Two questions, and the second one matters more than the first.

*Which rung* has an answer for every invoice. *Whether to climb at
all* does not, and the answer is often no.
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
    expected_recovery,
    plan_for,
    plan_portfolio,
    portfolio_summary,
    should_refer,
)

#: A cheap, effective first rung and an expensive, ineffective last
#: one. The gap between them is what the tests are about.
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


class TestTheOdds:
    def test_a_customer_with_no_history_has_the_base_rate(self):
        plan = plan_for(invoice(), POLICY)
        assert plan.starting_pay_off_rate == pytest.approx(0.55)

    def test_a_late_history_lowers_the_odds(self):
        """A customer who has been late before is not the same
        proposition from one who has never paid late."""
        clean = plan_for(invoice(late_history=0), POLICY)
        late = plan_for(invoice(late_history=3), POLICY)
        assert late.starting_pay_off_rate < clean.starting_pay_off_rate

    def test_each_late_payment_takes_the_same_slice(self):
        once = plan_for(invoice(late_history=1), POLICY)
        twice = plan_for(invoice(late_history=2), POLICY)
        assert once.starting_pay_off_rate - twice.starting_pay_off_rate == pytest.approx(
            POLICY.history_penalty
        )

    def test_the_steps_already_sent_lower_the_odds(self):
        """A customer who has been chased twice without paying is not
        going to pay because of the third."""
        fresh = plan_for(invoice(steps_sent=0), POLICY)
        chased = plan_for(invoice(steps_sent=2), POLICY)
        assert chased.starting_pay_off_rate < fresh.starting_pay_off_rate

    def test_the_odds_never_go_below_zero(self):
        plan = plan_for(invoice(late_history=20, steps_sent=10), POLICY)
        assert plan.starting_pay_off_rate == 0.0

    def test_the_odds_never_go_above_one(self):
        plan = plan_for(invoice(late_history=0, steps_sent=0), POLICY)
        assert plan.starting_pay_off_rate <= 1.0


class TestTheLadder:
    def test_the_steps_already_sent_are_not_tried_again(self):
        """Sending a reminder twice is not a strategy."""
        plan = plan_for(invoice(steps_sent=1), POLICY)
        assert [s.step.name for s in plan.steps][0] != "email"

    def test_a_step_lifts_the_odds(self):
        """A step lifts the odds by a share of what was left.

        The odds were 55% and the email lifts by 30% of the remaining
        45%, so they go to 68.5% -- not to 85%.
        """
        plan = plan_for(invoice(), POLICY)
        first = plan.steps[0]
        assert first.pay_off_rate == pytest.approx(0.55 + 0.30 * (1.0 - 0.55))

    def test_the_steps_are_tried_in_order(self):
        plan = plan_for(invoice(), POLICY)
        names = [s.step.name for s in plan.steps]
        order = [step.name for step in LADDER]
        assert names == sorted(names, key=order.index)

    def test_the_odds_carry_from_one_step_to_the_next(self):
        """Each step lifts the odds from where the last one left them,
        not from where the ladder started."""
        plan = plan_for(invoice(), POLICY)
        before = plan.steps[0].pay_off_rate
        assert plan.steps[1].pay_off_rate == pytest.approx(
            min(1.0, before + LADDER[1].lift * (1.0 - before))
        )


class TestWhatAStepBringsBack:
    def test_it_is_the_difference_between_the_odds(self):
        """A step is credited only with the money it is responsible
        for.

        The odds before the step were already going to bring some
        money in. Crediting the step with all of it would make every
        step look better than it is.
        """
        plan = plan_for(invoice(), POLICY)
        first = plan.steps[0]
        assert first.expected_recovery == pytest.approx(
            invoice().amount * LADDER[0].lift * (1.0 - plan.starting_pay_off_rate)
        )

    def test_the_lift_is_a_share_of_what_was_left(self):
        """A lift is a share of the odds that were left, not a share
        of the invoice.

        A step that lifts by 30% when the odds were 10% takes them to
        37%, not to 40% and certainly not to 30% plus a third of the
        invoice.
        """
        plan = plan_for(invoice(late_history=4), POLICY)
        first = plan.steps[0]
        start = plan.starting_pay_off_rate
        assert first.pay_off_rate == pytest.approx(min(1.0, start + 0.30 * (1.0 - start)))

    def test_a_step_that_would_pass_one_is_capped(self):
        """The odds cannot go above one, however much a step lifts."""
        policy = Policy(
            steps=(LadderStep(kind=StepKind.EMAIL, name="email", lift=1.0),),
            base_pay_off_rate=0.55,
        )
        plan = plan_for(invoice(), policy)
        assert plan.steps[0].pay_off_rate == 1.0


class TestWhatAStepCosts:
    def test_the_money_and_the_time_are_both_counted(self):
        """An hour spent on one invoice is an hour not spent on
        another, so the time is priced."""
        plan = plan_for(invoice(), POLICY)
        email = plan.steps[0]
        assert email.cost == pytest.approx(
            0.35 + (2.0 / 60.0) * POLICY.hourly_cost
        )

    def test_the_time_is_added_up(self):
        """The plan's time is the time it spends.

        The step that ends the ladder is listed so the report can say
        why it stopped, but it is not being taken, so its time is not
        being spent.
        """
        plan = plan_for(invoice(), POLICY)
        spent = [s for s in plan.steps if s.worth_taking]
        assert plan.minutes == pytest.approx(sum(s.minutes for s in spent))


class TestWhetherToClimbAtAll:
    def test_a_step_that_costs_more_than_it_brings_back_is_not_taken(self):
        """A step that returns less than it costs is money burnt."""
        ladder = (
            LadderStep(kind=StepKind.EMAIL, name="email", cost=0.35, lift=0.30),
            LadderStep(
                kind=StepKind.COURT, name="court", cost=5_000.00, minutes=60.0, lift=0.05
            ),
        )
        policy = Policy(steps=ladder, base_pay_off_rate=0.5, hourly_cost=0.0)
        plan = plan_for(invoice(amount=100.0), policy)
        assert plan.steps[-1].worth_taking is False
        assert plan.steps[-1].step.name == "court"

    def test_the_ladder_stops_at_the_first_step_that_does_not_pay(self):
        """A ladder that only goes upwards will spend the money
        anyway. This one stops."""
        ladder = (
            LadderStep(kind=StepKind.EMAIL, name="email", cost=0.35, lift=0.30),
            LadderStep(
                kind=StepKind.COURT, name="court", cost=5_000.00, minutes=60.0, lift=0.05
            ),
        )
        policy = Policy(steps=ladder, base_pay_off_rate=0.5, hourly_cost=0.0)
        plan = plan_for(invoice(amount=100.0), policy)
        assert [s.step.name for s in plan.steps] == ["email", "court"]

    def test_the_step_that_ends_the_ladder_is_not_recommended(self):
        """The step that is not worth taking must not be the step the
        plan tells the collector to take."""
        ladder = (
            LadderStep(kind=StepKind.EMAIL, name="email", cost=0.35, lift=0.30),
            LadderStep(
                kind=StepKind.COURT, name="court", cost=5_000.00, minutes=60.0, lift=0.05
            ),
        )
        policy = Policy(steps=ladder, base_pay_off_rate=0.5, hourly_cost=0.0)
        plan = plan_for(invoice(amount=100.0), policy)
        assert plan.next_step.step.name == "email"

    def test_the_money_the_ending_step_would_bring_in_is_not_counted(self):
        """The step that is not going to be taken is not part of the
        plan's return."""
        ladder = (
            LadderStep(kind=StepKind.EMAIL, name="email", cost=0.35, lift=0.30),
            LadderStep(
                kind=StepKind.COURT, name="court", cost=5_000.00, minutes=60.0, lift=0.05
            ),
        )
        policy = Policy(steps=ladder, base_pay_off_rate=0.5, hourly_cost=0.0)
        plan = plan_for(invoice(amount=100.0), policy)
        # The email step takes the odds from 50% to 65%, so it brings
        # back 100 x 0.15. The court step is not taken, so nothing it
        # would have brought back is counted.
        assert plan.expected_recovery == pytest.approx(100.0 * 0.30 * 0.5)

    def test_a_plan_that_stops_is_not_a_write_off_when_it_worked(self):
        """An invoice where the ladder got money in is not being
        written off. The ladder worked; the next rung is not worth
        taking."""
        ladder = (
            LadderStep(kind=StepKind.EMAIL, name="email", cost=0.35, lift=0.30),
            LadderStep(
                kind=StepKind.COURT, name="court", cost=5_000.00, minutes=60.0, lift=0.05
            ),
        )
        policy = Policy(steps=ladder, base_pay_off_rate=0.5, hourly_cost=0.0)
        plan = plan_for(invoice(amount=100.0), policy)
        assert plan.outcome is Outcome.ESCALATE

    def test_an_invoice_where_nothing_pays_is_a_write_off(self):
        ladder = (
            LadderStep(
                kind=StepKind.COURT, name="court", cost=5_000.00, minutes=60.0, lift=0.05
            ),
        )
        policy = Policy(steps=ladder, base_pay_off_rate=0.5, hourly_cost=0.0)
        plan = plan_for(invoice(amount=100.0), policy)
        assert plan.outcome is Outcome.WRITE_OFF
        assert plan.next_step is None

    def test_the_spend_limit_stops_the_ladder(self):
        policy = Policy(
            steps=LADDER,
            base_pay_off_rate=0.5,
            hourly_cost=0.0,
            max_spend_per_invoice=5.0,
        )
        plan = plan_for(invoice(), policy)
        assert plan.steps[-1].worth_taking is False
        assert "limit" in plan.steps[-1].reason

    def test_the_spend_limit_stops_it_on_its_own(self):
        """The money limit has to be able to stop the ladder by
        itself.

        The time limit is generous here, so the money limit is the
        only thing that can stop the court step. If the money limit
        were ignored, the court step would be taken.
        """
        policy = Policy(
            steps=LADDER,
            base_pay_off_rate=0.5,
            hourly_cost=0.0,
            max_spend_per_invoice=5.0,
            max_minutes_per_invoice=1_000.0,
        )
        plan = plan_for(invoice(), policy)
        court = plan.steps[-1]
        assert court.step.name == "court"
        assert court.worth_taking is False
        assert "limit" in court.reason
        assert "minute" not in court.reason

    def test_the_time_limit_stops_the_ladder(self):
        policy = Policy(
            steps=LADDER,
            base_pay_off_rate=0.5,
            hourly_cost=0.0,
            max_minutes_per_invoice=5.0,
        )
        plan = plan_for(invoice(), policy)
        assert plan.steps[-1].worth_taking is False
        assert "minute" in plan.steps[-1].reason

    def test_a_small_invoice_is_not_worth_chasing(self):
        """Below the threshold, the cost of chasing it is more than
        the money in it."""
        plan = plan_for(invoice(amount=100.0), POLICY)
        assert plan.outcome is Outcome.WRITE_OFF
        assert "threshold" in plan.reason

    def test_the_threshold_is_a_policy_setting(self):
        """The business decides the threshold. Changing it has to
        change the answer."""
        strict = Policy(steps=LADDER, min_amount_to_chase=10_000.0)
        lenient = Policy(steps=LADDER, min_amount_to_chase=10.0)
        assert plan_for(invoice(amount=5_000.0), strict).outcome is Outcome.WRITE_OFF
        assert plan_for(invoice(amount=5_000.0), lenient).outcome is not Outcome.WRITE_OFF


class TestTheStates:
    def test_a_paid_invoice_has_nothing_to_chase(self):
        plan = plan_for(invoice(paid=True), POLICY)
        assert plan.outcome is Outcome.SETTLED

    def test_a_referred_invoice_has_no_ladder_left(self):
        plan = plan_for(invoice(referred=True), POLICY)
        assert plan.outcome is Outcome.REFERRED
        assert not plan.steps

    def test_every_invoice_gets_an_outcome(self):
        """There is no third state where the tool works out the odds
        and then says nothing."""
        for inv in (
            invoice(),
            invoice(paid=True),
            invoice(referred=True),
            invoice(amount=1.0),
            invoice(steps_sent=10),
        ):
            assert plan_for(inv, POLICY).outcome in set(Outcome)


class TestTheWholeBook:
    def test_every_invoice_gets_a_plan(self):
        invoices = [invoice(invoice_id=f"INV-{i}") for i in range(5)]
        plans = plan_portfolio(invoices, POLICY)
        assert len(plans) == 5

    def test_the_plans_are_ordered_by_what_they_bring_in(self):
        invoices = [
            invoice(invoice_id="small", amount=1_000.0),
            invoice(invoice_id="big", amount=50_000.0),
            invoice(invoice_id="middle", amount=10_000.0),
        ]
        plans = plan_portfolio(invoices, POLICY)
        returns = [p.expected_recovery for p in plans]
        assert returns == sorted(returns, reverse=True)

    def test_the_summary_adds_up(self):
        invoices = [invoice(invoice_id=f"INV-{i}") for i in range(4)]
        plans = plan_portfolio(invoices, POLICY)
        summary = portfolio_summary(plans)
        assert summary["invoices"] == 4
        assert summary["total_recovered"] == pytest.approx(
            sum(p.expected_recovery for p in plans)
        )
        assert summary["total_cost"] == pytest.approx(sum(p.cost for p in plans))
        assert summary["net_recovery"] == pytest.approx(
            summary["total_recovered"] - summary["total_cost"]
        )

    def test_the_summary_counts_the_outcomes(self):
        invoices = [
            invoice(invoice_id="a"),
            invoice(invoice_id="b", paid=True),
            invoice(invoice_id="c", amount=1.0),
        ]
        summary = portfolio_summary(plan_portfolio(invoices, POLICY))
        assert summary["invoices"] == 3
        assert summary["escalating"] + summary["writing_off"] <= 3


class TestReferral:
    def test_an_old_enough_invoice_is_referred(self):
        assert should_refer(invoice(days_overdue=120), POLICY) is True

    def test_a_recent_invoice_is_not_referred(self):
        assert should_refer(invoice(days_overdue=30), POLICY) is False

    def test_the_age_is_a_policy_setting(self):
        policy = Policy(steps=LADDER, refer_after_days=10)
        assert should_refer(invoice(days_overdue=30), policy) is True

    def test_a_paid_invoice_is_not_referred(self):
        assert should_refer(invoice(days_overdue=200, paid=True), POLICY) is False

    def test_a_small_invoice_is_not_referred(self):
        """There is no point handing a hundred pounds to a
        collector."""
        assert should_refer(invoice(days_overdue=200, amount=100.0), POLICY) is False


class TestTheCeiling:
    def test_the_full_ladder_is_more_than_the_plan(self):
        """The plan stops when a step stops paying. The ceiling is
        what the whole ladder would bring in."""
        ladder = (
            LadderStep(kind=StepKind.EMAIL, name="email", cost=0.35, lift=0.30),
            LadderStep(
                kind=StepKind.COURT, name="court", cost=5_000.00, minutes=60.0, lift=0.05
            ),
        )
        policy = Policy(steps=ladder, base_pay_off_rate=0.5, hourly_cost=0.0)
        inv = invoice(amount=100.0)
        assert expected_recovery(inv, policy) > plan_for(inv, policy).expected_recovery

    def test_the_ceiling_uses_the_same_lift_as_the_plan(self):
        """The ceiling and the plan have to agree about what a lift
        means, or the ceiling is a different ladder from the one the
        plan climbs.

        The odds start at 50%. The email lifts by 30% of what was
        left, taking them to 65%. The court lifts by 5% of what was
        left, taking them to 68.25%. So the ceiling is 100 x 18.25%.
        """
        ladder = (
            LadderStep(kind=StepKind.EMAIL, name="email", cost=0.35, lift=0.30),
            LadderStep(
                kind=StepKind.COURT, name="court", cost=5_000.00, minutes=60.0, lift=0.05
            ),
        )
        policy = Policy(steps=ladder, base_pay_off_rate=0.5, hourly_cost=0.0)
        inv = invoice(amount=100.0)
        after_email = 0.5 + 0.30 * (1.0 - 0.5)
        after_court = after_email + 0.05 * (1.0 - after_email)
        assert expected_recovery(inv, policy) == pytest.approx(
            100.0 * (after_court - 0.5)
        )

    def test_the_ceiling_is_not_the_money_the_invoice_is_worth(self):
        """The odds before the first step were already going to bring
        something in."""
        inv = invoice(amount=100.0)
        assert expected_recovery(inv, POLICY) < inv.amount
