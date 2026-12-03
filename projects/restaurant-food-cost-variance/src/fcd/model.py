"""The inputs: the ingredients, the purchases, the recipes and the sales.

A restaurant knows what a dish should cost to make. The recipe says how
much of each ingredient goes into one portion, and the ingredient list
says what the business pays for one unit of each. Multiply the two and
you have the **theoretical** food cost of the dish: what it would cost
if the kitchen made it exactly as written and paid what the business
thinks it pays.

A restaurant also knows what it actually spent. The purchases say what
came in the door and what was paid for it. The waste sheet says what
was thrown away. Add the two up and you have the **actual** food cost:
what the dish really cost.

The gap between the two is money that leaked, and it leaks in places you
can name. An ingredient's price went up and the menu was never
re-costed. The kitchen over-ports the recipe. Waste runs above the
allowance. A delivery was received but never counted in, so the cost
looks lower than it is. The same ingredient is bought from two suppliers
at two prices. A dish is sold for less than it costs to make.

This module holds those inputs and the business's own assumptions about
them. The judgement is in `engine.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class WasteReason(str, Enum):
    """Why food was thrown away.

    The reasons are not all the same to the person who has to fix
    them. Spoilage is a buying problem. Over-prep is a planning
    problem. Plate waste is a portion-size problem. Theft and a stock
    count are not waste at all in the way the others are, and they are
    kept apart so that a reader can see which of them is growing.
    """

    #: The food went off before it could be used.
    SPOILAGE = "spoilage"

    #: More was prepared than the service needed.
    OVER_PREP = "over_prep"

    #: Food was sent back or left on a plate.
    PLATE_WASTE = "plate_waste"

    #: Food was taken without being sold.
    THEFT = "theft"

    #: The stock count did not agree with the book.
    STOCK_COUNT = "stock_count"

    @property
    def name(self) -> str:
        """The reason's name, as a reader would say it.

        The raw enum value is a machine name -- ``over_prep`` -- which
        is not something to put in front of a person.
        """
        return _WASTE_REASON_NAMES[self]


class VarianceKind(str, Enum):
    """Where the money went.

    Each of these is a different person in the business with a
    different thing to do about it, which is why they are kept apart
    rather than lumped together as "variance".
    """

    #: The business paid more per unit than it expects to pay.
    PRICE = "price"

    #: More food was thrown away than the allowance allows.
    WASTE = "waste"

    #: The kitchen used more of an ingredient than the recipe says.
    PORTION = "portion"

    #: A delivery arrived and was never counted in.
    UNRECONCILED = "unreconciled"

    #: The same ingredient is being bought from two suppliers.
    SUPPLIER_SPLIT = "supplier_split"

    #: A dish is sold for less than it costs to make.
    LOSING_MENU_ITEM = "losing_menu_item"

    #: A dish is on the menu and nobody buys it.
    DORMANT_MENU_ITEM = "dormant_menu_item"

    #: A dish costs more to make than the business is aiming for.
    FOOD_COST_OVER_TARGET = "food_cost_over_target"

    @property
    def name(self) -> str:
        """The kind's name, as a reader would say it."""
        return _VARIANCE_KIND_NAMES[self]


#: What each reason for waste is called. The enum value is a machine
#: name; this is the name a person would use.
_WASTE_REASON_NAMES = {
    WasteReason.SPOILAGE: "spoilage",
    WasteReason.OVER_PREP: "over-prep",
    WasteReason.PLATE_WASTE: "plate waste",
    WasteReason.THEFT: "theft",
    WasteReason.STOCK_COUNT: "stock count",
}


#: What each kind of finding is called.
_VARIANCE_KIND_NAMES = {
    VarianceKind.PRICE: "price",
    VarianceKind.WASTE: "waste",
    VarianceKind.PORTION: "portion",
    VarianceKind.UNRECONCILED: "unreconciled delivery",
    VarianceKind.SUPPLIER_SPLIT: "supplier split",
    VarianceKind.LOSING_MENU_ITEM: "losing menu item",
    VarianceKind.DORMANT_MENU_ITEM: "dormant menu item",
    VarianceKind.FOOD_COST_OVER_TARGET: "food cost over target",
}


