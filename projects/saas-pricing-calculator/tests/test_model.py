"""Tests for the pricing arithmetic."""

from __future__ import annotations

import pytest

from saas_pricing_calculator import (
    BusinessInputs,
    Tier,
    cac_payback_months,
    find_price_for_target,
    gross_profit_now,
    ltv,
    months_to_breakeven,
    project,
    scale_inputs,
    snapshot,
)


def _losing_business(**overrides) -> BusinessInputs:
    """A business that is losing money, with overridable knobs.

    100 customers at $20 each, $1 of service cost, so $19 of gross
    profit per customer and $1900 a month. Fixed costs of $5000 put it
    well under water, and the knobs let each test change exactly one
    thing.
    """
    base = dict(
        tiers=(Tier(name="Basic", monthly_price=20.0, included_units=1, cost_per_unit=1.0),),
        customers_per_tier={"Basic": 100},
        units_per_customer={"Basic": 1},
        monthly_churn_rate=0.05,
        acquisition_cost=100.0,
        fixed_monthly_costs=5000.0,
        months=12,
    )
    base.update(overrides)
    return BusinessInputs(**base)


class TestTierBilling:
    def test_flat_tier_bills_the_base_price(self):
        tier = Tier(name="Basic", monthly_price=20.0, included_units=1, cost_per_unit=0.0)
        assert tier.bill(1) == 20.0
        assert tier.bill(5) == 20.0

    def test_usage_tier_bills_the_overage(self):
        tier = Tier(
            name="Team",
            monthly_price=50.0,
            included_units=5,
            per_unit_price=8.0,
            cost_per_unit=0.0,
        )
        assert tier.bill(5) == 50.0
        assert tier.bill(7) == 50.0 + 2 * 8.0
        assert tier.bill(10) == 50.0 + 5 * 8.0

    def test_max_units_caps_the_bill(self):
        tier = Tier(
            name="Capped",
            monthly_price=10.0,
            included_units=1,
            per_unit_price=5.0,
            max_units=3,
            cost_per_unit=0.0,
        )
        # 1 included, so only 2 units are billable beyond it.
        assert tier.bill(100) == 10.0 + 2 * 5.0

    def test_negative_usage_is_rejected(self):
        tier = Tier(name="Basic", monthly_price=20.0)
        with pytest.raises(ValueError):
            tier.bill(-1)

    def test_gross_margin_is_revenue_minus_service_cost(self):
        tier = Tier(name="Basic", monthly_price=20.0, included_units=1, cost_per_unit=2.0)
        assert tier.gross_margin(1) == pytest.approx(0.9)

    def test_gross_margin_of_a_free_tier_is_zero_not_a_crash(self):
        tier = Tier(name="Free", monthly_price=0.0, included_units=1, cost_per_unit=0.0)
        assert tier.gross_margin(1) == 0.0

    def test_gross_margin_is_measured_on_the_revenue_the_business_keeps(self):
        """The tax comes out of the customer's bill, so a margin measured
        on the gross billings is a better number than the business
        actually earns.
        """
        tier = Tier(name="Basic", monthly_price=100.0, included_units=1, cost_per_unit=10.0)
        assert tier.gross_margin(1, sales_tax_rate=0.10) == pytest.approx(80.0 / 90.0)
        assert tier.gross_margin(1) == pytest.approx(90.0 / 100.0)

    def test_gross_margin_agrees_with_the_tier_table(self):
        """A caller reaching for this method must get the same number
        the report prints, or the two will drift apart."""
        tier = Tier(name="Basic", monthly_price=100.0, included_units=1, cost_per_unit=10.0)
        inputs = BusinessInputs(
            tiers=(tier,),
            customers_per_tier={"Basic": 10},
            units_per_customer={"Basic": 1},
            monthly_churn_rate=0.05,
            acquisition_cost=100.0,
            sales_tax_rate=0.10,
        )
        econ = snapshot(inputs).tier_economics[0]
        assert econ.gross_margin == pytest.approx(
            tier.gross_margin(1, sales_tax_rate=0.10)
        )

    def test_an_invalid_tax_rate_is_rejected(self):
        tier = Tier(name="Basic", monthly_price=20.0)
        with pytest.raises(ValueError):
            tier.gross_margin(1, sales_tax_rate=1.5)


