"""Tests for the whole commission run."""

from __future__ import annotations

import pytest

from commission_calc import (
    CommissionPolicy,
    CommissionPlan,
    CommissionTier,
    CostStructure,
    Deal,
    DealStage,
    run,
)


class TestTotals:
    """The totals."""

    def test_only_won_deals_are_paid(self, deals, flat_policy, costs):
        result = run(deals, flat_policy, costs)
        assert len(result.payouts) == 2

    def test_the_gross_is_the_sum_of_the_payouts(self, deals, flat_policy, costs):
        result = run(deals, flat_policy, costs)
        assert result.total_gross == pytest.approx(sum(p.gross_commission for p in result.payouts))

    def test_the_take_home_is_the_gross_less_tax(self, deals, flat_policy, costs):
        result = run(deals, flat_policy, costs)
        assert result.total_take_home == pytest.approx(result.total_gross * 0.70)

    def test_the_effective_rate_is_the_take_home_over_the_basis(self, deals, flat_policy, costs):
        result = run(deals, flat_policy, costs)
        assert result.effective_rate == pytest.approx(0.07)

    def test_the_target_comes_from_the_policy(self, deals, flat_policy, costs):
        result = run(deals, flat_policy, costs)
        assert result.target == 25_000

    def test_the_skipped_deals_are_recorded(self, deals, flat_policy, costs):
        result = run(deals, flat_policy, costs)
        assert {deal_id for deal_id, _ in result.skipped} == {"D-104", "D-105"}


class TestQuota:
    """How the quota is doing."""

    def test_attainment_is_the_gross_over_the_target(self, deals, flat_policy, costs):
        result = run(deals, flat_policy, costs)
        assert result.attainment == pytest.approx(result.total_gross / 25_000)

    def test_a_missed_quota_is_an_issue(self, deals, flat_policy, costs):
        result = run(deals, flat_policy, costs)
        assert any("quota" in issue for issue in result.issues)

    def test_a_beat_quota_is_not_an_issue(self, deals, flat_policy, costs):
        policy = CommissionPolicy(
            name="Small quota",
            base_rate=0.10,
            target=1_000,
            period_months=3,
        )
        result = run(deals, policy, costs)
        assert not any("quota" in issue for issue in result.issues)

    def test_no_quota_is_an_issue(self, deals, flat_policy, costs):
        policy = CommissionPolicy(name="No quota", base_rate=0.10, target=0, period_months=3)
        result = run(deals, policy, costs)
        assert any("no quota" in issue for issue in result.issues)


class TestEffectiveRateIssue:
    """The gap between the applied rate and the effective one."""

    def test_a_small_tax_does_not_raise_an_issue(self, won_deal, flat_policy):
        costs = CostStructure(tax_rate=0.05, billable_hours_per_week=28)
        result = run([won_deal], flat_policy, costs)
        assert not any("effective rate" in issue for issue in result.issues)

    def test_a_heavy_tax_raises_an_issue(self, won_deal, flat_policy, costs):
        result = run([won_deal], flat_policy, costs)
        assert any("effective rate" in issue for issue in result.issues)

    def test_the_drop_is_measured_against_the_applied_rate(self, won_deal, tiered_policy, costs):
        """On a tiered plan the base rate is the floor, not the rate
        that applied. Comparing against the base rate produced a
        negative drop, which read as a bonus."""
        result = run([won_deal], tiered_policy, costs)
        drop_issues = [i for i in result.issues if "effective rate" in i]
        if drop_issues:
            assert "drop from tax and costs" in drop_issues[0]
            assert "-" not in drop_issues[0].split("drop")[1]

    def test_a_tiered_plan_does_not_report_a_negative_drop(self, won_deal, tiered_policy, costs):
        result = run([won_deal], tiered_policy, costs)
        for issue in result.issues:
            assert "-20%" not in issue
            assert "a -" not in issue


class TestSellerCostIssue:
    """The commission measured against the cost of the seller's time."""

    def test_a_thin_commission_is_flagged(self, won_deal, flat_policy, costs):
        result = run([won_deal], flat_policy, costs)
        assert any("loaded seller cost" in issue for issue in result.issues)

    def test_the_comparison_is_against_the_seller_cost(self, won_deal, flat_policy, costs):
        """The delivery cost is what building the thing costs. It is
        not what the seller costs. Comparing the two is a category
        error."""
        result = run([won_deal], flat_policy, costs)
        issues = [i for i in result.issues if "loaded seller cost" in i]
        assert issues
        assert "$95" in issues[0]
        assert "$85" not in issues[0]

    def test_the_delivery_cost_is_falls_back_when_there_is_no_seller_cost(self, won_deal, flat_policy):
        costs = CostStructure(
            tax_rate=0.30,
            billable_hours_per_week=28,
            cost_rate_per_hour=85,
        )
        result = run([won_deal], flat_policy, costs)
        issues = [i for i in result.issues if "loaded seller cost" in i]
        assert issues
        assert "$85" in issues[0]

    def test_a_generous_commission_is_not_flagged(self, won_deal, flat_policy):
        policy = CommissionPolicy(name="Generous", base_rate=0.50, target=0, period_months=3)
        costs = CostStructure(tax_rate=0.30, billable_hours_per_week=28, seller_cost_per_hour=95)
        result = run([won_deal], policy, costs)
        assert not any("loaded seller cost" in issue for issue in result.issues)

    def test_no_costs_means_no_comparison(self, won_deal, flat_policy):
        costs = CostStructure(tax_rate=0.30, billable_hours_per_week=28)
        result = run([won_deal], flat_policy, costs)
        assert not any("loaded seller cost" in issue for issue in result.issues)


class TestTieredPlan:
    """The tiered plan run end to end."""

    def test_each_deal_gets_its_own_tier(self, won_deal, small_won_deal, tiered_policy, costs):
        result = run([won_deal, small_won_deal], tiered_policy, costs)
        rates = {p.deal_id: p.rate for p in result.payouts}
        assert rates["D-101"] == 0.12
        assert rates["D-103"] == 0.06

    def test_the_tiered_total_beats_the_flat_total(self, deals, flat_policy, tiered_policy, costs):
        flat = run(deals, flat_policy, costs)
        tiered = run(deals, tiered_policy, costs)
        assert tiered.total_gross > flat.total_gross

    def test_an_accelerator_plan_uses_the_period_attainment(self, won_deal, costs):
        policy = CommissionPolicy(
            name="Accelerator",
            plan_type=CommissionPlan.ACCELERATOR,
            base_rate=0.05,
            accelerator_threshold=1.0,
            accelerator_rate=0.15,
            period_months=3,
        )
        below = run([won_deal], policy, costs, period_attainment=0.5)
        above = run([won_deal], policy, costs, period_attainment=1.5)
        assert above.total_gross > below.total_gross

    def test_a_deal_with_no_revenue_is_skipped(self, flat_policy, costs):
        deal = Deal(deal_id="D-000", name="Free pilot", stage=DealStage.WON)
        result = run([deal], flat_policy, costs)
        assert result.payouts == []
        assert result.total_gross == 0.0
