#!/usr/bin/env python3
"""The demo.

A period's purchases, waste, recipes and sales, and the report on them.
The README quotes this output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fcd import (  # noqa: E402
    Book,
    Ingredient,
    MenuItem,
    Policy,
    Purchase,
    Recipe,
    RecipeLine,
    Sales,
    Waste,
    WasteReason,
    assess,
    assess_ingredients,
    render_report,
)


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        waste_allowance=0.03,
        critical_value=150.0,
        high_value=90.0,
        medium_value=40.0,
        target_food_cost=0.30,
        expected_deliveries_per_period=8,
        as_at=date(2026, 3, 1),
    )

    ingredients = (
        Ingredient("ING-BEEF", "Beef sirloin", "kg", 14.00),
        Ingredient("ING-BUTTER", "Butter", "kg", 9.40),
        Ingredient("ING-CHICK", "Chicken breast", "kg", 8.50),
        Ingredient("ING-FLOUR", "Plain flour", "kg", 1.20),
        Ingredient("ING-TOMATO", "Tinned tomatoes", "case", 11.50),
        Ingredient("ING-OIL", "Olive oil", "litre", 7.80),
        Ingredient("ING-RICE", "Basmati rice", "kg", 2.60),
        Ingredient("ING-CREAM", "Double cream", "litre", 3.40),
        Ingredient("ING-CHEDDAR", "Mature cheddar", "kg", 11.00),
        Ingredient("ING-STOCK", "Chicken stock", "litre", 0.90),
    )

    purchases = (
        # Beef, one supplier, counted in, on the standard price. The
        # kitchen used exactly what it needed.
        Purchase("ING-BEEF", "Ashfield Meats", 30.0, 14.00, date(2026, 2, 3)),
        # Butter, on the standard price.
        Purchase("ING-BUTTER", "Mill Lane Foods", 7.6, 9.40, date(2026, 2, 5)),
        # Chicken, one supplier, counted in, on the standard price. The
        # kitchen used more than the recipe says.
        Purchase("ING-CHICK", "Brookside Poultry", 100.0, 8.50, date(2026, 2, 4)),
        # Flour, on the standard price, with a little over-bought and
        # thrown away as over-prep.
        Purchase("ING-FLOUR", "Mill Lane Foods", 48.5, 1.20, date(2026, 2, 5)),
        # Tomatoes: the price has gone up and the menu has not been
        # re-costed. One supplier, counted in.
        Purchase("ING-TOMATO", "Crown Imports", 34.1, 16.20, date(2026, 2, 6)),
        # Olive oil: bought from two suppliers at two prices. The worse
        # one is over the standard cost.
        Purchase("ING-OIL", "Crown Imports", 6.9, 7.80, date(2026, 2, 6)),
        Purchase("ING-OIL", "Sunrise Oils", 6.0, 11.90, date(2026, 2, 20)),
        # Rice: a delivery that arrived and was never counted in.
        Purchase(
            "ING-RICE",
            "Mill Lane Foods",
            36.0,
            2.60,
            date(2026, 2, 25),
            counted_in=False,
        ),
        # Cream: a small overpayment, inside the noise.
        Purchase("ING-CREAM", "Brookside Poultry", 15.6, 3.48, date(2026, 2, 11)),
        # Cheddar and stock, bought in, on the standard price.
        Purchase("ING-CHEDDAR", "Mill Lane Foods", 18.6, 11.00, date(2026, 2, 5)),
        Purchase("ING-STOCK", "Mill Lane Foods", 84.0, 0.90, date(2026, 2, 5)),
    )

    waste = (
        # Chicken thrown away, well above the allowance.
        Waste("ING-CHICK", 9.0, WasteReason.SPOILAGE, date(2026, 2, 18)),
        Waste("ING-CHICK", 4.0, WasteReason.PLATE_WASTE, date(2026, 2, 21)),
        # A little flour waste, inside the allowance.
        Waste("ING-FLOUR", 2.0, WasteReason.OVER_PREP, date(2026, 2, 12)),
    )

    menu_items = (
        # A well-run item. The recipe is right and the price is right.
        MenuItem(
            "MENU-BEEF",
            "Sirloin steak",
            11.50,
            Recipe(
                "MENU-BEEF",
                (
                    RecipeLine("ING-BEEF", 0.250),
                    RecipeLine("ING-BUTTER", 0.020),
                    RecipeLine("ING-STOCK", 0.150),
                ),
            ),
        ),
        # A menu item losing money: the price was set years ago and
        # the ingredient prices have crept up past it. Nobody has
        # re-costed the dish. The food in it costs more than the
        # business charges for it, which is why it is on the list at
        # all.
        MenuItem(
            "MENU-CHICK",
            "Buttered chicken",
            3.10,
            Recipe(
                "MENU-CHICK",
                (
                    RecipeLine("ING-CHICK", 0.300),
                    RecipeLine("ING-BUTTER", 0.020),
                    RecipeLine("ING-CREAM", 0.060),
                    RecipeLine("ING-STOCK", 0.150),
                ),
            ),
        ),
        # The dish with the big waste in it.
        MenuItem(
            "MENU-PASTA",
            "Tomato pasta",
            8.50,
            Recipe(
                "MENU-PASTA",
                (
                    RecipeLine("ING-FLOUR", 0.150),
                    RecipeLine("ING-TOMATO", 0.110),
                    RecipeLine("ING-OIL", 0.030),
                    RecipeLine("ING-CHEDDAR", 0.060),
                ),
            ),
        ),
        # A second dish, well run, sharing the olive oil.
        MenuItem(
            "MENU-RICE",
            "Pilaf rice",
            3.20,
            Recipe(
                "MENU-RICE",
                (
                    RecipeLine("ING-RICE", 0.200),
                    RecipeLine("ING-OIL", 0.020),
                    RecipeLine("ING-STOCK", 0.150),
                ),
            ),
        ),
        # Nobody buys this one. It has been on the menu all period.
        MenuItem(
            "MENU-SOUP",
            "Cream of chicken soup",
            6.20,
            Recipe(
                "MENU-SOUP",
                (
                    RecipeLine("ING-CHICK", 0.150),
                    RecipeLine("ING-CREAM", 0.090),
                    RecipeLine("ING-STOCK", 0.200),
                ),
            ),
        ),
    )

    sales = (
        Sales("MENU-BEEF", 120.0),
        Sales("MENU-CHICK", 260.0),
        Sales("MENU-PASTA", 310.0),
        Sales("MENU-RICE", 180.0),
        Sales("MENU-SOUP", 0.0),
    )

    return Book(
        ingredients=ingredients,
        purchases=purchases,
        waste=waste,
        menu_items=menu_items,
        sales=sales,
        policy=policy,
    )


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    ingredient_assessments = assess_ingredients(book)
    print(render_report(book, assessments, ingredient_assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