class TestInputValidation:
    def test_churn_must_be_below_one(self):
        with pytest.raises(ValueError):
            BusinessInputs(
                tiers=(Tier(name="B", monthly_price=10.0),),
                customers_per_tier={"B": 1},
                units_per_customer={"B": 1},
                monthly_churn_rate=1.0,
                acquisition_cost=10.0,
            )

    def test_unknown_tier_name_is_rejected(self):
        with pytest.raises(ValueError):
            BusinessInputs(
                tiers=(Tier(name="B", monthly_price=10.0),),
                customers_per_tier={"Ghost": 1},
                units_per_customer={"B": 1},
                monthly_churn_rate=0.05,
                acquisition_cost=10.0,
            )


class TestSnapshot:
    def test_mrr_sums_the_tiers(self, simple_business):
        snap = snapshot(simple_business)
        assert snap.mrr == pytest.approx(2000.0)
        assert snap.total_customers == 100

    def test_arpu_is_mrr_over_customers(self, simple_business):
        snap = snapshot(simple_business)
        assert snap.arpu == pytest.approx(20.0)

    def test_net_profit_subtracts_fixed_costs(self, simple_business):
        snap = snapshot(simple_business)
        # 100 customers x ($20 - $1) = $1900 gross, minus $1000 fixed.
        assert snap.gross_profit == pytest.approx(1900.0)
        assert snap.net_profit == pytest.approx(900.0)

    def test_sales_tax_reduces_revenue(self, simple_business):
        taxed = BusinessInputs(
            tiers=simple_business.tiers,
            customers_per_tier=simple_business.customers_per_tier,
            units_per_customer=simple_business.units_per_customer,
            monthly_churn_rate=simple_business.monthly_churn_rate,
            acquisition_cost=simple_business.acquisition_cost,
            fixed_monthly_costs=simple_business.fixed_monthly_costs,
            sales_tax_rate=0.10,
            months=12,
        )
        assert snapshot(taxed).mrr == pytest.approx(1800.0)

    def test_breakeven_customers_is_a_whole_number(self, simple_business):
        snap = snapshot(simple_business)
        assert snap.breakeven_customers == 53  # ceil(1000 / 19)

    def test_breakeven_is_zero_when_nothing_is_profitable(self):
        inputs = BusinessInputs(
            tiers=(Tier(name="B", monthly_price=10.0, cost_per_unit=20.0),),
            customers_per_tier={"B": 10},
            units_per_customer={"B": 1},
            monthly_churn_rate=0.05,
            acquisition_cost=10.0,
            fixed_monthly_costs=1000.0,
        )
        snap = snapshot(inputs)
        assert snap.gross_margin < 0
        assert snap.breakeven_customers == 0

    def test_as_dict_is_json_friendly(self, simple_business):
        import json

        json.dumps(snapshot(simple_business).as_dict())


