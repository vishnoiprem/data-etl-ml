"""Tests for what the business actually sees.

A number that is right in the model and unreadable in the output is
still a failure, so these tests assert on the words and the figures
that appear on the page.
"""

from decimal import Decimal

from commission_plan import (
    Clawback,
    ClawbackType,
    CommissionPlan,
    Deal,
    DealStage,
    Guarantee,
    GuaranteeType,
    PlanType,
    RateBand,
    SellerCost,
    judge_plan,
    judge_seller,
)
from commission_plan.report import (
    _money,
    render_plan,
    render_seller,
    render_summary,
)

D = Decimal

CARD_PLAN = CommissionPlan(
    name="Test plan",
    plan_type=PlanType.FLAT,
    quota=D("100000"),
    base_rate=D("0.05"),
    period_end="2026-12-31",
)

CHEAP_COST = SellerCost(
    hours_per_week=D("40"),
    weeks_in_period=D("13"),
    cost_per_hour=D("5"),
)


def a_deal(**kwargs) -> Deal:
    """One won deal."""
    defaults = dict(
        deal_id="D-1",
        name="A deal",
        company="Acme",
        stage=DealStage.WON,
        booked_value=D("100000"),
        basis_value=D("100000"),
        salesperson="Ana Ruiz",
        closed=True,
    )
    defaults.update(kwargs)
    return Deal(**defaults)


def a_position(**kwargs) -> object:
    """A plan position, worked and ready to render."""
    plan = kwargs.pop("plan", CARD_PLAN)
    deals = kwargs.pop("deals", [a_deal()])
    cost = kwargs.pop("cost", CHEAP_COST)
    return judge_plan(plan, deals, cost)


class TestTheSeller:
    """The position on one seller."""

    def test_it_names_the_seller(self):
        text = render_seller(a_position().positions[0])
        assert "SELLER: Ana Ruiz" in text

    def test_it_shows_the_booked_value_and_the_rate_basis(self):
        text = render_seller(a_position().positions[0])
        assert "$100,000.00" in text

    def test_it_shows_the_attainment(self):
        text = render_seller(a_position().positions[0])
        assert "1.0x quota" in text

    def test_it_shows_the_gross_and_the_payout(self):
        text = render_seller(a_position().positions[0])
        assert "$5,000.00" in text

    def test_it_shows_the_effective_rate(self):
        text = render_seller(a_position().positions[0])
        assert "5.0%" in text

    def test_it_shows_the_reasons(self):
        text = render_seller(a_position().positions[0])
        assert "WHY" in text
        assert "quota is met" in text

    def test_it_shows_the_draw_repaid(self):
        plan = CommissionPlan(
            name="Draw plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("10000"),
                repaid=D("0"),
            ),
        )
        text = render_seller(a_position(plan=plan).positions[0])
        assert "draw repaid" in text

    def test_it_shows_the_clawback(self):
        plan = CommissionPlan(
            name="Clawback plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            clawback=Clawback(kind=ClawbackType.NEXT_PAYOUT, amount=D("2000")),
        )
        text = render_seller(a_position(plan=plan).positions[0])
        assert "clawback" in text

    def test_it_shows_the_guarantee_top_up(self):
        plan = CommissionPlan(
            name="Guarantee plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            guarantee=Guarantee(
                kind=GuaranteeType.DRAW,
                amount=D("8000"),
                repaid=D("0"),
            ),
        )
        text = render_seller(a_position(plan=plan).positions[0])
        assert "guarantee top-up" in text

    def test_it_says_when_the_seller_owes_money_back(self):
        plan = CommissionPlan(
            name="Clawback plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            clawback=Clawback(kind=ClawbackType.NEXT_PAYOUT, amount=D("8000")),
        )
        text = render_seller(a_position(plan=plan).positions[0])
        assert "owes this back" in text

    def test_it_shows_the_bands(self):
        plan = CommissionPlan(
            name="Tier plan",
            plan_type=PlanType.TIERED,
            quota=D("100000"),
            base_rate=D("0.04"),
            accelerator_bands=(RateBand(threshold=D("1"), rate=D("0.08")),),
        )
        deals = [a_deal(booked_value=D("150000"), basis_value=D("150000"))]
        text = render_seller(a_position(plan=plan, deals=deals).positions[0])
        assert "BANDS" in text
        assert "8.0%" in text

    def test_it_shows_the_cost_of_the_sellers_time(self):
        text = render_seller(a_position().positions[0])
        assert "THE SELLER'S TIME" in text
        assert "$2,600.00" in text

    def test_it_does_not_show_the_sellers_time_when_there_is_none(self):
        position = judge_plan(CARD_PLAN, [a_deal()])
        text = render_seller(position.positions[0])
        assert "THE SELLER'S TIME" not in text


