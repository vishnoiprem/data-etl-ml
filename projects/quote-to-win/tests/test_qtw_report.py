"""The report: what the seller actually sees.

A number that is right in the model and unreadable in the output is
still a failure, so these tests assert on the strings the seller
reads rather than on the objects behind them.

The fixtures are the same shape as the engine's: one rule broken at a
time. Where the report has to show two different margins, the fixture
carries a risk allowance so the two differ and the test is looking at
the right one.
"""

from __future__ import annotations

from decimal import Decimal

from quote_to_win import (
    ClientSegment,
    CostBasis,
    LineItem,
    PricingPolicy,
    Quote,
    judge_all,
    judge_quote,
)
from quote_to_win.report import (
    render_quote_decision,
    render_quote_list,
    render_summary,
)


def a_line(**kwargs) -> LineItem:
    """A plain line of work: 10 hours, priced and costed."""
    defaults = {
        "name": "Build",
        "price": Decimal("1000"),
        "cost": Decimal("0"),
        "hours": Decimal("10"),
        "hourly_cost": Decimal("50"),
    }
    defaults.update(kwargs)
    return LineItem(**defaults)


def a_quote(**kwargs) -> Quote:
    """A quote that is accepted, with a risk allowance on it.

    The overrun risk is there on purpose: the report shows the margin
    before the risk and the margin after it, and a fixture with no
    risk cannot tell the two apart. The price is set so the margin
    lands above the target, so the default verdict is an accept.
    """
    defaults = {
        "reference": "Q-1",
        "client": "Acme",
        "quoted_price": Decimal("2500"),
        "segment": ClientSegment.MID_MARKET,
        "win_probability": Decimal("0.70"),
        "estimated_client_budget": Decimal("3000"),
        "line_items": (a_line(price=Decimal("2500"), overrun_risk=Decimal("0.20")),),
    }
    defaults.update(kwargs)
    return Quote(**defaults)


def a_basis() -> CostBasis:
    """A plain cost basis."""
    return CostBasis(
        default_hourly_cost=Decimal("50"),
        overhead_multiplier=Decimal("1.35"),
        contingency_rate=Decimal("0.10"),
    )


def a_policy(**kwargs) -> PricingPolicy:
    """The seller's rules."""
    defaults = {
        "target_margin": Decimal("0.35"),
        "floor_margin": Decimal("0.15"),
        "max_discount": Decimal("0.15"),
        "change_request_allowance": Decimal("0.05"),
        "sunk_cost_share": Decimal("0.30"),
        "minimum_win_probability": Decimal("0.20"),
        "counter_aggression": Decimal("0.35"),
    }
    defaults.update(kwargs)
    return PricingPolicy(**defaults)


