"""Tests for the payout calculation."""

from __future__ import annotations

import pytest

from commission_calc import (
    CommissionPlan,
    CommissionPolicy,
    CommissionTier,
    CostStructure,
    Deal,
    DealStage,
    PayoutBasis,
    billable_hours_available,
    break_even_rate,
    calculate_all,
    calculate_payout,
    effective_hourly_rate,
    payout_basis_amount,
    rate_for,
    tier_rate,
)


class TestPayoutBasis:
    """Which number the commission is calculated on."""

    def test_first_year_revenue(self, won_deal, flat_policy):
        assert payout_basis_amount(won_deal, flat_policy) == 120_000

    def test_total_contract_value(self, won_deal, tcv_policy):
        assert payout_basis_amount(won_deal, tcv_policy) == 360_000

    def test_tcv_falls_back_to_first_year(self, small_won_deal):
        policy = CommissionPolicy(
            name="TCV",
            payout_basis=PayoutBasis.TOTAL_CONTRACT_VALUE,
            base_rate=0.05,
        )
        assert payout_basis_amount(small_won_deal, policy) == 30_000

    def test_gross_margin_basis(self, won_deal):
        policy = CommissionPolicy(
            name="Margin",
            payout_basis=PayoutBasis.GROSS_MARGIN,
            base_rate=0.10,
        )
        assert payout_basis_amount(won_deal, policy) == pytest.approx(360_000 * 0.78)

    def test_same_deal_different_basis_gives_different_commission(self, won_deal, flat_policy, tcv_policy):
        first_year = calculate_payout(won_deal, flat_policy)
        whole_contract = calculate_payout(won_deal, tcv_policy)
        assert first_year.gross_commission != whole_contract.gross_commission


class TestRates:
    """Which rate applies."""

    def test_flat_rate_uses_base_rate(self, won_deal, flat_policy):
        rate, _ = rate_for(won_deal, flat_policy)
        assert rate == 0.10

    def test_tiered_picks_the_highest_threshold_reached(self, won_deal, tiered_policy):
        rate, _ = rate_for(won_deal, tiered_policy)
        assert rate == 0.12

    def test_tiered_falls_to_the_lowest_tier(self, small_won_deal, tiered_policy):
        rate, _ = rate_for(small_won_deal, tiered_policy)
        assert rate == 0.06

    def test_tier_rate_is_the_base_rate_without_tiers(self, won_deal, flat_policy):
        assert tier_rate(120_000, flat_policy) == 0.10

    def test_accelerator_does_not_apply_below_the_threshold(self, won_deal):
        policy = CommissionPolicy(
            name="Accelerator",
            plan_type=CommissionPlan.ACCELERATOR,
            base_rate=0.05,
            accelerator_threshold=1.0,
            accelerator_rate=0.12,
        )
        rate, notes = rate_for(won_deal, policy, period_attainment=0.8)
        assert rate == 0.05
        assert any("no accelerator" in note for note in notes)

    def test_accelerator_applies_above_the_threshold(self, won_deal):
        policy = CommissionPolicy(
            name="Accelerator",
            plan_type=CommissionPlan.ACCELERATOR,
            base_rate=0.05,
            accelerator_threshold=1.0,
            accelerator_rate=0.12,
        )
        rate, notes = rate_for(won_deal, policy, period_attainment=1.4)
        assert rate == 0.12
        assert any("accelerator" in note for note in notes)

    def test_accelerator_threshold_can_be_below_full_quota(self, won_deal):
        policy = CommissionPolicy(
            name="Accelerator",
            plan_type=CommissionPlan.ACCELERATOR,
            base_rate=0.05,
            accelerator_threshold=0.75,
            accelerator_rate=0.12,
        )
        rate, _ = rate_for(won_deal, policy, period_attainment=0.8)
        assert rate == 0.12

    def test_on_target_uses_the_base_rate_below_quota(self, won_deal):
        policy = CommissionPolicy(
            name="On target",
            plan_type=CommissionPlan.ON_TARGET,
            base_rate=0.05,
            on_target_rate=0.09,
        )
        rate, _ = rate_for(won_deal, policy, period_attainment=0.9)
        assert rate == 0.05

    def test_on_target_uses_the_higher_rate_once_quota_is_met(self, won_deal):
        policy = CommissionPolicy(
            name="On target",
            plan_type=CommissionPlan.ON_TARGET,
            base_rate=0.05,
            on_target_rate=0.09,
        )
        rate, _ = rate_for(won_deal, policy, period_attainment=1.0)
        assert rate == 0.09


