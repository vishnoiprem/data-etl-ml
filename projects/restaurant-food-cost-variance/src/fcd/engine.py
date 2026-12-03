"""The judgement.

Where the food cost went, and what to do about it.

The rule that matters most in this file is the first one: the
theoretical cost of a dish is the recipe cost multiplied by the
portions **sold**. It is not multiplied by what was bought. A kitchen
that buys twice what it sells has not had a good month -- it has had a
month where it threw half of it away -- and a tool that multiplies the
recipe by the purchases will report that perfect month as perfect,
because the purchases and the usage would cancel out. So the theory is
driven by what was sold, and everything else is measured against it.

There are two levels to the book, and they are two different books
made of the same ingredients.

**The ingredients.** What the business paid against what it expected
to pay, what was thrown away against what the allowance allows, what
was never counted in, and where the same thing is bought from two
suppliers.

**The dishes.** What a portion of a dish should cost to make, what it
really cost, and which dishes are sold for less than they cost.

The two levels are joined by one step. For each ingredient the tool
works out what the business **consumed** in the period -- what came
in, less what was thrown away -- and what that cost per unit at the
prices actually paid. The dishes are then costed at those real prices,
and the gap against the recipe at standard prices is the portion and
waste variance the kitchen is responsible for.
"""

from __future__ import annotations

from fcd.model import (
    Action,
    Book,
    Finding,
    Ingredient,
    IngredientAssessment,
    ItemAssessment,
    MenuItem,
    Policy,
    Purchase,
    Recipe,
    Severity,
    VarianceKind,
    Waste,
    WasteReason,
)


