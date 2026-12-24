"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from msc.engine import (
    filed_count,
    leak_count,
    leak_counts,
    total_costs,
    total_gross_leak,
    total_owed_to_sellers,
    total_recoverable,
    worst_severity,
)
from msc.model import (
    Direction,
    Leak,
    LeakKind,
    OrderStatus,
    Policy,
    Route,
    Severity,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(leaks: tuple[Leak, ...]) -> list[Leak]:
    """The leaks, worst first.

    Within one severity the biggest amount comes first, because that is
    the one the reader should open.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    return sorted(
        leaks,
        key=lambda leak: (
            order[leak.severity],
            -leak.money_at_stake,
            leak.line_id,
        ),
    )


def _route_text(leak: Leak) -> str:
    """What the platform should do, in a few words."""
    if leak.route is Route.CLAWBACK:
        return "claw it back"
    if leak.route is Route.CREDIT:
        return "credit the seller"
    if leak.route is Route.DISPUTE:
        return "settle the dispute"
    if leak.route is Route.INVESTIGATE:
        return "investigate it"
    if leak.route is Route.WRITE_OFF:
        return "write it off"
    return "leave it alone"


def _direction_text(leak: Leak) -> str:
    """Who the money belongs to, in a few words."""
    if leak.direction is Direction.PLATFORM_OWED:
        return "platform is owed it"
    if leak.direction is Direction.SELLER_OWED:
        return "seller is owed it"
    return "nobody knows yet"


def render_book(leaks: tuple[Leak, ...], policy: Policy) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["MARKETPLACE SETTLEMENT CLAWBACK"]

    total = leak_count(leaks)
    filed = filed_count(leaks)
    leave_alone = sum(1 for leak in leaks if leak.route is Route.LEAVE_ALONE)
    write_off = sum(1 for leak in leaks if leak.route is Route.WRITE_OFF)
    investigate = sum(1 for leak in leaks if leak.route is Route.INVESTIGATE)
    clawed = sum(1 for leak in leaks if leak.route is Route.CLAWBACK)

    lines.append("")
    lines.append(f"  {total} leaks in the period")
    lines.append(f"  {filed} of them are worth filing")
    lines.append(f"  {clawed} of them are worth clawing back")
    lines.append(f"  {leave_alone} of them are not worth the effort")
    lines.append(f"  {write_off} of them are outside the window")
    lines.append(f"  {investigate} of them have to be investigated")
    lines.append(f"  the worst of them is {worst_severity(leaks).value}")
    lines.append(
        f"  {_money(total_gross_leak(leaks))} is what the {total} leaks in "
        f"the period are worth"
    )
    lines.append(
        f"  {_money(total_recoverable(leaks))} comes back from filing the "
        f"{filed} leaks worth filing, after what the filings cost"
    )
    lines.append(
        f"  {_money(total_costs(leaks))} is what it costs to file them"
    )
    lines.append(
        f"  {_money(total_owed_to_sellers(leaks))} of that is money the "
        f"platform owes its sellers"
    )

    counts = leak_counts(leaks)
    found = ", ".join(
        f"{count} {kind}" for kind, count in sorted(counts.items()) if count > 0
    )
    if found:
        lines.append(f"  the leaks on the book are: {found}")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for leak in _by_severity(leaks):
        lines.append(
            f"  {leak.line_id}  "
            f"{_money(leak.money_at_stake)}  "
            f"{leak.severity.value}  "
            f"{_route_text(leak)}  "
            f"{leak.kind.value}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for leak in _by_severity(leaks):
        lines.append(f"  {leak.line_id}")
        lines.append(f"    {_route_text(leak).capitalize()}.")
        lines.append(f"      {leak.reason_text}")
        lines.append(f"      WHAT TO DO        {leak.action_text}")

    lines.append("")
    lines.append("WHAT THE LEAKS MEAN")
    for kind in LeakKind:
        lines.append(f"  {kind.value:<26} {_LEAK_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is in this")
    lines.append("  high         a meaningful amount is in this")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing is wrong here")

    return "\n".join(lines)


def render_leak(leak: Leak, policy: Policy) -> list[str]:
    """One leak's block."""
    lines: list[str] = [f"  {leak.line_id}"]
    lines.append(f"    seller        {leak.seller_id}")
    if leak.order_id is not None:
        lines.append(f"    order         {leak.order_id}")
    lines.append(f"    what is wrong {leak.what_is_wrong}")
    if leak.status is not None:
        lines.append(f"    order status  {leak.status.name}")
    lines.append(f"    money at stake {_money(leak.money_at_stake)}")
    for label, value in leak.detail:
        lines.append(f"    {label:<14} {_money(value)}")
    lines.append(f"    the money is  {_direction_text(leak)}")
    lines.append(f"    filing costs  {_money(leak.cost)}")
    lines.append(f"    verdict       {_route_text(leak)}")
    lines.append(f"      {leak.reason_text}")
    lines.append(f"      WHAT TO DO        {leak.action_text}")
    return lines


def render_leaks(leaks: tuple[Leak, ...], policy: Policy) -> str:
    """Every leak's block."""
    lines: list[str] = ["THE LEAKS"]
    for leak in _by_severity(leaks):
        lines.append("")
        lines.extend(render_leak(leak, policy))
    return "\n".join(lines)


def render_report(leaks: tuple[Leak, ...], policy: Policy) -> str:
    """The whole page."""
    parts = [
        render_book(leaks, policy),
        render_leaks(leaks, policy),
    ]
    return "\n\n".join(parts)


#: What each kind of leak means.
#:
#: Two of these kinds sit on either a refunded order or a cancelled
#: one, and the key has to cover both: a key that says only "refunded"
#: for a kind that also covers a cancelled order leaves the reader
#: unable to tell what the kind means when the block above it is about
#: a sale that never happened.
_LEAK_MEANINGS = {
    LeakKind.COMMISSION_TIER: "commission charged at the wrong tier",
    LeakKind.COMMISSION_BASE: "commission charged on the gross, not the net",
    LeakKind.COMMISSION_ON_REFUND: "commission charged on a refunded or cancelled order",
    LeakKind.COMMISSION_MISSING: "commission earned and never charged",
    LeakKind.PROCESSING_FEE_REFUNDED: (
        "processing fee charged on a refunded or cancelled order"
    ),
    LeakKind.PROCESSING_FEE_DUPLICATE: "the same processing fee charged twice",
    LeakKind.PROCESSING_FEE_BASE: "processing fee charged on the gross, not the net",
    LeakKind.REFUND_CLAWBACK_MISSING: "refund issued and never clawed back",
    LeakKind.REFUND_CLAWBACK_UNBACKED: "clawback raised with no fee behind it",
    LeakKind.LATE_PAYOUT_FEE_MISSING: "late-payout fee earned and never charged",
    LeakKind.LATE_PAYOUT_FEE_UNWORTHY: "late-payout fee with no right behind it",
    LeakKind.ORPHAN_DEBIT: "debit with no order behind it",
}

#: What each order status is called, in words. Kept here so the report
#: has one place where the words live.
_STATUS_MEANINGS = {
    OrderStatus.SETTLED: "the order settled normally",
    OrderStatus.REFUNDED: "the order was refunded in full",
    OrderStatus.PARTIALLY_REFUNDED: "the order was part-refunded",
    OrderStatus.DISPUTED: "the order is in dispute",
    OrderStatus.CANCELLED: "the order was cancelled",
}