class TestTheMoney:
    """Money shows as money."""

    def test_the_sign_goes_inside_the_dollar(self):
        assert _money(D("-50")) == "-$50.00"
        assert _money(D("50")) == "$50.00"
        assert "$-" not in _money(D("-50"))

    def test_a_negative_payout_shows_the_sign_inside_the_dollar(self):
        plan = CommissionPlan(
            name="Clawback plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            clawback=Clawback(kind=ClawbackType.NEXT_PAYOUT, amount=D("8000")),
        )
        text = render_seller(a_position(plan=plan).positions[0])
        assert "-$3,000.00" in text
        assert "$-" not in text

    def test_a_reason_that_mentions_money_shows_it_as_money(self):
        # The reason line itself, not just anywhere on the page: the
        # clawback figure also appears in the summary of the
        # commission, and a test that passes on that is not guarding
        # the reason at all.
        plan = CommissionPlan(
            name="Clawback plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            clawback=Clawback(kind=ClawbackType.NEXT_PAYOUT, amount=D("2000")),
        )
        text = render_seller(a_position(plan=plan).positions[0])
        reasons = [
            line for line in text.splitlines() if line.strip().startswith("- ")
        ]
        assert any("$2,000.00" in line for line in reasons)
        assert not any("2000.00" in line for line in reasons)


class TestThePlan:
    """The whole plan for the period."""

    def test_it_names_the_plan(self):
        text = render_plan(a_position())
        assert "PLAN: Test plan" in text

    def test_it_shows_the_type_and_the_quota(self):
        text = render_plan(a_position())
        assert "flat" in text
        assert "$100,000.00" in text

    def test_it_shows_the_guarantee(self):
        plan = CommissionPlan(
            name="Draw plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("20000"),
                repaid=D("5000"),
            ),
        )
        text = render_plan(a_position(plan=plan))
        assert "salary-draw" in text
        assert "$20,000.00" in text

    def test_it_shows_the_clawback(self):
        plan = CommissionPlan(
            name="Clawback plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            clawback=Clawback(kind=ClawbackType.NEXT_PAYOUT, amount=D("6000")),
        )
        text = render_plan(a_position(plan=plan))
        assert "next-payout" in text
        assert "$6,000.00" in text

    def test_it_lists_the_sellers(self):
        text = render_plan(a_position())
        assert "SELLERS" in text
        assert "Ana Ruiz" in text

    def test_it_shows_the_totals(self):
        text = render_plan(a_position())
        assert "TOTALS" in text
        assert "$5,000.00" in text

    def test_it_shows_the_reasons(self):
        text = render_plan(a_position())
        assert "WHY" in text

    def test_a_plan_with_nothing_outstanding_says_so(self):
        text = render_plan(a_position())
        assert "nothing outstanding" in text


class TestTheSummary:
    """The summary across every plan."""

    def test_it_counts_the_plans(self):
        text = render_summary([a_position(), a_position()])
        assert "plans" in text
        assert "2" in text

    def test_it_totals_the_payout(self):
        text = render_summary([a_position()])
        assert "to pay" in text
        assert "$5,000.00" in text

    def test_it_totals_the_outstanding_draw(self):
        plan = CommissionPlan(
            name="Draw plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("10000"),
                repaid=D("0"),
            ),
        )
        text = render_summary([a_position(plan=plan)])
        assert "draw outstanding" in text
        assert "$5,000.00" in text

    def test_it_warns_about_a_payout_below_the_cost_of_the_time(self):
        cost = SellerCost(
            hours_per_week=D("40"),
            weeks_in_period=D("13"),
            cost_per_hour=D("50"),
        )
        text = render_summary([a_position(cost=cost)])
        assert "WARNING" in text
        assert "Ana Ruiz" in text

    def test_it_does_not_warn_when_the_plan_pays_enough(self):
        text = render_summary([a_position()])
        assert "WARNING" not in text

    def test_it_says_when_the_draw_is_carrying_the_difference(self):
        cost = SellerCost(
            hours_per_week=D("40"),
            weeks_in_period=D("13"),
            cost_per_hour=D("50"),
        )
        plan = CommissionPlan(
            name="Draw plan",
            plan_type=PlanType.FLAT,
            quota=D("100000"),
            base_rate=D("0.05"),
            guarantee=Guarantee(
                kind=GuaranteeType.SALARY_DRAW,
                amount=D("1000"),
                repaid=D("0"),
            ),
        )
        text = render_summary([a_position(plan=plan, cost=cost)])
        assert "salary-draw is carrying" in text