class Action(str, Enum):
    """What the business should do about a variance."""

    #: Re-cost the dish: the price on the menu no longer matches what
    #: the dish costs to make.
    RE_COST = "re_cost"

    #: Tighten the recipe: the kitchen is using more than the recipe
    #: says.
    TIGHTEN_RECIPE = "tighten_recipe"

    #: Go back to the supplier and get the price fixed.
    RENEGOTIATE_SUPPLIER = "renegotiate_supplier"

    #: Count the delivery in so it stops being invisible.
    FIX_DELIVERY_COUNT = "fix_delivery_count"

    #: Stop buying from one of the two suppliers.
    CONSOLIDATE_SUPPLIER = "consolidate_supplier"

    #: Move the price on the menu, or take the dish off.
    CHANGE_THE_PRICE = "change_the_price"

    #: Look at the waste sheet: something is going wrong in the kitchen.
    REVIEW_WASTE = "review_waste"

    #: Take the dish off the menu, or work out why nobody buys it.
    DORMANT = "dormant"

    #: Work the dish back towards the target food cost.
    FIX_FOOD_COST = "fix_food_cost"

    #: Nothing is wrong with this one.
    NONE = "none"


class Severity(str, Enum):
    """How much a finding is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Ingredient:
    """One thing the kitchen buys.

    The standard cost is what the business **expects** to pay for one
    unit. It is the number on the recipe sheet, and it is what the
    business believes the dish should cost. It is not the price on the
    last invoice -- when the two differ, that difference is the price
    variance the tool is looking for.
    """

    #: The business's own reference for the ingredient.
    ingredient_id: str

    #: What the kitchen calls it.
    name: str

    #: The unit the business buys it in -- "kg", "each", "litre".
    unit: str

    #: What the business expects to pay for one unit.
    standard_cost: float


@dataclass(frozen=True, slots=True)
class Purchase:
    """One delivery of one ingredient.

    A purchase is a row on the goods-in sheet. It says what came in,
    who brought it, how much of it there was, and what was paid for it.
    """

    #: The ingredient that came in.
    ingredient_id: str

    #: Who delivered it.
    supplier: str

    #: How much came in, in the ingredient's own unit.
    quantity: float

    #: What was paid for one unit of it.
    unit_cost: float

    #: The date it arrived.
    delivered_on: date

    #: Whether the delivery was counted in when it arrived.

    #: A delivery that was received but never counted in is money the
    #: business has spent and the kitchen has not booked. It shows up
    #: in the purchases and not in the stock, and the food cost looks
    #: lower than it is until somebody finds the gap. This flag is how
    #: the tool knows to look for it.
    counted_in: bool = True


@dataclass(frozen=True, slots=True)
class Waste:
    """One lot of food thrown away."""

    #: The ingredient that was thrown away.
    ingredient_id: str

    #: How much was thrown away, in the ingredient's own unit.
    quantity: float

    #: Why it was thrown away.
    reason: WasteReason

    #: The date it was thrown away.
    wasted_on: date


@dataclass(frozen=True, slots=True)
class RecipeLine:
    """One ingredient in a recipe, and how much of it goes in."""

    #: The ingredient.
    ingredient_id: str

    #: How much of it goes into one portion.
    quantity: float


@dataclass(frozen=True, slots=True)
class Recipe:
    """What goes into one portion of a dish."""

    #: The menu item this recipe is for.
    item_id: str

    #: The ingredients, and how much of each goes into one portion.
    lines: tuple[RecipeLine, ...]


@dataclass(frozen=True, slots=True)
class MenuItem:
    """One dish on the menu."""

    #: The business's own reference for the dish.
    item_id: str

    #: What it is called on the menu.
    name: str

    #: What the business charges for one portion.
    menu_price: float

    #: The recipe for one portion of it.
    recipe: Recipe


@dataclass(frozen=True, slots=True)
class Sales:
    """How many portions of one dish were sold in the period."""

    #: The menu item.
    item_id: str

    #: How many portions were sold.
    portions: float


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers anybody
    else sets, and every one of them is used by the engine. A setting
    that changes nothing would lie to the reader, so there are no
    settings here that do not change an answer.
    """

    #: How much food the business expects to throw away, as a
    #: percentage of what the dishes should have cost.
    #:
    #: This is a percentage of the **theoretical** cost, and it has to
    #: be. If it were a percentage of the actual cost then a bad month
    #: would set its own allowance: the more the kitchen threw away,
    #: the more it was allowed to throw away, and the waste would never
    #: show up as a variance at all.
    waste_allowance: float = 0.03

    #: The value bands the severity is cut at.
    critical_value: float = 2_000.0
    high_value: float = 750.0
    medium_value: float = 250.0

    #: The food cost the business is aiming for, as a percentage of
    #: the menu price.
    target_food_cost: float = 0.30

    #: How many deliveries the business expects in a period. When the
    #: sheet shows fewer deliveries than this, some deliveries are
    #: missing from the paperwork altogether, and the food cost on the
    #: period cannot be right.
    expected_deliveries_per_period: int = 8

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """Everything the tool reads, and the policy it is judged against."""

    #: The ingredients the kitchen buys.
    ingredients: tuple[Ingredient, ...] = ()

    #: The period's purchases.
    purchases: tuple[Purchase, ...] = ()

    #: The period's waste.
    waste: tuple[Waste, ...] = ()

    #: The menu.
    menu_items: tuple[MenuItem, ...] = ()

    #: The period's sales.
    sales: tuple[Sales, ...] = ()

    #: The business's own assumptions.
    policy: Policy = field(default_factory=Policy)


