"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from fcd.engine import (
    dormant_item_count,
    finding_counts,
    losing_item_count,
    missing_deliveries,
    total_recoverable,
    total_variance,
    worst_severity,
)
from fcd.model import (
    Action,
    Book,
    IngredientAssessment,
    ItemAssessment,
    Policy,
    Severity,
    VarianceKind,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[ItemAssessment, ...],
) -> list[ItemAssessment]:
    """The dishes, worst first.

    Within one severity the biggest amount at stake comes first,
    because that is the one the reader should open.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    return sorted(
        assessments,
        key=lambda assessment: (
            order[assessment.severity],
            -assessment.amount_at_stake,
            assessment.menu_item.item_id,
        ),
    )


def _by_money(
    assessments: tuple[IngredientAssessment, ...],
) -> list[IngredientAssessment]:
    """The ingredients, biggest first.

    The ingredients have no severity of their own in the reader's
    mind -- the reader is choosing which ingredient to look at -- so
    they are ordered by the money.
    """
    return sorted(
        assessments,
        key=lambda assessment: (
            -assessment.amount_at_stake,
            assessment.ingredient.ingredient_id,
        ),
    )


def _action_text(assessment: ItemAssessment) -> str:
    """What the business should do, in a few words."""
    if assessment.action is Action.NONE:
        return "nothing to do"
    if assessment.action is Action.DORMANT:
        return "take it off the menu"
    if assessment.action is Action.FIX_FOOD_COST:
        return "work the food cost down"
    if assessment.action is Action.CHANGE_THE_PRICE:
        return "change the price"
    if assessment.action is Action.TIGHTEN_RECIPE:
        return "tighten the recipe"
    if assessment.action is Action.RE_COST:
        return "re-cost the dish"
    if assessment.action is Action.REVIEW_WASTE:
        return "review the waste"
    if assessment.action is Action.RENEGOTIATE_SUPPLIER:
        return "renegotiate the supplier"
    if assessment.action is Action.FIX_DELIVERY_COUNT:
        return "count the delivery in"
    return "consolidate the supplier"


def _ingredient_action_text(assessment: IngredientAssessment) -> str:
    """What the business should do about an ingredient, in a few words."""
    if assessment.action is Action.NONE:
        return "nothing to do"
    if assessment.action is Action.RE_COST:
        return "re-cost the dishes"
    if assessment.action is Action.CONSOLIDATE_SUPPLIER:
        return "consolidate the supplier"
    if assessment.action is Action.FIX_DELIVERY_COUNT:
        return "count the delivery in"
    return "review the waste"


def _attention_line(
    subject_id: str,
    amount: float,
    severity: Severity,
    action: str,
    kinds: str,
) -> str:
    """One line of the list of things to look at.

    A row with no money in it says so rather than printing a zero.
    A dormant dish has no money in it -- nothing was sold and nothing
    was made -- and a zero beside it would read as "nothing to lose
    here", which is the wrong thing to say about a dish that nobody
    buys.
    """
    if amount > 0.0:
        figure = _money(amount)
    else:
        figure = "no money in it"
    return f"  {subject_id}  {figure}  {severity.value}  {action}  {kinds}"


def render_book(
    book: Book,
    assessments: tuple[ItemAssessment, ...],
    ingredients: tuple[IngredientAssessment, ...],
) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["RESTAURANT FOOD COST VARIANCE"]

    item_count = len(assessments)
    ingredient_count = len(ingredients)
    losing = losing_item_count(assessments)
    dormant = dormant_item_count(assessments)
    clean = sum(1 for a in assessments if a.action is Action.NONE)

    lines.append("")
    if book.policy.as_at is not None:
        # The date the review is done as at. A page about a period
        # that does not say which period it is about cannot be filed,
        # and two periods side by side cannot be told apart.
        lines.append(f"  the review is done as at {book.policy.as_at.isoformat()}")
    lines.append(f"  {item_count} dishes on the menu")
    lines.append(f"  {ingredient_count} ingredients bought in the period")
    lines.append(f"  {losing} of the dishes are losing money")
    lines.append(f"  {dormant} of the dishes nobody bought")
    lines.append(f"  {clean} of the dishes are clean")
    lines.append(
        f"  the worst of them is {worst_severity(assessments, ingredients).value}"
    )
    missing = missing_deliveries(book)
    if missing:
        lines.append(
            f"  {missing} deliveries are missing from the sheet of "
            f"{len(book.purchases)}, so the food cost on this period "
            f"cannot be right"
        )
    lines.append(
        f"  {_money(total_variance(assessments))} is what the food cost of the "
        f"{item_count} dishes came to over the theoretical"
    )
    lines.append(
        f"  {_money(total_recoverable(assessments))} is what the findings on "
        f"the {item_count} dishes add up to"
    )
    lines.append(
        f"  {_money(total_recoverable(ingredients))} is what the findings on "
        f"the {ingredient_count} ingredients add up to"
    )

    counts = finding_counts(assessments)
    found = ", ".join(
        f"{count} {kind.value}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the findings on the dishes are: {found}")

    ingredient_counts = finding_counts(ingredients)
    ingredient_found = ", ".join(
        f"{count} {kind.value}"
        for kind, count in ingredient_counts.items()
        if count > 0
    )
    if ingredient_found:
        lines.append(f"  the findings on the ingredients are: {ingredient_found}")

    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if assessment.action is Action.NONE:
            continue
        kinds = ", ".join(sorted({f.kind.value for f in assessment.findings}))
        lines.append(
            _attention_line(
                assessment.menu_item.item_id,
                assessment.amount_at_stake,
                assessment.severity,
                _action_text(assessment),
                kinds,
            )
        )
    for assessment in _by_money(ingredients):
        if assessment.action is Action.NONE:
            continue
        kinds = ", ".join(sorted({f.kind.value for f in assessment.findings}))
        lines.append(
            _attention_line(
                assessment.ingredient.ingredient_id,
                assessment.amount_at_stake,
                assessment.severity,
                _ingredient_action_text(assessment),
                kinds,
            )
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if assessment.action is Action.NONE:
            continue
        lines.append(f"  {assessment.menu_item.item_id}")
        lines.append(f"    {_action_text(assessment).capitalize()}.")
        for finding in assessment.findings:
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")
    for assessment in _by_money(ingredients):
        if assessment.action is Action.NONE:
            continue
        lines.append(f"  {assessment.ingredient.ingredient_id}")
        lines.append(f"    {_ingredient_action_text(assessment).capitalize()}.")
        for finding in assessment.findings:
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")

    lines.append("")
    lines.append("WHAT THE FINDINGS MEAN")
    for kind in VarianceKind:
        lines.append(f"  {kind.value:<28} {_FINDING_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is going on this")
    lines.append("  high         a meaningful amount is going on this")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_item(
    assessment: ItemAssessment,
    policy: Policy,
) -> list[str]:
    """One dish's block."""
    item = assessment.menu_item
    lines: list[str] = [f"  {item.item_id}"]
    lines.append(f"    dish             {item.name}")
    lines.append(f"    menu price       {_money(item.menu_price)}")
    lines.append(f"    portions sold    {assessment.portions_sold:,.0f}")
    lines.append(f"    theoretical      {_money(assessment.theoretical_cost)}")
    lines.append(f"    actual           {_money(assessment.actual_cost)}")
    lines.append(f"    variance         {_money(assessment.variance)}")
    lines.append(f"    with allowance   {_money(assessment.cost_with_allowance)}")
    if assessment.food_cost_percent is not None:
        lines.append(
            f"    food cost        {assessment.food_cost_percent * 100:,.1f} per cent"
        )
    else:
        # Nothing was sold, so there is no revenue and no food cost
        # percentage. Printing a figure here would put a number on a
        # dish that nobody ordered.
        lines.append("    food cost        not available, nothing was sold")
    if assessment.margin_per_portion is not None:
        lines.append(
            f"    margin a portion {_money(assessment.margin_per_portion)}"
        )
    else:
        lines.append("    margin a portion not available, nothing was sold")
    lines.append(f"    verdict          {_action_text(assessment)}")

    if assessment.findings:
        for finding in assessment.findings:
            lines.append(f"    finding          {finding.kind.value}")
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")
    else:
        lines.append("    finding          none")

    return lines


