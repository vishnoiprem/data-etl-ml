"""What the reader sees.

The report is where the tool meets a person. A tariff schedule change
is a set of numbers, and a set of numbers on its own tells nobody
anything. So the report shows what changed, what it is worth on the
trade the business actually does, and which changes are worth
telling someone about.

Five rules run through everything here:

- every figure in the summary **reconciles**, because a reader who
  adds them up has to land on the number above them;
- a headline and the list underneath it cover the **same
  declarations**;
- a figure that is an **expectation** is never introduced as a
  fact. The money the business expects to save is not the money the
  schedule actually saved;
- every figure says **where it is counted**, so that a reader knows
  which total to add it to; and
- every finding the tool works out is **shown somewhere**. A rate
  compared against the schedule and then never printed is not a
  finding.
"""

from __future__ import annotations

from .engine import diff as make_diff
from .model import (
    Book,
    ChangeKind,
    Impact,
    LineImpact,
    Policy,
    Schedule,
    TradeLine,
)

#: What each change means, in the reader's terms.
CHANGE_MEANINGS: tuple[tuple[ChangeKind, str], ...] = (
    (
        ChangeKind.RATE_UP,
        "the duty rate went up",
    ),
    (
        ChangeKind.RATE_DOWN,
        "the duty rate came down",
    ),
    (
        ChangeKind.PREFERENCE_CHANGED,
        "the preferential rate changed",
    ),
    (
        ChangeKind.MEASURE_ADDED,
        "an additional measure was added, and a preference does not reduce it",
    ),
    (
        ChangeKind.MEASURE_REMOVED,
        "the additional measure was removed",
    ),
    (
        ChangeKind.MEASURE_CHANGED,
        "the additional measure changed",
    ),
    (
        ChangeKind.RESTRICTED,
        "the line is now restricted and needs a licence",
    ),
    (
        ChangeKind.UNRESTRICTED,
        "the line has come off the restricted list",
    ),
    (
        ChangeKind.ADDED,
        "the line is new to the schedule",
    ),
    (
        ChangeKind.REMOVED,
        "the line has been removed, so nothing can be imported under it",
    ),
    (
        ChangeKind.DESCRIPTION_CHANGED,
        "the line's description changed but its rates did not",
    ),
    (
        ChangeKind.UNCHANGED,
        "the line has not changed",
    ),
)

#: What each impact means, in the reader's terms.
IMPACT_MEANINGS: tuple[tuple[Impact, str], ...] = (
    (
        Impact.COSTS_MONEY,
        "the change costs the business money",
    ),
    (
        Impact.SAVES_MONEY,
        "the change saves the business money",
    ),
    (
        Impact.NEUTRAL,
        "the line moved but the money did not",
    ),
    (
        Impact.NOTHING_DOES,
        "nothing the business imports is affected",
    ),
    (
        Impact.BLOCKS,
        "the business cannot import this line any more without a licence",
    ),
)


def money(amount: float) -> str:
    """A money amount, the way a business writes it.

    Two decimal places, always, and a thousands separator.
    """
    return f"{amount:,.2f}"


def _rate(rate: float) -> str:
    """A share, at a precision a person can use.

    One decimal place, because a share is not a measurement.
    """
    return f"{rate * 100:.1f}%"


def _points(change: float) -> str:
    """A change in a rate, in percentage points."""
    return f"{change * 100:.1f} points"


def render_impact(impact: LineImpact) -> list[str]:
    """One change, as the reader sees it."""
    change = impact.change
    lines: list[str] = []

    if change.kind is ChangeKind.UNCHANGED:
        # Nothing happened, so there is nothing to say in detail. But
        # the reader still wants to know the line is there and what
        # is on it, because "not in the list of changes" and "not in
        # the schedule" are different things.
        trade = impact.trade
        if trade is None or trade.value <= 0:
            lines.append(f"  {change.code}  {change.new_description}")
            lines.append("    has not changed, and nothing is imported under it")
        else:
            lines.append(f"  {change.code}  {change.new_description}")
            lines.append(
                f"    has not changed, and {money(trade.value)} of trade is on it"
            )
        return lines

    lines.append(f"  {change.code}  {change.new_description or change.old_description}")
    lines.append(f"    {change.reason_text}")

    if change.rate_change:
        lines.append(f"    {'rate moved by':<22} {_points(change.rate_change)}")
    if change.preference_change:
        lines.append(f"    {'preference moved by':<22} {_points(change.preference_change)}")
    if change.measure_change:
        lines.append(f"    {'measure moved by':<22} {_points(change.measure_change)}")

    if impact.trade is not None:
        lines.append(
            f"    {'trade under the line':<22}"
            f" {money(impact.trade.value):>14} over"
            f" {impact.trade.shipments} shipments"
        )
    else:
        lines.append(f"    {'trade under the line':<22} {'none':>14}")

    lines.append(f"    {'duty before':<22} {money(impact.old_duty):>14}")
    lines.append(f"    {'duty after':<22} {money(impact.new_duty):>14}")
    lines.append(f"    {'the change':<22} {money(impact.money):>14}")
    lines.append(f"    IMPACT      {impact.impact.value}")
    lines.append(f"    WHY  {impact.reason_text}")

    return lines


