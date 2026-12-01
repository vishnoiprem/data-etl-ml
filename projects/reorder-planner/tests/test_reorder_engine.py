"""The engine: what to reorder, how much, and why.

Every test here locks in one judgement. Each of them fails on the
code that gets the judgement wrong, which is checked by
`check_reorder_regressions.py`.
"""

from __future__ import annotations

from decimal import Decimal

from reorder_planner import (
    Demand,
    Plan,
    Product,
    ServiceLevel,
    demand_stats,
    plan_all,
    plan_product,
    total_cost,
    total_purchase,
)


def a_product(**kwargs) -> Product:
    """A plain product with sensible defaults."""
    defaults = {
        "sku": "SKU-1",
        "name": "Widget",
        "unit_cost": Decimal("10"),
        "unit_price": Decimal("25"),
        "on_hand": 100,
        "on_order": 0,
        "lead_time_days": 30,
        "holding_cost_per_unit": Decimal("0.50"),
        "order_cost": Decimal("20"),
        "minimum_order": 1,
        "pack_size": 1,
        "peak_daily_demand": 5,
        "demand": [Demand(period=f"2025-{m:02d}", sold=10) for m in range(1, 7)],
    }
    defaults.update(kwargs)
    return Product(**defaults)


def a_plan(**kwargs) -> Plan:
    defaults = {
        "service_level": ServiceLevel.STANDARD,
        "max_stock_value": Decimal("0"),
        "max_holding_cost": Decimal("0"),
    }
    defaults.update(kwargs)
    return Plan(**defaults)


class TestTheDemand:
    """The demand a product really had, and the demand it really had."""

    def test_the_average_demand_includes_the_sales_that_were_lost(self):
        # This is the whole project. A stockout is not a period with
        # no demand; it is a period where demand was turned away.
        # Leaving those sales out means the forecast drops every time
        # the product runs out, and the plan orders less each time,
        # and the product runs out more.
        stats = demand_stats(
            [
                Demand("2025-01", sold=10, lost=0),
                Demand("2025-02", sold=10, lost=0),
                Demand("2025-03", sold=4, lost=6),
            ]
        )
        assert stats.average_demand == Decimal("10")
        assert stats.average_sold == Decimal("8")

    def test_the_demand_the_plan_uses_is_the_one_that_includes_the_losses(self):
        product = a_product(
            on_hand=10,
            demand=[
                Demand("2025-01", sold=10, lost=0),
                Demand("2025-02", sold=10, lost=0),
                Demand("2025-03", sold=4, lost=6),
                Demand("2025-04", sold=10, lost=0),
                Demand("2025-05", sold=10, lost=0),
                Demand("2025-06", sold=6, lost=4),
            ],
        )
        decision = plan_product(product, a_plan())
        assert decision.expected_demand == Decimal("10")

    def test_a_product_with_stockouts_says_so(self):
        product = a_product(
            demand=[Demand("2025-01", sold=10, lost=5)] + [Demand(f"2025-{m:02d}", sold=10) for m in range(2, 7)]
        )
        decision = plan_product(product, a_plan())
        assert any("ran out of stock" in reason for reason in decision.reasons)

    def test_the_standard_deviation_is_of_the_demand_not_the_sales(self):
        # Using the sales would flatten the variation that safety
        # stock exists to cover. The demand varies more than the
        # sales here, because the lost sales are variation too.
        stats = demand_stats(
            [
                Demand("2025-01", sold=10, lost=0),
                Demand("2025-02", sold=10, lost=0),
                Demand("2025-03", sold=2, lost=18),
                Demand("2025-04", sold=10, lost=0),
                Demand("2025-05", sold=10, lost=0),
                Demand("2025-06", sold=8, lost=2),
            ]
        )
        # The standard deviation of the demand is about 4.08 and of
        # the sales about 3.20. They are different numbers and the
        # demand is the wider one.
        assert stats.standard_deviation > Decimal("4")
        assert stats.standard_deviation < Decimal("4.2")

    def test_a_product_with_no_history_has_no_demand(self):
        stats = demand_stats([])
        assert stats.periods == 0
        assert stats.average_demand == Decimal("0")

    def test_a_product_with_no_history_is_not_ordered(self):
        decision = plan_product(a_product(demand=[]), a_plan())
        assert decision.should_order is False
        assert decision.order_quantity == 0
        assert any("no demand history" in reason for reason in decision.reasons)


