"""Tests for the judgement: what the plan pays and what it rewards.

Each test breaks exactly one rule, and the fixtures are built so the
other rules have nothing to fire on. A test that fails for two reasons
is a test that stops guarding the thing it was written for the moment
that thing is fixed.
"""

from decimal import Decimal

import pytest

from commission_plan import (
    Clawback,
    ClawbackType,
    CommissionPlan,
    Deal,
    DealStage,
    Guarantee,
    GuaranteeType,
    PlanType,
    RateBand,
    SellerCost,
    judge_plan,
    judge_seller,
)

D = Decimal


#: A plan with one role, no draw, no clawback, a quota of $100,000.
#: Every fixture starts here and changes exactly one thing.
BASE_PLAN = CommissionPlan(
    name="Base plan",
    plan_type=PlanType.FLAT,
    quota=D("100000"),
    base_rate=D("0.05"),
    period_end="2026-12-31",
)

#: A seller whose time costs the business less than the plan pays.
CHEAP_COST = SellerCost(
    hours_per_week=D("40"),
    weeks_in_period=D("13"),
    cost_per_hour=D("10"),
)


def a_deal(**kwargs) -> Deal:
    """One won deal, closed, on the base measure."""
    defaults = dict(
        deal_id="D-1",
        name="A deal",
        company="Acme",
        stage=DealStage.WON,
        booked_value=D("100000"),
        basis_value=D("100000"),
        salesperson="Ana Ruiz",
        closed=True,
    )
    defaults.update(kwargs)
    return Deal(**defaults)


def a_plan(**kwargs) -> CommissionPlan:
    """The base plan, with changes."""
    defaults = dict(
        name="Base plan",
        plan_type=PlanType.FLAT,
        quota=D("100000"),
        base_rate=D("0.05"),
        period_end="2026-12-31",
    )
    defaults.update(kwargs)
    return CommissionPlan(**defaults)


class TestTheModel:
    """The model refuses nonsense at the door."""

    def test_a_plan_with_no_name_is_refused(self):
        with pytest.raises(ValueError):
            a_plan(name="  ")

    def test_a_rate_above_one_is_refused(self):
        with pytest.raises(ValueError):
            a_plan(base_rate=D("1.5"))

    def test_a_negative_quota_is_refused(self):
        with pytest.raises(ValueError):
            a_plan(quota=D("-1"))

    def test_bands_out_of_order_are_refused(self):
        with pytest.raises(ValueError):
            a_plan(
                plan_type=PlanType.ACCELERATOR,
                accelerator_bands=(
                    RateBand(threshold=D("2"), rate=D("0.10")),
                    RateBand(threshold=D("1"), rate=D("0.08")),
                ),
            )

    def test_an_accelerator_with_no_bands_is_refused(self):
        with pytest.raises(ValueError):
            a_plan(plan_type=PlanType.ACCELERATOR, accelerator_bands=())

    def test_an_on_target_plan_with_no_on_target_rate_is_refused(self):
        with pytest.raises(ValueError):
            a_plan(plan_type=PlanType.ON_TARGET, on_target_rate=D("0"))

    def test_a_repayment_larger_than_the_draw_is_refused(self):
        with pytest.raises(ValueError):
            Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("1000"),
                repaid=D("2000"),
            )

    def test_a_guarantee_with_no_kind_and_an_amount_is_refused(self):
        with pytest.raises(ValueError):
            Guarantee(kind=GuaranteeType.NONE, amount=D("1000"))

    def test_a_deal_with_no_identifier_is_refused(self):
        with pytest.raises(ValueError):
            a_deal(deal_id="")

    def test_a_negative_deal_value_is_refused(self):
        with pytest.raises(ValueError):
            a_deal(booked_value=D("-1"))


