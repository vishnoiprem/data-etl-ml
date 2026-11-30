"""The engine: putting the quotes on a common basis and choosing one."""

from datetime import date
from decimal import Decimal

import pytest

from bid import PurchasePolicy, Quote, Requirement, compare, normalise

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


class TestPuttingOnACommonBasis:
    def test_a_quote_without_tax_gets_the_tax_added(self):
        # 33.75 without tax is 40.50 with it. The buyer is comparing
        # prices that all include tax, or none of them include tax.
        result = normalise(
            quote(price="33.75", tax_included=False), REQUIREMENT, POLICY, AS_OF
        )
        assert result.unit_cost == Decimal("40.50")
        assert "quoted without tax" in result.issues

    def test_a_quote_with_tax_is_not_charged_twice(self):
        result = normalise(quote(price="40.50"), REQUIREMENT, POLICY, AS_OF)
        assert result.unit_cost == Decimal("40.50")

    def test_the_delivery_is_added_to_the_unit_price(self):
        # 450.00 of delivery over 200 boxes is 2.25 a box, and the
        # two quotes have to be comparable.
        result = normalise(
            quote(price="42.00", delivery_cost=Decimal("450.00")),
            REQUIREMENT,
            POLICY,
            AS_OF,
        )
        assert result.unit_cost == Decimal("44.25")
        assert result.total_cost == Decimal("8850.00")

    def test_a_quote_for_the_wrong_quantity_is_flagged(self):
        result = normalise(
            quote(quantity=Decimal("500")), REQUIREMENT, POLICY, AS_OF
        )
        assert any("500" in issue for issue in result.issues)

    def test_a_quote_that_arrives_too_late_is_flagged(self):
        # Twenty days late is a finding, and the buyer has to be told.
        result = normalise(
            quote(lead_time_days=40), REQUIREMENT, POLICY, AS_OF
        )
        assert any("late" in issue for issue in result.issues)

    def test_a_quote_that_arrives_in_time_is_not_flagged(self):
        result = normalise(quote(lead_time_days=10), REQUIREMENT, POLICY, AS_OF)
        assert not any("late" in issue for issue in result.issues)


class TestTheCostOfPaymentTerms:
    def test_the_target_terms_cost_nothing(self):
        result = normalise(quote(payment_days=30), REQUIREMENT, POLICY, AS_OF)
        assert result.financing_cost == Decimal("0.00")

    def test_terms_better_than_the_target_are_worth_money_to_the_buyer(self):
        # The buyer keeps the cash for longer, and the cash is worth
        # something. Ninety days is better than thirty.
        result = normalise(quote(payment_days=90), REQUIREMENT, POLICY, AS_OF)
        assert result.financing_cost > 0

    def test_terms_worse_than_the_target_cost_money(self):
        # Paying on delivery means giving the cash up straight away,
        # and the buyer cannot do anything with it.
        result = normalise(quote(payment_days=0), REQUIREMENT, POLICY, AS_OF)
        assert result.financing_cost < 0

    def test_the_financing_is_the_value_of_the_cash_for_that_time(self):
        # 42.00 a box for 200 boxes is 8,400.00, at 10% for 90 days
        # less the 30 day target, which is 60 days of interest.
        result = normalise(quote(payment_days=90), REQUIREMENT, POLICY, AS_OF)
        expected = Decimal("8400.00") * Decimal("0.10") * Decimal(60) / Decimal(365)
        assert result.financing_cost == pytest.approx(expected, abs=Decimal("0.01"))


