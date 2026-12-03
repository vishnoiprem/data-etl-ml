"""What the reader sees.

The engine can be right and the report can still be wrong. A report
that says two contradictory things at once is worse than no report,
because the reader has no way of knowing which half to believe. These
tests are about the page: the numbers on it, the order they come in,
and the promises the page makes about itself.
"""

from __future__ import annotations

from datetime import date

import pytest

from fcd import (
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
    render_book,
    render_ingredient,
    render_ingredients,
    render_item,
    render_items,
    render_report,
)

WHEN = date(2026, 2, 25)


def policy(**overrides) -> Policy:
    """The business's own assumptions, with the defaults for a test."""
    settings = {
        "waste_allowance": 0.03,
        "critical_value": 150.0,
        "high_value": 90.0,
        "medium_value": 40.0,
        "target_food_cost": 0.30,
        "expected_deliveries_per_period": 8,
        "as_at": WHEN,
    }
    settings.update(overrides)
    return Policy(**settings)


def ingredient(
    ingredient_id: str = "ING-FLOUR",
    name: str = "Plain flour",
    unit: str = "kg",
    standard_cost: float = 2.00,
) -> Ingredient:
    """One thing the kitchen buys."""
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
    """One delivery."""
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
    quantity: float = 2.0,
    reason: WasteReason = WasteReason.SPOILAGE,
) -> Waste:
    """One lot of food thrown away."""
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
    lines: tuple[RecipeLine, ...] | None = None,
) -> MenuItem:
    """One dish on the menu."""
    if lines is None:
        lines = (RecipeLine("ING-FLOUR", 0.250),)
    return MenuItem(
        item_id=item_id,
        name=name,
        menu_price=menu_price,
        recipe=Recipe(item_id=item_id, lines=lines),
    )


def book(
    ingredients: tuple[Ingredient, ...] = (),
    purchases: tuple[Purchase, ...] = (),
    waste_entries: tuple[Waste, ...] = (),
    menu_items: tuple[MenuItem, ...] = (),
    sales: tuple[Sales, ...] = (),
    **policy_overrides,
) -> Book:
    """The whole book."""
    return Book(
        ingredients=ingredients,
        purchases=purchases,
        waste=waste_entries,
        menu_items=menu_items,
        sales=sales,
        policy=policy(**policy_overrides),
    )


class TestTheHeadline:
    """The block at the top of the page."""

    def _demo_book(self) -> Book:
        flour = ingredient()
        pie = menu_item()
        return book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(waste(quantity=2.0),),
            menu_items=(pie,),
            sales=(Sales("MENU-PIE", 40.0),),
        )

    def test_it_says_how_many_dishes_and_ingredients_it_covers(self):
        """A total with no count on it is a total about nothing."""
        the_book = self._demo_book()
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "1 dishes on the menu" in text
        assert "1 ingredients bought in the period" in text

    def test_it_says_the_period_it_is_about(self):
        """The date the review is done as at.

        A page about a period that does not say which period it is
        about cannot be filed, and two periods side by side cannot be
        told apart.
        """
        the_book = self._demo_book()
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "the review is done as at 2026-02-25" in text

    def test_it_does_not_say_the_period_when_there_is_none(self):
        the_book = self._demo_book()
        the_book = Book(
            ingredients=the_book.ingredients,
            purchases=the_book.purchases,
            waste=the_book.waste,
            menu_items=the_book.menu_items,
            sales=the_book.sales,
            policy=Policy(),
        )
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "the review is done as at" not in text

    def test_the_totals_say_how_many_rows_they_cover(self):
        """Each total says which rows it is about.

        The reader adds the rows up and compares the total with the
        headline. If the total was about a different set of rows from
        the one printed underneath it, the two would not agree and the
        reader would be right to stop trusting the page.
        """
        the_book = self._demo_book()
        items = assess(the_book)
        ingredients = assess_ingredients(the_book)
        text = render_book(the_book, items, ingredients)
        assert "the 1 dishes came to over the theoretical" in text
        assert "the findings on the 1 dishes add up to" in text
        assert "the findings on the 1 ingredients add up to" in text

    def test_it_says_the_worst_severity_on_the_book(self):
        the_book = self._demo_book()
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "the worst of them is" in text

    def test_it_counts_the_dishes_nobody_bought(self):
        """A dish nobody sold is a fact about the menu."""
        flour = ingredient()
        soup = menu_item(item_id="MENU-SOUP", name="Soup")
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            menu_items=(soup,),
            sales=(),
        )
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "1 of the dishes nobody bought" in text

    def test_it_counts_the_dishes_that_are_losing_money(self):
        flour = ingredient()
        pie = menu_item(menu_price=0.40)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            menu_items=(pie,),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "1 of the dishes are losing money" in text

    def test_it_counts_the_dishes_that_are_clean(self):
        flour = ingredient()
        pie = menu_item(menu_price=10.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            menu_items=(pie,),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "1 of the dishes are clean" in text

    def test_it_says_when_deliveries_are_missing_from_the_sheet(self):
        """A short sheet means the food cost on the period cannot be right."""
        flour = ingredient()
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            expected_deliveries_per_period=8,
        )
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "7 deliveries are missing from the sheet" in text
        assert "cannot be right" in text

    def test_it_does_not_say_deliveries_are_missing_when_the_sheet_is_complete(self):
        flour = ingredient()
        the_book = book(
            ingredients=(flour,),
            purchases=tuple(purchase(quantity=1.0) for _ in range(8)),
            expected_deliveries_per_period=8,
        )
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "deliveries are missing" not in text

    def test_it_says_what_was_found(self):
        """The reader wants to know what the tool was looking for."""
        flour = ingredient()
        pie = menu_item(menu_price=0.40)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            waste_entries=(waste(quantity=2.0),),
            menu_items=(pie,),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        assert "the findings on the dishes are:" in text
        assert "losing_menu_item" in text
        assert "the findings on the ingredients are:" in text
        assert "waste" in text