def render_items(
    assessments: tuple[ItemAssessment, ...],
    policy: Policy,
) -> str:
    """Every dish's block."""
    lines: list[str] = ["THE DISHES"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_item(assessment, policy))
    return "\n".join(lines)


def render_ingredient(
    assessment: IngredientAssessment,
    policy: Policy,
) -> list[str]:
    """One ingredient's block."""
    ingredient = assessment.ingredient
    lines: list[str] = [f"  {ingredient.ingredient_id}"]
    lines.append(f"    ingredient       {ingredient.name}")
    lines.append(f"    unit             {ingredient.unit}")
    lines.append(
        f"    standard cost    {_money(ingredient.standard_cost)} per {ingredient.unit}"
    )
    lines.append(
        f"    bought           {assessment.quantity_bought:,.2f} {ingredient.unit}"
    )
    lines.append(f"    theoretical      {_money(assessment.theoretical_cost)}")
    lines.append(f"    actual           {_money(assessment.actual_cost)}")
    lines.append(f"    variance         {_money(assessment.variance)}")
    lines.append(f"    waste cost       {_money(assessment.waste_cost)}")
    lines.append(f"    allowance        {_money(assessment.allowance)}")
    lines.append(f"    verdict          {_ingredient_action_text(assessment)}")

    if assessment.findings:
        for finding in assessment.findings:
            lines.append(f"    finding          {finding.kind.value}")
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")
    else:
        lines.append("    finding          none")

    return lines


def render_ingredients(
    assessments: tuple[IngredientAssessment, ...],
    policy: Policy,
) -> str:
    """Every ingredient's block."""
    lines: list[str] = ["THE INGREDIENTS"]
    for assessment in _by_money(assessments):
        lines.append("")
        lines.extend(render_ingredient(assessment, policy))
    return "\n".join(lines)


def render_report(
    book: Book,
    assessments: tuple[ItemAssessment, ...],
    ingredients: tuple[IngredientAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [
        render_book(book, assessments, ingredients),
        render_items(assessments, policy),
        render_ingredients(ingredients, policy),
    ]
    return "\n\n".join(parts)


#: What each kind of finding means.
_FINDING_MEANINGS = {
    VarianceKind.PRICE: "the business paid more than it expects to pay",
    VarianceKind.WASTE: "more food was thrown away than the allowance allows",
    VarianceKind.PORTION: "the kitchen used more than the recipe says",
    VarianceKind.UNRECONCILED: "a delivery arrived and was never counted in",
    VarianceKind.SUPPLIER_SPLIT: "the same ingredient is bought from two suppliers",
    VarianceKind.LOSING_MENU_ITEM: "the dish is sold for less than it costs to make",
    VarianceKind.DORMANT_MENU_ITEM: "the dish is on the menu and nobody buys it",
    VarianceKind.FOOD_COST_OVER_TARGET: "the dish costs more to make than the business is aiming for",
}