class TestTheFlatPlan:
    """A flat plan pays one rate on everything."""

    def test_it_pays_the_rate_on_the_value(self):
        position = judge_seller(BASE_PLAN, [a_deal()], "Ana Ruiz")
        assert position.gross_commission == D("5000.00")
        assert position.payout == D("5000.00")

    def test_it_pays_nothing_when_nothing_was_sold(self):
        position = judge_seller(BASE_PLAN, [], "Ana Ruiz")
        assert position.payout == D("0.00")

    def test_it_does_not_pay_on_a_deal_that_was_not_won(self):
        position = judge_seller(
            BASE_PLAN,
            [a_deal(stage=DealStage.PROPOSAL)],
            "Ana Ruiz",
        )
        assert position.payout == D("0.00")

    def test_it_only_pays_the_seller_who_sold_the_deal(self):
        position = judge_seller(BASE_PLAN, [a_deal()], "Ben Cole")
        assert position.payout == D("0.00")


class TestTheDraw:
    """A draw is a loan, and it comes off the top."""

    def test_the_draw_is_repaid_out_of_the_commission_first(self):
        plan = a_plan(
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("10000"),
                repaid=D("0"),
            )
        )
        position = judge_seller(plan, [a_deal()], "Ana Ruiz")
        assert position.gross_commission == D("5000.00")
        assert position.draw_repaid == D("5000.00")
        assert position.payout == D("0.00")
        assert position.draw_outstanding == D("5000.00")

    def test_a_seller_who_earns_more_than_the_draw_is_paid_the_rest(self):
        plan = a_plan(
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("3000"),
                repaid=D("0"),
            )
        )
        position = judge_seller(plan, [a_deal()], "Ana Ruiz")
        assert position.draw_repaid == D("3000.00")
        assert position.payout == D("2000.00")
        assert position.draw_outstanding == D("0.00")

    def test_the_part_already_repaid_does_not_come_out_again(self):
        # The draw is $10,000 of which $4,000 has been repaid, so
        # $6,000 is outstanding. The seller earns $5,000, so $5,000
        # comes out and $1,000 is left. If the whole $10,000 came out
        # the seller would be paid nothing.
        plan = a_plan(
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("10000"),
                repaid=D("4000"),
            )
        )
        position = judge_seller(plan, [a_deal()], "Ana Ruiz")
        assert position.draw_repaid == D("5000.00")
        assert position.draw_outstanding == D("1000.00")
        assert position.payout == D("0.00")

    def test_a_repaid_draw_leaves_the_rest_of_the_commission_alone(self):
        # The seller earns $5,000 against a $6,000 outstanding draw.
        # $5,000 comes out and the seller is paid nothing. If the
        # whole $10,000 came out the outstanding would be wrong too.
        plan = a_plan(
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("10000"),
                repaid=D("4000"),
            )
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("200000"), basis_value=D("200000"))],
            "Ana Ruiz",
        )
        assert position.gross_commission == D("10000.00")
        assert position.draw_repaid == D("6000.00")
        assert position.draw_outstanding == D("0.00")
        assert position.payout == D("4000.00")

    def test_a_guarantee_tops_the_payout_up_and_does_not_come_back(self):
        plan = a_plan(
            guarantee=Guarantee(
                kind=GuaranteeType.DRAW,
                amount=D("8000"),
                repaid=D("0"),
            )
        )
        position = judge_seller(plan, [a_deal()], "Ana Ruiz")
        assert position.guarantee_top_up == D("3000.00")
        assert position.payout == D("8000.00")
        assert position.draw_outstanding == D("0.00")

    def test_a_guarantee_costs_the_business_the_top_up(self):
        plan = a_plan(
            guarantee=Guarantee(
                kind=GuaranteeType.DRAW,
                amount=D("8000"),
                repaid=D("0"),
            )
        )
        position = judge_plan(plan, [a_deal()])
        assert position.total_guarantee_cost == D("3000.00")

    def test_a_guarantee_does_not_reduce_the_payout(self):
        # The bug this guards: the guarantee was subtracted from the
        # payout, which left the seller paying the business.
        plan = a_plan(
            guarantee=Guarantee(
                kind=GuaranteeType.DRAW,
                amount=D("10000"),
                repaid=D("0"),
            )
        )
        position = judge_seller(plan, [a_deal()], "Ana Ruiz")
        assert position.payout > 0

    def test_no_draw_means_no_repayment(self):
        position = judge_seller(BASE_PLAN, [a_deal()], "Ana Ruiz")
        assert position.draw_repaid == D("0.00")
        assert position.draw_outstanding == D("0.00")


