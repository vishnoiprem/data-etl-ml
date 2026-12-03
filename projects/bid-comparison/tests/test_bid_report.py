"""The reports: what the buyer reads before signing."""

from datetime import date
from decimal import Decimal

from bid import PurchasePolicy, Quote, Requirement, compare
from bid.report import (
    render_comparison,
    render_recommendation,
    render_scorecard,
)

AS_OF = date(2026, 11, 30)

POLICY = PurchasePolicy(
    price_weight=50.0,
    lead_time_weight=20.0,
    payment_terms_weight=10.0,
    quality_weight=10.0,
    reliability_weight=10.0,
    sustainability_weight=0.0,
    cost_of_cash=0.10,
    target_lead_time_days=14,
    target_payment_days=30,
)

REQUIREMENT = Requirement(
    name="plasterboard",
    quantity=200,
    unit="boxes",
    needed_by=date(2026, 12, 20),
)


def quote(supplier: str = "Marchmont Contracts", price: str = "42.00", **kwargs) -> Quote:
    defaults = {
        "unit_price": Decimal(price),
        "quantity": Decimal("200"),
        "tax_included": True,
        "delivery_cost": Decimal("0"),
        "payment_days": 30,
        "lead_time_days": 10,
        "is_incumbent": False,
        "quality_score": 90.0,
        "reliability_score": 90.0,
    }
    defaults.update(kwargs)
    return Quote(supplier=supplier, **defaults)


def compare_quotes(*quotes: Quote):
    return compare(REQUIREMENT, list(quotes), policy=POLICY, as_of=AS_OF)


