"""What the reader sees.

The report answers four questions for each category of spend:

1. **How much of it is not managed** -- the off-contract share.
2. **What it is paying above the benchmark** -- the gap.
3. **Whether that gap can be closed** -- and if it cannot, why not.
4. **What it would cost to bring it under management**, against what it
   would save over the horizon.
"""

from __future__ import annotations

from .model import (
    CategoryVerdict,
    Gap,
    Plan,
    Policy,
    Verdict,
)

LINE = "=" * 74


def money(amount: float) -> str:
    """A sum of money, with thousands separators."""
    return f"{amount:,.2f}"


def _gap_words(gap: Gap) -> str:
    """The gap in words, so the reader does not have to know the code."""
    return gap.value.replace("_", " ")


def _benchmark_words(quality: str) -> str:
    """The benchmark's quality in words."""
    return quality.replace("_", " ")


def render_category(verdict: CategoryVerdict) -> list[str]:
    """One category of spend, rendered."""
    category = verdict.category
    policy = verdict.policy

    lines = [
        LINE,
        f"{category.name}",
        f"  VERDICT      {verdict.verdict.value.upper()}",
        f"  WHY          {verdict.reason_text}",
        "",
        f"  THE SPEND",
        f"    {money(category.annual_spend)} a period",
        f"    {money(category.off_contract_spend)} of it off contract"
        f" ({category.off_contract_share * 100:.0f}%)",
        f"    {money(category.managed_spend)} under an agreement",
    ]

    lines.append("")
    lines.append("  THE GAP")
    if verdict.addressable:
        lines.append(f"    the gap                     {_gap_words(category.gap)}")
        if category.lump_sum:
            lines.append(
                f"    a lump sum                  no unit price, so the"
                f" business says"
            )
            lines.append(
                f"                              {category.benchmark.addressable_share * 100:.0f}%"
                f" of it is addressable"
            )
            # A lump sum has no unit price, so there is no price gap.
            # The share of the spend the business believes is
            # addressable is the gap, and it is a share of a sum rather
            # than a difference between two prices. Calling it "the
            # difference" and putting it on the same line as a real
            # price gap would make the two look like the same kind of
            # number, and they are not.
            lines.append(
                f"    of which is addressable       {money(verdict.price_gap)} a period"
            )
        else:
            lines.append(
                f"    paying                      {money(category.actual_price)}"
                f" a unit, against a benchmark of"
                f" {money(category.benchmark.price)}"
            )
            lines.append(
                f"    the difference               {money(verdict.price_gap)} a period"
            )
        lines.append(
            f"    it would save                {money(verdict.addressable_saving)}"
            f" a period at a {policy.capture_rate * 100:.0f}% capture rate"
        )
        lines.append(
            f"    over {policy.horizon_months} periods"
            f"          {money(verdict.addressable_saving * policy.horizon_months)}"
        )
    else:
        # The difference is not shown, because there is not one that
        # means anything. Showing it and then saying "but it would save
        # nothing" underneath puts a number in the reader's head and
        # then takes it away, and the number is the part that sticks.
        #
        # The label the business gave is shown as a *claim* and not as
        # a finding. The tool has just judged the gap unclosable, so
        # printing the business's label on the "the gap" line would be
        # printing a claim as though the tool had confirmed it. The
        # claim is worth seeing -- it is why the category was on the
        # list -- but it has to be labelled as a claim.
        lines.append(
            f"    it was put on the list as     {_gap_words(category.gap)}"
        )
        lines.append(
            f"    but there is no gap to close   {verdict.blocked_reason}"
        )
    lines.append("")

    lines.append("  WHAT IT WOULD COST")
    if verdict.addressable:
        lines.append(
            f"    bringing it under management {money(verdict.remediation_cost)}"
        )
        lines.append(
            f"    and it would save            {money(verdict.saving)}"
            f" over {policy.horizon_months} periods"
        )
    else:
        # There is no action to weigh, so there is nothing to price.
        # Printing the cost of a contract for a category the tool has
        # just said not to touch invites the reader to compare it
        # against a saving of zero, and that comparison is meaningless.
        lines.append(
            f"    nothing, because there is nothing to do about it"
        )
    lines.append("")

    lines.append("  WHAT TO DO")
    lines.append(f"    {verdict.reason_text}")
    if verdict.verdict is Verdict.FIX:
        lines.append(
            f"    so bring {category.name} under management, and it is worth"
            f" {money(verdict.saving)} over {policy.horizon_months} periods"
        )
    elif verdict.addressable:
        lines.append(
            f"    so leave {category.name} alone for now, but it is worth"
            f" {money(verdict.addressable_saving)} a period if it is ever"
            f" cheap enough to do"
        )
    else:
        lines.append(
            f"    so there is nothing to do about {category.name}:"
            f" {verdict.blocked_reason}"
        )

    return lines


def render_plan(plan: Plan) -> str:
    """The whole book."""
    lines: list[str] = [
        LINE,
        "  THE CATEGORIES",
        LINE,
        "",
    ]

    if not plan.verdicts:
        lines.append("  no categories")
        return "\n".join(lines)

    lines.append(f"  {len(plan.verdicts)} categories")
    lines.append(f"  {money(plan.total_spend)} a period of spending on all of them")
    lines.append(
        f"  {money(plan.total_off_contract)} of it off contract"
        f" ({plan.total_off_contract / plan.total_spend * 100:.0f}%)"
        if plan.total_spend > 0
        else "  nothing at all"
    )
    lines.append(
        f"  {money(plan.total_addressable)} a period could be saved by"
        f" managing it"
    )
    lines.append(
        f"  {money(plan.total_saving)} over {plan.policy.horizon_months} periods"
        f" after what managing it costs"
    )

    worth = plan.worth_fixing
    if worth:
        lines.append(f"  {money(plan.worth_fixing_saving)} would be saved by:")
        for verdict in worth:
            lines.append(f"    {verdict.category.name} -> {_gap_words(verdict.category.gap)}")
    lines.append("")

    lines.append(LINE)
    lines.append("  EVERY CATEGORY")
    lines.append(LINE)
    lines.append("")
    for verdict in plan.verdicts:
        lines.append(f"    {verdict.category.name}")
        lines.append(
            f"      {verdict.verdict.value.upper()} - {verdict.reason_text}"
        )
        lines.append(
            f"      spends {money(verdict.category.annual_spend)} a period,"
            f" {money(verdict.category.off_contract_spend)} of it off contract"
        )
    lines.append("")

    lines.append(LINE)
    lines.append("  WHAT THE VERDICTS MEAN")
    lines.append(LINE)
    lines.append("")
    lines.append("  fix             it is worth bringing this under management")
    lines.append("  accept          it could be managed, but not at a price worth paying")
    lines.append("  ignore          there is no gap here the business can close")

    return "\n".join(lines)


def render_report(plan: Plan) -> str:
    """The whole book, with every category spelled out."""
    parts = [render_plan(plan)]
    for verdict in plan.verdicts:
        parts.append("\n".join(render_category(verdict)))
    return "\n\n".join(parts)
