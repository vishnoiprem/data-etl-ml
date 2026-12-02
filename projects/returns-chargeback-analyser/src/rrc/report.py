"""What the reader sees.

The report answers four questions for each category:

1. **What the losses cost** -- the refund, the handling, the postage,
   the goods, the margin, and what comes back, so the net figure can
   be seen to be net.
2. **Whose fault each one is**, because that is what decides whether
   it can be fixed.
3. **Which reason is worth putting right**, and what the fix costs.
4. **What to do.**
"""

from __future__ import annotations

from .model import (
    Case,
    CategoryVerdict,
    Plan,
    Policy,
    ReasonCost,
    Responsibility,
    Verdict,
)

LINE = "=" * 74


def money(amount: float) -> str:
    """A sum of money, with thousands separators."""
    return f"{amount:,.2f}"


def _responsibility_words(responsibility: Responsibility) -> str:
    if responsibility is Responsibility.BUSINESS:
        return "the business's"
    if responsibility is Responsibility.CARRIER:
        return "the carrier's"
    if responsibility is Responsibility.CUSTOMER:
        return "the customer's"
    if responsibility is Responsibility.CARD_SCHEME:
        return "the card scheme's"
    return "nobody's"


def _reason_words(reason: ReasonCost) -> str:
    """The reason in words, so the reader does not have to know the
    code."""
    return reason.reason.reason.value.replace("_", " ")


def _saving_lines(cost: ReasonCost, policy: Policy) -> list[str]:
    """What a fix would save, said so that it cannot be misread.

    A saving is the loss the fix avoids, less what the fix costs. When
    the fix costs more than it avoids, the saving is **negative** --
    and "it would save -37,612.20" is not a sentence. It is a sign
    error in the reader's head: a negative saving read as "it would
    save a negative amount", which is a way of saying it saves
    nothing, when in fact it would cost more than it saves.

    So a negative saving is shown as the loss the fix would avoid and
    the cost of avoiding it, which is what the reader needs to see.
    """
    if cost.saving >= 0.0:
        return [
            f"      it would save            {money(cost.saving)}"
            f" over {policy.horizon_months} periods"
        ]

    avoided = cost.net_cost * policy.horizon_months * (cost.reason.fix_effectiveness or 0.0)
    return [
        f"      it would avoid            {money(avoided)}"
        f" of loss over {policy.horizon_months} periods,",
        f"      but it costs {money(cost.fix_cost)} to do it",
    ]


def render_cost(cost: ReasonCost) -> list[str]:
    """One reason, costed.

    The lines are the arithmetic, so the reader can see how the total
    was reached. Every line is for **one period**; the horizon figures
    are shown separately, in the fix and in the summary.
    """
    lines = [
        f"      {_reason_words(cost)}"
        f" ({cost.reason.count})",
        f"        the money back            {money(cost.refund_total)}",
    ]
    if cost.goods_lost:
        lines.append(
            f"        the goods, not recovered   {money(cost.goods_lost)}"
        )
    if cost.goods_back:
        lines.append(
            f"        the goods, back as stock   {money(cost.goods_back)}"
        )
    if cost.handling_total:
        lines.append(f"        handling                  {money(cost.handling_total)}")
    if cost.postage_total:
        lines.append(f"        postage                   {money(cost.postage_total)}")
    if cost.margin_lost:
        lines.append(f"        the margin never earned   {money(cost.margin_lost)}")
    if cost.second_sale:
        lines.append(f"        the second sale           {money(cost.second_sale)}")
    if cost.recovered_claimed:
        lines.append(
            f"        claimed back              {money(cost.recovered_claimed)}"
        )
    if cost.recovered_appealed:
        lines.append(
            f"        won on appeal             {money(cost.recovered_appealed)}"
        )
    lines.append(f"        in total                 {money(cost.net_cost)}")
    if cost.recovery_surplus:
        lines.append(
            f"        which is more than the loss, so it made"
            f"        {money(cost.recovery_surplus)}"
        )
    return lines


