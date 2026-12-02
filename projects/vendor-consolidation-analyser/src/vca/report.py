"""What the reader sees.

The report answers five questions for each category:

1. **What it costs today** -- what the business spends, and what each
   supplier is paid for.
2. **What it would cost each way** -- option by option, with the
   thresholds each supplier charges.
3. **The difference**, which is the number the exercise is about.
4. **What is in the way** -- the commitments, the rules, the gaps, and
   the thresholds that are just out of reach.
5. **What to do.**
"""

from __future__ import annotations

from .model import Consolidation, Option, Outcome, Plan, Supplier


LINE = "=" * 74


def money(amount: float) -> str:
    """A sum of money, with thousands separators."""
    return f"{amount:,.2f}"


def units(value: float) -> str:
    """A number of units, with thousands separators."""
    return f"{value:,.0f}"


def months(value: float) -> str:
    """A number of periods, to one decimal place."""
    return f"{value:.1f}"


def _supplier_price(supplier: Supplier, quantity: float) -> float:
    """The unit price this supplier charges for this quantity."""
    if quantity <= 0:
        return supplier.unit_price
    return supplier.price_at(quantity)


def render_option(option: Option, horizon: int) -> list[str]:
    """One way of buying the category, rendered."""
    lines = [f"      {option.label}"]
    for supplier, quantity in option.allocation:
        price = _supplier_price(supplier, quantity)
        lines.append(
            f"        {supplier.name} for {units(quantity)} units"
            f"   at {price} = {money(price * quantity)}"
        )
        if supplier.minimum_spend > 0 and price * quantity < supplier.minimum_spend:
            # The minimum spend is a **floor**, not an addition, so the
            # reader has to be told that the bill is the floor rather
            # than the units.
            lines.append(
                f"        {supplier.name} has a minimum spend of"
                f" {money(supplier.minimum_spend)}, so that is what is paid"
            )
    lines.append(
        f"        {horizon} periods at {money(option.period_cost)}"
        f"   {money(option.period_cost * horizon)}"
    )
    if option.switching_cost:
        lines.append(
            f"        moving it                  {money(option.switching_cost)}"
        )
    lines.append(f"        in total                   {money(option.cost_over(horizon))}")
    if option.blocked_reason:
        lines.append(f"        NOT ALLOWED: {option.blocked_reason}")
    return lines


def render_consolidation(consolidation: Consolidation, horizon: int) -> list[str]:
    """One category, rendered."""
    category = consolidation.category

    lines = [
        LINE,
        f"{category.name}",
        f"  VERDICT      {_verdict(consolidation)}",
        f"  WHY          {_why(consolidation, horizon)}",
        "",
        "  THE CATEGORY",
        f"    units a period             {units(category.total_units())}",
    ]
    for supplier, quantity in category.suppliers:
        if quantity <= 0:
            continue
        price = _supplier_price(supplier, quantity)
        lines.append(
            f"    {supplier.name} for {units(quantity)} units   at {price}"
        )
    lines.append("")

    lines.append("  THE WAYS")
    lines.append(
        f"    the way it is bought today  "
        f"{money(consolidation.baseline.period_cost)} a period,"
        f" {money(consolidation.baseline.cost_over(horizon))} over {horizon}"
    )
    for option in consolidation.options:
        if option.label == consolidation.baseline.label:
            continue
        lines.extend(render_option(option, horizon))
    lines.append("")

    if consolidation.payback_months is not None:
        lines.append("  THE PAYBACK")
        lines.append(
            f"    it saves {money(consolidation.saving_per_period or 0.0)} a period"
            f" and costs {money(consolidation.best.switching_cost if consolidation.best else 0.0)}"
            f" to make, so it pays back in {months(consolidation.payback_months)}"
            f" periods"
        )
        lines.append("")

    if consolidation.caveats:
        lines.append("  WHAT IS IN THE WAY")
        for caveat in consolidation.caveats:
            lines.append(f"    {caveat}")
        lines.append("")

    lines.append("  WHAT TO DO")
    lines.append(f"    {_why(consolidation, horizon)}")
    if consolidation.service_tradeoff:
        lines.append(f"    {consolidation.service_tradeoff}")
        lines.append(
            "    so the decision is whether the saving is worth the service"
        )
    return lines