@dataclass(frozen=True, slots=True)
class Finding:
    """One thing where money went.

    A finding is a single thing: the price on one ingredient went up,
    the kitchen threw away more than the allowance, one delivery was
    never counted in. It says what it is, what it costs, and what the
    business should do about it.
    """

    #: What kind of thing this is.
    kind: VarianceKind

    #: What the finding is about -- an ingredient id or a menu item id.
    subject_id: str

    #: A short name for the subject, for the report.
    subject_name: str

    #: The money at stake, in the business's own currency.
    amount: float

    #: Why the tool says this is what is wrong.
    reason_text: str

    #: What the business should do about it.
    action_text: str

    #: The action, in the form the report prints.
    action: Action


@dataclass(frozen=True, slots=True)
class ItemAssessment:
    """What the tool worked out about one menu item."""

    #: The menu item.
    menu_item: MenuItem

    #: How many portions were sold in the period.
    portions_sold: float

    #: What the dish should have cost to make, at the recipe and the
    #: standard costs.
    theoretical_cost: float

    #: What it did cost to make: the food that went into it, plus the
    #: food that was thrown away.
    actual_cost: float

    #: The gap between the two. Negative when the dish cost less than
    #: the recipe says it should.
    variance: float

    #: The food cost as a percentage of the menu price.
    food_cost_percent: float | None

    #: What one portion should cost to make once the waste allowance
    #: is added on. This is the figure a dish is judged against, and it
    #: is a per-portion figure like the menu price it is compared with.
    cost_with_allowance: float

    #: How much the business makes on one portion, once the dish has
    #: cost what it costs.
    margin_per_portion: float | None

    #: What the tool found on this item.
    findings: tuple[Finding, ...]

    #: What the business should do about this item.
    action: Action

    #: How much this item is worth worrying about.
    severity: Severity

    @property
    def amount_at_stake(self) -> float:
        """The money the reader weighs this item by.

        This is the sum of the findings on the item, and it is the
        same figure the severity band is cut on and the same figure
        the report prints beside the item. A reader who adds up the
        findings, compares the total with the headline, and reads the
        severity has to get the same answer three times.

        It is not the net variance. A dish that is over-ported and
        another that is under-ported would net off against each
        other, and the reader would be left with a number that says
        nothing about either of them.
        """
        return sum(finding.amount for finding in self.findings)


@dataclass(frozen=True, slots=True)
class IngredientAssessment:
    """What the tool worked out about one ingredient."""

    #: The ingredient.
    ingredient: Ingredient

    #: How much was bought, in the ingredient's own unit.
    quantity_bought: float

    #: What the business expected to pay for all of it.
    theoretical_cost: float

    #: What it actually paid for all of it.
    actual_cost: float

    #: The gap between the two.
    variance: float

    #: How much of the ingredient was thrown away.
    waste_quantity: float

    #: What the waste cost, at the standard cost.
    waste_cost: float

    #: The money the waste allowance allows on this ingredient.
    allowance: float

    #: What the tool found on this ingredient.
    findings: tuple[Finding, ...]

    #: What the business should do about this ingredient.
    action: Action

    #: How much this ingredient is worth worrying about.
    severity: Severity

    @property
    def amount_at_stake(self) -> float:
        """The money the reader weighs this ingredient by.

        This is the money that can be recovered, and it is the sum of
        the findings on this ingredient. It is not the net variance:
        a delivery that was never counted in can make the net variance
        look better than it is, and the reader needs the gross figure
        to see how much is actually there.
        """
        return sum(finding.amount for finding in self.findings)
