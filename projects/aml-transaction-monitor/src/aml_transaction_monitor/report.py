"""Turning a monitoring result into something a human can act on.

The alert analyst's day is a queue. This produces the queue, and the
report for a single customer that goes with it.
"""

from __future__ import annotations

from .model import (
    Alert,
    AlertSeverity,
    Disposition,
    MonitoringResult,
    Policy,
    Typology,
)


def _disposition_label(disposition: Disposition) -> str:
    return {
        Disposition.MONITOR: "MONITOR",
        Disposition.CLOSE: "CLOSE -- no further action",
        Disposition.REVIEW: "REVIEW",
        Disposition.ESCALATE: "ESCALATE TO THE FINANCIAL CRIME TEAM",
        Disposition.FILE_SAR: "FILE A SAR",
    }[disposition]


def _severity_marker(alert: Alert) -> str:
    return {
        AlertSeverity.CRITICAL: "CRIT",
        AlertSeverity.HIGH: "HIGH",
        AlertSeverity.MEDIUM: "MED",
        AlertSeverity.LOW: "LOW",
    }[alert.severity]


def render(result: MonitoringResult, policy: Policy | None = None) -> str:
    """The full report for one customer."""
    if policy is None:
        policy = Policy()

    out: list[str] = []
    out.append("=" * 76)
    out.append(f"  AML MONITORING RESULT -- {result.customer_id}")
    out.append("=" * 76)
    out.append("")

    out.append("-" * 76)
    out.append("  THE RESULT")
    out.append("-" * 76)
    out.append(f"  Transactions reviewed  {result.transactions_reviewed:>8}")
    out.append(f"  Volume reviewed        {result.total_volume:>8,.0f}")
    out.append(f"  Patterns found         {len(result.alerts):>8}")
    out.append(f"  Score                  {result.score:>8}")
    out.append(f"  Disposition            {_disposition_label(result.disposition):>8}")
    out.append("")
    out.append(f"  {result.summary}")
    out.append("")

    out.append("-" * 76)
    out.append("  THE ALERTS")
    out.append("-" * 76)
    if not result.alerts:
        out.append("  Nothing found. Nothing to review.")
    else:
        for alert in result.alerts:
            marker = _severity_marker(alert)
            out.append(f"  [{marker}] {alert.title}  (+{alert.points})")
            out.append(f"          {alert.detail}")
            out.append(f"          Typology: {alert.typology.value}")
    out.append("")

    out.append("-" * 76)
    out.append("  WHAT TO DO")
    out.append("-" * 76)
    for index, action in enumerate(required_actions(result, policy), start=1):
        out.append(f"  {index}. {action}")
    out.append("")

    out.append("=" * 76)
    return "\n".join(out)


def required_actions(
    result: MonitoringResult, policy: Policy | None = None
) -> list[str]:
    """What the analyst has to do about this result.

    The disposition says what kind of work this is; these are the
    steps for that kind of work.
    """
    if policy is None:
        policy = Policy()

    actions: list[str] = []

    if result.disposition is Disposition.CLOSE:
        actions.append("Close the alert. No pattern warranting further action.")
        return actions

    if result.disposition is Disposition.FILE_SAR:
        actions.append(
            "File a suspicious activity report with the financial crime team."
        )
        actions.append(
            "Do not tell the customer that a report has been filed."
        )

    if result.disposition is Disposition.ESCALATE:
        actions.append(
            "Escalate to the financial crime team for a decision on whether "
            "to file a report."
        )

    if result.disposition is Disposition.REVIEW:
        actions.append(
            "Review the flagged transactions and record the outcome on the "
            "alert."
        )

    # Five findings of the same kind produce one instruction, not
    # five. The analyst needs to know what to look at, and a list of
    # forty identical actions is a list nobody reads.
    counted: dict[Typology, int] = {}

    for alert in result.alerts:
        seen = counted.get(alert.typology, 0)
        counted[alert.typology] = seen + 1
        if seen >= policy.max_actions_per_typology:
            continue

        if alert.typology is Typology.SANCTIONS_TOUCH:
            actions.append(
                "Hold any further transactions with this counterparty and "
                "escalate to sanctions screening immediately."
            )
        elif alert.typology is Typology.STRUCTURING:
            actions.append(
                "Request the source of the cash deposits and whether the "
                "deposits were made in person."
            )
        elif alert.typology is Typology.RAPID_MOVEMENT:
            actions.append(
                "Establish where the money went and who the beneficiaries are."
            )
        elif alert.typology is Typology.FUNNEL:
            actions.append(
                "Identify every sending counterparty and the relationship "
                "between them and the account holder."
            )
        elif alert.typology is Typology.VELOCITY_SPIKE:
            actions.append(
                "Establish what changed in the customer's circumstances to "
                "produce the increase in activity."
            )
        elif alert.typology is Typology.DORMANT_BURST:
            actions.append(
                "Establish whether the account has changed hands since it "
                "went dormant."
            )
        elif alert.typology is Typology.CASH_HEAVY:
            actions.append(
                "Establish the nature of the business and how the cash is "
                "generated."
            )
        elif alert.typology is Typology.HIGH_RISK_COUNTERPARTY:
            actions.append(
                "Establish the relationship with the flagged counterparty."
            )
        elif alert.typology is Typology.CROSS_BORDER:
            actions.append(
                "Establish the purpose of the cross border payments."
            )
        elif alert.typology is Typology.ROUND_AMOUNTS:
            actions.append(
                "Ask what the round amounts represent. Salaries and rent are "
                "round for a reason."
            )

    # The same action can be reached from two alerts.
    unique: list[str] = []
    for action in actions:
        if action not in unique:
            unique.append(action)
    return unique


def render_queue(results: list[MonitoringResult]) -> str:
    """The worklist.

    The most serious first, because that is the order the analyst
    should work through them in.
    """
    out: list[str] = []
    out.append("=" * 76)
    out.append("  AML ALERT QUEUE")
    out.append("=" * 76)
    out.append("")

    ordered = sorted(
        results,
        key=lambda r: (-r.disposition.rank, -r.score, r.customer_id),
    )

    if not ordered:
        out.append("  Nothing to review.")
        out.append("")
        out.append("=" * 76)
        return "\n".join(out)

    out.append(
        f"  {'CUSTOMER':<14} {'SCORE':>6} {'ALERTS':>7}  DISPOSITION"
    )
    out.append("  " + "-" * 72)
    for result in ordered:
        out.append(
            f"  {result.customer_id:<14} {result.score:>6} "
            f"{len(result.alerts):>7}  "
            f"{_disposition_label(result.disposition)}"
        )
    out.append("")
    out.append("=" * 76)
    return "\n".join(out)


def render_summary(result: MonitoringResult) -> str:
    """One line, for a batch."""
    marker = {
        Disposition.MONITOR: "MONITOR",
        Disposition.CLOSE: "CLOSE",
        Disposition.REVIEW: "REVIEW",
        Disposition.ESCALATE: "ESCALATE",
        Disposition.FILE_SAR: "SAR",
    }[result.disposition]
    return (
        f"[{marker}] score {result.score:>3} "
        f"alerts {len(result.alerts):>2} "
        f"{result.customer_id}"
    )