class TestCalculatePayout:
    """What one deal pays."""

    def test_a_won_deal_pays(self, won_deal, flat_policy):
        payout = calculate_payout(won_deal, flat_policy)
        assert payout is not None
        assert payout.gross_commission == 12_000

    def test_a_deal_in_negotiation_does_not_pay(self, open_deal, flat_policy):
        assert calculate_payout(open_deal, flat_policy) is None

    def test_a_lost_deal_does_not_pay(self, lost_deal, flat_policy):
        assert calculate_payout(lost_deal, flat_policy) is None

    def test_a_won_deal_with_no_revenue_does_not_pay(self, flat_policy):
        deal = Deal(deal_id="D-000", name="Free pilot", stage=DealStage.WON)
        assert calculate_payout(deal, flat_policy) is None

    def test_tax_is_taken_off_the_gross(self, won_deal, flat_policy, costs):
        payout = calculate_payout(won_deal, flat_policy, costs)
        assert payout.gross_commission == 12_000
        assert payout.take_home == pytest.approx(8_400)

    def test_the_effective_rate_is_the_take_home_over_the_basis(self, won_deal, flat_policy, costs):
        payout = calculate_payout(won_deal, flat_policy, costs)
        assert payout.effective_rate == pytest.approx(0.07)

    def test_no_costs_means_no_tax(self, won_deal, flat_policy):
        payout = calculate_payout(won_deal, flat_policy)
        assert payout.take_home == payout.gross_commission

    def test_the_payout_records_the_deal(self, won_deal, flat_policy):
        payout = calculate_payout(won_deal, flat_policy)
        assert payout.deal_id == "D-101"

    def test_the_payout_is_json_friendly(self, won_deal, flat_policy, costs):
        payload = calculate_payout(won_deal, flat_policy, costs).as_dict()
        assert payload["deal_id"] == "D-101"
        assert payload["gross_commission"] == 12_000.0


class TestCalculateAll:
    """Every deal at once."""

    def test_only_won_deals_are_paid(self, deals, flat_policy):
        payouts, skipped = calculate_all(deals, flat_policy)
        assert [p.deal_id for p in payouts] == ["D-101", "D-103"]

    def test_skipped_deals_say_why(self, deals, flat_policy):
        _, skipped = calculate_all(deals, flat_policy)
        reasons = dict(skipped)
        assert "negotiation" in reasons["D-104"]
        assert "lost" in reasons["D-105"]

    def test_a_won_deal_with_no_revenue_is_skipped_with_a_reason(self, flat_policy):
        deal = Deal(deal_id="D-000", name="Free pilot", stage=DealStage.WON)
        payouts, skipped = calculate_all([deal], flat_policy)
        assert payouts == []
        assert skipped == [("D-000", "no revenue on the deal")]


class TestBillableHours:
    """How many hours can actually be billed."""

    def test_non_billable_hours_reduce_the_total(self, costs):
        hours = billable_hours_available(costs)
        assert hours < costs.billable_hours_per_week * 52 / 12

    def test_forty_billable_hours_a_week_is_the_whole_month(self):
        cost = CostStructure(billable_hours_per_week=40, non_billable_hours_per_week=0)
        assert billable_hours_available(cost) == pytest.approx(40 * 52 / 12)

    def test_no_hours_means_no_billable_hours(self):
        cost = CostStructure(billable_hours_per_week=0, non_billable_hours_per_week=0)
        assert billable_hours_available(cost) == 0.0