def _verdict(consolidation: Consolidation) -> str:
    """The verdict in words."""
    if consolidation.outcome is Outcome.CONSOLIDATE:
        return (
            f"CONSOLIDATE - {consolidation.recommended_supplier} saves"
            f" {money(consolidation.saving)}"
        )
    if consolidation.outcome is Outcome.BLOCKED:
        return (
            "BLOCKED - it would be cheaper, but the business is not allowed to"
            f" do it, and it would save {money(consolidation.blocked_saving or 0.0)}"
        )
    return "KEEP AS IT IS - no way of buying it is cheaper"


def _why(consolidation: Consolidation, horizon: int) -> str:
    """The reason in words.

    The sentence names the option the tool actually chose. It must not
    be assembled from the recommended supplier, because the way of
    buying a category the business is allowed to do is often **not**
    "all of it with one supplier" -- it is a partial move, and saying
    "putting it all with Kirkby" when the tool means "moving 700 units
    to Kirkby" tells the reader to do something the policy forbids.
    """
    if consolidation.outcome is Outcome.CONSOLIDATE:
        best = consolidation.best
        what = best.label if best is not None else "the cheaper way"
        return (
            f"{what} is {money(consolidation.saving)} cheaper over"
            f" {horizon} periods"
        )
    if consolidation.outcome is Outcome.BLOCKED:
        blocked = consolidation.blocked_best
        reason = blocked.blocked_reason if blocked else "the business is not allowed to"
        return (
            f"{blocked.label if blocked else 'the cheaper way'} would be"
            f" {money(consolidation.blocked_saving or 0.0)} cheaper over"
            f" {horizon} periods, but {reason}"
        )
    allowed = [
        o
        for o in consolidation.options
        if o.label != consolidation.baseline.label and o.is_allowed
    ]
    if not allowed:
        return "there is no way of buying it with anybody else"
    cheapest = min(allowed, key=lambda o: o.cost_over(horizon))
    # A "cheapest alternative" that costs exactly what the business
    # pays today is not an alternative. Saying it is noise dressed up
    # as an answer, so the tool says plainly that nothing is cheaper.
    if cheapest.cost_over(horizon) >= consolidation.baseline.cost_over(horizon):
        return (
            f"the closest alternative, {cheapest.label}, costs the same as"
            f" buying it the way it is bought today"
        )
    return (
        f"the cheapest alternative is {cheapest.label} at"
        f" {money(cheapest.period_cost)} a period, against"
        f" {money(consolidation.baseline.period_cost)} today"
    )


def render_plan(plan: Plan) -> str:
    """The whole book."""
    lines: list[str] = [
        LINE,
        "  THE CATEGORIES",
        LINE,
        "",
    ]

    if not plan.consolidations:
        lines.append("  no categories")
        return "\n".join(lines)

    lines.append(f"  {len(plan.consolidations)} categories")
    lines.append(
        f"  {money(plan.total_baseline_cost)} a period of spending on all of them"
    )
    lines.append(f"  compared over {plan.horizon_months} periods")

    worth = [c for c in plan.consolidations if c.outcome is Outcome.CONSOLIDATE]
    if worth:
        lines.append(f"  {money(plan.total_saving)} would be saved by:")
        for consolidation in worth:
            lines.append(
                f"    {consolidation.category.name} ->"
                f" {consolidation.recommended_supplier}"
            )
    blocked = [c for c in plan.consolidations if c.outcome is Outcome.BLOCKED]
    if blocked:
        lines.append("  these would be cheaper, but are not allowed:")
        for consolidation in blocked:
            lines.append(
                f"    {consolidation.category.name} would save"
                f" {money(consolidation.blocked_saving or 0.0)}"
            )
    lines.append("")

    lines.append(LINE)
    lines.append("  EVERY CATEGORY")
    lines.append(LINE)
    lines.append("")
    for consolidation in plan.consolidations:
        lines.append(f"    {consolidation.category.name}")
        lines.append(f"      {_verdict(consolidation)}")
        lines.append(
            f"      costs {money(consolidation.baseline.period_cost)} a period today"
        )
    lines.append("")

    lines.append(LINE)
    lines.append("  WHAT THE VERDICTS MEAN")
    lines.append(LINE)
    lines.append("")
    lines.append("  consolidate  one supplier is cheaper, and the way of doing it")
    lines.append("               is open")
    lines.append("  blocked      one supplier would be cheaper, but the business")
    lines.append("               is not allowed to do it")
    lines.append("  keep         no way of buying it is cheaper")

    return "\n".join(lines)


def render_report(plan: Plan) -> str:
    """The whole book, with every category spelled out."""
    parts = [render_plan(plan)]
    for consolidation in plan.consolidations:
        parts.append(
            "\n".join(render_consolidation(consolidation, plan.horizon_months))
        )
    return "\n\n".join(parts)
