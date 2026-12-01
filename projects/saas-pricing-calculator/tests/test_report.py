"""Tests for the text rendering."""

from __future__ import annotations

import pytest

from saas_pricing_calculator import (
    BusinessInputs,
    Tier,
    analyse,
    render_findings,
    render_forecast,
    render_full,
    render_summary,
)


def _business(**overrides) -> BusinessInputs:
    base = dict(
        tiers=(Tier(name="Basic", monthly_price=50.0, included_units=1, cost_per_unit=5.0),),
        customers_per_tier={"Basic": 100},
        units_per_customer={"Basic": 1},
        monthly_churn_rate=0.03,
        acquisition_cost=100.0,
        fixed_monthly_costs=500.0,
        months=12,
    )
    base.update(overrides)
    return BusinessInputs(**base)


def test_summary_contains_the_headline_numbers():
    text = render_summary(_business())
    assert "MRR" in text
    assert "LTV:CAC" in text
    assert "Break-even" in text
    assert "Gross margin" in text


def test_summary_lists_every_tier():
    inputs = BusinessInputs(
        tiers=(
            Tier(name="Starter", monthly_price=19.0, included_units=1, cost_per_unit=1.0),
            Tier(name="Team", monthly_price=49.0, included_units=1, cost_per_unit=5.0),
        ),
        customers_per_tier={"Starter": 800, "Team": 200},
        units_per_customer={"Starter": 1, "Team": 1},
        monthly_churn_rate=0.03,
        acquisition_cost=100.0,
        fixed_monthly_costs=500.0,
        months=12,
    )
    text = render_summary(inputs)
    assert "Starter" in text
    assert "Team" in text


class TestTheTierTable:
    def test_the_tier_mrr_column_adds_up_to_the_headline_mrr(self):
        """The tier column used to be gross billings while the headline
        was net of sales tax, so adding the column gave a number larger
        than the MRR printed above it -- by exactly the tax.
        """
        inputs = BusinessInputs(
            tiers=(
                Tier(name="Starter", monthly_price=19.0, included_units=1, cost_per_unit=1.0),
                Tier(name="Team", monthly_price=49.0, included_units=1, cost_per_unit=5.0),
            ),
            customers_per_tier={"Starter": 800, "Team": 200},
            units_per_customer={"Starter": 1, "Team": 1},
            monthly_churn_rate=0.03,
            acquisition_cost=100.0,
            fixed_monthly_costs=500.0,
            sales_tax_rate=0.10,
            months=12,
        )
        text = render_summary(inputs)
        headline_mrr = _headline_mrr(text)
        tier_mrr = _tier_mrr_column(text)
        assert sum(tier_mrr) == pytest.approx(headline_mrr, rel=0.001)

    def test_the_table_prints_a_total_row(self):
        """The reader should not have to add the column up to check it."""
        inputs = BusinessInputs(
            tiers=(Tier(name="Basic", monthly_price=50.0, included_units=1, cost_per_unit=5.0),),
            customers_per_tier={"Basic": 100},
            units_per_customer={"Basic": 1},
            monthly_churn_rate=0.03,
            acquisition_cost=100.0,
            fixed_monthly_costs=500.0,
            months=12,
        )
        text = render_summary(inputs)
        total_line = next(
            ln for ln in text.splitlines() if ln.strip().startswith("total")
        )
        assert _headline_mrr(text) == pytest.approx(_tier_mrr_column(text)[0], rel=0.001)
        assert total_line.strip()


def _headline_mrr(text: str) -> float:
    """The MRR from the headline banner."""
    for line in text.splitlines():
        if "MRR" in line and "$" in line:
            return float(line.split("MRR $")[1].split()[0].replace(",", ""))
    raise AssertionError("no headline MRR found")


def _tier_mrr_column(text: str) -> list[float]:
    """The MRR figures from the tier table, in order."""
    values = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("tier") or stripped.startswith("total"):
            continue
        if stripped.startswith("-") or stripped.startswith("="):
            continue
        parts = stripped.split()
        if len(parts) == 5 and parts[0][0].isalpha():
            values.append(float(parts[4].replace(",", "")))
    return values


def test_findings_render_with_severity_labels():
    # This healthy business produces no findings, so use an unhealthy one.
    text = render_findings(analyse(_business(acquisition_cost=5000.0)))
    assert "[CRITICAL]" in text


def test_findings_render_no_findings_message():
    from saas_pricing_calculator.recommend import Recommendation

    text = render_findings(Recommendation(findings=(), required_price_change=1.0,
                                          suggested_price_change=1.0, headline="ok"))
    assert "No findings" in text


def test_findings_wrap_at_a_readable_width():
    rec = analyse(_business(acquisition_cost=5000.0, fixed_monthly_costs=100000.0))
    text = render_findings(rec)
    for line in text.splitlines():
        assert len(line) <= 80, line


def test_forecast_has_a_row_per_month():
    text = render_forecast(_business())
    rows = [ln for ln in text.splitlines() if ln.strip() and ln.split()[0].isdigit()]
    assert len(rows) == 12


def test_forecast_includes_new_customers():
    text = render_forecast(_business(), new_customers_per_month=10)
    rows = [ln for ln in text.splitlines() if ln.strip() and ln.split()[0].isdigit()]
    first_cust = float(rows[0].split()[1].replace(",", ""))
    last_cust = float(rows[-1].split()[1].replace(",", ""))
    assert last_cust > first_cust


class TestTheForecastUsesTheBusinessGrowthPlan:
    def test_the_forecast_defaults_to_the_plan_on_the_business(self):
        """The growth plan lives on the business, so the forecast and the
        advice are about the same plan. Before this, the forecast took a
        growth rate as an argument and the advice had no growth rate at
        all, so the two answered different questions about one business.
        """
        inputs = _business(new_customers_per_month=20)
        text = render_forecast(inputs)
        rows = [ln for ln in text.splitlines() if ln.strip() and ln.split()[0].isdigit()]
        first_cust = float(rows[0].split()[1].replace(",", ""))
        last_cust = float(rows[-1].split()[1].replace(",", ""))
        assert last_cust > first_cust

    def test_the_forecast_matches_the_business_plan_exactly(self):
        """The forecast with no argument must be the forecast of the
        plan the business says it has."""
        inputs = _business(new_customers_per_month=20)
        default = render_forecast(inputs)
        explicit = render_forecast(inputs, new_customers_per_month=20)
        assert default == explicit

    def test_an_explicit_growth_rate_still_overrides_the_plan(self):
        inputs = _business(new_customers_per_month=0)
        text = render_forecast(inputs, new_customers_per_month=20)
        rows = [ln for ln in text.splitlines() if ln.strip() and ln.split()[0].isdigit()]
        first_cust = float(rows[0].split()[1].replace(",", ""))
        last_cust = float(rows[-1].split()[1].replace(",", ""))
        assert last_cust > first_cust


def test_full_report_contains_all_three_sections():
    text = render_full(_business())
    assert "LTV:CAC" in text
    assert "FORECAST" in text
    assert "MRR" in text


def test_full_report_headline_is_uppercased():
    text = render_full(_business())
    rec = analyse(_business())
    assert rec.headline.upper() in text
