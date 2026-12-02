"""Tests for what the seller actually sees.

A number that is right in the model and unreadable in the output is
still a failure, so these tests assert on the words and the figures
that appear on the page.
"""

from decimal import Decimal

from wip_realization import (
    Agreement,
    Billability,
    BillingPolicy,
    Milestone,
    PricingModel,
    RateCard,
    Task,
    Timesheet,
    WipPolicy,
    realize,
)
from wip_realization.report import (
    _money,
    render_invoice,
    render_project,
    render_summary,
)

CARD = RateCard(
    cost_by_role={"developer": Decimal("100")},
    rate_by_role={"developer": Decimal("200")},
    default_cost=Decimal("100"),
    default_rate=Decimal("200"),
    overhead_multiplier=Decimal("1"),
)

POLICY = WipPolicy(
    floor_margin=Decimal("0.15"),
    target_margin=Decimal("0.35"),
    max_unbilled_share=Decimal("0.10"),
    weekly_hours_expected=Decimal("40"),
    period_weeks=Decimal("4"),
    estimate_error_hours=Decimal("8"),
)


def a_position(**kwargs) -> object:
    """A time-and-materials position, worked and ready to render."""
    agreement = kwargs.pop(
        "agreement",
        Agreement(
            project="Test project",
            client="Test client",
            contract_value=Decimal("10000"),
            pricing_model=PricingModel.TIME_AND_MATERIALS,
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
            ),
            milestones=(),
            period_end="2026-11-30",
        ),
    )
    sheets = kwargs.pop(
        "sheets",
        [
            Timesheet(
                "Ana Ruiz",
                "developer",
                "Build",
                Decimal("40"),
                "2026-11-20",
                Billability.BILLABLE,
            )
        ],
    )
    billing = kwargs.pop("billing", BillingPolicy())
    return realize(agreement, sheets, CARD, POLICY, billing)


