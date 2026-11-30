"""The engine: how they are performing, and what it is costing."""

from datetime import date
from decimal import Decimal

from suppliers import (
    DeliveryRecord,
    ScorecardPolicy,
    SupplierRecord,
    book,
    score,
)

POLICY = ScorecardPolicy(
    target_score=80.0,
    critical_score=60.0,
    late_grace_days=1,
    minimum_spend=Decimal("10000.00"),
    minimum_deliveries=3,
    cost_of_delay=Decimal("0.005"),
    replace_below=50.0,
)


def delivery(
    value: str = "10000.00",
    promised: date = date(2026, 5, 1),
    delivered: date = date(2026, 5, 1),
    correct: bool = True,
) -> DeliveryRecord:
    return DeliveryRecord(
        reference="DN-1",
        description="something",
        value=Decimal(value),
        promised_on=promised,
        delivered_on=delivered,
        correct=correct,
    )


def supplier(**kwargs) -> SupplierRecord:
    defaults = {
        "name": "Marchmont Contracts",
        "category": "delivery and haulage",
        "annual_spend": Decimal("50000.00"),
        "market_price": None,
        "responsiveness_score": 90.0,
        "critical": False,
        "deliveries": (
            delivery(),
            delivery(),
            delivery(),
        ),
    }
    defaults.update(kwargs)
    return SupplierRecord(**defaults)


class TestDelivery:
    def test_an_order_on_time_scores_full_marks(self):
        card = score(supplier(), POLICY)
        assert card.delivery == 100.0

    def test_an_order_a_day_late_is_still_on_time(self):
        # The grace period. A day late is not a failure.
        card = score(
            supplier(
                deliveries=(
                    delivery(delivered=date(2026, 5, 2)),
                    delivery(),
                    delivery(),
                )
            ),
            POLICY,
        )
        assert card.delivery == 100.0

    def test_an_order_later_than_the_grace_period_scores_less(self):
        card = score(
            supplier(
                deliveries=(
                    delivery(delivered=date(2026, 5, 6)),
                    delivery(),
                    delivery(),
                )
            ),
            POLICY,
        )
        assert card.delivery < 100.0

    def test_the_later_it_is_the_worse_the_score(self):
        slight = score(
            supplier(deliveries=(delivery(delivered=date(2026, 5, 6)),) * 3), POLICY
        )
        serious = score(
            supplier(deliveries=(delivery(delivered=date(2026, 5, 20)),) * 3), POLICY
        )
        assert serious.delivery < slight.delivery

    def test_an_early_delivery_scores_full_marks(self):
        card = score(
            supplier(
                deliveries=(
                    delivery(delivered=date(2026, 4, 25)),
                    delivery(),
                    delivery(),
                )
            ),
            POLICY,
        )
        assert card.delivery == 100.0

    def test_arriving_early_is_never_a_failure(self):
        # An order that arrived six days early must not be marked down.
        # It is a good order, and the scale has nothing above 100.
        card = score(
            supplier(
                deliveries=(
                    delivery(delivered=date(2026, 4, 25)),
                    delivery(),
                    delivery(),
                )
            ),
            POLICY,
        )
        assert card.delivery == 100.0
        assert card.overall <= 100.0

    def test_the_score_is_the_average_across_the_orders(self):
        card = score(
            supplier(
                deliveries=(
                    delivery(),
                    delivery(),
                    delivery(delivered=date(2026, 5, 21)),
                )
            ),
            POLICY,
        )
        # Two perfect, one scoring nothing.
        assert card.delivery == round((100.0 + 100.0 + 0.0) / 3, 1)

    def test_a_supplier_with_no_orders_scores_nothing_on_delivery(self):
        card = score(supplier(deliveries=()), POLICY)
        assert card.delivery == 0.0


class TestQuality:
    def test_a_supplier_that_always_gets_it_right_scores_full_marks(self):
        card = score(supplier(), POLICY)
        assert card.quality == 100.0

    def test_one_wrong_order_out_of_four(self):
        card = score(
            supplier(
                deliveries=(
                    delivery(),
                    delivery(),
                    delivery(),
                    delivery(correct=False),
                )
            ),
            POLICY,
        )
        assert card.quality == 75.0

    def test_a_supplier_with_no_orders_scores_nothing_on_quality(self):
        card = score(supplier(deliveries=()), POLICY)
        assert card.quality == 0.0