class TestTierEconomics:
    def test_the_tier_mrr_adds_up_to_the_headline_mrr(self):
        """The tier column used to be gross billings while the headline
        was net of sales tax, so a reader adding the column got a number
        larger than the MRR printed above it -- by exactly the tax.
        """
        inputs = BusinessInputs(
            tiers=(
                Tier(name="A", monthly_price=20.0, included_units=1, cost_per_unit=1.0),
                Tier(name="B", monthly_price=50.0, included_units=2, cost_per_unit=3.0),
            ),
            customers_per_tier={"A": 40, "B": 12},
            units_per_customer={"A": 1, "B": 3},
            monthly_churn_rate=0.05,
            acquisition_cost=100.0,
            fixed_monthly_costs=1000.0,
            sales_tax_rate=0.10,
        )
        snap = snapshot(inputs)
        assert sum(e.monthly_revenue for e in snap.tier_economics) == pytest.approx(
            snap.mrr
        )

    def test_a_tier_reports_its_gross_and_its_net_revenue(self):
        """Sales tax is collected from the customer and handed to the
        government, so it is never the seller's revenue. A reader has to
        be able to see both numbers."""
        inputs = BusinessInputs(
            tiers=(Tier(name="A", monthly_price=100.0, included_units=1, cost_per_unit=0.0),),
            customers_per_tier={"A": 10},
            units_per_customer={"A": 1},
            monthly_churn_rate=0.05,
            acquisition_cost=10.0,
            sales_tax_rate=0.10,
        )
        econ = snapshot(inputs).tier_economics[0]
        assert econ.gross_revenue_per_customer == pytest.approx(100.0)
        assert econ.revenue_per_customer == pytest.approx(90.0)
        assert econ.monthly_revenue == pytest.approx(900.0)

    def test_the_headline_mrr_is_not_charged_the_tax_twice(self):
        """The tier figures are already net, so the headline must be their
        sum and not the gross less the tax again."""
        inputs = BusinessInputs(
            tiers=(Tier(name="A", monthly_price=100.0, included_units=1, cost_per_unit=0.0),),
            customers_per_tier={"A": 10},
            units_per_customer={"A": 1},
            monthly_churn_rate=0.05,
            acquisition_cost=10.0,
            sales_tax_rate=0.10,
        )
        assert snapshot(inputs).mrr == pytest.approx(900.0)

    def test_the_tier_margins_blend_to_the_headline_margin(self):
        """If each tier is on the same net basis as the headline, then
        the tier gross profits sum to the headline gross profit."""
        inputs = BusinessInputs(
            tiers=(
                Tier(name="A", monthly_price=20.0, included_units=1, cost_per_unit=1.0),
                Tier(name="B", monthly_price=50.0, included_units=2, cost_per_unit=9.0),
            ),
            customers_per_tier={"A": 40, "B": 12},
            units_per_customer={"A": 1, "B": 3},
            monthly_churn_rate=0.05,
            acquisition_cost=100.0,
            sales_tax_rate=0.10,
        )
        snap = snapshot(inputs)
        assert sum(e.monthly_gross_profit for e in snap.tier_economics) == pytest.approx(
            snap.gross_profit
        )

    def test_a_tier_margin_is_measured_on_the_net_revenue(self):
        """The tax comes out of the customer's bill, so the margin has to
        be measured after it. A margin measured on the gross revenue
        would be a better number than the business actually earns.
        """
        inputs = BusinessInputs(
            tiers=(
                Tier(name="A", monthly_price=100.0, included_units=1, cost_per_unit=10.0),
            ),
            customers_per_tier={"A": 10},
            units_per_customer={"A": 1},
            monthly_churn_rate=0.05,
            acquisition_cost=100.0,
            sales_tax_rate=0.10,
        )
        econ = snapshot(inputs).tier_economics[0]
        # Net revenue 90, cost 10, so (90 - 10) / 90.
        assert econ.gross_margin == pytest.approx(80.0 / 90.0)
        # Not the gross figure, which would be (100 - 10) / 100.
        assert econ.gross_margin != pytest.approx(90.0 / 100.0)

    def test_a_tier_margin_is_lower_with_tax_than_without(self):
        """The tax comes out of the revenue and the service cost does not
        change, so the margin must fall."""
        without = BusinessInputs(
            tiers=(Tier(name="A", monthly_price=100.0, included_units=1, cost_per_unit=10.0),),
            customers_per_tier={"A": 10},
            units_per_customer={"A": 1},
            monthly_churn_rate=0.05,
            acquisition_cost=100.0,
        )
        with_tax = BusinessInputs(
            tiers=(Tier(name="A", monthly_price=100.0, included_units=1, cost_per_unit=10.0),),
            customers_per_tier={"A": 10},
            units_per_customer={"A": 1},
            monthly_churn_rate=0.05,
            acquisition_cost=100.0,
            sales_tax_rate=0.10,
        )
        taxed = snapshot(with_tax).tier_economics[0].gross_margin
        untaxed = snapshot(without).tier_economics[0].gross_margin
        assert taxed < untaxed