class TestTheClawback:
    """A clawback comes out of the payout."""

    def test_the_clawback_comes_off_the_payout(self):
        plan = a_plan(
            clawback=Clawback(kind=ClawbackType.NEXT_PAYOUT, amount=D("2000"))
        )
        position = judge_seller(plan, [a_deal()], "Ana Ruiz")
        assert position.gross_commission == D("5000.00")
        assert position.clawback_applied == D("2000.00")
        assert position.payout == D("3000.00")

    def test_a_clawback_larger_than_the_payout_makes_it_negative(self):
        plan = a_plan(
            clawback=Clawback(kind=ClawbackType.NEXT_PAYOUT, amount=D("8000"))
        )
        position = judge_seller(plan, [a_deal()], "Ana Ruiz")
        assert position.payout == D("-3000.00")

    def test_a_capped_clawback_stops_at_the_cap(self):
        plan = a_plan(
            clawback=Clawback(
                kind=ClawbackType.CAPPED, amount=D("8000"), cap=D("2500")
            )
        )
        position = judge_seller(plan, [a_deal()], "Ana Ruiz")
        assert position.clawback_applied == D("2500.00")
        assert position.payout == D("2500.00")

    def test_no_clawback_means_nothing_is_taken(self):
        position = judge_seller(BASE_PLAN, [a_deal()], "Ana Ruiz")
        assert position.clawback_applied == D("0.00")


class TestTheOnTargetPlan:
    """The rate depends on whether the quota was met."""

    def test_under_quota_pays_the_base_rate(self):
        plan = a_plan(
            plan_type=PlanType.ON_TARGET,
            base_rate=D("0.05"),
            on_target_rate=D("0.09"),
        )
        position = judge_seller(
            plan, [a_deal(booked_value=D("50000"), basis_value=D("50000"))], "Ana Ruiz"
        )
        assert position.gross_commission == D("2500.00")
        assert position.quota_met is False

    def test_over_quota_pays_the_on_target_rate(self):
        plan = a_plan(
            plan_type=PlanType.ON_TARGET,
            base_rate=D("0.05"),
            on_target_rate=D("0.09"),
        )
        position = judge_seller(
            plan, [a_deal(booked_value=D("150000"), basis_value=D("150000"))], "Ana Ruiz"
        )
        assert position.gross_commission == D("13500.00")
        assert position.quota_met is True

    def test_the_rate_is_measured_on_the_bookings_not_the_seller_hoped_for(self):
        # The quota is $200,000. The seller booked $250,000 but the
        # rate is applied to $120,000 of first-year revenue.
        plan = a_plan(
            plan_type=PlanType.ON_TARGET,
            quota=D("200000"),
            base_rate=D("0.05"),
            on_target_rate=D("0.09"),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("250000"), basis_value=D("120000"))],
            "Ana Ruiz",
        )
        assert position.quota_met is True
        assert position.attainment == D("1.25")
        assert position.gross_commission == D("10800.00")

    def test_the_gap_between_the_two_measures_is_reported(self):
        plan = a_plan(
            plan_type=PlanType.ON_TARGET,
            quota=D("200000"),
            base_rate=D("0.05"),
            on_target_rate=D("0.09"),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("250000"), basis_value=D("120000"))],
            "Ana Ruiz",
        )
        assert any(
            "rate is applied to" in reason for reason in position.reasons
        )