def render_category(verdict: CategoryVerdict) -> list[str]:
    """One category, rendered."""
    category = verdict.category
    policy = verdict.policy

    kind = "returns" if category.case is Case.RETURN else "chargebacks"

    lines = [
        LINE,
        f"{category.name}",
        f"  VERDICT      {verdict.verdict.value.upper()}",
        f"  WHY          {verdict.reason_text}",
        "",
        f"  THE CATEGORY",
        f"    {kind}, {len(category.reasons)} reason(s)",
        f"    costs {money(verdict.total_cost)} a period",
        f"    {money(verdict.total_cost_over)} over {policy.horizon_months} periods",
    ]
    if category.case is Case.CHARGEBACK:
        lines.append(
            "    the goods do not come back, so the cost of them is lost"
        )
    elif any(r.resaleable for r in category.reasons):
        lines.append("    the goods come back, so they are stock again")
    else:
        # They come back but nothing can be done with them, so the cost
        # of them is lost just the same. Saying "they are stock again"
        # here would be a lie the arithmetic does not support.
        lines.append(
            "    the goods come back but cannot be sold again, so the cost"
            " of them is lost"
        )
    lines.append("")

    lines.append("  THE REASONS")
    if not verdict.costs:
        lines.append("    there are none")
    for cost in verdict.costs:
        lines.extend(render_cost(cost))
        lines.append(
            f"        whose fault                {_responsibility_words(cost.responsibility)}"
        )
    lines.append("")

    if verdict.to_fix is not None:
        fix = verdict.to_fix
        lines.append("  THE FIX")
        lines.append(f"    {_reason_words(fix)}")
        lines.append(f"    it costs                   {money(fix.fix_cost)}")
        lines.append(
            f"    it saves                   {money(fix.saving)}"
            f" over {policy.horizon_months} periods"
        )
        lines.append(f"    {fix.reason_text}")
        lines.append("")

    # The other fixes that pay for themselves. The business is told
    # what to do first, but it is not told nothing about the rest --
    # a category can have two fixes worth making, and showing only one
    # of them leaves the other looking as if it had been ruled out.
    others = [c for c in verdict.candidate_fixes if c is not verdict.to_fix]
    if others:
        lines.append("  THE OTHER FIXES THAT PAY BACK")
        for cost in others:
            lines.append(f"    {_reason_words(cost)}")
            lines.append(f"      it would cost            {money(cost.fix_cost)}")
            lines.extend(_saving_lines(cost, policy))
        lines.append("")

    rejected = verdict.rejected_fixes
    if rejected:
        # A fix the business can make and that is not worth doing. The
        # business asked what it would cost, and the answer is a number
        # and a reason, not silence.
        lines.append("  THE FIXES THAT DO NOT PAY BACK")
        for cost in rejected:
            lines.append(f"    {_reason_words(cost)}")
            lines.append(f"      it would cost            {money(cost.fix_cost)}")
            lines.extend(_saving_lines(cost, policy))
            if cost.pays_back:
                # It comes out ahead, but by so little that it is not a
                # difference. Saying only that it "does not pay back"
                # would be wrong -- it does pay back -- and saying
                # nothing about why it was turned down would leave the
                # reader to work it out from two numbers.
                lines.append(
                    f"      it comes out ahead by {money(cost.saving)},"
                    f" which is less than the {money(policy.material_amount)}"
                    f" the business says is worth acting on"
                )
            else:
                lines.append(
                    f"      it would cost more than it saves, so it is not"
                    f" worth doing"
                )
        lines.append("")

    lines.append("  WHAT TO DO")
    lines.append(f"    {verdict.reason_text}")
    for cost in verdict.costs:
        if cost.responsibility is Responsibility.CUSTOMER:
            lines.append(
                f"    {_reason_words(cost)} is not a failure and should not be"
                f" counted as one"
            )
        if cost.responsibility is Responsibility.CARRIER:
            lines.append(f"    {_reason_words(cost)} should be claimed from the carrier")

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
    lines.append(f"  {money(plan.total_cost)} a period of losses on all of them")
    lines.append(
        f"  {money(plan.total_cost_over)}"
        f" compared over {plan.policy.horizon_months} periods"
    )

    worth = plan.worth_fixing
    if worth:
        lines.append(f"  {money(plan.total_saving)} would be saved by:")
        for verdict in worth:
            if verdict.to_fix is not None:
                lines.append(
                    f"    {verdict.category.name} -> {_reason_words(verdict.to_fix)}"
                )
    lines.append("")

    lines.append(LINE)
    lines.append("  EVERY CATEGORY")
    lines.append(LINE)
    lines.append("")
    for verdict in plan.verdicts:
        lines.append(f"    {verdict.category.name}")
        lines.append(f"      {verdict.verdict.value.upper()} - {verdict.reason_text}")
        lines.append(f"      costs {money(verdict.total_cost)} a period")
    lines.append("")

    lines.append(LINE)
    lines.append("  WHAT THE VERDICTS MEAN")
    lines.append(LINE)
    lines.append("")
    lines.append("  fix             one reason is worth putting right")
    lines.append("  accept          it costs money, but not enough to be worth the fix")
    lines.append("  ignore          it costs money the business cannot do anything about")

    return "\n".join(lines)


def render_report(plan: Plan) -> str:
    """The whole book, with every category spelled out."""
    parts = [render_plan(plan)]
    for verdict in plan.verdicts:
        parts.append("\n".join(render_category(verdict)))
    return "\n\n".join(parts)