class TestGrowthPlanOnTheBusiness:
    def test_a_scaled_copy_keeps_the_growth_plan(self):
        """A price search copies the business to test a different price.
        If the copy dropped the growth plan, every number computed from
        it would be about a different business."""
        inputs = _losing_business(new_customers_per_month=42)
        scaled = scale_inputs(inputs, 1.5)
        assert scaled.new_customers_per_month == 42

    def test_a_scaled_copy_keeps_the_whole_business(self):
        """Only the prices change. Everything else -- churn, tax, the
        customer counts, the fixed costs -- carries over."""
        inputs = _losing_business(
            monthly_churn_rate=0.07,
            sales_tax_rate=0.08,
            fixed_monthly_costs=4321.0,
            new_customers_per_month=42,
        )
        scaled = scale_inputs(inputs, 1.5)
        assert scaled.monthly_churn_rate == 0.07
        assert scaled.sales_tax_rate == 0.08
        assert scaled.fixed_monthly_costs == 4321.0
        assert scaled.customers_per_tier == inputs.customers_per_tier
        assert scaled.units_per_customer == inputs.units_per_customer
        assert scaled.acquisition_cost == inputs.acquisition_cost
        assert scaled.months == inputs.months

    def test_a_scaled_copy_scales_the_prices(self):
        inputs = _losing_business()
        scaled = scale_inputs(inputs, 2.0)
        assert scaled.tier("Basic").monthly_price == pytest.approx(40.0)

    def test_a_negative_growth_plan_is_rejected(self):
        with pytest.raises(ValueError):
            BusinessInputs(
                tiers=(Tier(name="A", monthly_price=20.0),),
                customers_per_tier={"A": 1},
                units_per_customer={"A": 1},
                monthly_churn_rate=0.05,
                acquisition_cost=10.0,
                new_customers_per_month=-1,
            )


class TestLtv:
    def test_ltv_is_arpu_times_margin_times_lifetime(self, simple_business):
        # arpu 20, margin 0.95, lifetime 1/0.05 = 20 months.
        assert ltv(simple_business, 20.0, 0.95) == pytest.approx(20.0 * 0.95 * 20)

    def test_zero_churn_gives_a_long_but_finite_lifetime(self):
        inputs = BusinessInputs(
            tiers=(Tier(name="B", monthly_price=10.0),),
            customers_per_tier={"B": 1},
            units_per_customer={"B": 1},
            monthly_churn_rate=0.0,
            acquisition_cost=10.0,
        )
        assert ltv(inputs, 10.0, 1.0) == pytest.approx(1200.0)

    def test_payback_is_infinite_without_gross_profit(self, simple_business):
        assert cac_payback_months(simple_business, 20.0, 0.0) == float("inf")

    def test_payback_equals_cac_over_monthly_gross_profit(self, simple_business):
        # 100 CAC / (20 * 0.95) monthly gross profit = 5.26 months.
        assert cac_payback_months(simple_business, 20.0, 0.95) == pytest.approx(
            100 / (20 * 0.95)
        )


