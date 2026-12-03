"""What the reader sees.

The report is the product. A correct engine that prints the wrong
sentence is not a working tool, so these tests check the sentences,
not the arithmetic.
"""

from __future__ import annotations

from vca import (
    Category,
    Option,
    Policy,
    Supplier,
    Tier,
    plan,
    render_consolidation,
    render_option,
    render_plan,
    render_report,
)

POLICY = Policy(material_amount=500.0, horizon_months=12)


def a_supplier(**overrides) -> Supplier:
    values = {
        "name": "Northgate",
        "unit_price": 10.0,
    }
    values.update(overrides)
    return Supplier(**values)


def a_category(**overrides) -> Category:
    values = {
        "name": "copper fittings",
        "monthly_units": 150.0,
        "suppliers": ((a_supplier(), 100.0), (a_supplier(name="Pellworth"), 50.0)),
    }
    values.update(overrides)
    return Category(**values)


def one_report(category=None, policy=None) -> str:
    book = plan((category or a_category(),), policy or POLICY)
    return "\n".join(render_consolidation(book.consolidations[0], book.horizon_months))


class TestTheOption:
    """One way of buying the category, rendered."""

    def test_the_option_is_named(self):
        option = Option(label="all of it with Northgate", period_cost=1_000.0)
        lines = render_option(option, 12)
        assert "all of it with Northgate" in lines[0]

    def test_each_supplier_is_shown_with_its_price(self):
        supplier = a_supplier()
        option = Option(
            label="all of it with Northgate",
            period_cost=1_000.0,
            allocation=((supplier, 100.0),),
        )
        text = "\n".join(render_option(option, 12))
        assert "Northgate for 100 units" in text
        assert "at 10.0" in text

    def test_the_period_and_the_horizon_are_both_shown(self):
        option = Option(label="all of it with Northgate", period_cost=1_000.0)
        text = "\n".join(render_option(option, 12))
        assert "12 periods at 1,000.00" in text
        assert "12,000.00" in text

    def test_the_moving_cost_is_shown_when_there_is_one(self):
        option = Option(
            label="all of it with Northgate",
            period_cost=1_000.0,
            switching_cost=500.0,
        )
        text = "\n".join(render_option(option, 12))
        assert "moving it" in text
        assert "500.00" in text

    def test_the_moving_cost_is_not_shown_when_there_is_none(self):
        option = Option(label="all of it with Northgate", period_cost=1_000.0)
        text = "\n".join(render_option(option, 12))
        assert "moving it" not in text

    def test_a_blocked_option_says_why(self):
        option = Option(
            label="all of it with Northgate",
            period_cost=1_000.0,
            blocked_reason="the policy allows 80% of the volume with one supplier",
        )
        text = "\n".join(render_option(option, 12))
        assert "NOT ALLOWED" in text
        assert "the policy allows 80%" in text

    def test_an_allowed_option_does_not_say_not_allowed(self):
        option = Option(label="all of it with Northgate", period_cost=1_000.0)
        text = "\n".join(render_option(option, 12))
        assert "NOT ALLOWED" not in text

    def test_the_minimum_spend_is_explained(self):
        # The reader has to be told that 4,000 is paid rather than the
        # 2,800 the units come to, or the number looks like a mistake.
        supplier = a_supplier(minimum_spend=4_000.0)
        option = Option(
            label="all of it with Northgate",
            period_cost=4_000.0,
            allocation=((supplier, 20.0),),
        )
        text = "\n".join(render_option(option, 12))
        assert "minimum spend of 4,000.00" in text
        assert "so that is what is paid" in text

    def test_the_minimum_spend_is_not_mentioned_when_there_is_none(self):
        supplier = a_supplier()
        option = Option(
            label="all of it with Northgate",
            period_cost=1_000.0,
            allocation=((supplier, 100.0),),
        )
        text = "\n".join(render_option(option, 12))
        assert "minimum spend" not in text


