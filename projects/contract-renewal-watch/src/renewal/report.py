"""The reports: what the buyer has to act on, and when."""

from __future__ import annotations

from decimal import Decimal

from .model import RenewalAssessment, RenewalWatch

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


def render_watch(watch: RenewalWatch) -> str:
    """The watchlist: what has to be decided, by when."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE WATCHLIST")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  As at {watch.as_of.strftime('%d %b %Y')}")
    lines.append("")

    if not watch.contracts:
        lines.append("  There are no contracts to watch.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append("  WHAT TO DO")
    lines.append("-" * (WIDTH - 2))
    lines.append(
        "  " + f"{_cell('SUPPLIER', 22)}{_cell('DEADLINE', 12)}{'DAYS':>6}"
        f"{'NOW':>11}{'AT RENEWAL':>13}{'ARGUE FOR':>12}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for assessment in watch.contracts:
        days = assessment.urgency.days_to_deadline
        days_text = "passed" if assessment.urgency.overdue else str(days)
        lines.append(
            "  " + f"{_cell(assessment.supplier, 22)}"
            f"{_cell(assessment.urgency.notice_deadline.strftime('%d %b %Y'), 12)}"
            f"{days_text:>6}{_money(assessment.current_cost):>11}"
            f"{_money(assessment.renewal_cost):>13}{_money(assessment.target_cost):>12}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'THE EXTRA A YEAR, IF NOTHING IS DONE':<52}"
        f"{_money(watch.total_at_stake):>14}"
    )
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_actions(watch: RenewalWatch) -> str:
    """The contracts, grouped by what to do about them."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHAT TO DO ABOUT EACH ONE")
    lines.append("=" * WIDTH)
    lines.append("")

    if not watch.contracts:
        lines.append("  There are no contracts to watch.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    groups = watch.by_action
    order = [
        "price committed",
        "renegotiate",
        "decide now",
        "monitor",
        "note",
    ]

    for action in order:
        assessments = groups.get(action)
        if not assessments:
            continue
        lines.append(f"  {action.upper()}")
        lines.append("-" * (WIDTH - 2))
        for assessment in assessments:
            lines.extend(_one(assessment))
        lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def _one(assessment: RenewalAssessment) -> list[str]:
    """One contract, and the reasons."""
    lines: list[str] = []
    lines.append(f"    {assessment.supplier} - {assessment.service}")
    for reason in assessment.reasons:
        lines.extend(_wrapped(f"- {reason}", indent="      ", width=WIDTH))
    lines.append("")
    return lines


def render_detail(watch: RenewalWatch, assessment: RenewalAssessment) -> str:
    """One contract in full."""
    contract = assessment.contract
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append(f"  {contract.supplier}")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  {contract.service}")
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Costs now':<38}{_money(assessment.current_cost):>14}")
    lines.append(f"  {'Renews on':<38}{contract.renews_on.strftime('%d %b %Y'):>14}")
    lines.append(
        f"  {'Notice needed by':<38}"
        f"{assessment.urgency.notice_deadline.strftime('%d %b %Y'):>14}"
    )
    lines.append(f"  {'Increase if nothing is done':<38}"
                 f"{assessment.increase * 100:>13.1f}%")
    lines.append(f"  {'Costs at renewal':<38}{_money(assessment.renewal_cost):>14}")
    lines.append(f"  {'The extra a year':<38}{_money(assessment.annual_increase):>14}")
    if contract.market_price is not None:
        lines.append(f"  {'The market price':<38}{_money(contract.market_price):>14}")
        lines.append(
            f"  {'Above the market':<38}{_money(assessment.market_gap):>14}"
        )
    lines.append(f"  {'Argue for':<38}{_money(assessment.target_cost):>14}")
    lines.append("")

    lines.append("  WHAT TO DO")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {assessment.action}")
    lines.append("")
    for reason in assessment.reasons:
        lines.extend(_wrapped(f"- {reason}", indent="    ", width=WIDTH))
    lines.append("")

    if contract.notes:
        lines.append("  NOTES")
        lines.append("-" * (WIDTH - 2))
        lines.extend(_wrapped(contract.notes, indent="    ", width=WIDTH))
        lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_summary(watch: RenewalWatch) -> str:
    """The headline numbers, and the verdict."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE RENEWAL WATCH")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  As at {watch.as_of.strftime('%d %b %Y')}")
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Contracts coming up':<38}{len(watch.contracts):>14}")
    lines.append(f"  {'Need deciding soon':<38}{len(watch.urgent):>14}")
    lines.append(
        f"  {'The extra a year, if nothing is done':<38}"
        f"{_money(watch.total_at_stake):>14}"
    )
    lines.append("")
    lines.append(
        f"  {'Above the market, and still winnable':<38}"
        f"{_money(watch.recoverable_gap):>14}"
    )
    lines.append(
        f"  {'Above the market, and already committed':<38}"
        f"{_money(watch.committed_gap):>14}"
    )
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append("-" * (WIDTH - 2))
    lines.extend(_wrapped(_verdict(watch), indent="    ", width=WIDTH))
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _verdict(watch: RenewalWatch) -> str:
    """What the watch is worth, in a sentence."""
    if not watch.contracts:
        return "There are no contracts to watch."

    overdue = [a for a in watch.contracts if a.urgency.overdue]
    soon = [
        a
        for a in watch.contracts
        if not a.urgency.overdue and a.urgency.days_to_deadline <= 30
    ]

    parts = []
    if overdue:
        names = ", ".join(a.supplier for a in overdue)
        parts.append(
            f"{names} {'has' if len(overdue) == 1 else 'have'} "
            f"committed to a new price without a decision being made"
        )
    if soon:
        names = ", ".join(a.supplier for a in soon)
        parts.append(f"{names} {'is' if len(soon) == 1 else 'are'} due within a month")

    if not parts:
        return (
            f"Nothing is due yet. The contracts are worth "
            f"{_money(watch.total_at_stake)} a year if nobody does "
            f"anything about them."
        )

    return (
        f"{'. '.join(parts)}. Between them, they cost "
        f"{_money(watch.total_at_stake)} a year more than they do now "
        f"if nothing is done."
    )