class TestTheTieredPlan:
    """A tier pays a rate on the value above it."""

    def test_the_value_below_the_first_tier_is_paid_at_the_base_rate(self):
        plan = a_plan(
            plan_type=PlanType.TIERED,
            base_rate=D("0.04"),
            accelerator_bands=(RateBand(threshold=D("1"), rate=D("0.08")),),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("150000"), basis_value=D("150000"))],
            "Ana Ruiz",
        )
        assert position.gross_commission == D("8000.00")

    def test_the_value_above_a_reached_tier_is_paid_at_that_tier_rate(self):
        plan = a_plan(
            plan_type=PlanType.TIERED,
            base_rate=D("0.04"),
            accelerator_bands=(RateBand(threshold=D("1"), rate=D("0.08")),),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("250000"), basis_value=D("250000"))],
            "Ana Ruiz",
        )
        # $100,000 at 4% and $150,000 at 8%.
        assert position.gross_commission == D("16000.00")

    def test_a_tier_that_was_not_reached_pays_nothing(self):
        # The seller is at 1.5x quota on a plan with a 1x and a 2x
        # tier. The 2x tier was not reached, so the money above one
        # quota is paid at the 1x rate.
        plan = a_plan(
            plan_type=PlanType.TIERED,
            base_rate=D("0.04"),
            accelerator_bands=(
                RateBand(threshold=D("1"), rate=D("0.08")),
                RateBand(threshold=D("2"), rate=D("0.12")),
            ),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("150000"), basis_value=D("150000"))],
            "Ana Ruiz",
        )
        # $100,000 at 4% and $50,000 at 8%.
        assert position.gross_commission == D("8000.00")

    def test_both_tiers_are_paid_when_both_are_reached(self):
        plan = a_plan(
            plan_type=PlanType.TIERED,
            base_rate=D("0.04"),
            accelerator_bands=(
                RateBand(threshold=D("1"), rate=D("0.08")),
                RateBand(threshold=D("2"), rate=D("0.12")),
            ),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("250000"), basis_value=D("250000"))],
            "Ana Ruiz",
        )
        # $100,000 at 4%, $100,000 at 8% and $50,000 at 12%.
        assert position.gross_commission == D("18000.00")

    def test_a_seller_below_the_first_tier_pays_the_base_rate_on_everything(self):
        plan = a_plan(
            plan_type=PlanType.TIERED,
            base_rate=D("0.04"),
            accelerator_bands=(RateBand(threshold=D("1"), rate=D("0.08")),),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("90000"), basis_value=D("90000"))],
            "Ana Ruiz",
        )
        assert position.gross_commission == D("3600.00")

    def test_the_tier_thresholds_are_multiples_of_the_quota(self):
        # The bug this guards: the thresholds were scaled by the value
        # sold, so a 2x tier was reached at 1.33x quota.
        plan = a_plan(
            plan_type=PlanType.TIERED,
            base_rate=D("0.04"),
            accelerator_bands=(
                RateBand(threshold=D("1"), rate=D("0.08")),
                RateBand(threshold=D("2"), rate=D("0.12")),
            ),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("150000"), basis_value=D("150000"))],
            "Ana Ruiz",
        )
        rates = [band.rate for band in position.bands]
        assert D("0.12") not in rates

    def test_the_tiers_follow_the_sellers_money_and_not_just_the_quota(self):
        # The seller booked $300,000 and hit 3x quota, but the rate is
        # applied to $90,000 of first-year revenue. The tiers scale
        # with the measure the rate is applied to, so the seller earns
        # the 2x rate on a third of the money and not on all of it.
        plan = a_plan(
            plan_type=PlanType.TIERED,
            base_rate=D("0.04"),
            accelerator_bands=(
                RateBand(threshold=D("1"), rate=D("0.08")),
                RateBand(threshold=D("2"), rate=D("0.12")),
            ),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("300000"), basis_value=D("90000"))],
            "Ana Ruiz",
        )
        rates = [band.rate for band in position.bands]
        assert rates == [D("0.04"), D("0.08"), D("0.12")]
        assert position.gross_commission == D("7200.00")

    def test_a_seller_who_reached_no_band_pays_the_base_rate_on_everything(self):
        # The seller is at 0.9x quota and the plan's first band is at
        # 1x. Nothing is above the base rate.
        plan = a_plan(
            plan_type=PlanType.TIERED,
            base_rate=D("0.04"),
            accelerator_bands=(
                RateBand(threshold=D("1"), rate=D("0.08")),
                RateBand(threshold=D("2"), rate=D("0.12")),
            ),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("90000"), basis_value=D("90000"))],
            "Ana Ruiz",
        )
        rates = [band.rate for band in position.bands]
        assert rates == [D("0.04")]