class TestPrice:
    def test_a_supplier_at_the_market_price_scores_full_marks(self):
        card = score(
            supplier(annual_spend=Decimal("50000.00"), market_price=Decimal("50000.00")),
            POLICY,
        )
        assert card.price == 100.0

    def test_a_supplier_below_the_market_price_scores_full_marks(self):
        card = score(
            supplier(annual_spend=Decimal("40000.00"), market_price=Decimal("50000.00")),
            POLICY,
        )
        assert card.price == 100.0

    def test_a_supplier_above_the_market_price_scores_less(self):
        card = score(
            supplier(annual_spend=Decimal("55000.00"), market_price=Decimal("50000.00")),
            POLICY,
        )
        assert card.price < 100.0

    def test_a_supplier_with_no_market_price_scores_full_marks(self):
        # The price is not known to be wrong, and a score that
        # punished the buyer for not knowing would be noise.
        card = score(supplier(market_price=None), POLICY)
        assert card.price == 100.0


class TestWhatItIsCosting:
    def test_an_order_on_time_costs_nothing(self):
        card = score(supplier(), POLICY)
        assert card.delay_cost == Decimal("0")

    def test_the_cost_of_being_late_is_the_order_times_the_rate_times_the_days(self):
        card = score(
            supplier(
                deliveries=(
                    delivery(value="10000.00", delivered=date(2026, 5, 6)),
                    delivery(),
                    delivery(),
                )
            ),
            POLICY,
        )
        # Five days late, less the one day grace, so four days of
        # delay at 0.5% a day on 10,000.
        assert card.delay_cost == Decimal("200.00")

    def test_the_grace_period_costs_nothing(self):
        card = score(
            supplier(
                deliveries=(
                    delivery(value="10000.00", delivered=date(2026, 5, 2)),
                    delivery(),
                    delivery(),
                )
            ),
            POLICY,
        )
        assert card.delay_cost == Decimal("0")

    def test_the_wrong_goods_cost_the_order_again(self):
        card = score(
            supplier(
                deliveries=(
                    delivery(value="10000.00", correct=False),
                    delivery(),
                    delivery(),
                )
            ),
            POLICY,
        )
        assert card.defect_cost == Decimal("10000.00")

    def test_the_price_gap_is_what_is_paid_over_the_market(self):
        card = score(
            supplier(annual_spend=Decimal("55000.00"), market_price=Decimal("50000.00")),
            POLICY,
        )
        assert card.price_gap == Decimal("5000.00")

    def test_a_supplier_below_the_market_has_no_price_gap(self):
        card = score(
            supplier(annual_spend=Decimal("40000.00"), market_price=Decimal("50000.00")),
            POLICY,
        )
        assert card.price_gap == Decimal("0")

    def test_the_price_gap_is_not_a_failure_cost(self):
        # A supplier who is expensive is not one who is failing. The
        # two are reported apart, so the failures are not buried under
        # the price.
        card = score(
            supplier(annual_spend=Decimal("55000.00"), market_price=Decimal("50000.00")),
            POLICY,
        )
        assert card.price_gap == Decimal("5000.00")
        assert card.total_cost == Decimal("0")

    def test_the_total_cost_is_the_failures_and_not_the_price(self):
        card = score(
            supplier(
                annual_spend=Decimal("55000.00"),
                market_price=Decimal("50000.00"),
                deliveries=(
                    delivery(value="10000.00", correct=False),
                    delivery(),
                    delivery(),
                ),
            ),
            POLICY,
        )
        assert card.total_cost == Decimal("10000.00")
        assert card.price_gap == Decimal("5000.00")


class TestTheVerdict:
    def test_a_good_supplier_is_kept(self):
        card = score(supplier(), POLICY)
        assert card.verdict == "keep"

    def test_a_supplier_with_no_history_is_not_judged(self):
        card = score(supplier(deliveries=()), POLICY)
        assert card.verdict == "not enough history"

    def test_a_supplier_with_too_little_history_is_not_judged(self):
        card = score(supplier(deliveries=(delivery(),)), POLICY)
        assert card.verdict == "not enough history"

    def test_a_supplier_the_business_depends_on_is_managed_not_replaced(self):
        card = score(
            supplier(
                critical=True,
                deliveries=(delivery(delivered=date(2026, 5, 20)),) * 3,
            ),
            POLICY,
        )
        assert card.verdict == "manage"

    def test_a_very_bad_supplier_is_replaced(self):
        card = score(
            supplier(
                deliveries=(delivery(delivered=date(2026, 6, 30)),) * 3,
                responsiveness_score=10.0,
            ),
            POLICY,
        )
        assert card.verdict == "replace"

    def test_a_supplier_with_one_bad_part_is_reviewed_even_with_a_good_average(self):
        # Excellent on three things, a bit late every time. The
        # average is good and the delivery is not, and the average
        # must not hide it.
        card = score(
            supplier(
                annual_spend=Decimal("50000.00"),
                market_price=Decimal("50000.00"),
                responsiveness_score=95.0,
                deliveries=(delivery(delivered=date(2026, 5, 5)),) * 3,
            ),
            POLICY,
        )
        assert card.delivery < 80.0
        assert card.overall > 80.0
        assert card.verdict == "review"

    def test_the_weakest_part_is_found(self):
        card = score(
            supplier(
                annual_spend=Decimal("50000.00"),
                market_price=Decimal("50000.00"),
                responsiveness_score=30.0,
                deliveries=(delivery(),) * 3,
            ),
            POLICY,
        )
        assert card.weakest == ("responsiveness", 30.0)


