"""What the reader sees.

The report answers four questions for each notice, in this order:

1. **What are we being asked to pay**, and what are we **owed** and what
   is **fair** -- the three prices, side by side.
2. **What does it cost**, per line, ranked by the money on the line.
3. **By when** the business has to decide.
4. **What to do** about it.

The order is deliberate: a reader who stops after the first block should
already know whether this is a problem.
"""

from __future__ import annotations

from .model import LineVerdict, NoticeVerdict, Outcome, Plan, Reference

LINE = "=" * 74
THIN = "-" * 74


def money(amount: float) -> str:
    """A sum of money, with thousands separators."""
    return f"{amount:,.2f}"


def percent(value: float) -> str:
    """A percentage, to one decimal place."""
    return f"{value:.1f}%"


def _reference_words(reference: Reference) -> str:
    if reference is Reference.CONTRACT:
        return "the contract"
    if reference is Reference.BENCHMARK:
        return "the market"
    return "nothing"


def render_line(verdict: LineVerdict) -> list[str]:
    """One line of the notice, rendered."""
    line = verdict.line
    lines = [
        f"      {line.line_name}",
        f"        today {money(line.current_price)}"
        f"   asked {percent(line.requested_increase_pct)}"
        f"   -> {money(verdict.requested_price)}",
    ]

    if verdict.entitled_price is not None:
        lines.append(
            f"        the contract allows {percent(line.contract_cap_pct)}"
            f"   -> {money(verdict.entitled_price)}"
        )
    if verdict.fair_price is not None:
        lines.append(
            f"        the market allows {percent(line.benchmark_increase_pct)}"
            f"   -> {money(verdict.fair_price)}"
        )
    if verdict.reference is Reference.NONE:
        lines.append("        there is nothing to measure this against")
    elif verdict.excess_over_reference is not None and verdict.excess_over_reference > 0:
        lines.append(
            f"        above {_reference_words(verdict.reference)} by"
            f" {money(verdict.excess_over_reference)}"
        )
    if (
        verdict.excess_over_contract is not None
        and verdict.excess_over_contract > 0
        and verdict.reference is not Reference.CONTRACT
    ):
        lines.append(
            f"        above the contract by {money(verdict.excess_over_contract)}"
        )
    return lines


def render_verdict(verdict: NoticeVerdict, policy) -> list[str]:
    """One supplier's notice, rendered."""
    notice = verdict.notice
    lines = [
        LINE,
        notice.supplier_name,
        f"  VERDICT      {verdict.outcome.value.upper()}",
        f"  WHY          {verdict.reason}",
        "",
        "  THE PRICES",
        f"    today                    {money(notice.current_total)}",
        f"    asked for                {money(notice.requested_total)}",
    ]

    if verdict.enforceable_excess is not None:
        lines.append(
            f"    above what the contract says {money(verdict.enforceable_excess)}"
        )
    if verdict.arguable_excess is not None:
        lines.append(
            f"    above what the market says   {money(verdict.arguable_excess)}"
        )
    if verdict.enforceable_excess is None and verdict.arguable_excess is None:
        lines.append("    there is nothing to measure this against")
    elif verdict.disputed_excess > 0:
        lines.append(
            f"    in dispute                    {money(verdict.disputed_excess)}"
        )
    if verdict.overspend_vs_budget is not None:
        if verdict.overspend_vs_budget > 0:
            lines.append(
                f"    over the budget          {money(verdict.overspend_vs_budget)}"
            )
        else:
            lines.append(
                f"    under the budget         {money(-verdict.overspend_vs_budget)}"
            )
    lines.append("")

    lines.append("  THE LINES")
    for line_verdict in verdict.lines:
        lines.extend(render_line(line_verdict))
    lines.append("")

    lines.append("  WHEN")
    if verdict.decision_deadline is None:
        lines.append("    the date for deciding has passed")
        lines.append(
            f"    the money starts {notice.effective_date.isoformat()}"
        )
    else:
        days = (verdict.decision_deadline - notice.received_date).days
        lines.append(
            f"    decide by {verdict.decision_deadline.isoformat()}"
            f"   ({days} days from the notice)"
        )
        lines.append(f"    the money starts {notice.effective_date.isoformat()}")
    if verdict.notice_was_short:
        lines.append(
            f"    the notice was {notice.notice_days} days;"
            f" the contract asks for {policy.contract_min_notice_days}"
        )
    lines.append("")

    lines.append("  WHAT TO DO")
    lines.append(f"    {verdict.reason}")
    return lines


def _verdict_line(verdict: NoticeVerdict) -> str:
    """The one-line summary of a notice in the table."""
    return f"    {verdict.notice.supplier_name}"


def render_plan(plan: Plan) -> str:
    """The whole book."""
    lines: list[str] = [
        LINE,
        "  THE PRICE INCREASES",
        LINE,
        "",
    ]

    if not plan.verdicts:
        lines.append("  no notices")
        return "\n".join(lines)

    counts = plan.counts
    lines.append(f"  {len(plan.verdicts)} notices from suppliers")
    summary = ", ".join(
        f"{counts[outcome]} {outcome.value}"
        for outcome in Outcome
        if counts[outcome]
    )
    lines.append(f"  {summary}")
    lines.append(f"  {money(plan.total_increase)} of increases in total")
    if plan.total_enforceable_excess:
        lines.append(
            f"  {money(plan.total_enforceable_excess)} of it is above what the contracts say"
        )
    if plan.total_overspend:
        lines.append(f"  {money(plan.total_overspend)} of overspend against the budgets")
    lines.append("")

    lines.append(LINE)
    lines.append("  WORTH RAISING")
    lines.append(LINE)
    lines.append("")
    raising = plan.worth_raising
    if not raising:
        lines.append("  nothing: every notice is either within the contract or unclear")
    for verdict in raising:
        lines.append(_verdict_line(verdict))
        lines.append(f"      {verdict.outcome.value.upper()} - {verdict.reason}")
        lines.append(f"      {money(verdict.increase_amount)} of increase")
    lines.append("")

    lines.append(LINE)
    lines.append("  EVERY NOTICE")
    lines.append(LINE)
    lines.append("")
    for verdict in plan.verdicts:
        lines.append(_verdict_line(verdict))
        lines.append(
            f"      {verdict.outcome.value.upper()} - {money(verdict.increase_amount)}"
            f" of increase"
        )
        if verdict.decision_deadline is not None:
            days = (verdict.decision_deadline - plan.as_of).days
            if days < 0:
                lines.append("      the date for deciding has passed")
            else:
                lines.append(f"      {days} days to decide")
        else:
            lines.append("      the date for deciding has passed")
    lines.append("")

    lines.append(LINE)
    lines.append("  WHAT THE VERDICTS MEAN")
    lines.append(LINE)
    lines.append("")
    lines.append("  accept       the ask is at or below what the yardstick says")
    lines.append("  push         the ask is above what the yardstick says")
    lines.append("  challenge    above the yardstick, or the notice was too short")
    lines.append("  no_reference nothing was said about what this is worth")
    lines.append("  too_late     the date for deciding has passed")

    return "\n".join(lines)


def render_report(plan: Plan) -> str:
    """The whole book, with every notice spelled out."""
    parts = [render_plan(plan)]
    for verdict in plan.verdicts:
        parts.append("\n".join(render_verdict(verdict, plan.policy)))
    return "\n\n".join(parts)