class TestTheRecommendation:
    def test_the_supplier_is_named(self):
        result = compare_quotes(quote("Marchmont Contracts"))
        assert "Marchmont Contracts" in render_recommendation(result)

    def test_the_money_is_shown(self):
        result = compare_quotes(quote("Marchmont Contracts", "42.00"))
        text = render_recommendation(result)
        assert "8,400.00" in text

    def test_the_saving_against_the_incumbent_is_shown(self):
        result = compare_quotes(
            quote("Current", "44.00", is_incumbent=True),
            quote("Better", "40.00"),
        )
        text = render_recommendation(result)
        assert "Better" in text
        assert "less than Current" in text

    def test_the_cheapest_price_is_shown_even_when_it_is_not_the_choice(self):
        # The buyer has to be able to see what the low price was and
        # why it was not taken.
        result = compare_quotes(
            quote("Cheap", "38.00", reliability_score=40.0, quality_score=50.0),
            quote("Solid", "42.00", reliability_score=95.0, quality_score=95.0),
        )
        text = render_recommendation(result)
        assert "Cheap" in text
        assert "not the" in text

    def test_the_reasons_the_cheapest_was_not_taken_are_given(self):
        # The reason has to name what the chosen supplier is better
        # at. The score breakdown below it also says "reliability"
        # and "quality", so this test looks for the reason itself and
        # not for the words.
        result = compare_quotes(
            quote("Cheap", "38.00", reliability_score=40.0, quality_score=50.0),
            quote("Solid", "42.00", reliability_score=95.0, quality_score=95.0),
        )
        text = render_recommendation(result)
        assert "because Solid is more reliable" in text

    def test_the_reason_names_the_recommended_supplier_before_the_pronoun(self):
        # The sentence this sits in has just named the cheapest quote,
        # so a pronoun on its own reads as the cheapest one. The
        # sentence then says the cheap quote arrives sooner and is more
        # reliable, which is the opposite of the truth.
        #
        # The supplier is named first, so the pronoun that follows
        # refers to it and not to the cheapest quote.
        result = compare_quotes(
            quote("Cheap", "38.00", lead_time_days=40,
                  reliability_score=40.0, quality_score=50.0),
            quote("Solid", "42.00", lead_time_days=5,
                  reliability_score=95.0, quality_score=95.0),
        )
        text = render_recommendation(result)
        flat = " ".join(text.split())
        assert "because Solid arrives sooner" in flat
        assert "is more reliable" in flat
        assert "has better quality" in flat
        # The cheap quote must not be given the credit.
        assert "Cheap arrives sooner" not in flat

    def test_the_incumbent_winning_says_so(self):
        result = compare_quotes(
            quote("Current", "40.00", is_incumbent=True),
            quote("Other", "44.00"),
        )
        text = render_recommendation(result)
        assert "already in use" in text

    def test_the_scores_are_shown(self):
        result = compare_quotes(quote("Marchmont Contracts"))
        text = render_recommendation(result)
        assert "out of 100" in text
        assert "lead time" in text

    def test_no_quotes_says_so(self):
        result = compare_quotes()
        assert "no quotes" in render_recommendation(result)

    def test_the_margin_against_the_runner_up_is_shown(self):
        # A buyer who is being asked to pay more has to be able to
        # see what the extra money is buying.
        result = compare_quotes(
            quote("Best", "42.00"),
            quote("Runner up", "41.00"),
        )
        text = render_recommendation(result)
        assert "points ahead of" in text
        assert "Runner up" in text

    def test_the_margin_says_what_the_extra_money_costs(self):
        # The dearer quote has to win for there to be an extra cost
        # to report, and it wins on quality and reliability.
        result = compare_quotes(
            quote("Best", "42.00", quality_score=100.0, reliability_score=100.0),
            quote("Runner up", "40.00", quality_score=50.0, reliability_score=50.0),
        )
        text = render_recommendation(result)
        # The sentence is wrapped to fit the page, so the words are
        # put back together before they are looked for.
        flat = " ".join(text.split())
        assert "400.00 more" in flat
        assert "ahead of Runner up" in flat

    def test_a_narrow_margin_says_that_it_is_narrow(self):
        # A recommendation that wins by a hair is a different thing
        # from one that wins clearly, and the buyer is entitled to
        # know which it is.
        result = compare_quotes(
            quote("Best", "42.00", quality_score=95.0, reliability_score=95.0),
            quote("Runner up", "41.00", quality_score=93.0, reliability_score=93.0),
        )
        assert "narrow margin" in render_recommendation(result)

    def test_a_clear_margin_does_not_claim_to_be_narrow(self):
        result = compare_quotes(
            quote("Best", "42.00", quality_score=100.0, reliability_score=100.0),
            quote("Runner up", "41.00", quality_score=40.0, reliability_score=40.0),
        )
        assert "narrow margin" not in render_recommendation(result)

    def test_the_things_to_check_are_shown(self):
        result = compare_quotes(
            quote("Late", "42.00", lead_time_days=40, tax_included=False)
        )
        text = render_recommendation(result)
        assert "late" in text
        assert "without tax" in text

    def test_the_payment_terms_are_shown_with_the_recommendation(self):
        # The buyer has to be able to see why the landed cost is what
        # it is, and the payment terms are part of it.
        result = compare_quotes(quote("Later", "42.00", payment_days=90))
        text = render_recommendation(result)
        flat = " ".join(text.split())
        assert "Paid in 90 days" in flat

    def test_the_score_breakdown_shows_the_payment_terms(self):
        # The terms are not a score any more, so they have to be
        # shown as money instead of leaving a hole in the breakdown.
        result = compare_quotes(quote("Later", "42.00", payment_days=90))
        text = render_recommendation(result)
        assert "payment terms" in text