#: The order the severities are written down in.
_SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
    Severity.NONE: 4,
}


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much a finding is worth worrying about.

    The band is cut on the **money at stake** -- the same figure the
    row prints. It is not cut on a rate.

    This is worth being explicit about, because a rate is the more
    obvious thing to reach for and it is the wrong one. A food cost
    percentage is a percentage of the menu price by construction, so
    it lives between zero and one and can never tell a reader which
    dish to open: a dish with a ninety per cent food cost on a twelve
    pound plate leaks eleven pounds, and a dish with a thirty-one per
    cent food cost on a ninety pound plate leaks two pounds and
    eighty. Band on the rate and the two come out the same. Band on
    the money and the reader knows which plate to look at.
    """
    if amount >= policy.critical_value:
        return Severity.CRITICAL
    if amount >= policy.high_value:
        return Severity.HIGH
    if amount >= policy.medium_value:
        return Severity.MEDIUM
    if amount > 0.0:
        return Severity.LOW
    return Severity.NONE


def _recipe_cost(recipe: Recipe, ingredients: dict[str, Ingredient]) -> float:
    """What one portion of a dish should cost to make.

    The recipe says how much of each ingredient goes in, and the
    ingredient list says what the business expects to pay for one unit.
    Multiply the two and add them up: that is the theoretical cost of
    one portion.
    """
    total = 0.0
    for line in recipe.lines:
        ingredient = ingredients.get(line.ingredient_id)
        if ingredient is None:
            # A recipe line naming an ingredient the business does not
            # sell is a hole in the data. There is no cost to work out
            # for it, so it carries nothing rather than carrying a
            # guess.
            continue
        total += line.quantity * ingredient.standard_cost
    return total


def _portion_counts(book: Book) -> dict[str, float]:
    """How many portions of each dish were sold.

    Sales that name a dish that is not on the menu are ignored: there
    is no recipe for them and no cost to work out.
    """
    item_ids = {item.item_id for item in book.menu_items}
    counts: dict[str, float] = {}
    for sale in book.sales:
        if sale.item_id not in item_ids:
            continue
        counts[sale.item_id] = counts.get(sale.item_id, 0.0) + sale.portions
    return counts


def _price_findings(
    ingredient: Ingredient,
    purchases: tuple[Purchase, ...],
) -> list[Finding]:
    """What the business paid against what it expected to pay.

    The standard cost is what the business believes it pays for one
    unit. Where the invoice says more than that, the gap is money that
    has leaked out of the dish and nobody has re-costed it.

    There is one thing this rule will not do: compare one supplier
    against another. An ingredient bought from two suppliers is a
    separate finding, and it is measured against the standard cost
    like everything else. If the worse supplier were measured against
    the better one, then the better supplier would set the standard and
    the worse one would look fine -- and the worse one is the one that
    has to be changed.
    """
    # A delivery that was never counted in is not in this figure. It
    # is money the business has lost, but it is lost in one place and
    # one place only: the unreconciled delivery. Counting it here as
    # well would put the same money on the book twice and the total
    # would overstate what the business has lost.
    counted = [p for p in purchases if p.counted_in]
    if not counted:
        return []
    paid = sum(p.quantity * p.unit_cost for p in counted)
    expected = sum(p.quantity * ingredient.standard_cost for p in counted)
    over = paid - expected
    if over <= 0.0:
        return []

    highest = max(counted, key=lambda p: p.unit_cost)
    return [
        Finding(
            kind=VarianceKind.PRICE,
            subject_id=ingredient.ingredient_id,
            subject_name=ingredient.name,
            amount=over,
            reason_text=(
                f"The business paid {paid:,.2f} for "
                f"{sum(p.quantity for p in counted):,.2f} {ingredient.unit} of "
                f"{ingredient.name} and expected to pay {expected:,.2f}. "
                f"The most expensive delivery came from {highest.supplier} at "
                f"{highest.unit_cost:,.2f} per {ingredient.unit} against a "
                f"standard cost of {ingredient.standard_cost:,.2f}. "
                f"The dishes that use it have not been re-costed since the "
                f"price moved."
            ),
            action_text=(
                f"Re-cost the dishes that use {ingredient.name}, and put "
                f"{highest.supplier} on the price list next time the "
                f"standard cost is set."
            ),
            action=Action.RE_COST,
        )
    ]


def _supplier_split_findings(
    ingredient: Ingredient,
    purchases: tuple[Purchase, ...],
) -> list[Finding]:
    """The same ingredient bought from two suppliers.

    Buying the same thing from two suppliers at two prices is how a
    price rise gets missed: one order comes in at the old price, the
    other at the new one, and the average sits in between.

    The comparison is against the **standard cost**, not against the
    other supplier's price. If it were measured against the cheaper
    supplier, then the cheaper supplier would set the standard and the
    more expensive one would look acceptable -- which is exactly the
    one that needs fixing.
    """
    suppliers = sorted({p.supplier for p in purchases})
    if len(suppliers) < 2:
        return []

    by_supplier: dict[str, float] = {}
    for purchase in purchases:
        by_supplier[purchase.supplier] = (
            by_supplier.get(purchase.supplier, 0.0)
            + purchase.quantity * purchase.unit_cost
        )
    worst = max(by_supplier, key=lambda s: by_supplier[s])
    best = min(by_supplier, key=lambda s: by_supplier[s])

    # The money in the gap is what the more expensive supplier's
    # deliveries cost above the standard cost of the ingredient.
    worst_purchases = [p for p in purchases if p.supplier == worst]
    paid = sum(p.quantity * p.unit_cost for p in worst_purchases)
    expected = sum(p.quantity * ingredient.standard_cost for p in worst_purchases)
    over = paid - expected
    if over <= 0.0:
        # The more expensive supplier is still at or under the standard
        # cost, so the split is a tidiness problem and not a money
        # problem. There is no money to report.
        return []

    return [
        Finding(
            kind=VarianceKind.SUPPLIER_SPLIT,
            subject_id=ingredient.ingredient_id,
            subject_name=ingredient.name,
            amount=over,
            reason_text=(
                f"{ingredient.name} is bought from {len(suppliers)} suppliers: "
                f"{', '.join(suppliers)}. The deliveries from {worst} cost "
                f"{by_supplier[worst]:,.2f} and the deliveries from {best} cost "
                f"{by_supplier[best]:,.2f}. {worst} is {over:,.2f} over the "
                f"standard cost of {ingredient.standard_cost:,.2f} per "
                f"{ingredient.unit}."
            ),
            action_text=(
                f"Buy all the {ingredient.name} from {best} and renegotiate "
                f"or drop {worst}."
            ),
            action=Action.CONSOLIDATE_SUPPLIER,
        )
    ]


def _unreconciled_findings(
    ingredient: Ingredient,
    purchases: tuple[Purchase, ...],
) -> list[Finding]:
    """A delivery that was received but never counted in.

    This is its own finding, and it is deliberately kept apart from the
    price variance. The two are about the same deliveries and they
    would otherwise be counted twice: an uncounted delivery that was
    also overpriced would put the same money on the book as a price
    variance and as an unreconciled delivery, and the total would
    overstate what the business has lost.

    The money at stake is what the delivery cost. It is money the
    business has paid and the kitchen has not booked, so the food cost
    on this period is lower than it is until the gap is found.
    """
    uncounted = [p for p in purchases if not p.counted_in]
    if not uncounted:
        return []

    paid = sum(p.quantity * p.unit_cost for p in uncounted)
    suppliers = sorted({p.supplier for p in uncounted})
    many = len(uncounted) != 1
    return [
        Finding(
            kind=VarianceKind.UNRECONCILED,
            subject_id=ingredient.ingredient_id,
            subject_name=ingredient.name,
            amount=paid,
            reason_text=(
                f"{len(uncounted)} deliver{'ies' if many else 'y'} of "
                f"{ingredient.name} from {', '.join(suppliers)} arrived in the "
                f"period and {'were' if many else 'was'} never counted in. "
                f"The business has paid {paid:,.2f} for "
                f"{'them' if many else 'it'} and the kitchen has not booked "
                f"{'them' if many else 'it'}, so the food cost on this period "
                f"is lower than it really is by that much."
            ),
            action_text=(
                f"Count the outstanding {ingredient.name} deliveries in and "
                f"close the gap with {', '.join(suppliers)}."
            ),
            action=Action.FIX_DELIVERY_COUNT,
        )
    ]


def _waste_findings(
    ingredient: Ingredient,
    waste: tuple[Waste, ...],
    allowance: float,
) -> list[Finding]:
    """Food thrown away against what the business expects to lose.

    The allowance is a percentage of the **theoretical** cost of the
    food, never of the actual cost. If it were a percentage of the
    actual cost then a bad month would set its own allowance: the more
    the kitchen threw away, the more it was allowed to throw away, and
    the waste would never show up at all.
    """
    if not waste:
        return []

    wasted_quantity = sum(w.quantity for w in waste)
    waste_cost = wasted_quantity * ingredient.standard_cost
    over = waste_cost - allowance
    if over <= 0.0:
        # Inside the allowance. There is nothing wrong here, so there
        # is no money to report and no action to give.
        return []

    by_reason: dict[WasteReason, float] = {}
    for entry in waste:
        by_reason[entry.reason] = by_reason.get(entry.reason, 0.0) + (
            entry.quantity * ingredient.standard_cost
        )
    worst_reason = max(by_reason, key=lambda r: by_reason[r])
    worst_cost = by_reason[worst_reason]

    return [
        Finding(
            kind=VarianceKind.WASTE,
            subject_id=ingredient.ingredient_id,
            subject_name=ingredient.name,
            amount=over,
            reason_text=(
                f"{wasted_quantity:,.2f} {ingredient.unit} of {ingredient.name} "
                f"was thrown away, which is {waste_cost:,.2f} at the standard "
                f"cost. The allowance for {ingredient.name} in this period is "
                f"{allowance:,.2f}, so {over:,.2f} of food was thrown away "
                f"that should not have been. Most of it was {worst_reason.name} "
                f"at {worst_cost:,.2f}."
            ),
            action_text=(
                f"Look at the {worst_reason.name} on the waste sheet for "
                f"{ingredient.name} and stop it happening."
            ),
            action=Action.REVIEW_WASTE,
        )
    ]


def assess_ingredient(
    ingredient: Ingredient,
    purchases: tuple[Purchase, ...],
    waste: tuple[Waste, ...],
    allowance: float,
    policy: Policy,
) -> IngredientAssessment:
    """Work out what went wrong with one ingredient."""
    findings: list[Finding] = []
    findings.extend(_price_findings(ingredient, purchases))
    findings.extend(_supplier_split_findings(ingredient, purchases))
    findings.extend(_unreconciled_findings(ingredient, purchases))
    findings.extend(_waste_findings(ingredient, waste, allowance))

    quantity_bought = sum(p.quantity for p in purchases)
    theoretical_cost = sum(
        p.quantity * ingredient.standard_cost for p in purchases
    )
    actual_cost = sum(p.quantity * p.unit_cost for p in purchases)

    wasted_quantity = sum(w.quantity for w in waste)
    waste_cost = wasted_quantity * ingredient.standard_cost

    amount_at_stake = sum(finding.amount for finding in findings)
    severity = _severity_for(amount_at_stake, policy)

    if not findings:
        action = Action.NONE
    elif any(f.action is Action.FIX_DELIVERY_COUNT for f in findings):
        action = Action.FIX_DELIVERY_COUNT
    elif any(f.action is Action.CONSOLIDATE_SUPPLIER for f in findings):
        action = Action.CONSOLIDATE_SUPPLIER
    elif any(f.action is Action.RE_COST for f in findings):
        action = Action.RE_COST
    else:
        action = Action.REVIEW_WASTE

    return IngredientAssessment(
        ingredient=ingredient,
        quantity_bought=quantity_bought,
        theoretical_cost=theoretical_cost,
        actual_cost=actual_cost,
        variance=actual_cost - theoretical_cost,
        waste_quantity=wasted_quantity,
        waste_cost=waste_cost,
        allowance=allowance,
        findings=tuple(findings),
        action=action,
        severity=severity,
    )


def assess_ingredients(book: Book) -> tuple[IngredientAssessment, ...]:
    """Work out what went wrong with every ingredient.

    The waste allowance for an ingredient is a percentage of what that
    ingredient **should** have cost in the period, and that is a
    percentage of the theoretical cost -- never of the actual cost.
    """
    policy = book.policy
    purchases_by: dict[str, list[Purchase]] = {}
    for purchase in book.purchases:
        purchases_by.setdefault(purchase.ingredient_id, []).append(purchase)
    waste_by: dict[str, list[Waste]] = {}
    for entry in book.waste:
        waste_by.setdefault(entry.ingredient_id, []).append(entry)

    results: list[IngredientAssessment] = []
    for ingredient in book.ingredients:
        purchases = tuple(purchases_by.get(ingredient.ingredient_id, ()))
        waste = tuple(waste_by.get(ingredient.ingredient_id, ()))
        theoretical = sum(
            p.quantity * ingredient.standard_cost for p in purchases
        )
        allowance = theoretical * policy.waste_allowance
        results.append(
            assess_ingredient(
                ingredient,
                purchases,
                waste,
                allowance,
                policy,
            )
        )
    return tuple(results)


def _consumption_by_ingredient(book: Book) -> dict[str, float]:
    """How much of each ingredient the kitchen consumed in the period.

    Consumption is what came in the door, less what was thrown away.
    It is the quantity of each ingredient that actually went through
    the kitchen, and it is what the recipes are checked against: if
    the kitchen consumed more of something than the recipes say the
    dishes need, the kitchen is over-portioning, or the recipes are
    out of date.

    A delivery that was never counted in **is** in this. The food came
    in the door and the kitchen cooked with it -- that is why the
    missing count is a problem and not a piece of admin. Leaving it
    out would make the kitchen look like it used less than it did,
    and every dish that uses the ingredient would come out as a
    perfect portion.
    """
    consumed: dict[str, float] = {}
    for purchase in book.purchases:
        consumed[purchase.ingredient_id] = consumed.get(
            purchase.ingredient_id, 0.0
        ) + purchase.quantity
    for entry in book.waste:
        consumed[entry.ingredient_id] = consumed.get(entry.ingredient_id, 0.0) - (
            entry.quantity
        )
    return consumed


def _real_unit_costs(book: Book) -> dict[str, float]:
    """What each ingredient really cost per unit in the period.

    This is the weighted average of the prices actually paid on the
    deliveries, and it is what the dishes are costed at. Where the
    business paid more than the standard cost, the dishes are costed
    at the higher price and the gap between that and the standard cost
    is the price variance.

    A delivery that was never counted in is in this average, because
    it was paid for at that price and it went into the food. It is
    not in the *price variance*, which is worked out over the
    deliveries that were counted in: an uncounted delivery that was
    also overpriced would otherwise put the same money on the book
    twice, once as a price variance and once as an unreconciled
    delivery.
    """
    quantity: dict[str, float] = {}
    paid: dict[str, float] = {}
    for purchase in book.purchases:
        quantity[purchase.ingredient_id] = quantity.get(
            purchase.ingredient_id, 0.0
        ) + purchase.quantity
        paid[purchase.ingredient_id] = paid.get(purchase.ingredient_id, 0.0) + (
            purchase.quantity * purchase.unit_cost
        )
    costs: dict[str, float] = {}
    for ingredient_id, bought in quantity.items():
        if bought <= 0.0:
            continue
        costs[ingredient_id] = paid[ingredient_id] / bought
    return costs


def _required_by_ingredient(book: Book) -> dict[str, float]:
    """How much of each ingredient the dishes needed in the period.

    A dish needs the recipe's quantity multiplied by the portions
    sold. This is the demand side of the book, and it is what the
    theoretical cost is built from. It is never built from the
    purchases.
    """
    portions = _portion_counts(book)
    required: dict[str, float] = {}
    for item in book.menu_items:
        sold = portions.get(item.item_id, 0.0)
        if sold <= 0.0:
            continue
        for line in item.recipe.lines:
            required[line.ingredient_id] = required.get(line.ingredient_id, 0.0) + (
                line.quantity * sold
            )
    return required


def _item_findings(
    menu_item: MenuItem,
    per_portion_cost: float,
    portion_variance: float,
    portions_sold: float,
    theoretical_cost: float,
    food_cost_percent: float | None,
    policy: Policy,
) -> list[Finding]:
    """What is wrong with one dish."""
    findings: list[Finding] = []

    if portions_sold <= 0.0:
        # Nobody bought this dish. Its variance is zero by definition
        # -- there is no cost and no revenue -- so there is no money to
        # report. It is still worth flagging, because a dish that has
        # been on the menu for a period and sold nothing is either
        # mispriced or not wanted, and that is worth knowing. But it is
        # flagged as dormant, without a money figure, and it is never
        # the biggest money-loser on the book.
        return [
            Finding(
                kind=VarianceKind.DORMANT_MENU_ITEM,
                subject_id=menu_item.item_id,
                subject_name=menu_item.name,
                amount=0.0,
                reason_text=(
                    f"{menu_item.name} was on the menu for the period and "
                    f"nobody ordered it. There is no money in it either way, "
                    f"because nothing was sold and nothing was made."
                ),
                action_text=(
                    f"Take {menu_item.name} off the menu, or work out why "
                    f"nobody orders it."
                ),
                action=Action.DORMANT,
            )
        ]

    # The cost of one portion, once the waste allowance is added on.
    # The allowance is applied to the cost of making the dish, so a
    # dish that costs more to make is judged against a bigger number.
    # A threshold that left the allowance out would compare one dish
    # with another on different terms, and the ranking would be wrong.
    cost_with_allowance = per_portion_cost * (1.0 + policy.waste_allowance)
    losing = menu_item.menu_price < cost_with_allowance
    if losing:
        short = cost_with_allowance - menu_item.menu_price
        findings.append(
            Finding(
                kind=VarianceKind.LOSING_MENU_ITEM,
                subject_id=menu_item.item_id,
                subject_name=menu_item.name,
                amount=short * portions_sold,
                reason_text=(
                    f"{menu_item.name} is sold for {menu_item.menu_price:,.2f} "
                    f"and one portion should cost {per_portion_cost:,.2f} to "
                    f"make at the recipe and the standard costs, which is "
                    f"{cost_with_allowance:,.2f} once the waste allowance of "
                    f"{policy.waste_allowance * 100:,.1f} per cent is added "
                    f"on. The business loses {short:,.2f} on every portion, "
                    f"or {short * portions_sold:,.2f} over the "
                    f"{portions_sold:,.0f} portions sold."
                ),
                action_text=(
                    f"Put the price of {menu_item.name} up to at least "
                    f"{cost_with_allowance:,.2f}, or take it off the menu."
                ),
                action=Action.CHANGE_THE_PRICE,
            )
        )

    # The food cost against the target.
    #
    # This only fires on a dish that is **not** already losing money.
    # A dish that is sold for less than it costs is already reported
    # as losing money, with the whole of the shortfall on it. Adding
    # the distance from the target on top of that would put the same
    # money on the book twice and the total would overstate what the
    # business has lost.
    if (
        not losing
        and food_cost_percent is not None
        and food_cost_percent > policy.target_food_cost
    ):
        revenue = menu_item.menu_price * portions_sold
        at_target = revenue * policy.target_food_cost
        gap = theoretical_cost - at_target
        if gap > 0.0:
            findings.append(
                Finding(
                    kind=VarianceKind.FOOD_COST_OVER_TARGET,
                    subject_id=menu_item.item_id,
                    subject_name=menu_item.name,
                    amount=gap,
                    reason_text=(
                        f"The food in {menu_item.name} costs "
                        f"{food_cost_percent * 100:,.1f} per cent of what it "
                        f"is sold for, and the business is aiming for "
                        f"{policy.target_food_cost * 100:,.1f} per cent. "
                        f"Over {portions_sold:,.0f} portions that is "
                        f"{gap:,.2f} of margin the business is not making "
                        f"that it planned to make."
                    ),
                    action_text=(
                        f"Work out what {menu_item.name} should cost to make "
                        f"and get it down towards "
                        f"{policy.target_food_cost * 100:,.1f} per cent."
                    ),
                    action=Action.FIX_FOOD_COST,
                )
            )

    # The portion variance: what the dish cost when it was costed at
    # the standard prices but at the quantities the kitchen actually
    # used, against what the recipe says it should have cost.
    #
    # The price is kept out of this on purpose. The price gap is the
    # ingredient's business and it is reported on the ingredient. If
    # it were counted here as well, the same money would be on the
    # book twice -- once as the price of the tomatoes and once as a
    # portion problem on the pasta -- and the total would overstate
    # what the business has lost.
    if portion_variance > 0.0:
        findings.append(
            Finding(
                kind=VarianceKind.PORTION,
                subject_id=menu_item.item_id,
                subject_name=menu_item.name,
                amount=portion_variance,
                reason_text=(
                    f"The kitchen used more of the ingredients for "
                    f"{menu_item.name} than the recipe says. Over "
                    f"{portions_sold:,.0f} portions that is "
                    f"{portion_variance:,.2f} of food that should not have "
                    f"been used, costed at the standard prices."
                ),
                action_text=(
                    f"Weigh the ingredients for {menu_item.name} for a week "
                    f"and correct the recipe."
                ),
                action=Action.TIGHTEN_RECIPE,
            )
        )

    return findings


def assess_item(
    menu_item: MenuItem,
    portions_sold: float,
    ingredients: dict[str, Ingredient],
    required: dict[str, float],
    consumed: dict[str, float],
    real_unit_costs: dict[str, float],
    policy: Policy,
) -> ItemAssessment:
    """Work out what went wrong with one dish."""
    # The theoretical cost of the dish: the recipe at the standard
    # costs, multiplied by the portions **sold**. It is never
    # multiplied by what was bought.
    per_portion = _recipe_cost(menu_item.recipe, ingredients)
    theoretical_cost = per_portion * portions_sold

    # The quantity of each ingredient the kitchen actually used per
    # portion of this dish, against what the recipe says. The
    # difference is the portion control.
    used_per_portion = _item_used_per_portion(
        menu_item,
        portions_sold,
        ingredients,
        required,
        consumed,
    )

    # The portion variance: the extra quantity, costed at the standard
    # prices, so that it is the kitchen's over-portioning and nothing
    # else.
    portion_variance = 0.0
    for line in menu_item.recipe.lines:
        ingredient = ingredients.get(line.ingredient_id)
        if ingredient is None:
            continue
        extra = used_per_portion.get(line.ingredient_id, 0.0) - line.quantity
        if extra > 0.0:
            portion_variance += extra * ingredient.standard_cost * portions_sold
    # Money is worked out in pennies. A gap that does not reach a
    # penny is not money, and a finding with nothing in it would put
    # a row on the report that the reader cannot act on and a
    # severity on it that says nothing.
    portion_variance = round(portion_variance, 2)

    # The actual cost of the dish: the recipe at the prices actually
    # paid, plus the over-portion.
    actual_cost = 0.0
    for line in menu_item.recipe.lines:
        ingredient = ingredients.get(line.ingredient_id)
        if ingredient is None:
            continue
        unit = real_unit_costs.get(line.ingredient_id, ingredient.standard_cost)
        actual_cost += used_per_portion.get(line.ingredient_id, 0.0) * unit * portions_sold

    # The cost of one portion once the waste allowance is added on.
    # This is the figure a dish is judged against, and it is a
    # per-portion figure like the menu price it is compared with.
    cost_with_allowance = per_portion * (1.0 + policy.waste_allowance)
    if portions_sold > 0.0:
        revenue = menu_item.menu_price * portions_sold
        food_cost_percent = theoretical_cost / revenue if revenue else None
        margin_per_portion = menu_item.menu_price - cost_with_allowance
    else:
        food_cost_percent = None
        margin_per_portion = None

    findings = _item_findings(
        menu_item,
        per_portion,
        portion_variance,
        portions_sold,
        theoretical_cost,
        food_cost_percent,
        policy,
    )

    amount_at_stake = sum(finding.amount for finding in findings)
    severity = _severity_for(amount_at_stake, policy)

    if not findings:
        action = Action.NONE
    elif any(f.action is Action.DORMANT for f in findings):
        action = Action.DORMANT
    elif any(f.action is Action.CHANGE_THE_PRICE for f in findings):
        action = Action.CHANGE_THE_PRICE
    elif any(f.action is Action.TIGHTEN_RECIPE for f in findings):
        action = Action.TIGHTEN_RECIPE
    else:
        action = Action.FIX_FOOD_COST

    return ItemAssessment(
        menu_item=menu_item,
        portions_sold=portions_sold,
        theoretical_cost=theoretical_cost,
        actual_cost=actual_cost,
        variance=actual_cost - theoretical_cost,
        food_cost_percent=food_cost_percent,
        cost_with_allowance=cost_with_allowance,
        margin_per_portion=margin_per_portion,
        findings=tuple(findings),
        action=action,
        severity=severity,
    )


def _item_used_per_portion(
    item: MenuItem,
    portions_sold: float,
    ingredients: dict[str, Ingredient],
    required: dict[str, float],
    consumed: dict[str, float],
) -> dict[str, float]:
    """How much of each ingredient went into one portion of this dish.

    The kitchen's consumption of an ingredient is shared out to the
    dishes that use it, in the proportion of each dish's own recipe.
    The dish's share is then divided by the portions sold, so the
    figure is a quantity per portion and can be compared with the
    recipe directly.

    This is where the tool earns its keep. The theoretical cost comes
    from the recipe and the standard costs; the actual cost comes from
    the deliveries and the waste. A kitchen that over-ports, throws
    food away, or buys at a price nobody expected shows up here, and
    the gap between the two is the money that leaked.
    """
    if portions_sold <= 0.0:
        # Nothing was sold, so nothing was made, so nothing was used.
        # There is no money in a dish nobody ordered.
        return {}

    used: dict[str, float] = {}
    for line in item.recipe.lines:
        ingredient = ingredients.get(line.ingredient_id)
        if ingredient is None:
            continue
        ratio = _use_ratio(line.ingredient_id, required, consumed)
        if ratio is None:
            continue
        used[line.ingredient_id] = line.quantity * ratio
    return used


def _use_ratio(
    ingredient_id: str,
    required: dict[str, float],
    consumed: dict[str, float],
) -> float | None:
    """How much more the kitchen used than the dishes needed.

    This is one number for the whole ingredient: the kitchen's
    consumption against what the recipes called for. It is worked out
    once and then applied to each dish's own recipe quantity, rather
    than being worked out per dish from the dish's share of the
    ingredient.

    The reason for that is worth spelling out. Working it out per
    dish means dividing and multiplying the same quantities in a
    different order for each dish, and the answers come out
    fractionally different from the recipe quantity even when the
    kitchen used exactly what it should have. A dish would then be
    reported as over-portioning by a hundredth of a gram, which is a
    finding with no money in it. Working it out once and applying it
    gives the recipe quantity back exactly when the kitchen was
    right.
    """
    needed = required.get(ingredient_id, 0.0)
    if needed <= 0.0:
        return None
    used = consumed.get(ingredient_id, 0.0)
    if used <= 0.0:
        return None
    if used <= needed:
        # The kitchen used no more than the recipes called for. There
        # is no over-portion here and nothing to report. The test is
        # on the two quantities the business wrote down, so that a
        # kitchen which used exactly what it needed comes out as
        # exactly right.
        return 1.0
    return used / needed


def assess(book: Book) -> tuple[ItemAssessment, ...]:
    """Work out what went wrong with every dish on the menu."""
    ingredients = {i.ingredient_id: i for i in book.ingredients}
    portions = _portion_counts(book)
    required = _required_by_ingredient(book)
    consumed = _consumption_by_ingredient(book)
    real_unit_costs = _real_unit_costs(book)
    return tuple(
        assess_item(
            item,
            portions.get(item.item_id, 0.0),
            ingredients,
            required,
            consumed,
            real_unit_costs,
            book.policy,
        )
        for item in book.menu_items
    )


def missing_deliveries(book: Book) -> int:
    """How many deliveries are missing from the sheet.

    The business knows roughly how many deliveries it takes to run a
    period. When the purchases sheet shows fewer deliveries than
    that, some deliveries never made it onto the sheet at all, and
    until they are found the food cost on the period cannot be right:
    there is food in the kitchen that the book does not know about.

    This is a check on the book and not on any one ingredient, so it
    has no ingredient to belong to. It is reported as a number at the
    top of the page.
    """
    return max(0, book.policy.expected_deliveries_per_period - len(book.purchases))


def worst_severity(
    assessments: tuple[ItemAssessment, ...],
    ingredients: tuple[IngredientAssessment, ...] = (),
) -> Severity:
    """The worst severity anywhere in the book.

    Both levels are looked at, not just the dishes. A headline that
    said "the worst of them is high" while a hundred and sixty pounds
    was going on an ingredient would be telling the reader the wrong
    thing about their own business, and the ingredient is the row with
    the most money on it.
    """
    severities = [assessment.severity for assessment in assessments]
    severities.extend(assessment.severity for assessment in ingredients)
    if not severities:
        return Severity.NONE
    return min(severities, key=_SEVERITY_ORDER.get)


def finding_counts(
    assessments: tuple[ItemAssessment, ...],
) -> dict[VarianceKind, int]:
    """How many of each kind of finding there are on the book."""
    counts: dict[VarianceKind, int] = {}
    for assessment in assessments:
        for finding in assessment.findings:
            counts[finding.kind] = counts.get(finding.kind, 0) + 1
    return counts


def total_variance(assessments: tuple[ItemAssessment, ...]) -> float:
    """The total variance across the dishes.

    This is the sum of the per-dish variances, over the dishes the
    total is about. A reader who adds up the rows and compares the
    total with the headline has to get the same number, and the two
    have to be about the same rows.
    """
    return sum(assessment.variance for assessment in assessments)


def losing_item_count(assessments: tuple[ItemAssessment, ...]) -> int:
    """How many dishes are losing money."""
    return sum(
        1
        for assessment in assessments
        if any(
            finding.kind is VarianceKind.LOSING_MENU_ITEM
            for finding in assessment.findings
        )
    )


def dormant_item_count(assessments: tuple[ItemAssessment, ...]) -> int:
    """How many dishes nobody bought."""
    return sum(1 for assessment in assessments if assessment.portions_sold <= 0.0)


def total_recoverable(
    assessments: tuple[ItemAssessment, ...],
) -> float:
    """How much money the findings on the dishes add up to."""
    return sum(
        finding.amount
        for assessment in assessments
        for finding in assessment.findings
    )