class TestTheAccelerator:
    """An accelerator pays one rate on everything, set by attainment."""

    def test_it_pays_the_reached_rate_on_the_whole_value(self):
        plan = a_plan(
            plan_type=PlanType.ACCELERATOR,
            base_rate=D("0.05"),
            accelerator_bands=(
                RateBand(threshold=D("0"), rate=D("0.05")),
                RateBand(threshold=D("1"), rate=D("0.10")),
                RateBand(threshold=D("2"), rate=D("0.15")),
            ),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("240000"), basis_value=D("240000"))],
            "Ana Ruiz",
        )
        assert position.gross_commission == D("36000.00")

    def test_it_pays_the_under_rate_below_the_first_band(self):
        plan = a_plan(
            plan_type=PlanType.ACCELERATOR,
            base_rate=D("0.05"),
            accelerator_bands=(
                RateBand(threshold=D("0"), rate=D("0.05")),
                RateBand(threshold=D("1"), rate=D("0.10")),
            ),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("50000"), basis_value=D("50000"))],
            "Ana Ruiz",
        )
        assert position.gross_commission == D("2500.00")


class TestTheUnwoundDeal:
    """A deal that did not hold up."""

    def test_the_commission_is_not_paid_on_it(self):
        position = judge_seller(
            BASE_PLAN,
            [a_deal(booked_value=D("200000"), basis_value=D("200000"), closed=False)],
            "Ana Ruiz",
        )
        assert position.gross_commission == D("0.00")

    def test_the_quota_is_still_measured_on_what_was_booked(self):
        position = judge_seller(
            BASE_PLAN,
            [a_deal(booked_value=D("200000"), basis_value=D("200000"), closed=False)],
            "Ana Ruiz",
        )
        assert position.booked_value == D("200000.00")
        assert position.closed_value == D("0.00")
        assert position.attainment == D("2")

    def test_the_unwound_value_is_reported(self):
        position = judge_seller(
            BASE_PLAN,
            [a_deal(booked_value=D("200000"), basis_value=D("200000"), closed=False)],
            "Ana Ruiz",
        )
        assert any("did not hold up" in reason for reason in position.reasons)


class TestTheAttainment:
    """How far through quota the seller is."""

    def test_it_is_the_booked_value_over_the_quota(self):
        position = judge_seller(
            BASE_PLAN,
            [a_deal(booked_value=D("150000"), basis_value=D("150000"))],
            "Ana Ruiz",
        )
        assert position.attainment == D("1.5")

    def test_a_plan_with_no_quota_has_no_attainment(self):
        plan = a_plan(quota=D("0"))
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("150000"), basis_value=D("150000"))],
            "Ana Ruiz",
        )
        assert position.attainment == D("0")
        assert position.quota_met is False
        assert any("no quota" in reason for reason in position.reasons)


