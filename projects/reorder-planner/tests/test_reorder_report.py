"""The report: what the buyer actually sees.

A number that is right in the model and unreadable in the output is
still a failure. These check the output, not the model.
"""

from __future__ import annotations

from decimal import Decimal

from reorder_planner import (
    Demand,
    Plan,
    Product,
    ServiceLevel,
    plan_all,
    plan_product,
    total_cost,
    total_purchase,
)
from reorder_planner.report import (
    render_decision,
    render_reorder_list,
    render_summary,
)


def a_product(**kwargs) -> Product:
    defaults = {
        "sku": "SKU-1",
        "name": "Widget",
        "unit_cost": Decimal("10"),
        "unit_price": Decimal("25"),
        "on_hand": 100,
        "lead_time_days": 30,
        "holding_cost_per_unit": Decimal("0.50"),
        "order_cost": Decimal("20"),
        "minimum_order": 1,
        "pack_size": 1,
        "shelf_life_days": 0,
        "demand": [Demand(period=f"2025-{m:02d}", sold=10) for m in range(1, 7)],
    }
    defaults.update(kwargs)
    return Product(**defaults)


def a_plan(**kwargs) -> Plan:
    defaults = {"service_level": ServiceLevel.STANDARD}
    defaults.update(kwargs)
    return Plan(**defaults)


class TestTheReorderList:
    def test_it_lists_every_product(self):
        products = [
            a_product(sku="A", name="Alpha", on_hand=0),
            a_product(sku="B", name="Beta", on_hand=500),
        ]
        out = render_reorder_list(plan_all(products, a_plan()))
        assert "Alpha" in out
        assert "Beta" in out

    def test_the_on_hand_column_shows_the_stock_not_the_target(self):
        # It showed the post-order level once, and a negative number
        # for a product with more stock than the target. The column
        # says "on hand", so it shows what is on hand.
        #
        # 5 on hand against a target of 31: the old code showed
        # 31 - 26 = 5, which happened to look right, but for the
        # wrong reason. This fixture has 5 on hand and a target of
        # 31 with a 20-unit order, so the post-order level is 11 and
        # the stock on hand is 5.
        product = a_product(on_hand=5, lead_time_days=30)
        decision = plan_product(product, a_plan())
        out = render_reorder_list(plan_all([product], a_plan()))
        row = next(line for line in out.splitlines() if line.startswith("Widget"))
        assert row.split()[2] == "5"

    def test_the_on_hand_column_shows_the_stock_on_the_way_too(self):
        product = a_product(on_hand=5, on_order=30, lead_time_days=30)
        decision = plan_product(product, a_plan())
        out = render_reorder_list(plan_all([product], a_plan()))
        row = next(line for line in out.splitlines() if line.startswith("Widget"))
        assert row.split()[2] == "35"

    def test_a_product_with_more_stock_than_the_target_shows_no_negative(self):
        # The dash in the "no order" columns is a dash, not a minus.
        # What must not appear is a negative *number*.
        product = a_product(on_hand=500)
        out = render_reorder_list(plan_all([product], a_plan()))
        for line in out.splitlines():
            if line.startswith("Widget"):
                for cell in line.split():
                    if cell.startswith("-"):
                        assert cell == "-", f"a negative number on the row: {line!r}"

    def test_a_product_that_needs_no_order_shows_a_dash(self):
        product = a_product(on_hand=500)
        out = render_reorder_list(plan_all([product], a_plan()))
        assert "-" in out

    def test_the_units_are_labelled(self):
        out = render_reorder_list(plan_all([a_product()], a_plan()))
        assert "on hand" in out
        assert "target" in out
        assert "order" in out

    def test_a_money_amount_has_no_space_after_the_dollar_sign(self):
        out = render_reorder_list(plan_all([a_product()], a_plan()))
        for line in out.splitlines():
            if "$" in line:
                assert "$ " not in line, f"space after the dollar: {line!r}"