class TestTheComparison:
    def test_every_quote_is_shown(self):
        result = compare_quotes(
            quote("Marchmont Contracts"),
            quote("Elm Street Glass"),
            quote("Kestrel Freight"),
        )
        text = render_comparison(result)
        assert "Marchmont Contracts" in text
        assert "Elm Street Glass" in text
        assert "Kestrel Freight" in text

    def test_the_delivery_is_in_the_unit_price(self):
        # The comparison is the whole point of the tool: the quote
        # with transport in it has to show the transport.
        result = compare_quotes(
            quote("Delivered", "42.00"),
            quote("ExWorks", "42.00", delivery_cost=Decimal("450.00")),
        )
        text = render_comparison(result)
        assert "44.25" in text

    def test_the_incumbent_is_marked(self):
        result = compare_quotes(quote("Current", "42.00", is_incumbent=True))
        text = render_comparison(result)
        assert "*" in text
        assert "currently in use" in text

    def test_the_totals_are_the_landed_costs(self):
        result = compare_quotes(quote("A", "40.00"))
        text = render_comparison(result)
        assert "8,000.00" in text

    def test_it_does_not_claim_the_payment_day_is_the_same(self):
        # The footnote used to say every figure was "paid for on the
        # same day", on the same page as a FINANCE column that is
        # non-zero exactly when the payment days differ. The claim was
        # false wherever it was most needed.
        result = compare_quotes(
            quote("Later", "42.00", payment_days=90),
            quote("Sooner", "42.00", payment_days=0),
        )
        text = render_comparison(result)
        assert "same day" not in text

    def test_the_finance_column_is_explained(self):
        # A negative figure has to mean something to the reader, so
        # the page has to say what it is.
        result = compare_quotes(
            quote("Later", "42.00", payment_days=90),
        )
        text = render_comparison(result)
        assert "FINANCE" in text
        assert "DAYS" in text
        flat = " ".join(text.split())
        assert "wants the money" in flat
        assert "LANDED is TOTAL plus FINANCE" in flat

    def test_the_payment_days_are_shown(self):
        # The reader has to be able to see which quote is asking for
        # the money when, next to the figure it is worth.
        result = compare_quotes(
            quote("Later", "42.00", payment_days=90),
            quote("Sooner", "42.00", payment_days=0),
        )
        text = render_comparison(result)
        assert "90" in text
        assert "0" in text

    def test_no_quotes_says_so(self):
        result = compare_quotes()
        assert "no quotes" in render_comparison(result)


class TestTheScorecard:
    def test_every_supplier_has_a_row(self):
        result = compare_quotes(
            quote("Marchmont Contracts"),
            quote("Elm Street Glass"),
            quote("Kestrel Freight"),
            quote("Bexley Foundry"),
        )
        text = render_scorecard(result)
        for supplier in (
            "Marchmont Contracts",
            "Elm Street Glass",
            "Kestrel Freight",
            "Bexley Foundry",
        ):
            assert supplier in text

    def test_the_weights_are_shown(self):
        result = compare_quotes(quote("A", "40.00"))
        text = render_scorecard(result)
        assert "WEIGHT" in text

    def test_the_total_score_is_shown(self):
        result = compare_quotes(quote("A", "40.00"))
        text = render_scorecard(result)
        assert "TOTAL" in text

    def test_the_scores_are_shown(self):
        result = compare_quotes(
            quote("A", "40.00", quality_score=77.0),
        )
        assert "77.0" in render_scorecard(result)

    def test_no_quotes_says_so(self):
        result = compare_quotes()
        assert "no quotes" in render_scorecard(result)


class TestThePageWidth:
    def test_no_report_is_wider_than_the_page(self):
        # Four suppliers, so the scorecard has to be laid out with one
        # row each rather than with the suppliers across the top.
        result = compare_quotes(
            quote("Marchmont Contracts", "42.00", is_incumbent=True),
            quote("Elm Street Glass", "42.00", delivery_cost=Decimal("450.00")),
            quote("Kestrel Freight", "40.50", payment_days=90, lead_time_days=28),
            quote("Bexley Foundry", "33.75", tax_included=False),
        )

        for report in (
            render_recommendation(result),
            render_comparison(result),
            render_scorecard(result),
        ):
            for line in report.splitlines():
                assert len(line) <= 78, f"line is {len(line)} wide: {line!r}"

    def test_a_long_supplier_name_does_not_break_the_page(self):
        result = compare_quotes(
            quote("Marchmont Contracts of the North West Industrial Estate", "42.00"),
            quote("Elm Street Glass", "40.00"),
        )
        for report in (
            render_recommendation(result),
            render_comparison(result),
            render_scorecard(result),
        ):
            for line in report.splitlines():
                assert len(line) <= 78, f"line is {len(line)} wide: {line!r}"
