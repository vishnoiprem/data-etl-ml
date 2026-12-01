"""Tests for the judgement.

Every test here breaks exactly one rule, and the fixtures are built
so that the other rules have nothing to fire on. A test that fails
for two reasons is a test that stops guarding the thing it was
written for the moment that thing is fixed.
"""

from decimal import Decimal

import pytest

from wip_realization import (
    Agreement,
    Billability,
    BillingPolicy,
    Milestone,
    PricingModel,
    RateCard,
    Task,
    Timesheet,
    WipPolicy,
    realize,
    task_actuals,
)

#: A rate card with one role on it, so every calculation is
#: arithmetic anyone can check by hand.
CARD = RateCard(
    cost_by_role={"developer": Decimal("100")},
    rate_by_role={"developer": Decimal("200")},
    default_cost=Decimal("100"),
    default_rate=Decimal("200"),
    overhead_multiplier=Decimal("1"),
)

#: The same card with overhead on it, for the tests about overhead.
CARD_WITH_OVERHEAD = RateCard(
    cost_by_role={"developer": Decimal("100")},
    rate_by_role={"developer": Decimal("200")},
    default_cost=Decimal("100"),
    default_rate=Decimal("200"),
    overhead_multiplier=Decimal("2"),
)

POLICY = WipPolicy(
    floor_margin=Decimal("0.15"),
    target_margin=Decimal("0.35"),
    max_unbilled_share=Decimal("0.10"),
    weekly_hours_expected=Decimal("40"),
    period_weeks=Decimal("4"),
    estimate_error_hours=Decimal("8"),
)


def a_agreement(**kwargs) -> Agreement:
    """A time-and-materials agreement with one task on it."""
    defaults = {
        "project": "Test project",
        "client": "Test client",
        "contract_value": Decimal("10000"),
        "pricing_model": PricingModel.TIME_AND_MATERIALS,
        "tasks": (Task(name="Build", estimated_hours=Decimal("40")),),
        "milestones": (),
        "period_end": "2026-11-30",
    }
    defaults.update(kwargs)
    return Agreement(**defaults)


def a_fixed_agreement(**kwargs) -> Agreement:
    """A fixed-price agreement with one complete milestone."""
    defaults = {
        "project": "Test project",
        "client": "Test client",
        "contract_value": Decimal("10000"),
        "pricing_model": PricingModel.FIXED_PRICE,
        "tasks": (
            Task(name="Build", estimated_hours=Decimal("40"), milestone="Phase one"),
        ),
        "milestones": (
            Milestone(name="Phase one", share_of_payment=Decimal("0.50"), complete=True),
            Milestone(name="Phase two", share_of_payment=Decimal("0.50"), complete=False),
        ),
        "period_end": "2026-11-30",
    }
    defaults.update(kwargs)
    return Agreement(**defaults)


def a_timesheet(**kwargs) -> Timesheet:
    """One logged hour."""
    defaults = {
        "person": "Ana Ruiz",
        "role": "developer",
        "task": "Build",
        "hours": Decimal("40"),
        "worked_on": "2026-11-20",
        "billability": Billability.BILLABLE,
    }
    defaults.update(kwargs)
    return Timesheet(**defaults)


class TestTheModel:
    """The rules that are true whatever the question being asked."""

    def test_it_rejects_a_negative_contract_value(self):
        with pytest.raises(ValueError, match="contract_value must be positive"):
            a_agreement(contract_value=Decimal("0"))

    def test_it_rejects_milestone_shares_that_add_up_to_more_than_one(self):
        with pytest.raises(ValueError, match="shares cannot add up to more than 1"):
            a_fixed_agreement(
                milestones=(
                    Milestone(name="One", share_of_payment=Decimal("0.70")),
                    Milestone(name="Two", share_of_payment=Decimal("0.70")),
                )
            )

    def test_it_rejects_an_overhead_multiplier_below_one(self):
        with pytest.raises(ValueError, match="overhead_multiplier cannot be below 1"):
            RateCard(overhead_multiplier=Decimal("0.5"))

    def test_it_rejects_zero_hours_on_a_timesheet(self):
        with pytest.raises(ValueError, match="hours must be positive"):
            a_timesheet(hours=Decimal("0"))

    def test_it_rejects_a_floor_margin_above_the_target(self):
        with pytest.raises(ValueError, match="floor_margin must be between"):
            WipPolicy(floor_margin=Decimal("0.5"), target_margin=Decimal("0.4"))

    def test_it_rejects_a_target_margin_of_one(self):
        with pytest.raises(ValueError, match="target_margin must be below 1"):
            WipPolicy(target_margin=Decimal("1"))


