"""The report: what the reader actually sees.

A number that is right in the model and unreadable in the output is
still a failure. These check the output, not the model.
"""

from __future__ import annotations

import datetime as dt

import pytest

from price_monitor import (
    OurPlan,
    PricePoint,
    Segment,
    analyse,
    detect_changes,
    recommend,
)
from price_monitor.report import render_report, render_summary


def _plan(price: float, competitor: str, plan_name: str = "Team") -> PricePoint:
    return PricePoint(
        competitor=competitor,
        plan_name=plan_name,
        segment=Segment.MID_MARKET,
        price=price,
        features=frozenset({"sso", "api_access", "email_support"}),
    )


def _run(our_plans, market, **kwargs):
    """The whole thing, with a cut applied to the market."""
    current = [p if p.plan_name != "Team" else _plan(149, "Dataflow") for p in market]
    changes = detect_changes(market, current)
    position = analyse(our_plans, current)
    plan = recommend(changes, position, {}, **kwargs)
    return changes, position, plan


class TestTheReport:
    def test_it_names_the_snapshot(self, our_plans, market, snapshot_date):
        _, position, plan = _run(our_plans, market)
        out = render_report([], position, plan, snapshot_date, our_plans)
        assert "2026-11-30" in out

    def test_the_price_index_is_shown(self, our_plans, market):
        _, position, plan = _run(our_plans, market)
        out = render_report([], position, plan, None, our_plans)
        assert "price index" in out.lower()

    def test_the_revenue_at_risk_is_shown(self, our_plans, market):
        """The headline number has to be on the page. A report that
        says a competitor cut their price without saying what it
        costs is a notification, not a monitor."""
        _, position, plan = _run(
            our_plans,
            market,
            revenue_by_segment={Segment.MID_MARKET: 100_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        out = render_report([], position, plan, None, our_plans)
        assert "Revenue at risk" in out
        assert f"${plan.total_revenue_at_risk:,.0f}" in out

    def test_the_threat_carries_the_revenue_at_risk(self, our_plans, market):
        """The threat and the number belong together. A reader who
        has to match a list of threats to a list of numbers cannot
        tell which is which."""
        _, position, plan = _run(
            our_plans,
            market,
            revenue_by_segment={Segment.MID_MARKET: 100_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        out = render_report([], position, plan, None, our_plans)
        assert "revenue at risk:" in out
        assert f"${plan.threats[0].revenue_at_risk:,.0f}" in out

    def test_the_unchanged_changes_are_not_printed(self, our_plans, market):
        """Three of the plans did not move. Printing them trains
        people to ignore the report."""
        changes, position, plan = _run(our_plans, market)
        out = render_report(changes, position, plan, None, our_plans)
        every_change = out.split("EVERY CHANGE")[1]
        assert "unchanged" not in every_change

    def test_the_changed_plans_are_printed(self, our_plans, market):
        changes, position, plan = _run(our_plans, market)
        out = render_report(changes, position, plan, None, our_plans)
        every_change = out.split("EVERY CHANGE")[1]
        assert "Dataflow" in every_change
        assert "decrease" in every_change

    def test_each_segment_shows_the_gap(self, our_plans, market):
        """The gap is how much dearer we are. It has to be on the
        page next to the prices, because a price without a gap is
        two numbers a reader has to subtract."""
        _, position, plan = _run(our_plans, market)
        out = render_report([], position, plan, None, our_plans)
        assert "+67%" in out

    def test_the_cheapest_competitor_is_named(self, our_plans, market):
        _, position, plan = _run(our_plans, market)
        out = render_report([], position, plan, None, our_plans)
        assert "Dataflow" in out

    def test_the_opportunities_are_printed(self, our_plans, market):
        """Good news is news. A competitor raising their price is
        worth knowing, and it must not be filed under threats."""
        raised = [p if p.plan_name != "Team" else _plan(399, "Dataflow") for p in market]
        changes = detect_changes(market, raised)
        position = analyse(our_plans, raised)
        plan = recommend(changes, position, {})
        out = render_report(changes, position, plan, None, our_plans)
        assert "OPPORTUNITIES" in out
        assert "raised their price" in out


class TestTheSummary:
    def test_it_has_the_three_numbers(self, our_plans, market):
        _, position, plan = _run(
            our_plans,
            market,
            revenue_by_segment={Segment.MID_MARKET: 100_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        out = render_summary(position, plan)
        assert "price index" in out
        assert "threat(s)" in out
        assert "opportunity(ies)" in out
        assert "/mo at risk" in out

    def test_the_at_risk_figure_matches_the_plan(self, our_plans, market):
        _, position, plan = _run(
            our_plans,
            market,
            revenue_by_segment={Segment.MID_MARKET: 100_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        out = render_summary(position, plan)
        assert f"${plan.total_revenue_at_risk:,.0f}/mo at risk" in out


class TestWhichSegmentsTheFigureCovers:
    """The figure has to say what it covers.

    "Revenue at risk: $1,457 per month" and "Revenue at risk: $1,457
    per month (mid_market only)" are different claims, and only the
    second one can be checked. A figure that comes from one segment
    looks the same as a figure that comes from the whole book, and
    the two mean very different things.
    """

    def test_the_report_says_which_segments_the_figure_covers(self, our_plans, market):
        _, position, plan = _run(
            our_plans,
            market,
            revenue_by_segment={Segment.MID_MARKET: 100_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        out = render_report([], position, plan, None, our_plans)
        assert "(mid_market only)" in out

    def test_the_summary_says_too(self, our_plans, market):
        _, position, plan = _run(
            our_plans,
            market,
            revenue_by_segment={Segment.MID_MARKET: 100_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        out = render_summary(position, plan)
        assert "(mid_market only)" in out

    def test_a_segment_with_no_revenue_is_not_claimed(self, our_plans, market):
        """A threat with no revenue behind it is still a threat worth
        reading about, and it is not part of the figure. Listing it
        as covered would overstate what the number covers."""
        _, position, plan = _run(
            our_plans,
            market,
            revenue_by_segment={Segment.MID_MARKET: 100_000.0},
            win_rate=0.3,
            our_share_of_market=1.0,
        )
        out = render_report([], position, plan, None, our_plans)
        assert "smb" not in out.split("Revenue at risk")[1].splitlines()[0]

    def test_no_threats_means_no_coverage_is_claimed(self, our_plans, market):
        _, position, plan = _run(our_plans, market)
        out = render_summary(position, plan)
        assert "only)" not in out