def render_book(book: Book) -> str:
    """The whole book, as the reader sees it."""
    lines: list[str] = []

    lines.append("THE SCHEDULES")
    lines.append(f"  {len(book.old_schedule.lines)} lines before")
    lines.append(f"  {len(book.new_schedule.lines)} lines after")
    lines.append(f"  {len(book.trade)} lines of trade")
    lines.append(f"  {money(book.total_trade)} of trade in total")
    lines.append("")

    lines.extend(_change_lines(book))
    lines.append("")

    lines.append("WHAT COSTS MONEY")
    costing = [i for i in book.changes if i.impact is Impact.COSTS_MONEY]
    if not costing:
        lines.append("  none")
    else:
        lines.append(f"  {money(book.total_cost_of_costing)} more to pay:")
        for impact in costing:
            lines.append(f"  {impact.change.code} -> {money(impact.money)}")
    lines.append("")

    lines.append("WHAT SAVES MONEY")
    saving = book.saving
    if not saving:
        lines.append("  none")
    else:
        lines.append(f"  {money(book.total_saving)} less to pay:")
        for impact in saving:
            lines.append(f"  {impact.change.code} -> {money(-impact.money)}")
    lines.append("")

    lines.append("WHAT IS BLOCKED")
    blocking = book.blocking
    if not blocking:
        lines.append("  none")
    else:
        for impact in blocking:
            lines.append(f"  {impact.change.code} - {impact.reason_text}")
    lines.append("")

    lines.extend(_action_lines(book))
    lines.append("")

    lines.append("WHAT THE CHANGES MEAN")
    for kind, meaning in CHANGE_MEANINGS:
        lines.append(f"  {kind.value:<20} {meaning}")
    lines.append("")

    lines.append("WHAT THE IMPACTS MEAN")
    for impact, meaning in IMPACT_MEANINGS:
        lines.append(f"  {impact.value:<20} {meaning}")
    lines.append("")

    return "\n".join(lines)


def _change_lines(book: Book) -> list[str]:
    """The headline figures.

    The figures have to reconcile, because a reader who adds them up
    must land on the number above them. The gross is what the change
    is worth across every line the business imports; the two shares
    split it by direction; and the net is the same figure worked the
    other way round.
    """
    lines: list[str] = []
    total = book.total_cost

    if not book.changes:
        lines.append("  the two schedules are the same")
        return lines

    lines.append(f"  {len(book.changes)} lines changed")
    lines.append(
        f"  {money(book.total_cost_of_costing)} of the changes cost money and"
        f" {money(book.total_saving)} of them save money, a net"
        f" {money(abs(total))} {'more to pay' if total >= 0 else 'less to pay'}"
    )
    lines.append(
        f"  duty before the change {money(book.total_old_duty)},"
        f" after it {money(book.total_new_duty)},"
        f" which is {money(abs(book.net_duty))}"
        f" {'more' if book.net_duty >= 0 else 'less'}"
    )
    lines.append(
        f"  the change reaches {money(book.trade_under_changed_lines)} of trade,"
        f" which is {_rate(book.trade_under_changed_lines_share)} of the book"
        f" -- the other {_rate(1.0 - book.trade_under_changed_lines_share)}"
        f" is not touched at all"
    )
    return lines


def _action_lines(book: Book) -> list[str]:
    """What to do about the changes.

    A tool that finds a problem and stops there has done half a job.
    Each material change gets an instruction, and the instructions
    are ordered by how much money is at stake.
    """
    lines: list[str] = []
    lines.append("WHAT TO DO")

    if not book.material_changes and not book.blocking:
        lines.append("  nothing here is worth acting on")
        return lines

    for impact in book.changes:
        action = _action_for(impact)
        if action is None:
            continue
        lines.append(f"  {impact.change.code} - {action}")
    return lines


def _action_for(impact: LineImpact) -> str | None:
    """What to do about one change, if anything."""
    change = impact.change

    if impact.impact is Impact.BLOCKS:
        if change.kind is ChangeKind.REMOVED:
            return (
                f"find another line for the {money(impact.trade.value)} of trade"
                f" under it -- it cannot be imported at all"
            )
        return (
            f"get a licence for the {money(impact.trade.value)} of trade under it,"
            f" or stop importing it"
        )

    if impact.impact is Impact.COSTS_MONEY:
        return (
            f"the duty on {money(impact.trade.value)} of trade goes up by"
            f" {money(impact.money)} -- re-price it or find a way round it"
        )

    if impact.impact is Impact.SAVES_MONEY:
        return (
            f"the duty on {money(impact.trade.value)} of trade comes down by"
            f" {money(-impact.money)} -- claim it back"
        )

    return None


def render_impacts(book: Book) -> str:
    """Every change in full."""
    parts = []
    for impact in book.impacts:
        lines = [f"THE CHANGE  {impact.change.code}"]
        lines.extend(render_impact(impact))
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def render_report(book: Book) -> str:
    """The whole book, in full: the summary and every change."""
    return "\n\n".join([render_book(book), render_impacts(book)])


def run(
    old_schedule: Schedule,
    new_schedule: Schedule,
    trade: tuple[TradeLine, ...],
    policy: Policy | None = None,
) -> Book:
    """Compare two schedules and return the book."""
    return make_diff(old_schedule, new_schedule, trade, policy)