class TestTheScores:
    def test_the_cheapest_quote_scores_a_hundred_on_price(self):
        result = compare(
            REQUIREMENT, [quote("A", "40.00"), quote("B", "44.00")],
            policy=POLICY, as_of=AS_OF,
        )
        cheapest = [q for q in result.quotes if q.supplier == "A"][0]
        assert cheapest.scores["price"] == 100.0

    def test_a_ten_percent_higher_price_comes_down_ten_points(self):
        result = compare(
            REQUIREMENT, [quote("A", "40.00"), quote("B", "44.00")],
            policy=POLICY, as_of=AS_OF,
        )
        dearer = [q for q in result.quotes if q.supplier == "B"][0]
        assert dearer.scores["price"] == pytest.approx(90.0)

    def test_no_score_goes_above_a_hundred(self):
        # A supplier cannot buy the ranking with speed or with
        # payment terms.
        result = compare(
            REQUIREMENT,
            [quote("Fast", "42.00", lead_time_days=1, payment_days=365)],
            policy=POLICY,
            as_of=AS_OF,
        )
        for score in result.quotes[0].scores.values():
            assert score <= 100.0

    def test_a_late_quote_scores_nothing_on_lead_time(self):
        result = compare(
            REQUIREMENT,
            [quote("Late", "42.00", lead_time_days=28)],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.quotes[0].scores["lead time"] == 0.0

    def test_the_total_score_is_the_weighted_average(self):
        result = compare(
            REQUIREMENT, [quote("A", "40.00")], policy=POLICY, as_of=AS_OF
        )
        scores = result.quotes[0].scores
        expected = (
            scores["price"] * 50.0
            + scores["lead time"] * 20.0
            + scores["payment terms"] * 10.0
            + scores["quality"] * 10.0
            + scores["reliability"] * 10.0
        ) / 100.0
        assert result.quotes[0].total_score == pytest.approx(expected)


class TestTheRecommendation:
    def test_the_cheapest_quote_wins_when_everything_else_is_the_same(self):
        result = compare(
            REQUIREMENT, [quote("Dear", "44.00"), quote("Cheap", "40.00")],
            policy=POLICY, as_of=AS_OF,
        )
        assert result.best.supplier == "Cheap"

    def test_a_quote_that_is_delivered_beats_one_that_is_not(self):
        # The same headline price, and one of them has 450.00 of
        # transport attached to it.
        result = compare(
            REQUIREMENT,
            [
                quote("Delivered", "42.00"),
                quote("ExWorks", "42.00", delivery_cost=Decimal("450.00")),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.best.supplier == "Delivered"
        assert result.cheapest.supplier == "Delivered"

    def test_a_quote_that_arrives_too_late_loses_to_one_that_arrives_in_time(self):
        result = compare(
            REQUIREMENT,
            [
                quote("Late", "39.00", lead_time_days=40),
                quote("OnTime", "41.00", lead_time_days=10),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.best.supplier == "OnTime"

    def test_the_weights_decide_the_answer(self):
        # The same two quotes, two different weightings, two different
        # answers. If the weights do nothing, the tool is just picking
        # the cheapest and pretending otherwise.
        quotes = [
            quote("Cheap", "38.00", reliability_score=40.0, quality_score=50.0),
            quote("Solid", "42.00", reliability_score=95.0, quality_score=95.0),
        ]
        cheap_first = PurchasePolicy(
            price_weight=90.0, lead_time_weight=5.0, payment_terms_weight=0.0,
            quality_weight=2.5, reliability_weight=2.5, sustainability_weight=0.0,
            cost_of_cash=0.10, target_lead_time_days=14, target_payment_days=30,
        )
        quality_first = PurchasePolicy(
            price_weight=40.0, lead_time_weight=10.0, payment_terms_weight=0.0,
            quality_weight=25.0, reliability_weight=25.0, sustainability_weight=0.0,
            cost_of_cash=0.10, target_lead_time_days=14, target_payment_days=30,
        )
        assert compare(REQUIREMENT, quotes, policy=cheap_first, as_of=AS_OF).best.supplier == "Cheap"
        assert compare(REQUIREMENT, quotes, policy=quality_first, as_of=AS_OF).best.supplier == "Solid"

    def test_the_cheapest_is_not_always_the_recommendation(self):
        # The point of the tool. The lowest landed cost loses.
        result = compare(
            REQUIREMENT,
            [
                quote("Cheap", "38.00", reliability_score=40.0, quality_score=50.0),
                quote("Solid", "42.00", reliability_score=95.0, quality_score=95.0),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.best.supplier == "Solid"
        assert result.cheapest.supplier == "Cheap"

    def test_the_incumbent_is_not_penalised_for_being_the_incumbent(self):
        # The same quote scored the same whether it is the supplier
        # in use or not.
        incumbent = compare(
            REQUIREMENT, [quote("A", "42.00", is_incumbent=True)],
            policy=POLICY, as_of=AS_OF,
        )
        challenger = compare(
            REQUIREMENT, [quote("A", "42.00", is_incumbent=False)],
            policy=POLICY, as_of=AS_OF,
        )
        assert incumbent.quotes[0].total_score == challenger.quotes[0].total_score

    def test_asking_who_the_incumbent_is_does_not_change_the_ranking(self):
        # A getter that changes the score it returns is a getter with
        # a side effect, and the side effect lands wherever the
        # getter is called from. The report asks who the incumbent is
        # in order to work out the saving, and that must not move the
        # recommendation.
        result = compare(
            REQUIREMENT,
            [
                quote("Current", "42.00", is_incumbent=True),
                quote("Other", "43.00"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        before = [q.supplier for q in result.ranked]
        before_score = result.quotes[0].total_score

        assert result.incumbent is not None
        assert result.saving >= 0

        after = [q.supplier for q in result.ranked]
        assert before == after
        assert result.quotes[0].total_score == before_score

    def test_the_saving_is_against_the_incumbent(self):
        result = compare(
            REQUIREMENT,
            [
                quote("Current", "44.00", is_incumbent=True),
                quote("Better", "40.00"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.best.supplier == "Better"
        assert result.saving > 0

    def test_the_saving_is_nothing_when_the_incumbent_wins(self):
        result = compare(
            REQUIREMENT,
            [
                quote("Current", "40.00", is_incumbent=True),
                quote("Other", "44.00"),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.best.supplier == "Current"
        assert result.saving == 0

    def test_the_ranking_is_by_score_and_not_by_price(self):
        result = compare(
            REQUIREMENT,
            [
                quote("Cheap", "38.00", reliability_score=40.0, quality_score=50.0),
                quote("Solid", "42.00", reliability_score=95.0, quality_score=95.0),
            ],
            policy=POLICY,
            as_of=AS_OF,
        )
        assert result.ranked[0].supplier == "Solid"


class TestEmpty:
    def test_no_quotes_gives_no_recommendation(self):
        result = compare(REQUIREMENT, [], policy=POLICY, as_of=AS_OF)
        assert result.best is None
        assert result.cheapest is None
        assert result.saving == 0
