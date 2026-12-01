"""Tests for the advice engine."""

from __future__ import annotations

import pytest

from saas_pricing_calculator import (
    BusinessInputs,
    Finding,
    Tier,
    analyse,
)


def _business(**overrides) -> BusinessInputs:
    """A single-tier business with overridable knobs."""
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


def _loss_finding(rec):
    """The 'Losing $N per month' finding, whichever severity it lands at."""
    found = [f for f in rec.findings if f.title.startswith("Losing $")]
    assert found, "expected a loss finding"
    return found[0]


def _titles(rec, severity=None):
    return [f.title for f in rec.findings if severity is None or f.severity == severity]


def test_a_healthy_business_produces_no_critical_findings():
    rec = analyse(_business())
    assert _titles(rec, "critical") == []


def test_a_healthy_business_says_so():
    rec = analyse(_business())
    assert "Healthy" in rec.headline


def test_losing_money_on_every_customer_is_critical():
    rec = analyse(_business(acquisition_cost=5000.0))
    assert "lose money on every customer" in " ".join(_titles(rec, "critical"))


def test_ltv_cac_below_three_is_a_warning():
    # CAC $900 against a $45-margin, $50 ARPU product: LTV is under 3x CAC
    # but still above 1x, so it is a warning, not a catastrophe.
    rec = analyse(_business(acquisition_cost=900.0))
    assert any("3x" in t for t in _titles(rec, "warning"))


def test_thin_margin_is_a_warning():
    rec = analyse(_business(
        tiers=(Tier(name="Basic", monthly_price=50.0, included_units=1, cost_per_unit=40.0),),
    ))
    assert "Gross margin is thin" in _titles(rec, "warning")


def test_negative_margin_is_critical():
    rec = analyse(_business(
        tiers=(Tier(name="Basic", monthly_price=50.0, included_units=1, cost_per_unit=60.0),),
    ))
    assert "You are losing money on every customer you have" in _titles(rec, "critical")


def test_fast_churn_is_critical():
    rec = analyse(_business(monthly_churn_rate=0.10))
    assert "Customers leave too quickly" in _titles(rec, "critical")


def test_moderate_churn_is_a_warning():
    rec = analyse(_business(monthly_churn_rate=0.06))
    assert "Churn is on the high side" in _titles(rec, "warning")


def test_losing_money_gets_a_critical_finding():
    rec = analyse(_business(fixed_monthly_costs=100000.0))
    assert any(t.startswith("Losing $") for t in _titles(rec, "critical"))


def test_the_loss_finding_distinguishes_smallness_from_structural_problems():
    # Small but not broken: gross profit covers most fixed costs, so the
    # business only needs to grow into its cost base.
    small = analyse(_business(fixed_monthly_costs=8000.0))
    detail = next(f.detail for f in small.findings if f.title.startswith("Losing $"))
    assert "not big enough" in detail

    # Structurally broken: gross profit barely covers fixed costs.
    broken = analyse(_business(fixed_monthly_costs=10000.0))
    detail = next(f.detail for f in broken.findings if f.title.startswith("Losing $"))
    assert "structural" in detail


def test_break_even_gap_is_reported_as_info():
    rec = analyse(_business(fixed_monthly_costs=8000.0))
    info = _titles(rec, "info")
    assert any("more customers to break even" in t for t in info)