class TestEffectiveHourlyRate:
    """What a commission works out to per hour."""

    def test_tax_is_taken_off(self, costs):
        rate = effective_hourly_rate(10_000, costs, billable_hours=100, period_months=1)
        # 10,000 less 30% tax is 7,000; the monthly costs are then
        # taken off and the rest spread over the hours.
        assert rate < 70

    def test_a_longer_period_scales_the_costs_and_the_hours(self, costs):
        one_month = effective_hourly_rate(10_000, costs, billable_hours=100, period_months=1)
        three_months = effective_hourly_rate(10_000, costs, billable_hours=100, period_months=3)
        assert one_month != three_months

    def test_the_period_scaling_keeps_the_rate_sane(self, costs):
        """A quarterly commission divided by a month's hours comes out
        twelve times too small."""
        hours = billable_hours_available(costs)
        one_month = effective_hourly_rate(3_000, costs, hours, period_months=1)
        three_months = effective_hourly_rate(9_000, costs, hours, period_months=3)
        assert three_months == pytest.approx(one_month, rel=0.02)

    def test_no_hours_gives_no_rate(self, costs):
        assert effective_hourly_rate(10_000, costs, billable_hours=0) == 0.0

    def test_more_costs_mean_a_lower_rate(self, costs):
        expensive = CostStructure(
            tax_rate=costs.tax_rate,
            non_billable_hours_per_week=costs.non_billable_hours_per_week,
            billable_hours_per_week=costs.billable_hours_per_week,
            overhead_per_week=costs.overhead_per_week,
            tooling_per_month=costs.tooling_per_month,
            bench_cost_per_month=costs.bench_cost_per_month * 3,
            seller_cost_per_hour=costs.seller_cost_per_hour,
        )
        cheap = effective_hourly_rate(10_000, costs, 100, period_months=1)
        dear = effective_hourly_rate(10_000, expensive, 100, period_months=1)
        assert dear < cheap


class TestBreakEvenRate:
    """The rate needed on the expected revenue to hit a take-home target."""

    def test_the_rate_is_the_needed_gross_over_the_expected_revenue(self, flat_policy, costs):
        needed = break_even_rate(
            flat_policy,
            costs,
            target_take_home=5_000,
            expected_revenue=100_000,
            period_months=3,
        )
        # Costs for three months: overhead 420 a week (1820 a month)
        # plus tooling and bench, times three.
        period_costs = (420 * 52 / 12 + 180 + 1_400) * 3
        needed_gross = (5_000 + period_costs) / (1 - 0.30)
        assert needed == pytest.approx(needed_gross / 100_000)

    def test_the_rate_is_not_just_the_base_rate(self, flat_policy, costs):
        """The old version divided the needed gross by the revenue
        that same gross would produce at the base rate, which
        collapsed back to the base rate every time."""
        needed = break_even_rate(
            flat_policy,
            costs,
            target_take_home=5_000,
            expected_revenue=100_000,
            period_months=3,
        )
        assert needed != pytest.approx(flat_policy.base_rate)

    def test_no_expected_revenue_means_no_rate(self, flat_policy, costs):
        assert break_even_rate(flat_policy, costs, target_take_home=5_000) == 0.0

    def test_a_bigger_target_needs_a_bigger_rate(self, flat_policy, costs):
        small = break_even_rate(
            flat_policy, costs, 2_000, expected_revenue=100_000, period_months=3
        )
        big = break_even_rate(
            flat_policy, costs, 8_000, expected_revenue=100_000, period_months=3
        )
        assert big > small

    def test_more_revenue_means_a_smaller_rate(self, flat_policy, costs):
        thin = break_even_rate(
            flat_policy, costs, 5_000, expected_revenue=50_000, period_months=3
        )
        fat = break_even_rate(
            flat_policy, costs, 5_000, expected_revenue=200_000, period_months=3
        )
        assert fat < thin

    def test_more_costs_need_a_bigger_rate(self, flat_policy, costs):
        expensive = CostStructure(
            tax_rate=costs.tax_rate,
            non_billable_hours_per_week=costs.non_billable_hours_per_week,
            billable_hours_per_week=costs.billable_hours_per_week,
            overhead_per_week=costs.overhead_per_week * 2,
            tooling_per_month=costs.tooling_per_month,
            bench_cost_per_month=costs.bench_cost_per_month,
        )
        cheap = break_even_rate(
            flat_policy, costs, 5_000, expected_revenue=100_000, period_months=3
        )
        dear = break_even_rate(
            flat_policy, expensive, 5_000, expected_revenue=100_000, period_months=3
        )
        assert dear > cheap

    def test_the_rate_at_the_base_rate_reaches_the_target(self, flat_policy, costs):
        """The point of the number: applying it to the expected
        revenue gives the take-home you asked for."""
        revenue = 100_000
        rate = break_even_rate(
            flat_policy, costs, 5_000, expected_revenue=revenue, period_months=3
        )
        gross = revenue * rate
        take_home = gross * (1 - costs.tax_rate)
        period_costs = (costs.overhead_per_week * 52 / 12 + costs.tooling_per_month
                        + costs.bench_cost_per_month) * 3
        assert take_home - period_costs == pytest.approx(5_000)
