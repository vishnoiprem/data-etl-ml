"""The monitoring pipeline.

Three steps: run the typologies over a customer's transactions, score
what they found, and decide what happens next.

The score is additive and not capped, for the same reason the KYC
risk score is not capped. A customer who triggered six typologies
and one who triggered three are not the same, and a score that stops
at some ceiling cannot say so.

The disposition is where the score stops being a number. Four
outcomes, and the score says which one applies.
"""

from __future__ import annotations

from datetime import date, timedelta

from .model import (
    Alert,
    AlertSeverity,
    BehaviourProfile,
    Disposition,
    MonitoringResult,
    Policy,
    Transaction,
    Typology,
)
from .typologies import (
    detect_cash_heavy,
    detect_cross_border,
    detect_dormant_burst,
    detect_funnel,
    detect_high_risk_counterparty,
    detect_rapid_movement,
    detect_round_amounts,
    detect_sanctions_touch,
    detect_structuring,
    detect_velocity_spike,
)


#: The detectors, in the order they run.
#:
#: The order is the order of seriousness, so the report reads from
#: the most serious thing down. It also means a customer with a
#: sanctioned touch has that alert at the top of the list, where the
#: person reading it will see it first.
DETECTORS = (
    detect_sanctions_touch,
    detect_structuring,
    detect_rapid_movement,
    detect_funnel,
    detect_velocity_spike,
    detect_dormant_burst,
    detect_cash_heavy,
    detect_high_risk_counterparty,
    detect_cross_border,
    detect_round_amounts,
)


def score_alerts(alerts: list[Alert]) -> int:
    """The risk score from the alerts.

    Not capped. The cap belongs on the disposition, not on the
    number, because a customer who triggered every typology is
    materially different from one who triggered two, and a score
    that stops at 100 cannot say which.
    """
    return sum(a.points for a in alerts)


def disposition_for(score: int, alerts: list[Alert], policy: Policy) -> Disposition:
    """What happens to the customer.

    A sanctions touch is always filed, whatever the score says. The
    other thresholds work as expected, and the ordering matters: a
    SAR is filed before an escalation is considered, because filing
    one implies the other.
    """
    if any(a.typology is Typology.SANCTIONS_TOUCH for a in alerts):
        return Disposition.FILE_SAR

    if score >= policy.sar_threshold:
        return Disposition.FILE_SAR

    if score >= policy.escalation_threshold:
        return Disposition.ESCALATE

    if score >= policy.close_threshold:
        return Disposition.REVIEW

    return Disposition.CLOSE


def _summary_line(
    result: MonitoringResult, policy: Policy
) -> str:
    """A sentence a compliance officer can read first."""
    if not result.alerts:
        return (
            f"{result.transactions_reviewed} transactions reviewed, no "
            f"patterns found."
        )

    typologies = sorted(
        {a.typology.value.replace("_", " ") for a in result.alerts}
    )
    return (
        f"{result.transactions_reviewed} transactions reviewed, "
        f"{result.total_volume:,.0f} in volume. "
        f"{len(result.alerts)} patterns found: {', '.join(typologies)}."
    )


def monitor(
    customer_id: str,
    transactions: list[Transaction],
    profile: BehaviourProfile,
    policy: Policy | None = None,
    as_of: date | None = None,
) -> MonitoringResult:
    """Monitor one customer's transactions.

    `transactions` is the window under review. `profile` is what the
    customer normally does, and every typology is measured against it.

    `as_of` is the date the monitoring run is for. It matters: the
    lookback window is the last N days of the bank's calendar, not
    the last N days of whatever data was handed over. Without it the
    window is anchored to the most recent transaction in the set, so
    a customer whose only activity was seven months ago has that
    activity treated as recent. When it is not given, the latest
    transaction stands in for it.
    """
    if policy is None:
        policy = Policy()

    if profile.customer_id != customer_id:
        raise ValueError(
            f"the profile is for {profile.customer_id}, not {customer_id}"
        )

    # Only transactions inside the lookback window are reviewed. A
    # transaction outside it is not part of this month's monitoring.
    if as_of is None and transactions:
        as_of = max(t.date for t in transactions)

    if as_of is not None:
        window_start = as_of - timedelta(days=policy.lookback_days)
        in_window = [
            t for t in transactions if window_start <= t.date <= as_of
        ]
    else:
        in_window = []

    alerts: list[Alert] = []
    for detector in DETECTORS:
        alerts.extend(detector(in_window, profile, policy))

    # Most severe first, so the report reads from the top down.
    alerts.sort(key=lambda a: (-a.severity.rank, -a.points, a.code))

    score = score_alerts(alerts)
    disposition = disposition_for(score, alerts, policy)

    result = MonitoringResult(
        customer_id=customer_id,
        score=score,
        alerts=alerts,
        transactions_reviewed=len(in_window),
        total_volume=sum(t.amount for t in in_window),
        disposition=disposition,
    )
    result.summary = _summary_line(result, policy)
    return result


def monitor_batch(
    accounts: list[tuple[str, list[Transaction], BehaviourProfile]],
    policy: Policy | None = None,
    as_of: date | None = None,
) -> list[MonitoringResult]:
    """Monitor several customers.

    The batch case is the one the bank actually runs: overnight, over
    the whole book, and the result is a worklist. The run date is
    shared, so every account is measured against the same window.
    """
    if policy is None:
        policy = Policy()
    return [
        monitor(customer_id, transactions, profile, policy, as_of)
        for customer_id, transactions, profile in accounts
    ]


def transactions_by_customer(
    transactions: list[Transaction],
) -> dict[str, list[Transaction]]:
    """Group a transaction stream by customer."""
    grouped: dict[str, list[Transaction]] = {}
    for transaction in transactions:
        grouped.setdefault(transaction.customer_id, []).append(transaction)
    for customer_transactions in grouped.values():
        customer_transactions.sort(key=lambda t: t.date)
    return grouped


def transactions_needing_reporting(
    transactions: list[Transaction], policy: Policy | None = None
) -> list[Transaction]:
    """The cash transactions that have to be reported on their own.

    This is a legal reporting obligation, separate from the pattern
    monitoring. A single cash deposit of 10,000 is reportable even
    if nothing else about the account looks unusual, and the monitor
    has to say so.
    """
    if policy is None:
        policy = Policy()
    return [
        t
        for t in transactions
        if t.is_cash
        and t.direction.value == "in"
        and t.amount >= policy.cash_reporting_threshold
    ]