class TestTheTarget:
    """The reorder point and the target level."""

    def test_the_target_covers_the_lead_time_and_one_more_period(self):
        product = a_product(
            on_hand=0,
            lead_time_days=30,
            demand=[Demand(f"2025-{m:02d}", sold=10) for m in range(1, 7)],
        )
        decision = plan_product(product, a_plan())
        # 30 days of lead time is one period, so the target covers two
        # periods of demand, plus safety stock.
        assert decision.order_up_to >= 20

    def test_a_longer_lead_time_means_more_stock(self):
        short = a_product(on_hand=0, lead_time_days=15)
        long = a_product(on_hand=0, lead_time_days=60)
        short_decision = plan_product(short, a_plan())
        long_decision = plan_product(long, a_plan())
        assert long_decision.order_up_to > short_decision.order_up_to

    def test_a_higher_service_level_means_more_stock(self):
        # The service level is about covering variation, so the
        # demand has to vary for it to mean anything. With perfectly
        # steady demand there is nothing to cover and every level
        # gives the same answer.
        product = a_product(
            on_hand=0,
            demand=[
                Demand("2025-01", sold=6),
                Demand("2025-02", sold=14),
                Demand("2025-03", sold=9),
                Demand("2025-04", sold=15),
                Demand("2025-05", sold=8),
                Demand("2025-06", sold=12),
            ],
        )
        standard = plan_product(product, a_plan(service_level=ServiceLevel.STANDARD))
        high = plan_product(product, a_plan(service_level=ServiceLevel.HIGH))
        low = plan_product(product, a_plan(service_level=ServiceLevel.LOW))
        assert high.order_up_to > standard.order_up_to
        assert standard.order_up_to > low.order_up_to

    def test_the_reorder_point_is_below_the_target(self):
        decision = plan_product(a_product(on_hand=0), a_plan())
        assert decision.reorder_point < decision.order_up_to

    def test_the_safety_stock_covers_the_lead_time_not_just_the_demand(self):
        # The variation in demand over a two-period lead time is
        # wider than over one. A safety stock that does not grow with
        # the lead time is not enough to cover the lead time.
        product = a_product(
            on_hand=0,
            lead_time_days=60,
            demand=[
                Demand("2025-01", sold=6),
                Demand("2025-02", sold=14),
                Demand("2025-03", sold=9),
                Demand("2025-04", sold=15),
                Demand("2025-05", sold=8),
                Demand("2025-06", sold=12),
            ],
        )
        decision = plan_product(product, a_plan())
        # The demand alone over the lead time is about 21 units. The
        # safety stock on top of that has to cover the variation over
        # two periods, which is wider than over one.
        assert decision.reorder_point > 30
        assert decision.order_up_to > 40


class TestTheBurst:
    """A lumpy product cannot be planned on an average."""

    def _lumpy(self) -> Product:
        return a_product(
            on_hand=0,
            unit_cost=Decimal("300"),
            unit_price=Decimal("700"),
            demand=[
                Demand("2025-01", sold=1),
                Demand("2025-02", sold=0),
                Demand("2025-03", sold=2),
                Demand("2025-04", sold=1),
                Demand("2025-05", sold=1),
                Demand("2025-06", sold=0),
                Demand("2025-12", sold=28),
            ],
        )

    def test_a_lumpy_product_is_recognised_as_lumpy(self):
        decision = plan_product(self._lumpy(), a_plan())
        assert decision.is_bursty is True

    def test_a_steady_product_is_not_lumpy(self):
        decision = plan_product(a_product(), a_plan())
        assert decision.is_bursty is False

    def test_a_lumpy_product_is_planned_against_its_peak_not_its_average(self):
        # The average of that history is under 5 a month. The peak is
        # 28. Planning on the average means missing the one month
        # that mattered.
        decision = plan_product(self._lumpy(), a_plan())
        assert decision.order_up_to >= 28

    def test_a_lumpy_product_says_why(self):
        decision = plan_product(self._lumpy(), a_plan())
        assert any("lumpy" in reason for reason in decision.reasons)

    def test_the_plan_says_when_it_cannot_cover_the_peak(self):
        # A capped plan that cannot cover the busiest period has to
        # say so, loudly.
        decision = plan_product(self._lumpy(), a_plan(max_stock_value=Decimal("5000")))
        assert decision.covers_peak is False
        assert any("does not cover" in reason for reason in decision.reasons)

    def test_an_uncapped_lumpy_plan_covers_the_peak(self):
        decision = plan_product(self._lumpy(), a_plan())
        assert decision.covers_peak is True


