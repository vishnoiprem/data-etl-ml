"""Tests for the text rendering."""

from __future__ import annotations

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


def test_full_report_contains_all_three_sections():
    text = render_full(_business())
    assert "LTV:CAC" in text
    assert "FORECAST" in text
    assert "MRR" in text


def test_full_report_headline_is_uppercased():
    text = render_full(_business())
    rec = analyse(_business())
    assert rec.headline.upper() in text
