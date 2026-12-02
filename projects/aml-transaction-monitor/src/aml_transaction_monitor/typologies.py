"""The typologies.

Each function looks for one pattern in a customer's transactions and
returns the alerts it produced. A detector never decides anything --
the pipeline does that.

Every detector measures against the customer's own baseline. A
deposit of 9,000 is not interesting; nine of them in a week from an
account that normally sees two transactions a month is. The baseline
is what makes a pattern a pattern rather than an event.

The detectors are deliberately conservative. A typology that fires on
everything is a typology that trains people to ignore it.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from .model import (
    Alert,
    AlertSeverity,
    BehaviourProfile,
    Channel,
    Direction,
    Policy,
    Transaction,
    Typology,
)


def _alert(
    code: str,
    typology: Typology,
    title: str,
    detail: str,
    points: int,
    severity: AlertSeverity = AlertSeverity.MEDIUM,
    transaction_ids: tuple[str, ...] = (),
) -> Alert:
    return Alert(
        code=code,
        typology=typology,
        title=title,
        detail=detail,
        points=points,
        severity=severity,
        transaction_ids=transaction_ids,
    )


def _typical_amount(values: list[float]) -> float:
    """What this customer normally transacts.

    The lower quartile, not the median. The distribution of a
    customer's transaction sizes is usually not a bell curve -- it is
    a mass of small everyday payments with a handful of large ones on
    top. With five transactions of 9,000 and three of 120, the median
    lands at 4,560 and the threshold comes out above the 9,000s, so
    the pattern the rule exists to find can never be found.

    The lower quartile says "the ordinary size of this customer's
    activity", which is what the rule wants to compare against. It
    is the statistic that stays put when a few large transactions
    arrive, which is exactly the situation being tested.
    """
    if not values:
        return 0.0
    ordered = sorted(values)
    index = int(len(ordered) * 0.25)
    return ordered[min(index, len(ordered) - 1)]


def _is_round(amount: float) -> bool:
    """Whether the amount is suspiciously exact.

    A rent payment of 1,450 is exact but it is also a rent payment.
    The threshold is 500, below which roundness is just how small
    amounts are.
    """
    if amount < 500:
        return False
    return abs(amount - round(amount / 100.0) * 100.0) < 0.01


def _window_end(transactions: list[Transaction]) -> date | None:
    """The last date in the window, or nothing if there is no window.

    An account with no activity in the period is a normal thing for
    the monitor to see, so this has to be able to say "there is no
    window" rather than crash on an empty sequence.
    """
    if not transactions:
        return None
    return max(t.date for t in transactions)


def detect_structuring(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """Several cash deposits just under the reporting threshold.

    The law says a cash deposit of 10,000 has to be reported. It
    says nothing about nine deposits of 9,500 in a week, but the
    reason for the threshold is obvious, so the pattern is the thing
    to look at.

    A deposit has to be cash to count. A transfer of 9,500 is not
    structuring; it is a transfer.
    """
    alerts: list[Alert] = []

    end = _window_end(transactions)
    if end is None:
        return alerts
    window_start = end - timedelta(days=policy.structuring_window_days)

    cash_deposits = [
        t
        for t in transactions
        if t.txn_type.value == "cash_deposit"
        and t.date >= window_start
        and t.date <= end
    ]

    if len(cash_deposits) < policy.structuring_minimum_count:
        return alerts

    # "Just under" the threshold, not merely under it. A deposit of
    # 8,500 when the threshold is 10,000 is nowhere near the line --
    # it is a cafe taking its day's takings. A deposit of 9,900 is
    # sitting right under it, which is the whole point.
    floor = policy.structuring_ceiling * policy.structuring_band
    below = [
        t
        for t in cash_deposits
        if floor <= t.amount < policy.structuring_ceiling
    ]
    if len(below) < policy.structuring_minimum_count:
        return alerts

    ratio = len(below) / len(cash_deposits)
    if ratio < policy.structuring_ratio:
        return alerts

    # Every deposit has to be under the threshold for this to be
    # structuring. If some of the cash deposits were large enough to
    # be reported on their own, the customer was not hiding the
    # money and the pattern is not what it looks like.
    if any(t.amount >= policy.structuring_ceiling for t in cash_deposits):
        return alerts

    total = sum(t.amount for t in below)
    identifiers = tuple(t.transaction_id for t in below)

    alerts.append(
        _alert(
            "STRUCTURING",
            Typology.STRUCTURING,
            "Cash deposits just below the reporting threshold",
            f"{len(below)} cash deposits totalling {total:,.0f} over "
            f"{policy.structuring_window_days} days, each between "
            f"{floor:,.0f} and the {policy.structuring_ceiling:,.0f} "
            f"reporting threshold ({ratio:.0%} of cash deposits in the window).",
            55,
            severity=AlertSeverity.HIGH,
            transaction_ids=identifiers,
        )
    )

    return alerts


def detect_rapid_movement(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """Money arrives and leaves without settling.

    An account that takes money in and sends most of it straight back
    out is not holding money, it is moving it. That is what layering
    looks like.

    The measure is the ratio of money that leaves within the window
    to money that arrives. A savings account legitimately keeps a
    balance, so a low ratio is fine.
    """
    alerts: list[Alert] = []

    incoming = [t for t in transactions if t.direction is Direction.IN]
    outgoing = [t for t in transactions if t.direction is Direction.OUT]
    if not incoming or not outgoing:
        return alerts

    money_in = sum(t.amount for t in incoming)
    if money_in <= 0:
        return alerts

    # Money that left within the window of the money it corresponds
    # to. The pairing is by date, not by amount: the monitor sees the
    # flows, not the ledgers.
    #
    # Each outgoing transaction is counted once, against the most
    # recent incoming transaction that could have funded it. Without
    # that, one large incoming transaction would match several
    # outgoing ones and the total would be counted more than once.
    window = timedelta(days=policy.rapid_movement_days)
    money_out_quickly = 0.0
    identifiers: list[str] = []

    for out_txn in outgoing:
        candidates = [
            t
            for t in incoming
            if 0 <= (out_txn.date - t.date).days <= policy.rapid_movement_days
        ]
        if not candidates:
            continue
        source = max(candidates, key=lambda t: t.date)
        money_out_quickly += out_txn.amount
        identifiers.append(source.transaction_id)
        identifiers.append(out_txn.transaction_id)

    if money_out_quickly <= 0:
        return alerts

    ratio = money_out_quickly / money_in
    if ratio < policy.rapid_movement_ratio:
        return alerts

    alerts.append(
        _alert(
            "RAPID_MOVEMENT",
            Typology.RAPID_MOVEMENT,
            "Money moving through without settling",
            f"{ratio:.0%} of the {money_in:,.0f} received left the account "
            f"within {policy.rapid_movement_days} days of arriving. The "
            "account is passing money on rather than holding it.",
            45,
            severity=AlertSeverity.HIGH,
            transaction_ids=tuple(dict.fromkeys(identifiers)),
        )
    )

    return alerts


def detect_velocity_spike(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """Activity far above what this customer normally does.

    This is the detector that most needs the baseline. A hundred
    transactions in a month is a lot for a student and ordinary for a
    market trader.
    """
    alerts: list[Alert] = []

    if len(transactions) < policy.velocity_minimum_transactions:
        return alerts

    end = _window_end(transactions)
    if end is None:
        return alerts
    window_start = end - timedelta(days=policy.lookback_days)
    in_window = [t for t in transactions if window_start <= t.date <= end]
    if not in_window:
        return alerts

    # Scale the expectation to the window, so a 90-day lookback is
    # compared against three months of the customer's normal activity
    # and not against one month of it.
    months = max(policy.lookback_days / 30.0, 1.0)
    expected_count = profile.expected_monthly_transactions * months
    expected_volume = profile.expected_monthly_volume * months

    actual_count = len(in_window)
    actual_volume = sum(t.amount for t in in_window)

    count_multiple = actual_count / expected_count if expected_count else 0.0
    volume_multiple = actual_volume / expected_volume if expected_volume else 0.0

    if count_multiple < policy.velocity_spike_multiple and (
        volume_multiple < policy.velocity_spike_multiple
    ):
        return alerts

    # Report whichever signal fired, and say which one it was.
    if volume_multiple >= count_multiple:
        signal = "value"
        multiple = volume_multiple
        measured = f"{actual_volume:,.0f} against an expected {expected_volume:,.0f}"
    else:
        signal = "frequency"
        multiple = count_multiple
        measured = (
            f"{actual_count} transactions against an expected "
            f"{expected_count:.0f}"
        )

    alerts.append(
        _alert(
            "VELOCITY_SPIKE",
            Typology.VELOCITY_SPIKE,
            "Activity well above the customer's normal",
            f"In the last {policy.lookback_days} days the account showed "
            f"{measured} -- {multiple:.1f} times its normal {signal}.",
            40,
            severity=AlertSeverity.HIGH,
            transaction_ids=tuple(t.transaction_id for t in in_window),
        )
    )

    return alerts


def detect_round_amounts(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """Suspiciously exact, and suspiciously large.

    Round numbers are how people move money they are trying not to
    attribute. Salaries and rent are round too, so roundness on its
    own is not a signal -- 3,200 is a multiple of 100, and so is
    every ordinary transaction in a bank's book. The rule that fired
    on roundness alone flagged five of the six demo scenarios,
    including a payroll.

    What makes round amounts interesting is the combination: the
    amounts are round *and* they are large relative to what this
    customer normally transacts. A payroll of 2,450 a month is a
    payroll. A run of 9,500 deposits on an account that normally
    sees 200 is not.

    So the rule measures both. The customer's typical transaction
    size gives the scale, and a round amount has to clear that
    scale by the policy's multiple to count.
    """
    alerts: list[Alert] = []

    if len(transactions) < 3:
        return alerts

    amounts = [t.amount for t in transactions]
    typical = _typical_amount(amounts)
    if typical <= 0:
        return alerts

    threshold = typical * policy.round_amount_multiple

    round_txns = [
        t for t in transactions if _is_round(t.amount) and t.amount >= threshold
    ]
    if not round_txns:
        return alerts

    ratio = len(round_txns) / len(transactions)
    if ratio < policy.round_amount_ratio:
        return alerts

    total = sum(t.amount for t in round_txns)
    typical_is_round = _is_round(typical)
    alerts.append(
        _alert(
            "ROUND_AMOUNTS",
            Typology.ROUND_AMOUNTS,
            "Large round amounts in the activity",
            f"{len(round_txns)} of {len(transactions)} transactions "
            f"({ratio:.0%}) are exact multiples of 100 and at least "
            f"{threshold:,.0f}, against a typical transaction of "
            f"{typical:,.0f}"
            + ("" if not typical_is_round else " which is itself round")
            + f". They total {total:,.0f}.",
            20,
            severity=AlertSeverity.MEDIUM,
            transaction_ids=tuple(t.transaction_id for t in round_txns),
        )
    )

    return alerts


def detect_funnel(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """Many separate sources converging on one account.

    A funnel account is the middle of a laundering chain: money from
    many places goes in, and one place out. The signal is the number
    of distinct senders.

    A customer with a single counterparty -- a payroll, a mortgage
    lender -- is not a funnel however much money moves.
    """
    alerts: list[Alert] = []

    incoming = [t for t in transactions if t.direction is Direction.IN]
    if not incoming:
        return alerts

    counterparties = {t.counterparty for t in incoming if t.counterparty}
    if len(counterparties) < policy.funnel_minimum_sources:
        return alerts

    total = sum(t.amount for t in incoming)
    alerts.append(
        _alert(
            "FUNNEL",
            Typology.FUNNEL,
            "Money converging from many sources",
            f"{len(counterparties)} distinct counterparties sent "
            f"{len(incoming)} payments totalling {total:,.0f} into the account.",
            45,
            severity=AlertSeverity.HIGH,
            transaction_ids=tuple(t.transaction_id for t in incoming),
        )
    )

    return alerts


def detect_dormant_burst(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """A quiet account that suddenly wakes up.

    The baseline says the account has been quiet for months. Then a
    burst of activity arrives. Either the account changed hands, or
    something happened that the customer did not want noticed.
    """
    alerts: list[Alert] = []

    if profile.last_activity_months_ago <= 0:
        return alerts

    end = _window_end(transactions)
    if end is None:
        return alerts
    window_start = end - timedelta(days=policy.dormant_burst_days)
    in_window = [t for t in transactions if window_start <= t.date <= end]
    if not in_window:
        return alerts

    total = sum(t.amount for t in in_window)
    alerts.append(
        _alert(
            "DORMANT_BURST",
            Typology.DORMANT_BURST,
            "Activity on an account that had gone quiet",
            f"The account had been inactive for "
            f"{profile.last_activity_months_ago} months and then showed "
            f"{len(in_window)} transactions worth {total:,.0f} in the last "
            f"{policy.dormant_burst_days} days.",
            35,
            severity=AlertSeverity.HIGH,
            transaction_ids=tuple(t.transaction_id for t in in_window),
        )
    )

    return alerts


def detect_cash_heavy(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """Cash is a large share of the activity.

    Cash is anonymous, so a customer who deals mostly in cash cannot
    be traced the way a customer who transfers can. A cash-heavy
    business is legitimate -- a market trader, a cafe -- so this
    measures against the customer's own history rather than against
    an absolute.

    A business that is expected to handle cash is not flagged. The
    policy knows the difference.
    """
    alerts: list[Alert] = []

    if profile.is_expected_to_be_cash_business:
        return alerts

    total = sum(t.amount for t in transactions)
    if total < policy.cash_heavy_minimum_volume:
        return alerts

    cash_total = sum(t.amount for t in transactions if t.is_cash)
    ratio = cash_total / total
    if ratio < policy.cash_heavy_ratio:
        return alerts

    # The signal only means something if it is a change. A customer
    # who has always been cash-heavy has not become cash-heavy.
    if profile.average_cash_ratio >= policy.cash_heavy_ratio:
        return alerts

    alerts.append(
        _alert(
            "CASH_HEAVY",
            Typology.CASH_HEAVY,
            "Most of the activity is in cash",
            f"{ratio:.0%} of {total:,.0f} was handled in cash, against a "
            f"usual {profile.average_cash_ratio:.0%}. Cash cannot be traced "
            "back to a source.",
            30,
            severity=AlertSeverity.MEDIUM,
            transaction_ids=tuple(
                t.transaction_id for t in transactions if t.is_cash
            ),
        )
    )

    return alerts


def detect_high_risk_counterparty(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """Money to or from a counterparty the bank treats as elevated.

    Not sanctioned -- that is handled at onboarding and is a different
    system. This is the counterparty on a watch list: a jurisdiction
    the bank is careful about, or a business type it is careful about.
    """
    alerts: list[Alert] = []

    flagged = [t for t in transactions if t.counterparty_is_high_risk]
    if not flagged:
        return alerts

    total = sum(t.amount for t in flagged)
    identifiers = tuple(t.transaction_id for t in flagged)

    alerts.append(
        _alert(
            "HIGH_RISK_COUNTERPARTY",
            Typology.HIGH_RISK_COUNTERPARTY,
            "Activity with a high risk counterparty",
            f"{len(flagged)} transactions worth {total:,.0f} involved a "
            "counterparty on the bank's high risk list.",
            30,
            severity=AlertSeverity.MEDIUM,
            transaction_ids=identifiers,
        )
    )

    return alerts


def detect_cross_border(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """Money crossing a border the customer does not normally cross.

    A customer who has only ever dealt with their own country and
    suddenly sends money abroad has either changed, or is sending it
    somewhere they should not be.
    """
    alerts: list[Alert] = []

    usual = set(profile.usual_counterparty_countries)
    if not usual:
        return alerts

    cross_border = [
        t
        for t in transactions
        if t.counterparty_country
        and t.counterparty_country not in usual
    ]
    if not cross_border:
        return alerts

    total = sum(t.amount for t in cross_border)
    countries = sorted({t.counterparty_country for t in cross_border})

    alerts.append(
        _alert(
            "CROSS_BORDER",
            Typology.CROSS_BORDER,
            "Money sent to countries the account has not used before",
            f"{len(cross_border)} transactions worth {total:,.0f} went to "
            f"{', '.join(countries)}, which the account has not used before.",
            25,
            severity=AlertSeverity.MEDIUM,
            transaction_ids=tuple(t.transaction_id for t in cross_border),
        )
    )

    return alerts


def detect_sanctions_touch(
    transactions: list[Transaction], profile: BehaviourProfile, policy: Policy
) -> list[Alert]:
    """A transaction touching a counterparty on a sanctions list.

    The single most serious thing the monitor can find. A transaction
    is not proof of a breach -- screening produces false positives
    every day -- but it has to stop the transaction and go to a human
    immediately rather than sit in a queue.
    """
    alerts: list[Alert] = []

    touched = [
        t
        for t in transactions
        if t.counterparty_country and t.counterparty_country in policy.sanctioned_countries
    ]
    if not touched:
        return alerts

    total = sum(t.amount for t in touched)
    countries = sorted({t.counterparty_country for t in touched})

    alerts.append(
        _alert(
            "SANCTIONS_TOUCH",
            Typology.SANCTIONS_TOUCH,
            "Transaction with a sanctioned jurisdiction",
            f"{len(touched)} transactions worth {total:,.0f} involved a "
            f"counterparty in {', '.join(countries)}, which is a sanctioned "
            "jurisdiction.",
            100,
            severity=AlertSeverity.CRITICAL,
            transaction_ids=tuple(t.transaction_id for t in touched),
        )
    )

    return alerts
