"""The reports.

Three of them:

- the reconciliation summary, which says how the two files compared
- the breaks, ordered by what needs doing first
- the ageing, which says which breaks are going stale
"""

from __future__ import annotations

from datetime import date

from .engine import ageing, ageing_labels, recoverability, scheme_totals, ledger_totals
from .model import (
    Break,
    BreakReason,
    LedgerEntry,
    ReconciliationPolicy,
    ReconciliationResult,
    Resolution,
    SchemeRecord,
)

WIDTH = 78


def _money(value: float) -> str:
    """Money with a thousands separator and two decimals."""
    return f"{value:,.2f}"


def render_summary(
    result: ReconciliationResult,
    scheme_records: list[SchemeRecord],
    ledger_entries: list[LedgerEntry],
) -> str:
    """How the two files compared.

    The match rate is the headline. A merchant matching 98% has a
    process; one matching 82% has a problem.
    """
    lines = []
    lines.append("=" * WIDTH)
    lines.append("  SETTLEMENT RECONCILIATION")
    lines.append(f"  {result.as_of.strftime('%d %b %Y')}")
    lines.append("=" * WIDTH)

    scheme_total = sum(r.signed_amount for r in scheme_records)
    ledger_total = sum(e.signed_amount for e in ledger_entries)

    # The counts are the reconciled population, not the length of the
    # lists handed in. A file that carries a record the other side
    # never had is still a record the reconciliation covered, and
    # printing the raw list length next to the match rate lets the
    # reader divide two numbers that do not agree.
    scheme_count = result.total_scheme_records or len(scheme_records)
    ledger_count = result.total_ledger_entries or len(ledger_entries)

    lines.append("")
    lines.append("  HEADLINE")
    lines.append(f"    Scheme records        {scheme_count:>16}")
    lines.append(f"    Ledger entries        {ledger_count:>16}")
    lines.append(f"    Matched               {len(result.matches):>16}")
    lines.append(f"    Breaks                {len(result.breaks):>16}")
    rate = result.match_rate * 100
    lines.append(f"    Match rate            {rate:>15.1f}%")
    lines.append("")
    lines.append(f"    Scheme net            {_money(scheme_total):>16}")
    lines.append(f"    Ledger net            {_money(ledger_total):>16}")
    difference = scheme_total - ledger_total
    lines.append(f"    Difference            {_money(difference):>16}")

    lines.append("")
    lines.append("  BY TRANSACTION TYPE")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(f"  {'TYPE':<24}{'SCHEME':>16}{'LEDGER':>16}{'DIFFERENCE':>16}")
    scheme_by_type = scheme_totals(scheme_records)
    ledger_by_type = ledger_totals(ledger_entries)
    for key in sorted(set(scheme_by_type) | set(ledger_by_type)):
        s = scheme_by_type.get(key, 0.0)
        l = ledger_by_type.get(key, 0.0)
        lines.append(f"  {key:<24}{_money(s):>16}{_money(l):>16}{_money(s - l):>16}")

    action = result.breaks_needing_action
    lines.append("")
    if action:
        lines.append(
            f"    {len(action)} break(s) need somebody to look at them, "
            f"worth {_money(sum(b.value_at_risk for b in action))}."
        )
    else:
        lines.append("    Nothing needs a person to look at it.")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def _resolution_label(resolution: Resolution) -> str:
    """A short label for what should be done."""
    return {
        Resolution.PENDING: "Waiting",
        Resolution.TIMING: "Timing",
        Resolution.INVESTIGATE: "Investigate",
        Resolution.ESCALATE: "Escalate",
        Resolution.DISPUTE: "Dispute",
        Resolution.WRITE_OFF: "Write off",
    }[resolution]