class TestProject:
    def test_projection_has_one_row_per_month(self, simple_business):
        history = project(simple_business)
        assert len(history) == 12
        assert history[0]["month"] == 1
        assert history[-1]["month"] == 12

    def test_churn_shrinks_the_customer_base_without_new_customers(self, simple_business):
        history = project(simple_business, new_customers_per_month=0)
        assert history[0]["customers"] < 100
        assert history[-1]["customers"] < history[0]["customers"]

    def test_new_customers_offset_churn(self, simple_business):
        # 5% churn on 100 customers loses 5; adding 5 keeps it flat.
        history = project(simple_business, new_customers_per_month=5)
        assert history[0]["customers"] == pytest.approx(100.0, abs=0.5)

    def test_price_change_scales_revenue(self, simple_business):
        base = project(simple_business, new_customers_per_month=0)[0]["revenue"]
        raised = project(simple_business, new_customers_per_month=0, price_change=1.5)[0][
            "revenue"
        ]
        assert raised == pytest.approx(base * 1.5, rel=0.01)

    def test_acquisition_cost_reduces_cash(self, simple_business):
        history = project(simple_business, new_customers_per_month=10)
        # Cash = net profit - (new customers x CAC).
        expected = history[0]["net_profit"] - 10 * simple_business.acquisition_cost
        assert history[0]["cash"] == pytest.approx(expected, rel=0.01)

    def test_negative_new_customers_is_rejected(self, simple_business):
        with pytest.raises(ValueError):
            project(simple_business, new_customers_per_month=-1)

    def test_non_positive_price_change_is_rejected(self, simple_business):
        with pytest.raises(ValueError):
            project(simple_business, price_change=0.0)


class TestMonthsToBreakeven:
    def test_a_business_that_is_already_profitable_has_no_time_to_break_even(self):
        """It has already arrived. Reporting month 1 would be a true-looking
        number answering a question nobody asked."""
        inputs = _losing_business(fixed_monthly_costs=1000.0)
        assert months_to_breakeven(inputs) is None

    def test_a_business_that_shrinks_never_breaks_even(self):
        """No new customers and 5% churn means the base only shrinks, so
        the loss only grows. The honest answer is 'never'."""
        assert months_to_breakeven(_losing_business(), new_customers_per_month=0) is None

    def test_the_answer_depends_on_the_growth_plan(self):
        """The same business reaches break-even sooner with more new
        customers. A number that cannot move is not measuring anything."""
        slow = months_to_breakeven(_losing_business(), new_customers_per_month=20)
        fast = months_to_breakeven(_losing_business(), new_customers_per_month=100)
        assert slow is not None
        assert fast is not None
        assert fast < slow

    def test_the_answer_depends_on_the_churn_rate(self):
        """Churn was read from the inputs but never entered the old
        formula: it reported the same 16.5 months at 0% churn and at 20%.

        The growth plan is held at 20 a month, which is enough to break
        even at low churn and not enough at high churn, so the churn
        rate is the only thing that changes.
        """
        steady = months_to_breakeven(
            _losing_business(monthly_churn_rate=0.0), new_customers_per_month=20
        )
        leaky = months_to_breakeven(
            _losing_business(monthly_churn_rate=0.20), new_customers_per_month=20
        )
        assert steady is not None
        assert leaky is None

    def test_a_bigger_business_is_not_faster_to_break_even(self):
        """The old formula divided the gap by the *whole* customer base,
        so a bigger business got a shorter time to break even -- exactly
        backwards.

        The fixed costs are scaled with the size so that every one of
        these businesses is losing money by the same proportion. If the
        costs were left alone, the big ones would be profitable and the
        test would not be testing what it claims to test.
        """
        for customers in (100, 500, 1000, 5000):
            inputs = _losing_business(
                customers_per_tier={"Basic": customers},
                fixed_monthly_costs=customers * 19 * 2,
            )
            assert snapshot(inputs).net_profit < 0
            assert months_to_breakeven(inputs, new_customers_per_month=0) is None

    def test_the_answer_is_a_whole_number_of_months(self):
        result = months_to_breakeven(_losing_business(), new_customers_per_month=100)
        assert result is not None
        assert result == int(result)
        assert result >= 1

    def test_the_month_reported_is_the_first_month_that_profits(self):
        """The month it says is the month the net profit turns
        non-negative, not an approximation of it."""
        inputs = _losing_business()
        result = months_to_breakeven(inputs, new_customers_per_month=100)
        assert result is not None

        history = project(inputs, new_customers_per_month=100)
        at_reported = history[int(result) - 1]
        assert at_reported["net_profit"] >= 0
        if int(result) > 1:
            before = history[int(result) - 2]
            assert before["net_profit"] < 0

    def test_a_negative_growth_plan_is_rejected(self):
        with pytest.raises(ValueError):
            months_to_breakeven(_losing_business(), new_customers_per_month=-1)

    def test_a_zero_horizon_is_rejected(self):
        with pytest.raises(ValueError):
            months_to_breakeven(_losing_business(), horizon_months=0)