class TestTheAttentionList:
    """The list of things to look at."""

    def _book_with_two_dishes(self) -> Book:
        flour = ingredient()
        pie = menu_item(item_id="MENU-PIE", name="Pie", menu_price=0.48)
        stew = menu_item(item_id="MENU-STEW", name="Stew", menu_price=0.40)
        return book(
            ingredients=(flour,),
            purchases=(purchase(quantity=1000.0),),
            menu_items=(pie, stew),
            sales=(Sales("MENU-PIE", 40.0), Sales("MENU-STEW", 4000.0)),
        )

    def test_the_worst_dish_comes_first(self):
        """The reader opens the top line. It has to be the worst one."""
        the_book = self._book_with_two_dishes()
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        rows = [line for line in attention.splitlines() if line.strip()]
        assert "MENU-STEW" in rows[0]
        assert "MENU-PIE" in rows[-1]

    def test_a_dish_with_no_money_in_it_says_so(self):
        """Not a zero.

        A zero beside a dormant dish would read as "nothing to lose
        here", which is the wrong thing to say about a dish nobody
        buys.

        The check is on the row in the list of things to look at, not
        on the page. The same words turn up in the explanation of the
        finding further down, and a test that looked at the whole page
        would pass either way.
        """
        flour = ingredient()
        soup = menu_item(item_id="MENU-SOUP", name="Soup")
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            menu_items=(soup,),
            sales=(),
        )
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        row = next(line for line in attention.splitlines() if "MENU-SOUP" in line)
        assert "no money in it" in row
        assert "0.00" not in row

    def test_the_clean_dishes_are_left_out(self):
        """A dish with nothing wrong with it is not on a list of
        things to look at."""
        flour = ingredient()
        pie = menu_item(menu_price=10.00)
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            menu_items=(pie,),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        text = render_book(the_book, assess(the_book), assess_ingredients(the_book))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "MENU-PIE" not in attention

    def test_the_row_carries_the_amount_the_severity_was_cut_on(self):
        """The same figure twice.

        A reader who adds the findings up, compares the total with the
        headline, and reads the severity has to get the same answer
        three times.
        """
        the_book = self._book_with_two_dishes()
        items = assess(the_book)
        text = render_book(the_book, items, assess_ingredients(the_book))
        stew = next(a for a in items if a.menu_item.item_id == "MENU-STEW")
        assert f"{stew.amount_at_stake:,.2f}" in text


class TestTheDishBlock:
    """One dish's block on the page."""

    def _assessment(self, **overrides):
        flour = ingredient()
        pie = menu_item(**overrides.pop("item_overrides", {}))
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            menu_items=(pie,),
            sales=(Sales("MENU-PIE", 40.0),),
            **overrides,
        )
        return assess(the_book)[0], the_book.policy

    def test_it_shows_the_price_and_the_cost(self):
        assessment, policy = self._assessment()
        text = "\n".join(render_item(assessment, policy))
        assert "menu price       10.00" in text
        assert "portions sold    40" in text

    def test_it_shows_the_cost_with_the_allowance_on_it(self):
        """The figure the dish is judged against."""
        assessment, policy = self._assessment()
        text = "\n".join(render_item(assessment, policy))
        assert "with allowance" in text

    def test_a_dish_nobody_bought_has_no_food_cost_percentage(self):
        """There is no revenue, so there is no percentage.

        Printing a figure here would put a number on a dish that
        nobody ordered.
        """
        flour = ingredient()
        soup = menu_item(item_id="MENU-SOUP", name="Soup")
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            menu_items=(soup,),
            sales=(),
        )
        assessment = assess(the_book)[0]
        text = "\n".join(render_item(assessment, the_book.policy))
        assert "not available, nothing was sold" in text
        assert "food cost        0.0 per cent" not in text

    def test_it_says_when_there_is_no_finding(self):
        assessment, policy = self._assessment()
        text = "\n".join(render_item(assessment, policy))
        assert "finding          none" in text

    def test_it_shows_what_to_do_under_the_finding(self):
        assessment, policy = self._assessment(item_overrides={"menu_price": 0.40})
        text = "\n".join(render_item(assessment, policy))
        assert "WHAT TO DO" in text
        assert "losing_menu_item" in text