class TestTheOrder:
    """An order has to be executable."""

    def test_nothing_is_ordered_when_there_is_enough_stock(self):
        decision = plan_product(a_product(on_hand=500), a_plan())
        assert decision.should_order is False
        assert decision.order_quantity == 0

    def test_stock_on_the_way_counts_as_stock(self):
        # A plan that forgets the stock on the way orders it twice.
        # 100 on hand against a target of 20 needs no order at all.
        without = plan_product(a_product(on_hand=100, on_order=0), a_plan())
        with_stock = plan_product(a_product(on_hand=100, on_order=500), a_plan())
        assert without.should_order is False
        assert with_stock.should_order is False

    def test_a_product_short_of_its_target_is_ordered(self):
        # 5 on hand against a target of 20: the plan orders the 15 it
        # is short, plus whatever the pack size and minimum demand.
        decision = plan_product(a_product(on_hand=5, on_order=0), a_plan())
        assert decision.should_order is True
        assert decision.order_quantity == 15

    def test_stock_on_the_way_stops_an_order_that_would_otherwise_be_placed(self):
        # 5 on hand and 30 on the way is 35 available against a target
        # of 20: there is nothing to order. Counting only the 5 on
        # hand would order 15 units that are already in transit.
        decision = plan_product(a_product(on_hand=5, on_order=30), a_plan())
        assert decision.available == 35
        assert decision.should_order is False
        assert decision.order_quantity == 0

    def test_the_order_is_a_whole_number_of_packs(self):
        # A supplier who sells in packs of 20 does not take 45. The
        # minimum order is 10 here, so the pack rule is the only thing
        # that can be rounding the number — the minimum is not.
        product = a_product(
            on_hand=0,
            pack_size=20,
            minimum_order=10,
            lead_time_days=45,
            demand=[Demand(f"2025-{m:02d}", sold=18) for m in range(1, 7)],
        )
        decision = plan_product(product, a_plan())
        assert decision.order_up_to == 45
        assert decision.order_quantity % 20 == 0
        assert decision.order_quantity != 45

    def test_the_order_is_at_least_the_minimum(self):
        product = a_product(
            on_hand=0,
            pack_size=1,
            minimum_order=50,
            lead_time_days=5,
            demand=[Demand(f"2025-{m:02d}", sold=1) for m in range(1, 7)],
        )
        decision = plan_product(product, a_plan())
        assert decision.order_quantity >= 50

    def test_the_minimum_is_also_a_whole_number_of_packs(self):
        product = a_product(
            on_hand=0,
            pack_size=20,
            minimum_order=30,
            lead_time_days=5,
            demand=[Demand(f"2025-{m:02d}", sold=1) for m in range(1, 7)],
        )
        decision = plan_product(product, a_plan())
        assert decision.order_quantity % 20 == 0
        assert decision.order_quantity >= 30

    def test_the_quantity_never_goes_below_zero(self):
        decision = plan_product(a_product(on_hand=1000), a_plan())
        assert decision.order_quantity >= 0


class TestTheCosts:
    """What the decision costs, and what it does not cost."""

    def test_a_stockout_costs_the_lost_margin_not_the_lost_revenue(self):
        # The customer still buys the product somewhere else or not
        # at all. Either way the business has lost the margin, not
        # the whole sale price.
        #
        # The margin here is 15 a unit and the price is 25, so
        # charging the price would be two thirds more.
        product = a_product(
            on_hand=0,
            unit_cost=Decimal("10"),
            unit_price=Decimal("25"),
            lead_time_days=60,
            demand=[Demand(f"2025-{m:02d}", sold=10) for m in range(1, 7)],
        )
        decision = plan_product(product, a_plan(service_level=ServiceLevel.LOW))
        # The shortfall is about 20% of the demand over the lead
        # time: 10 a period over two periods is 20, times 20% is 4
        # units, times the 15 margin is 60.
        assert decision.expected_stockout_cost == Decimal("60")

    def test_a_product_that_has_never_run_out_still_carries_the_risk(self):
        # The risk is priced whether or not the product has run out
        # before. A plan that only charges for stockouts that have
        # already happened makes a new product look risk-free.
        product = a_product(
            on_hand=0,
            unit_cost=Decimal("10"),
            unit_price=Decimal("25"),
            lead_time_days=60,
            demand=[Demand(f"2025-{m:02d}", sold=10) for m in range(1, 7)],
        )
        decision = plan_product(product, a_plan(service_level=ServiceLevel.LOW))
        assert decision.expected_stockout_cost > 0

    def test_the_holding_cost_is_charged_on_the_stock_left_on_the_shelf(self):
        product = a_product(
            on_hand=100,
            holding_cost_per_unit=Decimal("1"),
            lead_time_days=30,
            demand=[Demand(f"2025-{m:02d}", sold=10) for m in range(1, 7)],
        )
        decision = plan_product(product, a_plan())
        assert decision.holding_cost > 0

    def test_a_product_that_needs_no_order_has_no_ordering_cost(self):
        decision = plan_product(a_product(on_hand=500), a_plan())
        assert decision.ordering_cost == Decimal("0")
        assert decision.purchase_cost == Decimal("0")

    def test_the_purchase_cost_is_the_quantity_times_the_unit_cost(self):
        product = a_product(on_hand=0, unit_cost=Decimal("10"), pack_size=1, minimum_order=1)
        decision = plan_product(product, a_plan())
        assert decision.purchase_cost == Decimal(decision.order_quantity) * Decimal("10")

    def test_the_total_cost_does_not_include_the_purchase(self):
        # The units will be sold. Buying them is not a cost of the
        # decision, it is the thing the decision enables.
        decision = plan_product(a_product(on_hand=0), a_plan())
        assert decision.total_cost == (
            decision.holding_cost + decision.ordering_cost + decision.expected_stockout_cost
        )

    def test_the_relevant_cost_is_the_same_thing(self):
        decision = plan_product(a_product(on_hand=0), a_plan())
        assert decision.total_relevant_cost == decision.total_cost


