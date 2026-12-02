"""Tests for the rendered report."""

from __future__ import annotations

from commission_calc import CommissionPolicy, CostStructure, render_report, render_summary, run


def CostStructureNoSeller():
    """A cost structure with no seller cost, so no comparison is made."""
    return CostStructure(tax_rate=0.10, billable_hours_per_week=28)


class TestReport:
    """The rendered report."""

    def test_it_leads_with_the_take_home(self, deals, flat_policy, costs):
        text = render_report(run(deals, flat_policy, costs), flat_policy, costs, deals)
        assert "WHAT YOU TAKE HOME" in text
        assert "COMMISSION CALCULATION" in text

    def test_it_shows_the_applied_rate(self, deals, flat_policy, costs):
        text = render_report(run(deals, flat_policy, costs), flat_policy, costs, deals)
        assert "Average rate applied" in text

    def test_it_does_not_say_drop_from_headline(self, deals, flat_policy, costs):
        """The headline is not the rate that applied, so the drop is
        not measured against it."""
        text = render_report(run(deals, flat_policy, costs), flat_policy, costs, deals)
        assert "Drop from headline" not in text

    def test_it_shows_the_seller_cost_and_the_delivery_cost_separately(
        self, deals, flat_policy, costs
    ):
        text = render_report(run(deals, flat_policy, costs), flat_policy, costs, deals)
        assert "Loaded seller cost" in text
        assert "Delivery cost/hour" in text

    def test_it_names_the_period(self, deals, flat_policy, costs):
        text = render_report(run(deals, flat_policy, costs), flat_policy, costs, deals)
        assert "over 3 month(s)" in text

    def test_it_lists_every_deal(self, deals, flat_policy, costs):
        text = render_report(run(deals, flat_policy, costs), flat_policy, costs, deals)
        assert "Northwind migration" in text
        assert "Fabrikam renewal" in text

    def test_it_lists_the_deals_that_were_not_paid_on(self, deals, flat_policy, costs):
        text = render_report(run(deals, flat_policy, costs), flat_policy, costs, deals)
        assert "NOT PAID ON" in text
        assert "D-104" in text

    def test_it_says_none_when_there_are_no_issues(self, won_deal):
        policy = CommissionPolicy(name="Generous", base_rate=0.50, target=1_000, period_months=3)
        cheap = CostStructureNoSeller()
        result = run([won_deal], policy, cheap)
        text = render_report(result, policy, cheap, [won_deal])
        assert "none" in text.lower()

    def test_a_negative_amount_reads_as_minus_dollars(self, won_deal, flat_policy, costs):
        """-$7 is a currency amount. $-7 is not, and people misread
        it as a typo."""
        text = render_report(run([won_deal], flat_policy, costs), flat_policy, costs, [won_deal])
        assert "$-" not in text
        assert "-$" in text

    def test_a_positive_amount_has_no_minus(self, won_deal, costs):
        from commission_calc import CommissionPolicy

        policy = CommissionPolicy(name="Big", base_rate=0.50, target=1_000, period_months=3)
        cheap = CostStructureNoSeller()
        text = render_report(run([won_deal], policy, cheap), policy, cheap, [won_deal])
        assert "-$" not in text

    def test_the_numbers_line_up(self, deals, flat_policy, costs):
        """The report shows the same total the summary does."""
        result = run(deals, flat_policy, costs)
        text = render_report(result, flat_policy, costs, deals)
        assert f"{result.total_gross:,.0f}" in text
        assert f"{result.total_take_home:,.0f}" in text


class TestSummary:
    """The one-line summary."""

    def test_it_names_the_count_and_the_totals(self, deals, flat_policy, costs):
        result = run(deals, flat_policy, costs)
        summary = render_summary(result)
        assert "2 deal(s)" in summary
        assert f"{result.total_gross:,.0f}" in summary
        assert f"{result.total_take_home:,.0f}" in summary