class TestTheReasons:
    def test_the_late_orders_are_counted(self):
        card = score(
            supplier(
                deliveries=(
                    delivery(delivered=date(2026, 5, 10)),
                    delivery(),
                    delivery(),
                )
            ),
            POLICY,
        )
        assert any("1 of 3 orders arrived late" in r for r in card.reasons)

    def test_one_order_is_said_as_one_order(self):
        # A supplier with a single order on record. The plural has to
        # follow the count, not the default.
        card = score(
            supplier(
                deliveries=(delivery(delivered=date(2026, 5, 10)),),
            ),
            POLICY,
        )
        assert any("1 of 1 order arrived late" in r for r in card.reasons)
        assert not any("1 orders" in r for r in card.reasons)

    def test_one_wrong_order_is_said_as_was_not_were(self):
        card = score(
            supplier(
                deliveries=(
                    delivery(correct=False),
                    delivery(),
                    delivery(),
                )
            ),
            POLICY,
        )
        assert any("1 of 3 orders was wrong" in r for r in card.reasons)

    def test_the_price_gap_is_given(self):
        card = score(
            supplier(annual_spend=Decimal("55000.00"), market_price=Decimal("50000.00")),
            POLICY,
        )
        assert any("more than the market price" in r for r in card.reasons)

    def test_a_critical_supplier_is_said_to_be_depended_on(self):
        card = score(supplier(critical=True), POLICY)
        assert any("depends on this supplier" in r for r in card.reasons)

    def test_a_good_supplier_has_nothing_to_raise(self):
        card = score(supplier(), POLICY)
        assert card.reasons == ["nothing to raise"]


class TestTheWholeBook:
    def test_the_book_holds_every_supplier(self):
        the_book = book([supplier(name="A"), supplier(name="B")], POLICY)
        assert len(the_book.scores) == 2

    def test_the_total_spend_is_the_sum(self):
        the_book = book(
            [supplier(name="A", annual_spend=Decimal("10000.00")),
             supplier(name="B", annual_spend=Decimal("20000.00"))],
            POLICY,
        )
        assert the_book.total_spend == Decimal("30000.00")

    def test_the_failure_cost_does_not_include_the_price_gap(self):
        the_book = book(
            [supplier(
                name="A",
                annual_spend=Decimal("55000.00"),
                market_price=Decimal("50000.00"),
            )],
            POLICY,
        )
        assert the_book.total_cost_of_poor_performance == Decimal("0")
        assert the_book.total_price_gap == Decimal("5000.00")

    def test_the_book_is_ranked_by_what_the_failures_are_costing(self):
        the_book = book(
            [
                supplier(
                    name="Expensive",
                    annual_spend=Decimal("50000.00"),
                    market_price=Decimal("10000.00"),
                ),
                supplier(
                    name="Broken",
                    annual_spend=Decimal("50000.00"),
                    deliveries=(
                        delivery(value="10000.00", delivered=date(2026, 5, 11)),
                        delivery(),
                        delivery(),
                    ),
                ),
            ],
            POLICY,
        )
        # The expensive one is not first, because being expensive is
        # not a failure.
        assert the_book.ranked_by_cost[0].supplier == "Broken"

    def test_a_supplier_with_a_bad_part_is_underperforming(self):
        the_book = book(
            [
                supplier(
                    name="Bad",
                    annual_spend=Decimal("50000.00"),
                    market_price=Decimal("50000.00"),
                    responsiveness_score=30.0,
                )
            ],
            POLICY,
        )
        assert [s.supplier for s in the_book.underperforming] == ["Bad"]

    def test_an_empty_book_is_not_a_problem(self):
        the_book = book([], POLICY)
        assert the_book.scores == []
        assert the_book.total_spend == Decimal("0")
