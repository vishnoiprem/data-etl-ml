"""The reports: what is waiting, and on whom."""

from __future__ import annotations

from decimal import Decimal

from .model import ApprovalQueue, OrderAssessment

WIDTH = 78


def _money(amount: Decimal) -> str:
    return f"{amount:,.2f}"


def _cell(text: str, width: int) -> str:
    """A value in a column of a fixed width."""
    text = text or "-"
    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…"


def _wrapped(text: str, indent: str, width: int) -> list[str]:
    """A sentence broken across lines to fit the width of the page."""
    words = text.split()
    lines: list[str] = []
    current = indent

    for word in words:
        candidate = f"{current} {word}" if current.strip() else f"{current}{word}"
        if len(candidate) > width and current.strip():
            lines.append(current.rstrip())
            current = f"{indent}{word}"
        else:
            current = candidate

    if current.strip():
        lines.append(current.rstrip())

    return lines


def render_summary(q: ApprovalQueue) -> str:
    """The headline numbers, and the verdict."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE APPROVAL QUEUE")
    lines.append("=" * WIDTH)
    lines.append("")

    lines.append(f"  As at {q.as_of.strftime('%d %b %Y')}")
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Orders raised':<38}{len(q.orders):>14}")
    lines.append(f"  {'Waiting to be approved':<38}{len(q.pending):>14}")
    lines.append(f"  {'Waiting too long':<38}{len(q.stuck):>14}")
    lines.append(f"  {'Worth chasing':<38}{len(q.urgent):>14}")
    lines.append("")
    lines.append(
        f"  {'Value waiting to be approved':<38}"
        f"{_money(q.total_pending_value):>14}"
    )
    lines.append(f"  {'Value waiting too long':<38}{_money(q.total_stuck_value):>14}")
    lines.append(
        f"  {'Value worth chasing':<38}{_money(q.total_urgent_value):>14}"
    )
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append("-" * (WIDTH - 2))
    lines.extend(_wrapped(_verdict(q), indent="    ", width=WIDTH))
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _verdict(q: ApprovalQueue) -> str:
    """What the queue is worth, in a sentence."""
    if not q.orders:
        return "There are no orders in the queue."

    if not q.pending:
        return (
            f"Nothing is waiting. All {len(q.orders)} orders have been "
            f"decided."
        )

    parts = []
    if q.urgent:
        names = ", ".join(a.reference for a in q.urgent)
        parts.append(
            f"{names} {'needs' if len(q.urgent) == 1 else 'need'} chasing"
        )

    if not parts:
        return (
            f"Nothing is worth chasing. {len(q.pending)} order"
            f"{'s are' if len(q.pending) != 1 else ' is'} waiting to be "
            f"approved, worth {_money(q.total_pending_value)}."
        )

    return (
        f"{'. '.join(parts)}. The orders waiting are worth "
        f"{_money(q.total_pending_value)}, and the ones worth chasing are "
        f"worth {_money(q.total_urgent_value)}."
    )


def render_queue(q: ApprovalQueue) -> str:
    """The queue: what is waiting, on whom, and for how long."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE QUEUE")
    lines.append("=" * WIDTH)
    lines.append("")

    if not q.orders:
        lines.append("  There are no orders in the queue.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(f"  As at {q.as_of.strftime('%d %b %Y')}")
    lines.append("")

    lines.append("  WHAT IS WAITING")
    lines.append("-" * (WIDTH - 2))
    lines.append(
        "  " + f"{_cell('ORDER', 10)}{_cell('DEPARTMENT', 20)}{_cell('WAITING ON', 18)}"
        f"{'DAYS':>6}{'AMOUNT':>13}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for assessment in q.pending:
        days = assessment.days_waiting
        late = days > q.policy.chase_after_days
        days_text = f"{days} late" if late else str(days)
        lines.append(
            "  " + f"{_cell(assessment.reference, 10)}"
            f"{_cell(assessment.department, 20)}{_cell(assessment.waiting_on, 18)}"
            f"{days_text:>6}{_money(assessment.amount):>13}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'WAITING TO BE APPROVED':<52}{_money(q.total_pending_value):>14}"
    )
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _one(assessment: OrderAssessment) -> list[str]:
    """One order, and the reasons."""
    lines: list[str] = []
    lines.append(f"    {assessment.reference} - {assessment.order.description}")
    lines.append(
        f"      {_cell(assessment.department, 20)}{_cell(assessment.supplier, 22)}"
        f"{_money(assessment.amount):>13}"
    )
    for reason in assessment.reasons:
        lines.extend(_wrapped(f"- {reason}", indent="      ", width=WIDTH))
    lines.append("")
    return lines


def render_stuck(q: ApprovalQueue) -> str:
    """The ones that have been waiting too long and are worth chasing."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE ONES TO CHASE")
    lines.append("=" * WIDTH)
    lines.append("")

    if not q.stuck:
        lines.append("  Nothing is stuck.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        f"  Waiting more than {q.policy.chase_after_days} days, and worth "
        f"more than {q.policy.chase_value:,.2f}."
    )
    lines.append("")

    for assessment in q.urgent:
        lines.extend(_one(assessment))

    too_small = [a for a in q.stuck if not a.is_actionable]
    if too_small:
        names = ", ".join(a.reference for a in too_small)
        lines.append(
            f"  {names} {'is' if len(too_small) == 1 else 'are'} also waiting "
            f"too long, but not worth a chase."
        )
        lines.append("")

    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'WORTH CHASING':<52}{_money(q.total_urgent_value):>14}"
    )
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_by_role(q: ApprovalQueue) -> str:
    """Who is holding what."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHO IS HOLDING WHAT")
    lines.append("=" * WIDTH)
    lines.append("")

    if not q.pending:
        lines.append("  Nothing is waiting to be approved.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    groups = q.by_role
    for role in sorted(groups, key=lambda r: -sum(a.amount for a in groups[r])):
        assessments = groups[role]
        value = sum(a.amount for a in assessments)
        lines.append(f"  {role.upper()}")
        lines.append("-" * (WIDTH - 2))
        for assessment in assessments:
            lines.append(
                f"    {_cell(assessment.reference, 16)}"
                f"{_cell(assessment.supplier, 22)}"
                f"{_money(assessment.amount):>13}"
            )
        lines.append("")
        lines.append(f"    {'Held here':<40}{_money(value):>13}")
        lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_detail(q: ApprovalQueue, assessment: OrderAssessment) -> str:
    """One order in full."""
    order = assessment.order
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append(f"  {order.reference}")
    lines.append("=" * WIDTH)
    lines.append("")

    lines.append(f"  {order.description}")
    lines.append("")

    lines.append("  THE ORDER")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Amount':<38}{_money(order.amount):>14}")
    lines.append(f"  {'Department':<38}{order.department:>14}")
    lines.append(f"  {'Supplier':<38}{order.supplier:>14}")
    lines.append(f"  {'Raised by':<38}{order.raised_by:>14}")
    lines.append(f"  {'Raised on':<38}{order.raised_on.strftime('%d %b %Y'):>14}")
    lines.append(f"  {'Waiting':<38}{assessment.days_waiting:>13} days")
    lines.append("")

    lines.append("  THE CHAIN")
    lines.append("-" * (WIDTH - 2))
    for index, step in enumerate(assessment.chain):
        done = index < assessment.current_step
        if assessment.approved:
            mark = "signed off"
        elif done:
            mark = "signed off"
        elif index == assessment.current_step:
            mark = "WAITING"
        else:
            mark = "not yet"
        lines.append(f"  {index + 1}. {step.role:<28}{mark:>12}")
    lines.append("")

    lines.append("  WHY")
    lines.append("-" * (WIDTH - 2))
    for reason in assessment.reasons:
        lines.extend(_wrapped(f"- {reason}", indent="    ", width=WIDTH))
    lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"