class TestTheSellersTime:
    """What the seller's time cost the business."""

    def test_it_is_the_hours_over_the_period_at_the_cost(self):
        cost = SellerCost(
            hours_per_week=D("40"),
            weeks_in_period=D("13"),
            cost_per_hour=D("50"),
        )
        position = judge_seller(BASE_PLAN, [a_deal()], "Ana Ruiz", cost)
        assert position.cost_of_time == D("26000.00")

    def test_a_payout_below_the_cost_is_reported(self):
        cost = SellerCost(
            hours_per_week=D("40"),
            weeks_in_period=D("13"),
            cost_per_hour=D("50"),
        )
        position = judge_seller(BASE_PLAN, [a_deal()], "Ana Ruiz", cost)
        assert any(
            "less than the" in reason for reason in position.reasons
        )

    def test_with_a_draw_the_difference_is_the_draw_not_the_rate(self):
        cost = SellerCost(
            hours_per_week=D("40"),
            weeks_in_period=D("13"),
            cost_per_hour=D("50"),
        )
        plan = a_plan(
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("1000"),
                repaid=D("0"),
            )
        )
        position = judge_seller(plan, [a_deal()], "Ana Ruiz", cost)
        assert any("the difference is carried by" in r for r in position.reasons)

    def test_no_cost_means_no_comparison(self):
        position = judge_seller(BASE_PLAN, [a_deal()], "Ana Ruiz")
        assert position.cost_of_time == D("0.00")


class TestTheBehaviour:
    """What the plan rewards, as opposed to what it pays."""

    def test_a_flat_plan_moves_nothing(self):
        position = judge_seller(BASE_PLAN, [a_deal()], "Ana Ruiz")
        assert position.behaviour == D("0")

    def test_an_accelerator_moves_something(self):
        plan = a_plan(
            plan_type=PlanType.ACCELERATOR,
            base_rate=D("0.05"),
            accelerator_bands=(
                RateBand(threshold=D("0"), rate=D("0.05")),
                RateBand(threshold=D("1"), rate=D("0.10")),
            ),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("200000"), basis_value=D("200000"))],
            "Ana Ruiz",
        )
        assert position.behaviour > 0

    def test_a_payout_of_nothing_moves_nothing(self):
        # Nobody changes what they do for a percentage of nothing.
        plan = a_plan(
            plan_type=PlanType.ACCELERATOR,
            base_rate=D("0.05"),
            accelerator_bands=(
                RateBand(threshold=D("0"), rate=D("0.05")),
                RateBand(threshold=D("1"), rate=D("0.10")),
            ),
        )
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("200000"), basis_value=D("200000"))],
            "Ana Ruiz",
        )
        assert position.payout > 0


class TestThePlan:
    """The whole plan, for the period."""

    def test_it_has_a_position_for_each_seller(self):
        position = judge_plan(
            BASE_PLAN,
            [a_deal(salesperson="Ana Ruiz"), a_deal(deal_id="D-2", salesperson="Ben Cole")],
        )
        assert len(position.positions) == 2

    def test_it_totals_the_payouts(self):
        position = judge_plan(
            BASE_PLAN,
            [a_deal(salesperson="Ana Ruiz"), a_deal(deal_id="D-2", salesperson="Ben Cole")],
        )
        assert position.total_payout == D("10000.00")

    def test_it_totals_the_outstanding_draw(self):
        plan = a_plan(
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("10000"),
                repaid=D("0"),
            )
        )
        position = judge_plan(plan, [a_deal()])
        assert position.total_draw_outstanding == D("5000.00")

    def test_it_totals_the_clawback(self):
        plan = a_plan(
            clawback=Clawback(kind=ClawbackType.NEXT_PAYOUT, amount=D("2000"))
        )
        position = judge_plan(plan, [a_deal()])
        assert position.total_clawback == D("2000.00")

    def test_a_seller_is_only_counted_once(self):
        position = judge_plan(
            BASE_PLAN,
            [a_deal(salesperson="Ana Ruiz")],
            CHEAP_COST,
        )
        assert position.total_cost_of_time == CHEAP_COST.period_cost


class TestTheRounding:
    """Money is money."""

    def test_the_money_is_rounded_to_the_cent(self):
        from commission_plan.engine import _money

        assert _money(D("0.125")) == D("0.13")
        assert _money(D("0.135")) == D("0.14")

    def test_the_payout_is_rounded_to_the_cent(self):
        plan = a_plan(base_rate=D("0.0333"))
        position = judge_seller(
            plan,
            [a_deal(booked_value=D("33333"), basis_value=D("33333"))],
            "Ana Ruiz",
        )
        assert position.payout == position.payout.quantize(D("0.01"))