class TestTheBreakevenAnswer:
    def test_the_finding_carries_the_time_to_break_even(self):
        rec = analyse(_business(fixed_monthly_costs=8000.0, new_customers_per_month=200))
        assert _loss_finding(rec).evidence["months_to_breakeven"] is not None

    def test_the_finding_says_when_the_business_never_breaks_even(self):
        """With no growth and with churn, the base only shrinks. The
        finding has to say that rather than print a number."""
        rec = analyse(_business(fixed_monthly_costs=8000.0, new_customers_per_month=0))
        finding = _loss_finding(rec)
        assert finding.evidence["months_to_breakeven"] is None
        assert "never reaches break-even" in finding.detail

    def test_the_finding_carries_the_assumptions_it_used(self):
        """A number without the churn rate and the growth plan behind it
        is a number nobody can check."""
        rec = analyse(_business(fixed_monthly_costs=8000.0, new_customers_per_month=7))
        evidence = _loss_finding(rec).evidence
        assert evidence["new_customers_per_month"] == 7
        assert evidence["monthly_churn_rate"] == 0.03

    def test_a_bigger_business_is_not_reported_as_breaking_even_sooner(self):
        """The old evidence divided the gap by the whole customer base,
        so a business with 5000 customers reported 3 months while one
        with 100 reported 165 -- backwards.

        The fixed costs are scaled with the size so both businesses are
        losing money by the same proportion; with the costs left alone
        the big one would be profitable and would have no loss finding
        at all.
        """
        small = _loss_finding(
            analyse(
                _business(
                    customers_per_tier={"Basic": 100},
                    fixed_monthly_costs=100 * 45 * 2,
                )
            )
        )
        large = _loss_finding(
            analyse(
                _business(
                    customers_per_tier={"Basic": 5000},
                    fixed_monthly_costs=5000 * 45 * 2,
                )
            )
        )
        assert small.evidence["months_to_breakeven"] is None
        assert large.evidence["months_to_breakeven"] is None

    def test_the_advice_follows_the_growth_plan(self):
        """The forecast and the advice must be about the same plan, so
        the growth rate lives on the business."""
        rec = analyse(_business(fixed_monthly_costs=8000.0, new_customers_per_month=0))
        assert "never reaches break-even" in _loss_finding(rec).detail

        rec = analyse(_business(fixed_monthly_costs=8000.0, new_customers_per_month=300))
        assert "stops losing money in month" in _loss_finding(rec).detail


class TestTheGapFinding:
    def test_the_gap_finding_says_whether_the_plan_actually_closes_it(self):
        """The static gap says how many customers would be needed if
        nothing changed. On a plan that is losing customers the two
        answers contradict each other, and the report used to print
        only the one that looked like progress.
        """
        rec = analyse(_business(fixed_monthly_costs=8000.0, new_customers_per_month=0))
        gap_finding = next(
            f for f in rec.findings if "more customers to break even" in f.title
        )
        assert "does not get you there" in gap_finding.detail
        assert gap_finding.evidence["net_new_customers_per_month"] < 0

    def test_the_gap_finding_says_the_gap_widens_on_a_losing_plan(self):
        """Not merely that the plan is short of customers, but that the
        distance gets *bigger*. A plan that is losing customers does not
        close a gap; it opens one.
        """
        rec = analyse(_business(fixed_monthly_costs=8000.0, new_customers_per_month=0))
        gap_finding = next(
            f for f in rec.findings if "more customers to break even" in f.title
        )
        assert "fewer every month" in gap_finding.detail
        assert "gap only gets wider" in gap_finding.detail

    def test_the_gap_finding_says_how_long_the_gap_takes_to_close(self):
        rec = analyse(_business(fixed_monthly_costs=8000.0, new_customers_per_month=50))
        gap_finding = next(
            f for f in rec.findings if "more customers to break even" in f.title
        )
        assert "the gap closes in about" in gap_finding.detail
        assert gap_finding.evidence["net_new_customers_per_month"] > 0


def test_an_unachievable_price_target_is_reported_honestly():
    rec = analyse(_business(acquisition_cost=5000.0))
    assert "No price makes this work" in _titles(rec, "critical")
    assert rec.required_price_change == 4.0


def test_findings_are_ordered_by_severity():
    rec = analyse(_business(acquisition_cost=5000.0, fixed_monthly_costs=100000.0))
    order = {"critical": 0, "warning": 1, "info": 2}
    severities = [order[f.severity] for f in rec.findings]
    assert severities == sorted(severities)


def test_recommendation_is_json_friendly():
    rec = analyse(_business())
    payload = rec.as_dict()
    assert set(payload) == {
        "headline",
        "required_price_change",
        "suggested_price_change",
        "findings",
    }
    assert all(isinstance(f, dict) for f in payload["findings"])


def test_finding_is_json_friendly():
    f = Finding(severity="info", title="t", detail="d", evidence={"x": 1})
    assert f.as_dict() == {
        "severity": "info",
        "title": "t",
        "detail": "d",
        "evidence": {"x": 1},
    }


def test_suggested_price_change_is_capped_at_25_percent():
    rec = analyse(_business(acquisition_cost=5000.0))
    assert rec.suggested_price_change <= 1.25


def test_suggested_price_change_is_one_when_no_change_is_needed():
    rec = analyse(_business())
    assert rec.suggested_price_change == 1.0


@pytest.mark.parametrize("severity", ["critical", "warning", "info"])
def test_severities_are_from_the_known_set(severity):
    rec = analyse(_business())
    assert all(f.severity in {"critical", "warning", "info"} for f in rec.findings)