class TestGrossProfitNow:
    def test_it_is_the_gross_profit_of_the_business_as_it_stands(self):
        inputs = _losing_business()
        assert gross_profit_now(inputs) == pytest.approx(1900.0)

    def test_sales_tax_is_taken_out(self):
        taxed = _losing_business(sales_tax_rate=0.10)
        assert gross_profit_now(taxed) == pytest.approx(100 * (20 * 0.9 - 1.0))

    def test_it_agrees_with_the_snapshot(self):
        """The snapshot's gross profit and this function are two routes
        to the same number. If they disagree, one of them is wrong."""
        inputs = _losing_business()
        assert gross_profit_now(inputs) == pytest.approx(snapshot(inputs).gross_profit)


class TestFindPriceForTarget:
    def test_a_healthy_business_needs_no_price_change(self, simple_business):
        target = find_price_for_target(simple_business)
        assert target.achievable
        assert target.multiplier == pytest.approx(1.0, abs=0.05)

    def test_an_unhealthy_business_needs_a_higher_price(self):
        inputs = BusinessInputs(
            tiers=(Tier(name="B", monthly_price=10.0, cost_per_unit=1.0),),
            customers_per_tier={"B": 50},
            units_per_customer={"B": 1},
            monthly_churn_rate=0.08,
            acquisition_cost=150.0,
            fixed_monthly_costs=5000.0,
        )
        target = find_price_for_target(inputs, target_ltv_cac=3.0, target_payback_months=12.0)
        assert target.achievable
        assert target.multiplier > 1.5

    def test_the_found_price_actually_meets_the_targets(self):
        inputs = BusinessInputs(
            tiers=(Tier(name="B", monthly_price=10.0, cost_per_unit=1.0),),
            customers_per_tier={"B": 50},
            units_per_customer={"B": 1},
            monthly_churn_rate=0.08,
            acquisition_cost=150.0,
            fixed_monthly_costs=5000.0,
        )
        target = find_price_for_target(inputs)
        assert target.achievable
        scaled = BusinessInputs(
            tiers=(
                Tier(
                    name="B",
                    monthly_price=10.0 * target.multiplier,
                    included_units=1,
                    cost_per_unit=1.0,
                ),
            ),
            customers_per_tier={"B": 50},
            units_per_customer={"B": 1},
            monthly_churn_rate=0.08,
            acquisition_cost=150.0,
            fixed_monthly_costs=5000.0,
        )
        snap = snapshot(scaled)
        assert snap.ltv_cac_ratio >= 3.0 - 0.01
        assert snap.cac_payback_months <= 12.0 + 0.01

    def test_an_impossible_target_is_reported_as_unachievable(self):
        # A $10 product can never pay back a $600 CAC -- no price fixes it.
        inputs = BusinessInputs(
            tiers=(Tier(name="B", monthly_price=10.0, cost_per_unit=1.0),),
            customers_per_tier={"B": 50},
            units_per_customer={"B": 1},
            monthly_churn_rate=0.08,
            acquisition_cost=600.0,
            fixed_monthly_costs=5000.0,
        )
        target = find_price_for_target(inputs)
        assert not target.achievable
        # The multiplier is the search ceiling, not a working price.
        assert target.multiplier == 4.0

    def test_price_target_is_float_convertible(self, simple_business):
        target = find_price_for_target(simple_business)
        assert float(target) == target.multiplier
