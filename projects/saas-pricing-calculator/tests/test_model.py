"""Tests for the pricing arithmetic."""

from __future__ import annotations

import pytest

from saas_pricing_calculator import (
    BusinessInputs,
    Tier,
    breakeven_customers,
    cac_payback_months,
    find_price_for_target,
    ltv,
    project,
    snapshot,
)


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