class TestTheIngredientBlock:
    """One ingredient's block on the page."""

    def _assessment(self, **overrides):
        flour = ingredient()
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0, unit_cost=3.00),),
            waste_entries=(waste(quantity=2.0),),
            **overrides,
        )
        return assess_ingredients(the_book)[0], the_book.policy

    def test_it_shows_the_standard_cost_and_what_was_paid(self):
        assessment, policy = self._assessment()
        text = "\n".join(render_ingredient(assessment, policy))
        assert "standard cost    2.00 per kg" in text
        assert "bought           10.00 kg" in text

    def test_it_shows_the_waste_and_the_allowance_side_by_side(self):
        """The reader has to see both to see whether the waste is over."""
        assessment, policy = self._assessment()
        text = "\n".join(render_ingredient(assessment, policy))
        assert "waste cost       4.00" in text
        assert "allowance        0.60" in text

    def test_the_ingredients_are_ordered_by_the_money(self):
        """The biggest first, because that is the one to look at."""
        flour = ingredient()
        beef = ingredient(ingredient_id="ING-BEEF", name="Beef", standard_cost=14.00)
        the_book = book(
            ingredients=(flour, beef),
            purchases=(
                purchase(quantity=10.0, unit_cost=3.00),
                purchase(ingredient_id="ING-BEEF", quantity=10.0, unit_cost=16.00),
            ),
        )
        text = render_ingredients(assess_ingredients(the_book), the_book.policy)
        assert text.index("ING-BEEF") < text.index("ING-FLOUR")


class TestTheWholePage:
    """The page as a whole."""

    def test_it_has_the_sections_the_reader_needs(self):
        the_book = book(
            ingredients=(ingredient(),),
            purchases=(purchase(quantity=10.0),),
            menu_items=(menu_item(),),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        text = render_report(
            the_book,
            assess(the_book),
            assess_ingredients(the_book),
            the_book.policy,
        )
        for heading in (
            "RESTAURANT FOOD COST VARIANCE",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE FINDINGS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE DISHES",
            "THE INGREDIENTS",
        ):
            assert heading in text

    def test_every_kind_of_finding_is_explained(self):
        """A finding with no explanation is a mystery on the page."""
        the_book = book(
            ingredients=(ingredient(),),
            purchases=(purchase(quantity=10.0),),
            menu_items=(menu_item(),),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        text = render_report(
            the_book,
            assess(the_book),
            assess_ingredients(the_book),
            the_book.policy,
        )
        for kind in VarianceKind:
            assert kind.value in text

    def test_the_money_is_shown_to_the_penny(self):
        """A figure the reader cannot check is a figure they will not trust."""
        the_book = book(
            ingredients=(ingredient(),),
            purchases=(purchase(quantity=10.0, unit_cost=3.00),),
            menu_items=(menu_item(),),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        text = render_report(
            the_book,
            assess(the_book),
            assess_ingredients(the_book),
            the_book.policy,
        )
        assert "10.00" in text
        assert "10.0" not in text.replace("10.00", "").replace("10.0 ", "")

    def test_the_page_says_the_same_thing_as_the_headline(self):
        """The total at the top and the rows underneath must agree."""
        the_book = book(
            ingredients=(ingredient(),),
            purchases=(purchase(quantity=100.0, unit_cost=3.00),),
            waste_entries=(waste(quantity=2.0),),
            menu_items=(menu_item(menu_price=0.40),),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        items = assess(the_book)
        ingredients = assess_ingredients(the_book)
        text = render_report(the_book, items, ingredients, the_book.policy)
        expected = sum(f.amount for a in items for f in a.findings)
        assert f"{expected:,.2f} is what the findings on the 1 dishes add up to" in text

    def test_the_severities_are_all_explained(self):
        the_book = book(
            ingredients=(ingredient(),),
            purchases=(purchase(quantity=10.0),),
            menu_items=(menu_item(),),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        text = render_report(
            the_book,
            assess(the_book),
            assess_ingredients(the_book),
            the_book.policy,
        )
        for severity in Severity:
            assert severity.value in text


class TestTheDishesSection:
    """The rows of dishes underneath the headline."""

    def test_the_clean_dishes_are_still_shown(self):
        """The reader is told what is clean as well as what is not.

        A section of dishes that only lists the problems cannot be
        used to check that a dish that was fine yesterday is fine
        today.
        """
        flour = ingredient()
        pie = menu_item()
        the_book = book(
            ingredients=(flour,),
            purchases=(purchase(quantity=10.0),),
            menu_items=(pie,),
            sales=(Sales("MENU-PIE", 40.0),),
        )
        text = render_items(assess(the_book), the_book.policy)
        assert "MENU-PIE" in text
        assert "finding          none" in text