class TestTheInvoice:
    """The invoice, ready to send."""

    def test_it_names_the_project_and_the_client(self):
        text = render_invoice(a_position())
        assert "INVOICE: Test project" in text
        assert "client: Test client" in text

    def test_it_shows_a_line_for_the_work_done(self):
        text = render_invoice(a_position())
        assert "Build" in text
        assert "40" in text
        assert "$200.00" in text
        assert "$8,000.00" in text

    def test_it_shows_the_total(self):
        text = render_invoice(a_position())
        assert "total" in text
        assert "$8,000.00" in text

    def test_it_shows_the_money_with_the_sign_inside_the_dollar(self):
        text = render_invoice(a_position())
        assert "$-" not in text

    def test_a_negative_amount_reads_as_minus_dollars(self):
        # `$-50` reads as a typo. The sign goes inside the dollar.
        assert _money(Decimal("-50")) == "-$50.00"
        assert _money(Decimal("50")) == "$50.00"
        assert "$-" not in _money(Decimal("-50"))

    def test_it_says_when_there_is_nothing_to_invoice(self):
        agreement = Agreement(
            project="Test project",
            client="Test client",
            contract_value=Decimal("10000"),
            pricing_model=PricingModel.TIME_AND_MATERIALS,
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),),
        )
        position = realize(agreement, [], CARD, POLICY)
        text = render_invoice(position)
        assert "nothing to invoice this period" in text

    def test_it_says_that_work_done_and_not_billable_is_not_the_same_as_work_not_done(self):
        agreement = Agreement(
            project="Test project",
            client="Test client",
            contract_value=Decimal("10000"),
            pricing_model=PricingModel.TIME_AND_MATERIALS,
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),),
        )
        sheets = [
            Timesheet(
                "Ana Ruiz",
                "developer",
                "Build",
                Decimal("40"),
                "2026-11-20",
                Billability.OVERHEAD,
            )
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        text = render_invoice(position)
        assert "different" in text

    def test_it_says_how_much_work_is_not_on_the_invoice(self):
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.50"))
        text = render_invoice(a_position(billing=billing))
        assert "$4,000.00" in text
        assert "work-in-progress" in text

    def test_it_does_not_mention_work_in_progress_when_there_is_none(self):
        text = render_invoice(a_position())
        assert "work-in-progress is not on this" not in text


class TestTheFixedPriceInvoice:
    """A fixed-price invoice has no hours on it."""

    def test_it_shows_the_milestone_and_not_the_hours(self):
        agreement = Agreement(
            project="Test project",
            client="Test client",
            contract_value=Decimal("10000"),
            pricing_model=PricingModel.FIXED_PRICE,
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),),
            milestones=(
                Milestone(
                    name="Phase one",
                    share_of_payment=Decimal("0.50"),
                    complete=True,
                ),
                Milestone(
                    name="Phase two",
                    share_of_payment=Decimal("0.50"),
                    complete=False,
                ),
            ),
        )
        sheets = [
            Timesheet(
                "Ana Ruiz",
                "developer",
                "Build",
                Decimal("40"),
                "2026-11-20",
                Billability.BILLABLE,
            )
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        text = render_invoice(position)
        assert "Phase one" in text
        assert "$5,000.00" in text
        assert "Phase two" not in text

    def test_it_says_that_the_work_past_the_estimate_is_the_sellers_own(self):
        agreement = Agreement(
            project="Test project",
            client="Test client",
            contract_value=Decimal("10000"),
            pricing_model=PricingModel.FIXED_PRICE,
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),),
            milestones=(
                Milestone(
                    name="Phase one",
                    share_of_payment=Decimal("0.50"),
                    complete=True,
                ),
            ),
        )
        sheets = [
            Timesheet(
                "Ana Ruiz",
                "developer",
                "Build",
                Decimal("60"),
                "2026-11-20",
                Billability.BILLABLE,
            )
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        text = render_invoice(position)
        assert "past the" in text
        assert "seller's own cost" in text


class TestTheProject:
    """The position on one project, with the numbers behind it."""

    def test_it_names_the_project_and_the_client(self):
        text = render_project(a_position())
        assert "PROJECT: Test project (Test client)" in text

    def test_it_shows_the_contract_value_and_the_invoice(self):
        text = render_project(a_position())
        assert "$10,000.00" in text
        assert "$8,000.00" in text

    def test_it_shows_all_three_margins_and_the_floor(self):
        text = render_project(a_position())
        assert "planned" in text
        assert "realized so far" in text
        assert "forecast to finish" in text
        assert "floor" in text
        assert "50.0%" in text

    def test_it_shows_the_estimated_worked_and_remaining_hours(self):
        text = render_project(a_position())
        assert "estimated" in text
        assert "worked" in text
        assert "remaining" in text
        assert "40 hours" in text

    def test_it_shows_the_over_estimate_only_when_there_is_one(self):
        text = render_project(a_position())
        assert "over estimate" not in text

    def test_a_reason_that_mentions_money_shows_it_as_money(self):
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.50"))
        text = render_project(a_position(billing=billing))
        assert "$4,000.00" in text
        assert "4000.00 of work-in-progress" not in text

    def test_it_shows_the_reasons(self):
        agreement = Agreement(
            project="Test project",
            client="Test client",
            contract_value=Decimal("10000"),
            pricing_model=PricingModel.TIME_AND_MATERIALS,
            tasks=(Task(name="Build", estimated_hours=Decimal("40")),),
        )
        sheets = [
            Timesheet(
                "Ana Ruiz",
                "developer",
                "Build",
                Decimal("30"),
                "2026-11-20",
                Billability.BILLABLE,
            ),
            Timesheet(
                "Ana Ruiz",
                "developer",
                "Build",
                Decimal("10"),
                "2026-11-20",
                Billability.OVERHEAD,
            ),
        ]
        position = realize(agreement, sheets, CARD, POLICY)
        text = render_project(position)
        assert "WHY" in text
        assert "overhead" in text


class TestTheSummary:
    """The summary across every project on the book."""

    def test_it_counts_the_projects(self):
        text = render_summary([a_position(), a_position()])
        assert "projects" in text
        assert "2" in text

    def test_it_totals_the_invoices_and_the_work_in_progress(self):
        billing = BillingPolicy(carry_unbilled_share=Decimal("0.50"))
        text = render_summary([a_position(billing=billing)])
        assert "to invoice" in text
        assert "$4,000.00" in text
        assert "work in progress" in text

    def test_it_warns_about_the_projects_that_need_a_decision(self):
        losing_card = RateCard(
            cost_by_role={"developer": Decimal("100")},
            rate_by_role={"developer": Decimal("80")},
            default_cost=Decimal("100"),
            default_rate=Decimal("80"),
            overhead_multiplier=Decimal("1"),
        )
        agreement = Agreement(
            project="Losing project",
            client="Test client",
            contract_value=Decimal("10000"),
            pricing_model=PricingModel.TIME_AND_MATERIALS,
            tasks=(
                Task(
                    name="Build",
                    estimated_hours=Decimal("40"),
                    planned_role="developer",
                ),
            ),
        )
        sheets = [
            Timesheet(
                "Ana Ruiz",
                "developer",
                "Build",
                Decimal("40"),
                "2026-11-20",
                Billability.BILLABLE,
            )
        ]
        position = realize(agreement, sheets, losing_card, POLICY)
        text = render_summary([position])
        assert "WARNING" in text
        assert "Losing project" in text
        assert "floor of 15.0%" in text

    def test_it_does_not_warn_when_every_project_is_fine(self):
        text = render_summary([a_position()])
        assert "WARNING" not in text