def render_breaks(result: ReconciliationResult, policy: ReconciliationPolicy) -> str:
    """The breaks, ordered by what needs doing first.

    The order is not by size. A small break that nobody has chased
    for four months is a worse problem than a large one that is being
    dealt with this week, and a big break that is still waiting to be
    looked at is worse than a small one already resolved.
    """
    order = {
        Resolution.ESCALATE: 0,
        Resolution.INVESTIGATE: 1,
        Resolution.DISPUTE: 1,
        Resolution.PENDING: 2,
        Resolution.TIMING: 3,
        Resolution.WRITE_OFF: 4,
    }

    breaks = sorted(
        result.breaks,
        key=lambda b: (
            order.get(result.resolution_for(b), 1),
            -(b.value_at_risk),
        ),
    )

    lines = []
    lines.append("=" * WIDTH)
    lines.append("  BREAKS")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(
        f"  {'ID':<16}{'REASON':<22}{'ACTION':<13}{'AMOUNT':>14}{'AT RISK':>13}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    # The action is padded to a fixed width, and there is money after
    # it, so the padding survives the trailing whitespace that is
    # stripped from every line. The reader wants to know what to do,
    # and then how much it is worth, so the action comes first.
    for difference in breaks:
        resolution = result.resolution_for(difference)
        lines.append(
            f"  {difference.identifier:<16}"
            f"{difference.reason.value:<22}"
            f"{_resolution_label(resolution):<13}"
            f"{_money(difference.amount):>14}"
            f"{_money(difference.value_at_risk):>13}"
        )

    lines.append("")
    lines.append("  WHY EACH BREAK IS WHAT IT IS")
    lines.append("  " + "-" * (WIDTH - 2))
    for difference in breaks:
        lines.append(f"    {difference.identifier:<16}{difference.reason.description}")

    action = result.breaks_needing_action
    if action:
        lines.append("")
        lines.append("  TO DO")
        lines.append("  " + "-" * (WIDTH - 2))
        # The queue is ordered by the money at stake, biggest first.
        # It is a list of what to do next, and starting it with the
        # smallest item is a list nobody trusts.
        action = sorted(action, key=lambda b: -b.value_at_risk)
        for difference in action:
            recovery = recoverability(difference, policy)
            lines.append(
                f"    {difference.identifier:<16}"
                f"{_money(difference.value_at_risk):>12} at risk, "
                f"{_money(recovery):>12} recoverable"
            )
            lines.append(f"    {'':<16}{difference.note}")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_ageing(result: ReconciliationResult, policy: ReconciliationPolicy) -> str:
    """Which breaks are going stale.

    A break that nobody is chasing does not go away. It gets older,
    and eventually it is not a reconciliation difference any more, it
    is a write-off that nobody has made.
    """
    buckets = ageing(result)
    labels = ageing_labels()

    lines = []
    lines.append("=" * WIDTH)
    lines.append("  BREAK AGEING")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  {'AGE':<20}{'BREAKS':>8}{'VALUE':>16}{'AT RISK':>16}")
    lines.append("  " + "-" * (WIDTH - 2))

    for index in (0, 1, 2, 3):
        items = buckets.get(index, [])
        value = sum(b.amount for b in items)
        at_risk = sum(b.value_at_risk for b in items)
        lines.append(
            f"  {labels[index]:<20}{len(items):>8}{_money(value):>16}{_money(at_risk):>16}"
        )

    old = buckets.get(3, [])
    stale = buckets.get(2, [])
    lines.append("")
    if old:
        lines.append(
            f"    {len(old)} break(s) are over 90 days old, worth "
            f"{_money(sum(b.amount for b in old))}. These have stopped"
        )
        lines.append("    being a reconciliation problem and become a write-off.")
    elif stale:
        lines.append(
            f"    {len(stale)} break(s) are over 30 days old. These are the ones"
        )
        lines.append("    that are going stale.")
    else:
        lines.append("    Nothing is going stale.")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_reasons(result: ReconciliationResult) -> str:
    """The breaks counted by reason.

    A merchant with two hundred missing-from-ledger breaks and three
    amount mismatches has a data feed problem. One with the reverse
    has a posting problem. The counts say which.
    """
    counts: dict[BreakReason, int] = {}
    for difference in result.breaks:
        counts[difference.reason] = counts.get(difference.reason, 0) + 1

    lines = []
    lines.append("=" * WIDTH)
    lines.append("  BREAKS BY REASON")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  {'REASON':<26}{'COUNT':>8}{'VALUE':>16}")
    lines.append("  " + "-" * (WIDTH - 2))

    for reason in sorted(counts, key=lambda r: -counts[r]):
        items = [b for b in result.breaks if b.reason is reason]
        lines.append(
            f"  {reason.value:<26}"
            f"{len(items):>8}"
            f"{_money(sum(b.amount for b in items)):>16}"
        )
        lines.append(f"  {'':<26}{reason.description}")

    return "\n".join(line.rstrip() for line in lines) + "\n"