class TestTheQuoteList:
    def test_it_names_the_columns(self):
        text = render_quote_list([judge_quote(a_quote(), a_basis(), a_policy())])
        assert "client" in text
        assert "quoted" in text
        assert "floor" in text
        assert "decision" in text

    def test_it_shows_the_client_and_the_decision(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        text = render_quote_list([verdict])
        assert "Acme" in text
        assert verdict.decision in text

    def test_it_explains_what_the_floor_column_is(self):
        # A column headed "floor" with nothing under it is a number
        # the seller has to guess the meaning of.
        text = render_quote_list([judge_quote(a_quote(), a_basis(), a_policy())])
        assert "floor is the lowest price" in text

    def test_it_explains_what_the_margin_column_is(self):
        text = render_quote_list([judge_quote(a_quote(), a_basis(), a_policy())])
        assert "margin is what the deal leaves" in text

    def test_the_quotes_that_need_a_decision_come_first(self):
        good = a_quote(reference="Q-1", client="Alpha")
        bad = a_quote(reference="Q-2", client="Beta", win_probability=Decimal("0.05"))
        verdicts = judge_all([good, bad], a_basis(), a_policy())
        text = render_quote_list(verdicts)
        assert text.index("Beta") < text.index("Alpha")

    def test_the_margin_column_shows_the_margin_after_the_risk(self):
        # The list and the detail page have to agree on the margin.
        # The one in the list is the one the seller scans down a
        # column of, so it has to be the margin the business really
        # keeps -- the paper margin before the risk would make a thin
        # deal look healthy.
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        text = render_quote_list([verdict])
        assert f"{verdict.margin_rate * 100:.1f}%" in text
        assert f"{verdict.cost.margin_at_quoted_price * 100:.1f}%" not in text

    def test_the_floor_column_shows_the_floor_price(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        text = render_quote_list([verdict])
        assert f"${verdict.floor_price:,.2f}" in text


class TestTheQuoteDecision:
    def test_it_leads_with_the_client_and_the_reference(self):
        text = render_quote_decision(judge_quote(a_quote(), a_basis(), a_policy()))
        assert text.startswith("DECISION: Acme (Q-1)")

    def test_it_states_the_decision(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        text = render_quote_decision(verdict)
        assert f"decision          {verdict.decision}" in text

    def test_it_shows_the_quoted_price_and_the_floor_price(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        text = render_quote_decision(verdict)
        assert "quoted price" in text
        assert "floor price" in text

    def test_it_shows_the_cost_of_the_work(self):
        text = render_quote_decision(judge_quote(a_quote(), a_basis(), a_policy()))
        assert "COST" in text
        assert "direct" in text
        assert "overhead" in text
        assert "total cost" in text

    def test_it_shows_the_margin_before_the_risk_and_after_it(self):
        # The two margins are the whole point, so both have to be on
        # the page, and they have to be labelled differently.
        text = render_quote_decision(judge_quote(a_quote(), a_basis(), a_policy()))
        assert "before the risk" in text
        assert "after the risk" in text

    def test_the_margin_shown_is_the_one_after_the_risk(self):
        # The margin column in the list and the margin in the detail
        # have to be the same figure. A report that shows the paper
        # margin in one place and the real margin in another is worse
        # than one that shows only one of them.
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        text = render_quote_decision(verdict)
        assert f"after the risk    {verdict.margin_rate * 100:.1f}%" in text

    def test_it_shows_the_counter_price_when_there_is_a_counter(self):
        line = a_line(price=Decimal("1700"), hours=Decimal("10"))
        quote = a_quote(quoted_price=Decimal("1700"), line_items=(line,))
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "counter"
        text = render_quote_decision(verdict)
        assert "counter at" in text

    def test_it_does_not_show_a_counter_on_a_walk_away(self):
        # A counter on a refused quote is a refusal with extra steps.
        quote = a_quote(win_probability=Decimal("0.05"))
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "walk away"
        text = render_quote_decision(verdict)
        assert "counter at" not in text

    def test_it_shows_the_client_budget(self):
        text = render_quote_decision(judge_quote(a_quote(), a_basis(), a_policy()))
        assert "client budget" in text

    def test_it_shows_the_expected_value(self):
        text = render_quote_decision(judge_quote(a_quote(), a_basis(), a_policy()))
        assert "expected value" in text

    def test_it_lists_the_reasons(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        text = render_quote_decision(verdict)
        assert "WHY" in text
        for reason in verdict.reasons:
            assert reason in text

    def test_the_money_has_the_sign_inside_the_dollar(self):
        # "-$50" reads as negative money. "$-50" reads as a typo.
        quote = a_quote(
            quoted_price=Decimal("900"),
            line_items=(a_line(price=Decimal("900"), hours=Decimal("20")),),
        )
        text = render_quote_decision(judge_quote(quote, a_basis(), a_policy()))
        assert "$-" not in text

    def test_a_negative_amount_is_written_with_the_sign_inside(self):
        quote = a_quote(
            quoted_price=Decimal("900"),
            line_items=(a_line(price=Decimal("900"), hours=Decimal("20")),),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        text = render_quote_decision(verdict)
        if verdict.margin_amount < 0:
            assert "-$" in text
        else:
            assert "-$" not in text


class TestTheSummary:
    def test_it_counts_the_decisions(self):
        verdicts = judge_all([a_quote()], a_basis(), a_policy())
        text = render_summary(verdicts)
        assert "quotes reviewed    1" in text
        assert "accept             1" in text

    def test_it_counts_the_refusals(self):
        good = a_quote(reference="Q-1", client="Alpha")
        bad = a_quote(reference="Q-2", client="Beta", win_probability=Decimal("0.05"))
        verdicts = judge_all([good, bad], a_basis(), a_policy())
        text = render_summary(verdicts)
        assert "walk away          1" in text

    def test_it_warns_loudly_about_the_walk_aways(self):
        # The warning goes last and it goes loudly. A quote that has
        # to be walked away from is the most important line on the
        # page, and a seller reading only the list would never know.
        bad = a_quote(reference="Q-2", client="Beta", win_probability=Decimal("0.05"))
        verdicts = judge_all([bad], a_basis(), a_policy())
        text = render_summary(verdicts)
        assert "WARNING" in text
        assert "Beta" in text

    def test_the_warning_says_why_and_not_just_the_numbers(self):
        # A quote refused for the discount, with a price above the
        # floor, has to be refused for the discount. A warning that
        # cites only the floor tells the reader nothing about why the
        # quote is on the list at all.
        quote = a_quote(
            reference="Q-2",
            client="Beta",
            quoted_price=Decimal("1600"),
            previous_quote_price=Decimal("2000"),
            line_items=(a_line(price=Decimal("1600"), hours=Decimal("10")),),
        )
        verdicts = judge_all([quote], a_basis(), a_policy())
        assert verdicts[0].refusal_reason.startswith("the discount")
        text = render_summary(verdicts)
        assert "discount" in text

    def test_there_is_no_warning_when_everything_is_fine(self):
        verdicts = judge_all([a_quote()], a_basis(), a_policy())
        text = render_summary(verdicts)
        assert "WARNING" not in text

    def test_it_shows_the_value_on_the_table(self):
        verdicts = judge_all([a_quote()], a_basis(), a_policy())
        text = render_summary(verdicts)
        assert "value on the table" in text