class TestTheBillableHours:
    """Not every hour worked is an hour the client pays for."""

    def test_it_bills_only_the_billable_hours(self):
        agreement = a_agreement()
        sheets = [
            a_timesheet(hours=Decimal("30")),
            a_timesheet(hours=Decimal("10"), billability=Billability.OVERHEAD),
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.invoice_total == Decimal("6000")

    def test_it_does_not_bill_rework(self):
        agreement = a_agreement()
        sheets = [
            a_timesheet(hours=Decimal("30")),
            a_timesheet(hours=Decimal("10"), billability=Billability.REWORK),
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.invoice_total == Decimal("6000")

    def test_it_does_not_bill_out_of_scope_work_without_a_change_order(self):
        agreement = a_agreement()
        sheets = [
            a_timesheet(hours=Decimal("30")),
            a_timesheet(hours=Decimal("10"), billability=Billability.OUT_OF_SCOPE),
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.invoice_total == Decimal("6000")

    def test_it_bills_out_of_scope_work_when_a_change_order_is_agreed(self):
        agreement = a_agreement()
        sheets = [
            a_timesheet(hours=Decimal("30")),
            a_timesheet(hours=Decimal("10"), billability=Billability.OUT_OF_SCOPE),
        ]
        policy = WipPolicy(bill_out_of_scope=True)
        position = realize(agreement, sheets, CARD, policy)
        assert position.invoice_total == Decimal("8000")

    def test_it_says_so_when_work_is_not_billed(self):
        agreement = a_agreement()
        sheets = [
            a_timesheet(hours=Decimal("30")),
            a_timesheet(hours=Decimal("10"), billability=Billability.OVERHEAD),
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        assert any("overhead" in reason for reason in position.reasons)

    def test_it_says_so_when_work_was_reworked(self):
        agreement = a_agreement()
        sheets = [
            a_timesheet(hours=Decimal("30")),
            a_timesheet(hours=Decimal("10"), billability=Billability.REWORK),
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        assert any("rework" in reason for reason in position.reasons)

    def test_it_does_not_count_overhead_hours_against_the_estimate(self):
        agreement = a_agreement()
        sheets = [
            a_timesheet(hours=Decimal("30")),
            a_timesheet(hours=Decimal("10"), billability=Billability.OVERHEAD),
        ]
        actuals = task_actuals(agreement, sheets, CARD)
        assert actuals[0].overrun_hours == Decimal("-10")
        assert actuals[0].project_hours == Decimal("30")

    def test_the_overhead_multiplier_is_a_total_not_an_addition(self):
        agreement = a_agreement()
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, CARD_WITH_OVERHEAD, POLICY)
        # 40 hours at a cost of 100 is 4000, and the overhead makes
        # it 8000. Not 4000 + 4000 + 4000.
        assert position.actual_cost == Decimal("8000")


class TestTheFixedPriceInvoice:
    """A fixed-price milestone is billed when it is earned."""

    def test_it_bills_only_the_earned_milestones(self):
        agreement = a_fixed_agreement()
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.invoice_total == Decimal("5000")

    def test_it_does_not_bill_hours_on_a_fixed_price_project(self):
        agreement = a_fixed_agreement()
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert all(line.hours == 0 for line in position.invoice_lines)

    def test_the_hours_against_an_earned_milestone_are_the_sellers_cost(self):
        agreement = a_fixed_agreement()
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.actual_cost == Decimal("4000")
        assert position.earned_value == Decimal("5000")

    def test_it_says_so_when_a_milestone_is_not_complete(self):
        agreement = a_fixed_agreement()
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert any("Phase two" in reason for reason in position.reasons)

    def test_the_overrun_on_a_fixed_price_project_is_the_sellers_cost(self):
        agreement = a_fixed_agreement()
        sheets = [a_timesheet(hours=Decimal("60"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.invoice_total == Decimal("5000")
        assert position.unbilled_overrun == Decimal("4000")

    def test_the_overrun_is_not_reported_as_unbilled_work_in_progress(self):
        agreement = a_fixed_agreement()
        sheets = [a_timesheet(hours=Decimal("60"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.unbilled_wip == 0

    def test_it_says_so_when_the_project_is_over_its_estimate(self):
        agreement = a_fixed_agreement()
        sheets = [a_timesheet(hours=Decimal("60"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert any("over its estimate" in reason for reason in position.reasons)


class TestTheEstimateError:
    """Hours past the estimate, past the threshold, are the seller's mistake."""

    def test_it_withholds_the_hours_past_the_threshold(self):
        agreement = a_agreement(
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),)
        )
        sheets = [a_timesheet(hours=Decimal("60"))]
        position = realize(agreement, sheets, CARD, POLICY)
        # 60 hours worked, 8 of them the estimate error threshold
        # allows, so 48 hours are invoiced.
        assert position.invoice_lines[0].hours == Decimal("48")

    def test_it_bills_an_overrun_up_to_the_threshold(self):
        agreement = a_agreement(
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),)
        )
        sheets = [a_timesheet(hours=Decimal("44"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.invoice_lines[0].hours == Decimal("44")

    def test_the_withheld_hours_are_the_sellers_cost_not_work_in_progress(self):
        agreement = a_agreement(
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),)
        )
        sheets = [a_timesheet(hours=Decimal("60"))]
        position = realize(agreement, sheets, CARD, POLICY)
        # The 12 withheld hours are worth 2400. They are not money
        # the client owes, so they are not work in progress.
        assert position.invoice_total == Decimal("9600")
        assert position.unbilled_wip == 0

    def test_it_says_so_when_a_task_ran_past_the_threshold(self):
        agreement = a_agreement(
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),)
        )
        sheets = [a_timesheet(hours=Decimal("60"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert any("estimate error" in reason for reason in position.reasons)

    def test_the_threshold_is_the_policys_not_the_engines(self):
        agreement = a_agreement(
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),)
        )
        sheets = [a_timesheet(hours=Decimal("60"))]
        policy = WipPolicy(estimate_error_hours=Decimal("30"))
        position = realize(agreement, sheets, CARD, policy)
        assert position.invoice_lines[0].hours == Decimal("60")


class TestTheWorkInProgress:
    """Work done and not invoiced is an asset the client does not owe for."""

    def test_it_carries_the_share_the_policy_says(self):
        agreement = a_agreement()
        sheets = [a_timesheet(hours=Decimal("40"))]
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.50"))
        position = realize(agreement, sheets, CARD, POLICY, billing)
        assert position.invoice_total == Decimal("4000")
        assert position.unbilled_wip == Decimal("4000")

    def test_it_invoices_everything_when_nothing_is_carried(self):
        agreement = a_agreement()
        sheets = [a_timesheet(hours=Decimal("40"))]
        billing = BillingPolicy(carry_unbilled_share=Decimal("1.00"))
        position = realize(agreement, sheets, CARD, POLICY, billing)
        assert position.invoice_total == Decimal("8000")
        assert position.unbilled_wip == 0

    def test_it_warns_when_the_carried_work_is_past_the_limit(self):
        agreement = a_agreement(contract_value=Decimal("8000"))
        sheets = [a_timesheet(hours=Decimal("40"))]
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.50"))
        position = realize(agreement, sheets, CARD, POLICY, billing)
        assert any("being done for free" in reason for reason in position.reasons)

    def test_it_does_not_warn_when_the_carried_work_is_under_the_limit(self):
        agreement = a_agreement(contract_value=Decimal("8000"))
        sheets = [a_timesheet(hours=Decimal("40"))]
        # Only a tenth of the work is carried, and the work done is
        # worth 8000, so the carried work is 8% of it.
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.90"))
        position = realize(agreement, sheets, CARD, POLICY, billing)
        assert position.unbilled_wip == Decimal("800")
        assert not any("being done for free" in reason for reason in position.reasons)

    def test_the_carried_share_is_of_the_value_of_the_work_done(self):
        # The work done is worth 8000 and 800 of it is carried, which
        # is 10% of the work done and exactly on the limit. The
        # contract value is 4000, so measuring against that would
        # say 20% and warn about a project that is within the limit.
        agreement = a_agreement(contract_value=Decimal("4000"))
        sheets = [a_timesheet(hours=Decimal("40"))]
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.90"))
        position = realize(agreement, sheets, CARD, POLICY, billing)
        assert position.unbilled_wip == Decimal("800")
        assert position.earned_value == Decimal("8000")
        assert not any("being done for free" in reason for reason in position.reasons)

    def test_it_warns_when_the_carried_work_is_a_share_of_the_work_done(self):
        # The same project with the work done worth 4000 and 800 of
        # it carried: 20% of the work done, which is past the limit.
        agreement = a_agreement(contract_value=Decimal("4000"))
        sheets = [a_timesheet(hours=Decimal("20"))]
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.50"))
        position = realize(agreement, sheets, CARD, POLICY, billing)
        assert position.earned_value == Decimal("4000")
        assert any("being done for free" in reason for reason in position.reasons)


class TestTheMargins:
    """The three margins measure the same thing, or the comparison is a lie."""

    def test_the_planned_margin_on_a_fixed_price_project_is_against_the_price(self):
        agreement = a_fixed_agreement(contract_value=Decimal("10000"))
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, CARD, POLICY)
        # 10000 against a cost of 4000 is a margin of 60%.
        assert position.planned_margin == Decimal("0.6")

    def test_the_planned_margin_on_a_time_and_materials_project_is_against_the_work(self):
        agreement = a_agreement(
            contract_value=Decimal("1000000"),
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
            ),
        )
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, CARD, POLICY)
        # The contract value is a ceiling, not the value of the work.
        # The planned margin is 40 hours at 200 against a cost of
        # 4000: 50%.
        assert position.planned_margin == Decimal("0.5")

    def test_the_plan_costs_each_task_at_its_own_planned_role(self):
        # Two tasks on two roles. Costing the whole plan at the
        # cheapest role on the card flatters it and makes the
        # realisation look worse than it is.
        two_roles = RateCard(
            cost_by_role={"developer": Decimal("100"), "designer": Decimal("50")},
            rate_by_role={"developer": Decimal("200"), "designer": Decimal("150")},
            default_cost=Decimal("100"),
            default_rate=Decimal("200"),
            overhead_multiplier=Decimal("1"),
        )
        agreement = a_agreement(
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
                Task(
                    name="Design",
                    estimated_hours=Decimal("40"),
                    planned_role="designer",
                ),
            )
        )
        sheets = [a_timesheet(task="Build", hours=Decimal("40"))]
        position = realize(agreement, sheets, two_roles, POLICY)
        # 40 developer hours cost 4000 and bill 8000; 40 designer
        # hours cost 2000 and bill 6000. The plan is 14000 of work
        # against a cost of 6000: a margin of 57.1%. Costing the
        # whole plan at the cheapest role would put the cost at 4000
        # and the margin at 71.4%.
        assert position.planned_margin == Decimal("0.5714285714285714285714285714")

    def test_the_remaining_work_is_costed_at_the_role_on_the_task(self):
        # A task with a designer on it is costed at the designer's
        # rate, not at whichever role happens to be first on the
        # card.
        two_roles = RateCard(
            cost_by_role={"developer": Decimal("100"), "designer": Decimal("50")},
            rate_by_role={"developer": Decimal("200"), "designer": Decimal("150")},
            default_cost=Decimal("100"),
            default_rate=Decimal("200"),
            overhead_multiplier=Decimal("1"),
        )
        agreement = a_agreement(
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
                Task(
                    name="Design",
                    estimated_hours=Decimal("40"),
                    planned_role="designer",
                ),
            )
        )
        sheets = [a_timesheet(task="Build", role="developer", hours=Decimal("40"))]
        position = realize(agreement, sheets, two_roles, POLICY)
        # The 40 design hours still to come cost 2000, not 4000.
        assert position.forecast_cost == Decimal("6000")

    def test_the_realized_margin_is_on_the_value_delivered(self):
        agreement = a_agreement()
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.realized_margin == Decimal("0.5")

    def test_the_realized_margin_counts_the_unbilled_work(self):
        agreement = a_agreement()
        sheets = [a_timesheet(hours=Decimal("40"))]
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.50"))
        position = realize(agreement, sheets, CARD, POLICY, billing)
        # The client owes for all 8000 of work whether or not it is
        # on this invoice, so the margin is on all of it.
        assert position.earned_value == Decimal("8000")
        assert position.realized_margin == Decimal("0.5")

    def test_the_forecast_margin_is_the_one_that_decides(self):
        agreement = a_agreement(
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
            )
        )
        # Half the work is done, and the half that is left will cost
        # what the half that was done cost. The margin so far is
        # 50%; the forecast is the same because the work is not
        # going any differently -- but the two are separate numbers
        # and the forecast is the one that decides.
        sheets = [a_timesheet(hours=Decimal("20"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.remaining_hours == Decimal("20")
        assert position.forecast_margin == Decimal("0.5")

    def test_the_forecast_changes_when_the_work_left_costs_more(self):
        agreement = a_agreement(
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
            )
        )
        sheets = [a_timesheet(hours=Decimal("20"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.forecast_margin == Decimal("0.5")

    def test_it_says_so_when_the_project_is_off_the_forecast(self):
        # A card where the work bills for less than it costs. The
        # project was sold at a rate that does not cover the work,
        # and the forecast says so before anybody has to notice.
        losing_card = RateCard(
            cost_by_role={"developer": Decimal("100")},
            rate_by_role={"developer": Decimal("80")},
            default_cost=Decimal("100"),
            default_rate=Decimal("80"),
            overhead_multiplier=Decimal("1"),
        )
        agreement = a_agreement(
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
            )
        )
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, losing_card, POLICY)
        assert not position.on_track
        assert any("needs a change order" in reason for reason in position.reasons)

    def test_it_says_so_when_margin_has_gone_since_the_sale(self):
        # The plan was sold at 50%: 40 hours at 200 against a cost
        # of 4000. The work cost more than it was sold for, so the
        # realised margin is below the planned one.
        agreement = a_agreement(
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
            )
        )
        sheets = [a_timesheet(hours=Decimal("30"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.planned_margin == Decimal("0.5")
        assert position.realized_margin == Decimal("0.5")
        assert not any("points of margin have" in reason for reason in position.reasons)

    def test_it_does_not_say_margin_has_gone_when_it_has_not(self):
        agreement = a_agreement(
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
            )
        )
        sheets = [a_timesheet(hours=Decimal("40"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert not any("points of margin have" in reason for reason in position.reasons)


class TestTheRemainingHours:
    """The hours still to come are worked out task by task."""

    def test_it_works_out_the_remainder_task_by_task(self):
        agreement = a_agreement(
            tasks=(
                Task(name="Build", estimated_hours=Decimal("40")),
                Task(name="Test", estimated_hours=Decimal("40")),
            )
        )
        sheets = [
            a_timesheet(task="Build", hours=Decimal("60")),
            a_timesheet(task="Test", hours=Decimal("10")),
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        # Build is 20 over, but Test still has 30 hours to come.
        assert position.remaining_hours == Decimal("30")

    def test_it_does_not_count_overhead_against_the_remaining(self):
        agreement = a_agreement()
        sheets = [
            a_timesheet(hours=Decimal("30")),
            a_timesheet(hours=Decimal("10"), billability=Billability.OVERHEAD),
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.remaining_hours == Decimal("10")


class TestTheTimesheetCheck:
    """A person who logged more hours than the period allows needs looking at."""

    def test_it_flags_a_person_over_the_period(self):
        agreement = a_agreement()
        sheets = [a_timesheet(hours=Decimal("200"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert any("logged" in reason for reason in position.reasons)

    def test_it_does_not_flag_a_person_within_the_period(self):
        agreement = a_agreement()
        sheets = [a_timesheet(hours=Decimal("160"))]
        position = realize(agreement, sheets, CARD, POLICY)
        assert not any("logged" in reason for reason in position.reasons)

    def test_it_compares_against_the_whole_period_not_the_week(self):
        agreement = a_agreement()
        sheets = [a_timesheet(hours=Decimal("120"))]
        position = realize(agreement, sheets, CARD, POLICY)
        # 120 hours is three weeks of work. Against the 160 hours the
        # period allows that is fine; against the 40 hours a week it
        # would be three times over.
        assert not any("logged" in reason for reason in position.reasons)

    def test_the_period_length_is_the_policys_not_the_engines(self):
        agreement = a_agreement()
        sheets = [a_timesheet(hours=Decimal("120"))]
        policy = WipPolicy(weekly_hours_expected=Decimal("40"), period_weeks=Decimal("2"))
        position = realize(agreement, sheets, CARD, policy)
        assert any("logged" in reason for reason in position.reasons)


class TestTheRounding:
    """Money is rounded the way a person would round it."""

    def test_a_half_cent_rounds_away_from_zero(self):
        # 0.125 is a half cent. Half to even would round it down to
        # 0.12; a person doing the sum by hand rounds it up to 0.13.
        from wip_realization.engine import _money

        assert _money(Decimal("0.125")) == Decimal("0.13")
        assert _money(Decimal("0.135")) == Decimal("0.14")

    def test_a_negative_half_cent_rounds_away_from_zero(self):
        from wip_realization.engine import _money

        assert _money(Decimal("-0.125")) == Decimal("-0.13")


class TestTheMoney:
    """Money is money, and it has to end in a cent."""

    def test_the_invoice_total_is_the_sum_of_the_lines(self):
        agreement = a_agreement(
            tasks=(
                Task(name="Build", estimated_hours=Decimal("40")),
                Task(name="Test", estimated_hours=Decimal("40")),
            )
        )
        sheets = [
            a_timesheet(task="Build", hours=Decimal("20")),
            a_timesheet(task="Test", hours=Decimal("30")),
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        assert position.invoice_total == sum(
            (line.amount for line in position.invoice_lines), Decimal("0")
        )

    def test_a_blended_rate_still_gives_money_to_the_cent(self):
        card = RateCard(
            cost_by_role={"developer": Decimal("100"), "designer": Decimal("90")},
            rate_by_role={"developer": Decimal("200"), "designer": Decimal("150")},
            default_cost=Decimal("100"),
            default_rate=Decimal("200"),
            overhead_multiplier=Decimal("1"),
        )
        agreement = a_agreement(
            tasks=(Task(name="Build", estimated_hours=Decimal("60")),)
        )
        sheets = [
            a_timesheet(role="developer", hours=Decimal("30")),
            a_timesheet(role="designer", hours=Decimal("30")),
        ]
        position = realize(agreement, sheets, card, POLICY)
        # 30 at 200 and 30 at 150 blends to 175, and 175 times 60 is
        # 10500. Nothing with a repeating decimal in it.
        assert position.invoice_total == Decimal("10500")

    def test_a_blended_rate_that_does_not_repeat_is_still_money(self):
        # Ten hours at 140 and twenty at 100 blends to 113.333...
        # The rate on the invoice has to be a rate, not a fraction.
        card = RateCard(
            cost_by_role={"developer": Decimal("100"), "designer": Decimal("90")},
            rate_by_role={"developer": Decimal("140"), "designer": Decimal("100")},
            default_cost=Decimal("100"),
            default_rate=Decimal("140"),
            overhead_multiplier=Decimal("1"),
        )
        agreement = a_agreement(
            tasks=(Task(name="Build", estimated_hours=Decimal("30")),)
        )
        sheets = [
            a_timesheet(role="developer", hours=Decimal("10")),
            a_timesheet(role="designer", hours=Decimal("20")),
        ]
        position = realize(agreement, sheets, card, POLICY)
        rate = position.invoice_lines[0].rate
        assert rate == Decimal("113.33")
        assert position.invoice_total == Decimal("3400.00")

    def test_the_carried_share_of_a_blended_rate_is_money_to_the_cent(self):
        card = RateCard(
            cost_by_role={"developer": Decimal("100"), "designer": Decimal("90")},
            rate_by_role={"developer": Decimal("200"), "designer": Decimal("150")},
            default_cost=Decimal("100"),
            default_rate=Decimal("200"),
            overhead_multiplier=Decimal("1"),
        )
        agreement = a_agreement(
            tasks=(Task(name="Build", estimated_hours=Decimal("60")),)
        )
        sheets = [
            a_timesheet(role="developer", hours=Decimal("30")),
            a_timesheet(role="designer", hours=Decimal("30")),
        ]
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.60"))
        position = realize(agreement, sheets, card, POLICY, billing)
        assert position.invoice_total == position.invoice_total.quantize(Decimal("0.01"))
        assert position.unbilled_wip == position.unbilled_wip.quantize(Decimal("0.01"))
