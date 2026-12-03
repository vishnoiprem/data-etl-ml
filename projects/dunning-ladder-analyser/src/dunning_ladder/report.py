"""The reports: what the collections manager actually reads.

Two things:

- what to do about each invoice, and why
- what the book of invoices is worth dunning, and what it costs
"""

from __future__ import annotations

from .model import EscalationPlan, Outcome, StepOutcome

WIDTH = 78


def _money(value: float) -> str:
    """Money with a thousands separator and two decimals."""
    return f"{value:,.2f}"


def _percent(value: float) -> str:
    """A rate as a percentage with two decimals."""
    return f"{value * 100:.2f}%"


def _rule(lines: list[str]) -> None:
    lines.append("  " + "-" * (WIDTH - 2))


def _outcome_label(outcome: Outcome) -> str:
    if outcome is Outcome.ESCALATE:
        return "ESCALATE"
    if outcome is Outcome.WRITE_OFF:
        return "WRITE OFF"
    if outcome is Outcome.SETTLED:
        return "SETTLED"
    return "REFERRED"


def render_plan(plan: EscalationPlan) -> str:
    """What to do about one invoice."""
    lines: list[str] = []
    invoice = plan.invoice

    lines.append("=" * WIDTH)
    lines.append(f"  {_outcome_label(plan.outcome)} -- {invoice.invoice_id}")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  {invoice.customer_name}")
    lines.append(
        f"  {invoice.amount:,.2f} overdue for {invoice.days_overdue} day(s), "
        f"{invoice.steps_sent} step(s) sent"
    )
    lines.append("")

    lines.append("  THE NUMBERS")
    _rule(lines)
    lines.append(f"  {'Amount owed':<28}{_money(invoice.amount):>22}")
    lines.append(
        f"  {'Odds before chasing':<28}{_percent(plan.starting_pay_off_rate):>22}"
    )
    lines.append(
        f"  {'Odds after the plan':<28}{_percent(plan.pay_off_rate):>22}"
    )
    lines.append(f"  {'Expected to come in':<28}{_money(plan.expected_recovery):>22}")
    lines.append(f"  {'What the plan costs':<28}{_money(plan.cost):>22}")
    lines.append(f"  {'Time the plan takes':<28}{plan.minutes:>17.0f} min")
    lines.append(f"  {'Net':<28}{_money(plan.net_recovery):>22}")
    lines.append(f"  {'Still at risk':<28}{_money(plan.outstanding):>22}")
    lines.append("")

    if plan.steps:
        lines.append("  THE LADDER")
        _rule(lines)
        lines.append(
            f"  {'STEP':<26}{'COST':>12}{'RETURNS':>14}{'NET':>12}{'WORTH IT':>11}"
        )
        for step in plan.steps:
            # A step that is not being taken brings in nothing. Showing
            # what it *would* have brought in, in the same column as
            # the steps that really do, is how a reader ends up adding
            # up money that is never going to arrive.
            if step.worth_taking:
                returns = _money(step.expected_recovery)
                net = _money(step.expected_recovery - step.cost)
            else:
                returns = "not taken"
                net = "not taken"
            lines.append(
                f"  {step.step.name:<26}"
                f"{_money(step.cost):>12}"
                f"{returns:>14}"
                f"{net:>12}"
                f"{('yes' if step.worth_taking else 'no'):>11}"
            )
        lines.append("")
        if not plan.steps[-1].worth_taking:
            lines.append(
                f"    The '{plan.steps[-1].step.name}' step is where the "
                "ladder stops."
            )
            lines.append("")

    lines.append("  THE VERDICT")
    _rule(lines)
    lines.append(f"    {plan.reason}")
    if plan.next_step is not None and plan.outcome is Outcome.ESCALATE:
        # The odds are the chance the invoice is paid **in full**. They
        # are not a share of the money, and turning one into the other
        # is how a collections manager ends up with a 21% chance of
        # payment reading as "21% still to come in" when 11,000 of
        # actual money is still at risk.
        lines.append(
            f"    After the plan, the invoice is paid in full "
            f"{_percent(plan.pay_off_rate)} of the time."
        )
        lines.append(
            f"    {_money(plan.outstanding)} of it is still at risk."
        )

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_portfolio(plans: list[EscalationPlan]) -> str:
    """What the whole book is worth dunning."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE BOOK OF INVOICES")
    lines.append("=" * WIDTH)
    lines.append("")

    total_billed = sum(p.invoice.amount for p in plans)
    total_recovered = sum(p.expected_recovery for p in plans)
    total_cost = sum(p.cost for p in plans)
    total_minutes = sum(p.minutes for p in plans)
    total_outstanding = sum(p.outstanding for p in plans)
    escalating = [p for p in plans if p.outcome is Outcome.ESCALATE]
    writing_off = [p for p in plans if p.outcome is Outcome.WRITE_OFF]
    # The part of the book this team can still do something about. The
    # settled invoices are money in the bank and the referred ones are
    # somebody else's job, so putting them in the denominator of "is
    # this book worth dunning" makes the dunning look less effective
    # than it is.
    chaseable = sum(p.invoice.amount for p in escalating)

    lines.append("  THE NUMBERS")
    _rule(lines)
    lines.append(f"  {'Invoices':<28}{len(plans):>22}")
    lines.append(f"  {'Billed':<28}{_money(total_billed):>22}")
    lines.append(f"  {'Still worth chasing':<28}{_money(chaseable):>22}")
    lines.append(f"  {'Dunning brings in':<28}{_money(total_recovered):>22}")
    lines.append(f"  {'Dunning costs':<28}{_money(total_cost):>22}")
    lines.append(f"  {'Net':<28}{_money(total_recovered - total_cost):>22}")
    lines.append(f"  {'Time':<28}{total_minutes:>17.0f} min")
    lines.append(f"  {'Still at risk':<28}{_money(total_outstanding):>22}")
    lines.append(f"  {'Worth escalating':<28}{len(escalating):>22}")
    lines.append(f"  {'Worth writing off':<28}{len(writing_off):>22}")
    lines.append("")

    lines.append("  THE VERDICT")
    _rule(lines)
    if total_recovered > total_cost:
        lines.append(
            f"    The dunning brings in {_money(total_recovered)} and costs "
            f"{_money(total_cost)}, so it is worth "
            f"{_money(total_recovered - total_cost)}."
        )
    else:
        lines.append(
            f"    The dunning brings in {_money(total_recovered)} and costs "
            f"{_money(total_cost)}, so it is worth doing to stop."
        )
    if chaseable:
        lines.append(
            f"    That is {_percent(total_recovered / chaseable)} of the "
            f"{_money(chaseable)} still worth chasing."
        )
    lines.append(
        f"    The money the dunning brings in is only what the dunning is "
        "responsible"
    )
    lines.append(
        "    for. The invoices would have brought in some money anyway."
    )

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_ladder(plans: list[EscalationPlan]) -> str:
    """Every invoice, in the order they should be worked."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHAT TO WORK, AND WHAT TO LEAVE")
    lines.append("=" * WIDTH)
    lines.append("")

    if not plans:
        lines.append("    There is nothing to work.")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        f"  {'INVOICE':<14}{'CUSTOMER':<20}{'AMOUNT':>12}{'RETURNS':>12}"
        f"{'AT RISK':>12}{'ACTION':>12}"
    )
    _rule(lines)
    for plan in plans:
        lines.append(
            f"  {plan.invoice.invoice_id:<14}"
            f"{plan.invoice.customer_name[:19]:<20}"
            f"{_money(plan.invoice.amount):>12}"
            f"{_money(plan.expected_recovery):>12}"
            f"{_money(plan.outstanding):>12}"
            f"{_outcome_label(plan.outcome):>12}"
        )
    lines.append("")

    left = [p for p in plans if p.outcome is not Outcome.ESCALATE]
    if left:
        lines.append("  AND WHY THE REST ARE NOT BEING WORKED")
        _rule(lines)
        for plan in left:
            lines.append(f"    {plan.invoice.invoice_id}: {plan.reason}")
        lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_summary(plans: list[EscalationPlan]) -> str:
    """One line for a log."""
    total_recovered = sum(p.expected_recovery for p in plans)
    total_cost = sum(p.cost for p in plans)
    escalating = len([p for p in plans if p.outcome is Outcome.ESCALATE])
    writing_off = len([p for p in plans if p.outcome is Outcome.WRITE_OFF])
    return (
        f"{len(plans)} invoice(s), {escalating} to escalate, "
        f"{writing_off} to write off, {_money(total_recovered)} recovered, "
        f"{_money(total_cost)} spent, "
        f"{_money(total_recovered - total_cost)} net\n"
    )