class TestTheDecision:
    def test_it_names_the_product(self):
        product = a_product(name="Espresso Machine")
        decision = plan_product(product, a_plan())
        out = render_decision(decision, product)
        assert "Espresso Machine" in out

    def test_it_says_order_or_hold(self):
        product = a_product(on_hand=0)
        out = render_decision(plan_product(product, a_plan()), product)
        assert "ORDER" in out

        quiet = a_product(on_hand=500)
        out = render_decision(plan_product(quiet, a_plan()), quiet)
        assert "HOLD" in out

    def test_it_shows_the_reorder_point_and_the_target(self):
        product = a_product(on_hand=0)
        out = render_decision(plan_product(product, a_plan()), product)
        assert "reorder point" in out
        assert "target" in out

    def test_it_shows_both_averages(self):
        # The two averages are the whole point of the project, so
        # both have to be on the page, and they have to be different
        # numbers.
        product = a_product(
            demand=[Demand("2025-01", sold=10, lost=5)]
            + [Demand(f"2025-{m:02d}", sold=10) for m in range(2, 7)]
        )
        decision = plan_product(product, a_plan())
        out = render_decision(decision, product)
        assert "average demand" in out
        assert "average sold" in out
        # The demand average is 10.83 and the sold average is 9.17.
        # If they are the same, one of them is being computed from
        # the wrong thing.
        demand_line = next(line for line in out.splitlines() if "average demand" in line)
        sold_line = next(line for line in out.splitlines() if "average sold" in line)
        assert demand_line.split()[-3] != sold_line.split()[-3]
        assert float(demand_line.split()[-3]) > float(sold_line.split()[-3])

    def test_it_shows_the_biggest_period(self):
        product = a_product(on_hand=0)
        out = render_decision(plan_product(product, a_plan()), product)
        assert "biggest period" in out

    def test_it_shows_the_costs_separately(self):
        product = a_product(on_hand=0)
        out = render_decision(plan_product(product, a_plan()), product)
        assert "holding" in out
        assert "ordering" in out
        assert "expected stockout" in out

    def test_it_shows_the_reasons(self):
        product = a_product(
            on_hand=0,
            demand=[Demand("2025-01", sold=10, lost=5)]
            + [Demand(f"2025-{m:02d}", sold=10) for m in range(2, 7)]
        )
        out = render_decision(plan_product(product, a_plan()), product)
        assert "WHY" in out
        assert "ran out of stock" in out

    def test_a_lumpy_product_says_its_demand_is_lumpy(self):
        product = a_product(
            on_hand=0,
            unit_cost=Decimal("300"),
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
        out = render_decision(plan_product(product, a_plan()), product)
        assert "lumpy" in out


class TestTheSummary:
    def test_it_counts_the_products_and_the_orders(self):
        products = [
            a_product(sku="A", name="Alpha", on_hand=0),
            a_product(sku="B", name="Beta", on_hand=500),
        ]
        decisions = plan_all(products, a_plan())
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        assert "products considered   2" in out
        assert "orders to place       1" in out

    def test_it_shows_the_cost_breakdown(self):
        products = [a_product(sku="A", name="Alpha", on_hand=0)]
        decisions = plan_all(products, a_plan())
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        assert "holding" in out
        assert "ordering" in out
        assert "expected stockout" in out
        assert "total" in out

    def test_a_constrained_product_is_listed(self):
        products = [
            a_product(
                sku="A",
                name="Alpha",
                on_hand=0,
                unit_cost=Decimal("100"),
                lead_time_days=60,
                demand=[Demand(f"2025-{m:02d}", sold=50) for m in range(1, 7)],
            )
        ]
        decisions = plan_all(products, a_plan(max_stock_value=Decimal("500")))
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        assert "cut back" in out
        assert "Alpha" in out

    def test_a_plan_that_cannot_cover_the_peak_is_warned_about(self):
        # This is the most dangerous thing on the page, so it gets its
        # own warning rather than being buried in the reasons.
        products = [
            a_product(
                sku="A",
                name="Alpha",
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
        ]
        decisions = plan_all(products, a_plan(max_stock_value=Decimal("5000")))
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        assert "WARNING" in out
        assert "does not cover" in out
        assert "28" in out

    def test_a_healthy_plan_has_no_warning(self):
        products = [a_product(sku="A", name="Alpha", on_hand=0)]
        decisions = plan_all(products, a_plan())
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        assert "WARNING" not in out


class TestTheWriteOffOnThePage:
    """A loss the plan knows about has to be on the page."""

    def _perishable(self) -> Product:
        return a_product(
            sku="A",
            name="Alpha",
            on_hand=400,
            unit_cost=Decimal("3.20"),
            shelf_life_days=90,
            lead_time_days=5,
            demand=[Demand(f"2025-{m:02d}", sold=10) for m in range(1, 7)],
        )

    def test_the_summary_shows_the_write_off(self):
        # The summary's total was a third less than the truth because
        # the write-off was not on it.
        product = self._perishable()
        decisions = plan_all([product], a_plan())
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        write_off_line = next(
            line for line in out.splitlines() if "expected write off" in line
        )
        expected = f"{decisions[0].expected_write_off_cost:,.2f}"
        assert expected in write_off_line
        assert expected != "0.00"

    def test_the_summary_warns_about_the_stock_that_will_be_written_off(self):
        product = self._perishable()
        decisions = plan_all([product], a_plan())
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        assert "written off" in out
        assert "Alpha" in out

    def test_the_summary_totals_the_write_off(self):
        # The total on the summary has to be the sum of the parts,
        # write-off included, or it is not the plan's cost.
        product = self._perishable()
        decisions = plan_all([product], a_plan())
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        total_line = next(
            line for line in out.splitlines() if line.strip().startswith("total")
        )
        assert f"{total_cost(decisions):,.2f}" in total_line

    def test_the_summary_notes_the_stock_that_has_to_be_cleared(self):
        # Stock that is still good but is past the age limit has to be
        # moved, and the page has to say which stock it is.
        product = a_product(
            sku="A",
            name="Alpha",
            on_hand=400,
            lead_time_days=5,
            demand=[Demand(f"2025-{m:02d}", sold=10) for m in range(1, 7)],
        )
        decisions = plan_all([product], a_plan(max_age_days=30))
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        assert "cleared" in out
        assert "Alpha" in out

    def test_a_plan_with_nothing_to_clear_says_nothing(self):
        product = a_product(sku="A", name="Alpha", on_hand=0)
        decisions = plan_all([product], a_plan())
        out = render_summary(decisions, total_cost(decisions), total_purchase(decisions))
        assert "has to be cleared" not in out

    def test_the_decision_shows_the_write_off(self):
        product = self._perishable()
        decision = plan_product(product, a_plan())
        out = render_decision(decision, product)
        write_off_line = next(
            line for line in out.splitlines() if "expected write off" in line
        )
        assert f"{decision.expected_write_off_cost:,.2f}" in write_off_line

    def test_the_decision_total_includes_the_write_off(self):
        product = self._perishable()
        decision = plan_product(product, a_plan())
        out = render_decision(decision, product)
        total_line = next(
            line for line in out.splitlines() if line.strip().startswith("total")
        )
        assert f"{decision.total_cost:,.2f}" in total_line