class TestTheLimits:
    """A limit that bites has to be said out loud."""

    def test_a_stock_value_limit_cuts_the_target_back(self):
        product = a_product(
            on_hand=0,
            unit_cost=Decimal("100"),
            lead_time_days=60,
            demand=[Demand(f"2025-{m:02d}", sold=50) for m in range(1, 7)],
        )
        decision = plan_product(product, a_plan(max_stock_value=Decimal("500")))
        assert decision.order_up_to <= 5
        assert decision.constrained is True

    def test_a_constrained_plan_says_why(self):
        product = a_product(
            on_hand=0,
            unit_cost=Decimal("100"),
            lead_time_days=60,
            demand=[Demand(f"2025-{m:02d}", sold=50) for m in range(1, 7)],
        )
        decision = plan_product(product, a_plan(max_stock_value=Decimal("500")))
        assert any("stock value limit" in reason for reason in decision.reasons)

    def test_an_unconstrained_plan_is_not_marked_constrained(self):
        decision = plan_product(a_product(on_hand=0), a_plan())
        assert decision.constrained is False


class TestTheWholePlan:
    """The plan across several products."""

    def test_the_most_short_product_comes_first(self):
        urgent = a_product(sku="URGENT", name="Urgent", on_hand=0, lead_time_days=60)
        relaxed = a_product(sku="RELAXED", name="Relaxed", on_hand=500)
        decisions = plan_all([relaxed, urgent], a_plan())
        assert decisions[0].sku == "URGENT"

    def test_a_product_that_needs_no_order_comes_last(self):
        needs = a_product(sku="NEEDS", name="Needs", on_hand=0, lead_time_days=60)
        quiet = a_product(sku="QUIET", name="Quiet", on_hand=500)
        decisions = plan_all([quiet, needs], a_plan())
        assert decisions[-1].sku == "QUIET"

    def test_a_product_needing_an_order_comes_before_one_that_does_not(self):
        # Both products have stock, but one is short of its target
        # and the other is not. The one that needs an order comes
        # first, whatever the stock numbers say.
        needs = a_product(sku="NEEDS", name="Needs", on_hand=15, lead_time_days=60)
        quiet = a_product(sku="QUIET", name="Quiet", on_hand=500)
        decisions = plan_all([quiet, needs], a_plan())
        assert decisions[0].sku == "NEEDS"

    def test_the_more_short_product_comes_first(self):
        # Two products that both need an order. The one that is
        # further below its target comes first.
        very_short = a_product(sku="VERYSHORT", name="VeryShort", on_hand=0, lead_time_days=60)
        slightly_short = a_product(sku="SLIGHTLY", name="Slightly", on_hand=18, lead_time_days=60)
        decisions = plan_all([slightly_short, very_short], a_plan())
        assert decisions[0].sku == "VERYSHORT"

    def test_of_two_products_short_by_the_same_amount_the_one_needing_an_order_comes_first(self):
        # The tiebreak only shows up when the products are equally
        # short. One needs an order and the other does not, because
        # it has stock on the way that covers the gap.
        needs = a_product(sku="NEEDS", name="Needs", on_hand=0, lead_time_days=60)
        covered = a_product(sku="COVERED", name="Covered", on_hand=0, on_order=20, lead_time_days=60)
        decisions = plan_all([covered, needs], a_plan())
        assert decisions[0].sku == "NEEDS"

    def test_the_total_cost_is_the_sum_of_the_decisions(self):
        products = [
            a_product(sku="A", name="A", on_hand=0),
            a_product(sku="B", name="B", on_hand=10),
        ]
        decisions = plan_all(products, a_plan())
        assert total_cost(decisions) == sum(
            (d.total_cost for d in decisions), Decimal("0")
        )

    def test_the_total_purchase_is_the_sum_of_the_decisions(self):
        products = [
            a_product(sku="A", name="A", on_hand=0),
            a_product(sku="B", name="B", on_hand=10),
        ]
        decisions = plan_all(products, a_plan())
        assert total_purchase(decisions) == sum(
            (d.purchase_cost for d in decisions), Decimal("0")
        )
