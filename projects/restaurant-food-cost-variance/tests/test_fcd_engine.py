"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.

The dates in here are all written out. Nothing in this file asks what
today's date is, because a test that depends on the day it was
written stops working the day after.
"""

from __future__ import annotations

from datetime import date

import pytest

from fcd import (
    Action,
    Book,
    Ingredient,
    MenuItem,
    Policy,
    Purchase,
    Recipe,
    RecipeLine,
    Sales,
    Severity,
    VarianceKind,
    Waste,
    WasteReason,
    assess,
    assess_ingredients,
    assess_item,
    dormant_item_count,
    finding_counts,
    losing_item_count,
    missing_deliveries,
    total_recoverable,
    total_variance,
    worst_severity,
)

#: A fixed date for every delivery and every waste entry. The tool
#: does not use the date to make its judgements, and the tests must
#: not use it either.
WHEN = date(2026, 2, 25)


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    return Policy(**overrides)  # type: ignore[arg-type]


def ingredient(
    ingredient_id: str = "ING-FLOUR",
    name: str = "Plain flour",
    unit: str = "kg",
    standard_cost: float = 2.00,
) -> Ingredient:
    """An ingredient the tests can vary."""
    return Ingredient(
        ingredient_id=ingredient_id,
        name=name,
        unit=unit,
        standard_cost=standard_cost,
    )


def purchase(
    ingredient_id: str = "ING-FLOUR",
    supplier: str = "Mill Lane Foods",
    quantity: float = 10.0,
    unit_cost: float = 2.00,
    counted_in: bool = True,
) -> Purchase:
    """A purchase the tests can vary."""
    return Purchase(
        ingredient_id=ingredient_id,
        supplier=supplier,
        quantity=quantity,
        unit_cost=unit_cost,
        delivered_on=WHEN,
        counted_in=counted_in,
    )


def waste(
    ingredient_id: str = "ING-FLOUR",
    quantity: float = 1.0,
    reason: WasteReason = WasteReason.SPOILAGE,
) -> Waste:
    """A waste entry the tests can vary."""
    return Waste(
        ingredient_id=ingredient_id,
        quantity=quantity,
        reason=reason,
        wasted_on=WHEN,
    )


def menu_item(
    item_id: str = "MENU-PIE",
    name: str = "Pie",
    menu_price: float = 10.00,
    lines: tuple[RecipeLine, ...] = (RecipeLine("ING-FLOUR", 0.250),),
) -> MenuItem:
    """A menu item the tests can vary."""
    return MenuItem(
        item_id=item_id,
        name=name,
        menu_price=menu_price,
        recipe=Recipe(item_id, lines),
    )


def book(
    ingredients: tuple[Ingredient, ...] = (),
    purchases: tuple[Purchase, ...] = (),
    waste_entries: tuple[Waste, ...] = (),
    menu_items: tuple[MenuItem, ...] = (),
    sales: tuple[Sales, ...] = (),
    **policy_overrides: object,
) -> Book:
    """A book the tests can vary."""
    return Book(
        ingredients=ingredients,
        purchases=purchases,
        waste=waste_entries,
        menu_items=menu_items,
        sales=sales,
        policy=policy(**policy_overrides),
    )


def one_item(
    ingredients: tuple[Ingredient, ...],
    purchases: tuple[Purchase, ...],
    waste_entries: tuple[Waste, ...],
    item: MenuItem,
    portions: float,
    **policy_overrides: object,
):
    """The assessment of a book with one dish on it."""
    the_book = book(
        ingredients=ingredients,
        purchases=purchases,
        waste_entries=waste_entries,
        menu_items=(item,),
        sales=(Sales(item.item_id, portions),),
        **policy_overrides,
    )
    return assess(the_book)[0]


class TestTheTheory:
    """What the dishes should have cost."""

    def test_the_theoretical_cost_is_the_recipe_times_the_portions_sold(self):
        """The theory is driven by what was SOLD.

        This is the most important rule in the tool. A dish's
        theoretical cost is the recipe at the standard costs,
        multiplied by the portions sold. If it were multiplied by what
        was bought instead, a kitchen that bought twice what it sold
        would look perfect: the purchases and the usage would cancel
        out and the tool would report a clean month for a kitchen that
        is throwing half of what it buys away.
        """
        flour = ingredient()
        item = menu_item(lines=(RecipeLine("ING-FLOUR", 0.250),))
        # 40 kg bought, but only 20 portions sold.
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=40.0),),
            waste_entries=(),
            item=item,
            portions=20.0,
        )
        assert assessment.theoretical_cost == pytest.approx(20.0 * 0.250 * 2.00)

    def test_a_kitchen_that_buys_twice_what_it_sells_is_not_reported_as_clean(self):
        """The other half of the rule above.

        The kitchen bought 40 kg and sold 20 portions that need 5 kg.
        The rest of it has gone somewhere, and the tool has to say so
        rather than shrug and report a variance of nothing.
        """
        flour = ingredient()
        item = menu_item(lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=40.0),),
            waste_entries=(),
            item=item,
            portions=20.0,
        )
        assert assessment.variance > 0.0
        assert assessment.severity is not Severity.NONE

    def test_the_theoretical_cost_of_a_dish_nobody_bought_is_nothing(self):
        flour = ingredient()
        item = menu_item(lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=40.0),),
            waste_entries=(),
            item=item,
            portions=0.0,
        )
        assert assessment.theoretical_cost == 0.0
        assert assessment.actual_cost == 0.0
        assert assessment.variance == 0.0

    def test_a_recipe_line_for_an_ingredient_the_business_does_not_sell_costs_nothing(self):
        """A hole in the data carries no cost rather than a guess."""
        item = menu_item(lines=(RecipeLine("ING-NOWHERE", 0.250),))
        assessment = one_item(
            ingredients=(ingredient(),),
            purchases=(purchase(),),
            waste_entries=(),
            item=item,
            portions=10.0,
        )
        assert assessment.theoretical_cost == 0.0


class TestTheWasteAllowance:
    """How much food the business expects to throw away."""

    def test_the_allowance_is_a_percentage_of_the_theoretical_cost(self):
        """Never of the actual cost.

        If the allowance were a percentage of the actual cost then a
        bad month would set its own allowance: the more the kitchen
        threw away, the more it was allowed to throw away, and the
        waste would never show up at all.

        The delivery is paid for at more than the standard cost on
        purpose, so that the theoretical cost and the actual cost are
        different numbers and the allowance has to pick one of them.
        """
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            # 10 kg at 4.00. The theoretical cost is 20.00 and the
            # actual cost is 40.00, so the allowance is 2.00 and not
            # 4.00.
            purchases=(purchase(quantity=10.0, unit_cost=4.00),),
            waste_entries=(),
            menu_items=(),
            sales=(),
            waste_allowance=0.10,
        )
        result = assess_ingredients(the_book)[0]
        assert result.theoretical_cost == pytest.approx(20.00)
        assert result.actual_cost == pytest.approx(40.00)
        assert result.allowance == pytest.approx(20.00 * 0.10)

    def test_the_allowance_does_not_follow_the_actual_cost_up(self):
        """The bad month cannot set its own allowance.

        The ingredient was paid for at 4.00 a unit -- double the
        standard cost -- and 4 kg was thrown away. The allowance is
        worked out on the theoretical cost of 20.00, so the waste of
        16.00 is well over the allowance of 2.00. An allowance worked
        out on the actual cost of 40.00 would have been 4.00, and the
        waste would still be over it, but the number would be
        different.
        """
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0, unit_cost=4.00),),
            waste_entries=(waste(quantity=4.0),),
            waste_allowance=0.10,
        )
        result = assess_ingredients(the_book)[0]
        assert result.theoretical_cost == pytest.approx(20.00)
        assert result.actual_cost == pytest.approx(40.00)
        assert result.allowance == pytest.approx(2.00)
        assert result.waste_cost == pytest.approx(8.00)

    def test_waste_inside_the_allowance_is_not_a_finding(self):
        """A clean ingredient is not charged for anything.

        Nothing wrong means no money on the book and no action to give.
        """
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(waste(quantity=0.5),),
            waste_allowance=0.10,
        )
        result = assess_ingredients(the_book)[0]
        assert result.findings == ()
        assert result.action is Action.NONE
        assert result.severity is Severity.NONE

    def test_waste_over_the_allowance_is_a_finding(self):
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(waste(quantity=4.0),),
            waste_allowance=0.10,
        )
        result = assess_ingredients(the_book)[0]
        assert len(result.findings) == 1
        assert result.findings[0].kind is VarianceKind.WASTE
        assert result.findings[0].amount == pytest.approx(8.00 - 2.00)


class TestThePriceVariance:
    """What the business paid against what it expected to pay."""

    def test_paying_more_than_the_standard_cost_is_a_price_variance(self):
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0, unit_cost=2.50),),
            waste_allowance=0.10,
        )
        result = assess_ingredients(the_book)[0]
        prices = [f for f in result.findings if f.kind is VarianceKind.PRICE]
        assert len(prices) == 1
        assert prices[0].amount == pytest.approx(10.0 * 0.50)

    def test_paying_the_standard_cost_is_not_a_price_variance(self):
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0, unit_cost=2.00),),
        )
        result = assess_ingredients(the_book)[0]
        assert result.findings == ()

    def test_an_uncounted_delivery_is_not_also_a_price_variance(self):
        """The same money must not be on the book twice.

        An uncounted delivery that was also overpriced would be a
        price variance and an unreconciled delivery on the same
        deliveries. It is one loss, not two.
        """
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(
                purchase(quantity=10.0, unit_cost=4.00, counted_in=False),
            ),
        )
        result = assess_ingredients(the_book)[0]
        kinds = [f.kind for f in result.findings]
        assert VarianceKind.PRICE not in kinds
        assert VarianceKind.UNRECONCILED in kinds
        assert len(result.findings) == 1
        assert result.findings[0].amount == pytest.approx(40.00)

    def test_an_uncounted_delivery_is_its_own_exception(self):
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(
                purchase(quantity=10.0, unit_cost=2.00, counted_in=False),
            ),
        )
        result = assess_ingredients(the_book)[0]
        assert len(result.findings) == 1
        assert result.findings[0].kind is VarianceKind.UNRECONCILED
        assert result.findings[0].amount == pytest.approx(20.00)
        assert result.action is Action.FIX_DELIVERY_COUNT

    def test_a_counted_delivery_and_an_uncounted_one_are_separate_findings(self):
        """The counted delivery is priced; the uncounted one is not.

        The counted delivery was overpriced and that is a price
        variance. The uncounted delivery is money that has gone
        missing from the books and that is an unreconciled delivery.
        The two figures are the two deliveries' own money, and
        neither carries the other's.
        """
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(
                purchase(quantity=10.0, unit_cost=3.00, counted_in=True),
                purchase(quantity=10.0, unit_cost=5.00, counted_in=False),
            ),
        )
        result = assess_ingredients(the_book)[0]
        by_kind = {f.kind: f.amount for f in result.findings}
        assert by_kind[VarianceKind.PRICE] == pytest.approx(10.0)
        assert by_kind[VarianceKind.UNRECONCILED] == pytest.approx(50.0)
        assert result.amount_at_stake == pytest.approx(60.0)


class TestTheTwoSuppliers:
    """The same ingredient bought from two suppliers."""

    def test_two_suppliers_is_a_finding(self):
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(
                purchase(supplier="Mill Lane Foods", quantity=10.0, unit_cost=2.00),
                purchase(supplier="Sunrise Oils", quantity=10.0, unit_cost=3.00),
            ),
        )
        result = assess_ingredients(the_book)[0]
        splits = [f for f in result.findings if f.kind is VarianceKind.SUPPLIER_SPLIT]
        assert len(splits) == 1

    def test_the_worse_supplier_is_measured_against_the_standard_cost(self):
        """Not against the other supplier's price.

        If the worse supplier were measured against the better one,
        then the better supplier would set the standard and the worse
        one would look fine. The worse one is the one that has to be
        changed, so it is measured against the standard cost, which is
        the cost the business believes it pays.
        """
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(
                purchase(supplier="Mill Lane Foods", quantity=10.0, unit_cost=2.00),
                purchase(supplier="Sunrise Oils", quantity=10.0, unit_cost=3.00),
            ),
        )
        result = assess_ingredients(the_book)[0]
        split = [f for f in result.findings if f.kind is VarianceKind.SUPPLIER_SPLIT][0]
        # Sunrise Oils paid 30.00 for 10 kg against a standard cost of
        # 20.00. Measured against Mill Lane's 20.00 it would have been
        # 10.00; measured against the standard cost it is 10.00 too.
        # The two agree here, so the fixture below is the one that
        # tells them apart.
        assert split.amount == pytest.approx(10.0)

    def test_the_worse_supplier_is_still_worse_when_the_better_one_is_cheap(self):
        """Here the two readings give different answers.

        The good supplier is well under the standard cost and the bad
        one is over it. Measured against the good supplier, the bad
        one looks like it is only a little dear; measured against the
        standard cost, it is over. The standard cost is the one the
        business uses to decide what a dish should cost, so it is the
        one the comparison is made against.
        """
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(
                purchase(supplier="Mill Lane Foods", quantity=10.0, unit_cost=1.00),
                purchase(supplier="Sunrise Oils", quantity=10.0, unit_cost=3.00),
            ),
        )
        result = assess_ingredients(the_book)[0]
        split = [f for f in result.findings if f.kind is VarianceKind.SUPPLIER_SPLIT][0]
        # Against the standard cost of 2.00, Sunrise is 10.00 over.
        # Against Mill Lane's 1.00 it would have been 20.00 over.
        assert split.amount == pytest.approx(10.0)

    def test_one_supplier_is_not_a_split(self):
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(supplier="Mill Lane Foods", quantity=10.0),),
        )
        result = assess_ingredients(the_book)[0]
        assert not any(
            f.kind is VarianceKind.SUPPLIER_SPLIT for f in result.findings
        )

    def test_two_suppliers_both_at_the_standard_cost_is_not_a_split(self):
        """A split with no money in it is not a finding.

        There is nothing to consolidate and nothing to renegotiate.
        """
        flour = ingredient(standard_cost=2.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(
                purchase(supplier="Mill Lane Foods", quantity=10.0, unit_cost=2.00),
                purchase(supplier="Sunrise Oils", quantity=10.0, unit_cost=2.00),
            ),
        )
        result = assess_ingredients(the_book)[0]
        assert not any(
            f.kind is VarianceKind.SUPPLIER_SPLIT for f in result.findings
        )


class TestTheLosingDish:
    """A dish sold for less than it costs to make."""

    def test_a_dish_sold_for_less_than_it_costs_is_losing_money(self):
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=0.40, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(),
            item=item,
            portions=40.0,
        )
        losing = [
            f for f in assessment.findings if f.kind is VarianceKind.LOSING_MENU_ITEM
        ]
        assert len(losing) == 1
        # The dish costs 0.50 to make, the allowance is three per cent
        # on top of that, so the price has to be under 0.515 to be
        # losing money. The shortfall is measured against that same
        # 0.515 -- the threshold and the money come off one figure, or
        # the reader would be shown a loss that does not match the
        # test that produced it.
        assert losing[0].amount == pytest.approx((0.515 - 0.40) * 40.0)

    def test_the_waste_allowance_is_in_the_threshold(self):
        """A dish has to be under its cost **plus the allowance**.

        Without the allowance the dishes would be compared with each
        other on different terms, and the ranking would be wrong: one
        dish would be judged against the raw cost and another
        against the cost with the allowance on it.
        """
        flour = ingredient(standard_cost=2.00)
        # The dish costs 0.50 to make. With a ten per cent allowance
        # that is 0.55, and the price of 0.52 is under it, so the dish
        # is losing money. Without the allowance the price of 0.52
        # would look above the cost and the dish would come out
        # clean.
        item = menu_item(menu_price=0.52, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(),
            item=item,
            portions=40.0,
            waste_allowance=0.10,
        )
        losing = [
            f for f in assessment.findings if f.kind is VarianceKind.LOSING_MENU_ITEM
        ]
        assert len(losing) == 1
        assert losing[0].amount == pytest.approx(0.03 * 40.0)

    def test_a_dish_sold_well_above_its_cost_is_not_losing_money(self):
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=10.00, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(),
            item=item,
            portions=40.0,
        )
        assert not any(
            f.kind is VarianceKind.LOSING_MENU_ITEM for f in assessment.findings
        )

    def test_the_money_on_a_losing_dish_is_over_the_portions_sold(self):
        """Not the shortfall on one portion.

        The reader has to know what the dish cost over the period,
        not what it cost on one plate.
        """
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=0.40, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(),
            item=item,
            portions=40.0,
        )
        losing = [
            f for f in assessment.findings if f.kind is VarianceKind.LOSING_MENU_ITEM
        ][0]
        assert losing.amount == pytest.approx((0.515 - 0.40) * 40.0)
        assert losing.amount != pytest.approx(0.515 - 0.40)


class TestTheDormantDish:
    """A dish nobody bought."""

    def test_a_dish_nobody_bought_is_flagged_as_dormant(self):
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=0.40, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(),
            item=item,
            portions=0.0,
        )
        kinds = [f.kind for f in assessment.findings]
        assert VarianceKind.DORMANT_MENU_ITEM in kinds
        assert VarianceKind.LOSING_MENU_ITEM not in kinds

    def test_a_dish_nobody_bought_has_no_money_in_it(self):
        """Its variance is zero by definition and there is no money.

        It is still worth flagging -- a dish nobody buys is either
        mispriced or not wanted -- but it is not the biggest
        money-loser on the book, and it is not given a money figure.
        """
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=0.40, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(),
            item=item,
            portions=0.0,
        )
        dormant = [
            f for f in assessment.findings if f.kind is VarianceKind.DORMANT_MENU_ITEM
        ][0]
        assert dormant.amount == 0.0
        assert assessment.amount_at_stake == 0.0
        assert assessment.severity is Severity.NONE

    def test_a_dormant_dish_is_not_the_biggest_money_loser(self):
        """The zero-sold dish must not come out on top.

        The price is well under the cost, so if the dormant rule did
        not hold the dish would be reported as losing money on every
        portion it never sold.
        """
        flour = ingredient(standard_cost=2.00)
        dormant = menu_item(
            item_id="MENU-SOUP",
            name="Soup",
            menu_price=0.10,
            lines=(RecipeLine("ING-FLOUR", 0.250),),
        )
        selling = menu_item(
            item_id="MENU-PIE",
            name="Pie",
            menu_price=10.00,
            lines=(RecipeLine("ING-FLOUR", 0.250),),
        )
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=100.0),),
            waste_entries=(),
            menu_items=(dormant, selling),
            sales=(Sales("MENU-PIE", 100.0),),
        )
        assessments = assess(the_book)
        by_id = {a.menu_item.item_id: a for a in assessments}
        assert by_id["MENU-SOUP"].amount_at_stake == 0.0
        assert by_id["MENU-SOUP"].severity is Severity.NONE


class TestThePortionVariance:
    """The kitchen using more than the recipe says."""

    def test_using_more_than_the_recipe_says_is_a_portion_variance(self):
        flour = ingredient(standard_cost=2.00)
        item = menu_item(lines=(RecipeLine("ING-FLOUR", 0.250),))
        # 10 kg bought and no waste: the kitchen used 10 kg to make
        # 20 portions that needed 5 kg.
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(),
            item=item,
            portions=20.0,
        )
        portions = [f for f in assessment.findings if f.kind is VarianceKind.PORTION]
        assert len(portions) == 1
        assert portions[0].amount == pytest.approx(5.0 * 2.00)

    def test_using_exactly_what_the_recipe_says_is_not_a_portion_variance(self):
        """A kitchen that was right must come out right.

        There is no money in it and there is nothing to weigh the
        kitchen on, so there is no finding and no action.
        """
        flour = ingredient(standard_cost=2.00)
        item = menu_item(lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=5.0),),
            waste_entries=(),
            item=item,
            portions=20.0,
        )
        assert not any(f.kind is VarianceKind.PORTION for f in assessment.findings)
        assert assessment.action is Action.NONE
        assert assessment.severity is Severity.NONE

    def test_a_portion_variance_with_no_money_in_it_is_not_a_finding(self):
        """A finding with nothing in it is not a finding.

        The report prints money to the cent, so a variance that does
        not reach a penny is not money and there is nothing for the
        reader to act on.
        """
        flour = ingredient(standard_cost=2.00)
        item = menu_item(lines=(RecipeLine("ING-FLOUR", 0.250),))
        # 5 kg needed, 5.0000000001 kg used: a rounding artefact, not
        # a kitchen that over-ported.
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=5.0000000001),),
            waste_entries=(),
            item=item,
            portions=20.0,
        )
        assert not any(f.kind is VarianceKind.PORTION for f in assessment.findings)


class TestTheFoodCostTarget:
    """The food cost the business is aiming for."""

    def test_a_dish_over_the_target_food_cost_is_a_finding(self):
        flour = ingredient(standard_cost=2.00)
        # The dish costs 0.50 and is sold for 1.00, so the food cost
        # is fifty per cent against a target of thirty.
        item = menu_item(menu_price=1.00, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=5.0),),
            waste_entries=(),
            item=item,
            portions=20.0,
            target_food_cost=0.30,
        )
        over = [
            f for f in assessment.findings if f.kind is VarianceKind.FOOD_COST_OVER_TARGET
        ]
        assert len(over) == 1
        assert over[0].amount == pytest.approx(20.0 * 1.00 * 0.50 - 20.0 * 1.00 * 0.30)

    def test_a_dish_that_is_already_losing_money_is_not_also_over_the_target(self):
        """The same money must not be on the book twice.

        A dish that is sold for less than it costs is already reported
        with the whole of the shortfall on it. Adding the distance
        from the target on top would count the same money twice.
        """
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=0.40, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(),
            item=item,
            portions=40.0,
            target_food_cost=0.30,
        )
        kinds = [f.kind for f in assessment.findings]
        assert VarianceKind.LOSING_MENU_ITEM in kinds
        assert VarianceKind.FOOD_COST_OVER_TARGET not in kinds

    def test_a_dish_under_the_target_is_not_a_finding(self):
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=10.00, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=5.0),),
            waste_entries=(),
            item=item,
            portions=20.0,
            target_food_cost=0.30,
        )
        assert not any(
            f.kind is VarianceKind.FOOD_COST_OVER_TARGET
            for f in assessment.findings
        )


class TestTheSeverity:
    """How much a finding is worth worrying about."""

    def test_the_severity_is_cut_on_the_money_not_on_a_rate(self):
        """The band is about the size of the problem.

        A food cost percentage lives between zero and one by
        construction, so a band cut on it would call every dish the
        same. The band has to be cut on the money, which is the
        figure the row prints.
        """
        flour = ingredient(standard_cost=2.00)
        # The dish costs 0.50 and is sold for 1.00, so the food cost
        # is fifty per cent -- a high rate -- but over 20 portions
        # the money is only 4.00.
        item = menu_item(menu_price=1.00, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=5.0),),
            waste_entries=(),
            item=item,
            portions=20.0,
            target_food_cost=0.30,
            critical_value=100.0,
            high_value=50.0,
            medium_value=10.0,
        )
        assert assessment.food_cost_percent == pytest.approx(0.50)
        assert assessment.severity is Severity.LOW

    def test_a_big_loss_is_critical(self):
        """The band follows the money, up and down.

        The same dish, sold the same number of times, is a different
        size of problem depending on how many portions went through
        it. If the band were cut on anything else the two would come
        out the same.
        """
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=0.40, lines=(RecipeLine("ING-FLOUR", 0.250),))
        small = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(),
            item=item,
            portions=40.0,
            critical_value=100.0,
            high_value=50.0,
            medium_value=10.0,
        )
        # The dish costs 0.50, the allowance takes it to 0.515, and the
        # price is 0.40, so 0.115 a portion is short. Over 40
        # portions that is 4.60 -- under the medium band.
        assert small.amount_at_stake == pytest.approx(4.60)
        assert small.severity is Severity.LOW

        medium = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=100.0),),
            waste_entries=(),
            item=item,
            portions=400.0,
            critical_value=100.0,
            high_value=50.0,
            medium_value=10.0,
        )
        assert medium.amount_at_stake == pytest.approx(46.00)
        assert medium.severity is Severity.MEDIUM

        big = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=1000.0),),
            waste_entries=(),
            item=item,
            portions=4000.0,
            critical_value=100.0,
            high_value=50.0,
            medium_value=10.0,
        )
        assert big.amount_at_stake == pytest.approx(460.00)
        assert big.severity is Severity.CRITICAL

    def test_a_clean_dish_has_no_severity(self):
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=10.00, lines=(RecipeLine("ING-FLOUR", 0.250),))
        assessment = one_item(
            ingredients=(flour,),
            purchases=(purchase(quantity=5.0),),
            waste_entries=(),
            item=item,
            portions=20.0,
        )
        assert assessment.severity is Severity.NONE


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> Book:
        flour = ingredient(standard_cost=2.00)
        pie = menu_item(
            item_id="MENU-PIE",
            name="Pie",
            menu_price=10.00,
            lines=(RecipeLine("ING-FLOUR", 0.250),),
        )
        stew = menu_item(
            item_id="MENU-STEW",
            name="Stew",
            menu_price=0.40,
            lines=(RecipeLine("ING-FLOUR", 0.250),),
        )
        return book(
            ingredients=(flour,),
            purchases=(purchase(quantity=100.0),),
            waste_entries=(),
            menu_items=(pie, stew),
            sales=(Sales("MENU-PIE", 100.0), Sales("MENU-STEW", 100.0)),
        )

    def test_the_total_adds_up_the_rows(self):
        """The headline and the rows have to agree.

        A reader who adds up the findings and compares the total with
        the headline must get the same number.
        """
        assessments = assess(self._book())
        assert total_recoverable(assessments) == pytest.approx(
            sum(a.amount_at_stake for a in assessments)
        )

    def test_the_total_and_the_rows_cover_the_same_dishes(self):
        assessments = assess(self._book())
        assert len(assessments) == 2
        assert total_recoverable(assessments) == pytest.approx(
            sum(
                finding.amount
                for assessment in assessments
                for finding in assessment.findings
            )
        )

    def test_the_variance_total_adds_up_the_rows(self):
        assessments = assess(self._book())
        assert total_variance(assessments) == pytest.approx(
            sum(a.variance for a in assessments)
        )


class TestTheBook:
    """The book as a whole."""

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        """The worst dish on the book, not the first one.

        Two dishes: one loses a little, one loses a lot. The book has
        to report the big one, whichever order the dishes come in.
        """
        flour = ingredient(standard_cost=2.00)
        small = menu_item(
            item_id="MENU-SMALL",
            name="Small",
            menu_price=0.48,
            lines=(RecipeLine("ING-FLOUR", 0.250),),
        )
        big = menu_item(
            item_id="MENU-BIG",
            name="Big",
            menu_price=0.40,
            lines=(RecipeLine("ING-FLOUR", 0.250),),
        )
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=1000.0),),
            waste_entries=(),
            menu_items=(small, big),
            sales=(
                Sales("MENU-SMALL", 400.0),
                Sales("MENU-BIG", 4000.0),
            ),
            critical_value=100.0,
        )
        assert worst_severity(assess(the_book)) is Severity.CRITICAL

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_worst_severity_covers_the_ingredients_too(self):
        """The whole book, not just the dishes.

        A headline that said "the worst of them is high" while the
        most money on the book was going on an ingredient would be
        telling the reader the wrong thing about their own business.
        """
        flour = ingredient(standard_cost=2.00)
        pie = menu_item(menu_price=10.00)
        the_book = book(
            ingredients=(flour,),
            # Bought at three times the standard cost, and bought in
            # exactly the quantity the dish needs, so the dish itself
            # is clean and the only thing wrong is the price paid for
            # the ingredient.
            purchases=(purchase(quantity=40.0, unit_cost=6.00),),
            menu_items=(pie,),
            sales=(Sales("MENU-PIE", 160.0),),
            critical_value=100.0,
            high_value=50.0,
            medium_value=10.0,
        )
        items = assess(the_book)
        ingredients = assess_ingredients(the_book)
        assert worst_severity(items) is Severity.NONE
        assert worst_severity(items, ingredients) is Severity.CRITICAL

    def test_the_finding_counts_tell_the_reader_what_was_found(self):
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=0.40, lines=(RecipeLine("ING-FLOUR", 0.250),))
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=100.0),),
            waste_entries=(),
            menu_items=(item,),
            sales=(Sales(item.item_id, 400.0),),
        )
        counts = finding_counts(assess(the_book))
        assert counts[VarianceKind.LOSING_MENU_ITEM] == 1

    def test_the_losing_count_does_not_count_a_dormant_dish(self):
        """A dish nobody sold is not a dish losing money."""
        flour = ingredient(standard_cost=2.00)
        item = menu_item(menu_price=0.40, lines=(RecipeLine("ING-FLOUR", 0.250),))
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=100.0),),
            waste_entries=(),
            menu_items=(item,),
            sales=(Sales(item.item_id, 0.0),),
        )
        assessments = assess(the_book)
        assert losing_item_count(assessments) == 0
        assert dormant_item_count(assessments) == 1

    def test_the_missing_delivery_count_is_the_shortfall(self):
        """Deliveries that never made it onto the sheet.

        The business knows how many deliveries it takes to run a
        period. When the sheet shows fewer, some deliveries are
        missing from the paperwork and the food cost cannot be right.
        """
        the_book = book(
            purchases=(purchase(), purchase(quantity=5.0)),
            expected_deliveries_per_period=8,
        )
        assert missing_deliveries(the_book) == 6

    def test_there_are_no_missing_deliveries_when_the_sheet_is_complete(self):
        the_book = book(
            purchases=(purchase(),) * 8,
            expected_deliveries_per_period=8,
        )
        assert missing_deliveries(the_book) == 0