class TestTheCategory:
    """One category, rendered."""

    def test_the_category_is_named(self):
        assert "copper fittings" in one_report()

    def test_the_verdict_is_shown(self):
        assert "VERDICT" in one_report()

    def test_the_way_it_is_bought_today_is_shown_first(self):
        text = one_report()
        today = text.index("the way it is bought today")
        first_option = text.index("all of it with")
        assert today < first_option

    def test_the_units_are_shown(self):
        assert "units a period             150" in one_report()

    def test_each_supplier_and_its_price_is_shown(self):
        text = one_report()
        assert "Northgate for 100 units" in text
        assert "Pellworth for 50 units" in text

    def test_the_payback_is_shown_when_there_is_one(self):
        banded = a_supplier(
            unit_price=11.0,
            switching_cost=1_500.0,
            tiers=(Tier(threshold=150.0, unit_price=10.0),),
        )
        category = a_category(
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        text = one_report(category)
        assert "THE PAYBACK" in text
        assert "pays back in" in text

    def test_the_payback_is_not_shown_when_there_is_none(self):
        assert "THE PAYBACK" not in one_report()

    def test_what_is_in_the_way_is_shown_when_there_is_something(self):
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        text = one_report(a_category(), policy)
        assert "WHAT IS IN THE WAY" in text
        assert "the policy allows 80%" in text

    def test_what_is_in_the_way_is_left_out_when_there_is_nothing(self):
        text = one_report()
        assert "WHAT IS IN THE WAY" not in text


class TestTheVerdict:
    """The sentences that carry the answer."""

    def test_a_consolidation_is_announced(self):
        banded = a_supplier(
            unit_price=11.0,
            switching_cost=1_500.0,
            tiers=(Tier(threshold=150.0, unit_price=10.0),),
        )
        category = a_category(
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        assert "CONSOLIDATE" in one_report(category)

    def test_a_block_is_announced(self):
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        banded = a_supplier(tiers=(Tier(threshold=100.0, unit_price=8.0),))
        category = a_category(
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        text = one_report(category, policy)
        assert "BLOCKED" in text

    def test_a_blocked_saving_is_reported(self):
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        banded = a_supplier(tiers=(Tier(threshold=100.0, unit_price=8.0),))
        category = a_category(
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        text = one_report(category, policy)
        assert "would save" in text

    def test_the_reason_names_the_way_it_is_bought_today(self):
        # The reason must not tell the reader to do something the
        # policy forbids. When the tool means a partial move, it has to
        # say a partial move.
        banded = a_supplier(tiers=(Tier(threshold=1_000.0, unit_price=1.90),))
        category = a_category(
            monthly_units=4_000.0,
            suppliers=(
                (banded, 2_500.0),
                (a_supplier(name="Ashby", unit_price=2.30), 1_500.0),
            ),
        )
        policy = Policy(
            material_amount=500.0,
            max_single_supplier_share=0.80,
        )
        text = one_report(category, policy)
        why = next(line for line in text.splitlines() if line.strip().startswith("WHY"))
        assert "units moved from" in why

    def test_the_reason_does_not_quote_an_option_that_is_not_allowed(self):
        banded = a_supplier(tiers=(Tier(threshold=1_000.0, unit_price=1.90),))
        category = a_category(
            monthly_units=4_000.0,
            suppliers=(
                (banded, 2_500.0),
                (a_supplier(name="Ashby", unit_price=2.30), 1_500.0),
            ),
        )
        policy = Policy(
            material_amount=500.0,
            max_single_supplier_share=0.80,
        )
        text = one_report(category, policy)
        why = next(line for line in text.splitlines() if line.strip().startswith("WHY"))
        assert "putting it all with" not in why

    def test_an_alternative_that_costs_the_same_is_not_called_cheaper(self):
        # Sealed bearings: the only alternative is the supplier the
        # business already buys from, at the same price.
        supplier = a_supplier(unit_price=48.0)
        category = a_category(
            monthly_units=60.0,
            suppliers=((supplier, 60.0),),
        )
        text = one_report(category)
        why = next(line for line in text.splitlines() if line.strip().startswith("WHY"))
        assert "cheapest alternative" not in why
        assert "costs the same" in why

    def test_the_reason_does_not_quote_an_option_that_is_not_allowed(self):
        # Northgate holds 120 of the 150 units and Pellworth 30 at a
        # slightly higher price. Consolidating on Northgate is the
        # cheapest thing in the list and the policy forbids it, so the
        # reason must name an option the business is allowed to take.
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        northgate = a_supplier(unit_price=10.0)
        pellworth = a_supplier(name="Pellworth", unit_price=10.2)
        category = a_category(
            monthly_units=150.0,
            suppliers=((northgate, 120.0), (pellworth, 30.0)),
        )
        text = one_report(category, policy)
        why = next(line for line in text.splitlines() if line.strip().startswith("WHY"))
        assert "all of it with Northgate" not in why
        assert "all of it with Pellworth" not in why

    def test_the_nearest_miss_is_explained_when_the_move_costs_too_much(self):
        # Moving to Elmtree is dearer a period and costs 40,000 to
        # make. The reader has to be told why the verdict is KEEP.
        supplier = a_supplier(
            unit_price=450.0,
            switching_cost=40_000.0,
            minimum_order_units=10.0,
        )
        other = a_supplier(
            name="Elmtree",
            unit_price=487.5,
            minimum_order_units=10.0,
        )
        category = a_category(monthly_units=40.0, suppliers=((supplier, 40.0), (other, 0.0)))
        text = one_report(category)
        assert "nearest alternative" in text
        assert "40,000.00" in text

    def test_the_service_trade_off_is_shown_beside_the_money(self):
        supplier = a_supplier(
            tiers=(Tier(threshold=100.0, unit_price=8.0),), service_score=70.0
        )
        category = a_category(
            suppliers=(
                (supplier, 100.0),
                (a_supplier(name="Pellworth", service_score=90.0), 50.0),
            ),
        )
        text = one_report(category)
        assert "point opposite ways" in text
        assert "whether the saving is worth the service" in text

    def test_the_service_trade_off_is_left_out_when_there_is_none(self):
        text = one_report()
        assert "point opposite ways" not in text


class TestTheBook:
    """Every category, costed."""

    def test_the_book_counts_the_categories(self):
        book = plan((a_category(), a_category()), POLICY)
        assert "2 categories" in render_plan(book)

    def test_the_book_shows_the_total_spending(self):
        book = plan((a_category(), a_category()), POLICY)
        assert "3,000.00 a period" in render_plan(book)

    def test_the_book_names_what_would_be_saved(self):
        banded = a_supplier(
            unit_price=11.0,
            switching_cost=1_500.0,
            tiers=(Tier(threshold=150.0, unit_price=10.0),),
        )
        category = a_category(
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        book = plan((category,), POLICY)
        text = render_plan(book)
        assert "would be saved by" in text
        assert "copper fittings -> Northgate" in text

    def test_the_book_names_what_would_be_blocked(self):
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        banded = a_supplier(tiers=(Tier(threshold=100.0, unit_price=8.0),))
        category = a_category(
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        book = plan((category,), policy)
        text = render_plan(book)
        assert "not allowed" in text
        assert "copper fittings would save" in text

    def test_an_empty_book_says_so(self):
        book = plan((), POLICY)
        assert "no categories" in render_plan(book)

    def test_the_book_explains_the_verdicts(self):
        book = plan((a_category(),), POLICY)
        text = render_plan(book)
        assert "WHAT THE VERDICTS MEAN" in text
        for word in ("consolidate", "blocked", "keep"):
            assert word in text

    def test_the_whole_report_has_every_category(self):
        book = plan((a_category(), a_category()), POLICY)
        text = render_report(book)
        assert text.count("copper fittings") >= 2

    def test_the_horizon_the_business_states_is_the_one_that_is_shown(self):
        # The business thinks three years ahead, so the report says
        # three years -- not the year that happens to be the default.
        banded = a_supplier(
            unit_price=11.0,
            switching_cost=1_500.0,
            tiers=(Tier(threshold=150.0, unit_price=10.0),),
        )
        category = a_category(
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        text = one_report(category, Policy(material_amount=500.0, horizon_months=36))
        assert "36 periods" in text
        assert "12 periods" not in text

    def test_the_book_says_the_horizon_it_used(self):
        book = plan((a_category(),), Policy(horizon_months=24))
        assert "compared over 24 periods" in render_plan(book)
