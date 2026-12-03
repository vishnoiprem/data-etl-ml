"""What the reader sees.

The report answers five questions for each contract:

1. **What staying costs** -- the remaining commitment, and the sunk
   money shown separately so it is clear it is not in the comparison.
2. **What leaving costs**, option by option.
3. **The difference**, which is the number the exercise is about.
4. **Whether the way out is open**, and until when.
5. **What to do.**
"""

from __future__ import annotations

from .model import ExitOption, ExitVerdict, Outcome, Plan, Replacement

LINE = "=" * 74


def money(amount: float) -> str:
    """A sum of money, with thousands separators."""
    return f"{amount:,.2f}"


def months(value: float) -> str:
    """A number of months, to one decimal place."""
    return f"{value:.1f}"


def _replacement_words(replacement: Replacement) -> str:
    if replacement is Replacement.SUPPLIER:
        return "another supplier"
    if replacement is Replacement.IN_HOUSE:
        return "doing it in-house"
    if replacement is Replacement.STOP:
        return "stopping the work"
    return "nothing decided yet"


def render_option(option: ExitOption) -> list[str]:
    """One way of leaving, rendered."""
    lines = [
        f"      {option.label}",
        f"        notice {option.notice_days} days"
        f"   out by {option.exit_date.isoformat()}",
        f"        the old supplier for {months(option.months_paid_for)} months"
        f"   {money(option.old_supplier_cost)}",
    ]
    if option.overlap_months > 0:
        lines.append(
            f"        paying the replacement as well"
            f"   {money(option.replacement_cost)}"
        )
    elif option.overlap_months < 0:
        lines.append(
            f"        a gap of {months(-option.overlap_months)} months with nothing"
        )
    else:
        lines.append("        no overlap and no gap")
    if option.penalty:
        lines.append(f"        the penalty                {money(option.penalty)}")
    if option.migration_cost:
        lines.append(f"        moving across              {money(option.migration_cost)}")
    lines.append(f"        in total                   {money(option.total_cost)}")
    if option.difference > 0:
        lines.append(
            f"        which is {money(option.difference)} MORE than staying"
        )
    elif option.difference < 0:
        lines.append(
            f"        which is {money(-option.difference)} LESS than staying"
        )
    else:
        lines.append("        which is the same as staying")
    return lines


def render_verdict(verdict: ExitVerdict) -> list[str]:
    """One contract, rendered."""
    contract = verdict.contract
    alternative = verdict.alternative

    lines = [
        LINE,
        f"{contract.supplier_name} -- {contract.contract_name}",
        f"  VERDICT      {verdict.outcome.value.upper()}",
        f"  WHY          {verdict.reason}",
        "",
        "  THE CONTRACT",
        f"    a month                 {money(contract.monthly_cost)}",
        f"    months used             {contract.months_used}",
    ]
    if verdict.months_remaining:
        lines.append(f"    months left             {months(verdict.months_remaining)}")
    if contract.end_date is not None:
        lines.append(f"    the term ends            {contract.end_date.isoformat()}")
    if contract.notice_days is not None:
        lines.append(f"    the notice it needs      {contract.notice_days} days")
    lines.append("")

    lines.append("  THE TWO WAYS")
    lines.append(
        f"    staying costs            {money(verdict.stay_cost)}"
        f"   (the rest of the term)"
    )
    lines.append(
        f"    already paid for          {money(verdict.sunk_cost)}"
        f"   (sunk: gone either way)"
    )
    if verdict.can_wait_it_out:
        lines.append(
            f"    or do nothing and wait    {verdict.days_until_expiry} days"
            f"   (it ends on its own)"
        )
    lines.append("")

    if alternative.reason:
        lines.append("  WHY SOMEONE MIGHT WANT OUT")
        lines.append(f"    {alternative.reason}")
        lines.append("")

    lines.append("  THE WAYS OUT")
    if verdict.outcome is Outcome.CANNOT_LEAVE:
        # A contract that cannot be terminated has no ways out. Showing
        # them anyway invites somebody to serve notice on a contract that
        # cannot be terminated.
        lines.append("    this contract cannot be terminated, so there are none")
        lines.append(
            f"    it ends on {contract.end_date.isoformat()}"
            if contract.end_date is not None
            else "    it has no end date"
        )
    elif not verdict.options:
        lines.append("    there is no way of leaving this contract")
    else:
        for option in verdict.options:
            lines.extend(render_option(option))
    lines.append("")

    lines.append("  WHAT TO DO")
    lines.append(f"    {verdict.reason}")
    if alternative.reason and verdict.outcome is Outcome.STAY:
        lines.append(
            f"    the reason for wanting out is not a money reason"
            f" ({alternative.reason}),"
        )
        lines.append(
            f"    so the decision is whether that is worth"
            f" {money(verdict.best_difference or 0.0)}"
        )
    return lines


def render_plan(plan: Plan) -> str:
    """The whole book."""
    lines: list[str] = [
        LINE,
        "  THE CONTRACTS",
        LINE,
        "",
    ]

    if not plan.verdicts:
        lines.append("  no contracts")
        return "\n".join(lines)

    lines.append(f"  {len(plan.verdicts)} contracts")
    lines.append(f"  {money(plan.total_stay_cost)} of staying with all of them")

    leaving = plan.worth_leaving
    if leaving:
        lines.append(f"  {money(plan.total_saving)} would be saved by leaving these:")
        for verdict in leaving:
            lines.append(f"    {verdict.contract.supplier_name}")
    stuck = plan.stuck
    if stuck:
        lines.append("  these cannot be left:")
        for verdict in stuck:
            lines.append(f"    {verdict.contract.supplier_name}")
    lines.append("")

    lines.append(LINE)
    lines.append("  EVERY CONTRACT")
    lines.append(LINE)
    lines.append("")
    for verdict in plan.verdicts:
        contract = verdict.contract
        lines.append(f"    {contract.supplier_name} -- {contract.contract_name}")
        lines.append(f"      {verdict.outcome.value.upper()} - {verdict.reason}")
        if verdict.outcome is Outcome.CANNOT_LEAVE:
            lines.append(
                f"      staying costs {money(verdict.stay_cost)}, no way out"
            )
        elif verdict.outcome is Outcome.NOT_ENOUGH_TO_SAY:
            lines.append(
                f"      staying costs {money(verdict.stay_cost)}, cannot compare"
            )
        else:
            lines.append(
                f"      staying costs {money(verdict.stay_cost)},"
                f" leaving costs {money(verdict.options[0].total_cost)}"
            )
    lines.append("")

    lines.append(LINE)
    lines.append("  WHAT THE VERDICTS MEAN")
    lines.append(LINE)
    lines.append("")
    lines.append("  leave            leaving is cheaper over the rest of the term")
    lines.append("  stay             staying is cheaper over the rest of the term")
    lines.append("  cannot_leave     there is no way out before a date")
    lines.append("  not_enough_to_say the numbers are not there to decide")

    return "\n".join(lines)


def render_report(plan: Plan) -> str:
    """The whole book, with every contract spelled out."""
    parts = [render_plan(plan)]
    for verdict in plan.verdicts:
        parts.append("\n".join(render_verdict(verdict)))
    return "\n\n".join(parts)
