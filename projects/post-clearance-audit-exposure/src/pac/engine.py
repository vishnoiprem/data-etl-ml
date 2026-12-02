"""The judgement.

The authority re-assesses an entry months or years after it was
released. This module works out what it would find, what that would
cost, and whether looking first is cheaper than waiting.

The measure first, then the prose: every figure here is worked out
from the entries and the policy, and the report only prints what this
module decides.
"""

from __future__ import annotations

from datetime import date

from pac.model import (
    Basis,
    Book,
    Entry,
    EntryAssessment,
    ErrorKind,
    Policy,
    Risk,
    RiskKind,
    Severity,
)


def _as_at(book: Book) -> date:
    """The date the review is done as at.

    The business sets it, because a review run on a different day is a
    different review.
    """
    return book.policy.as_at or date.today()


def _days_remaining(entry: Entry, policy: Policy, as_at: date) -> int:
    """How long the authority can still audit the entry.

    It goes negative once the entry is out of time.
    """
    return (policy.audit_window_days - (as_at - entry.released_on).days)


def _out_of_window(entry: Entry, policy: Policy, as_at: date) -> bool:
    """Whether the entry is out of time.

    An entry the authority cannot audit any more carries no exposure
    and nothing to spend putting right. A missing invoice on a
    five-year-old entry costs nothing, because nobody can ask for it.
    """
    return _days_remaining(entry, policy, as_at) < 0


def _value_shortfall(entry: Entry) -> float:
    """The duty paid on an entry whose value was understated.

    The business says what it paid and what it should have paid. The
    gap between them is the shortfall.
    """
    if entry.declared_value >= entry.correct_value:
        return 0.0
    if entry.basis is Basis.FIRST_SALE:
        # A first-sale valuation is not the price the goods were sold
        # for. The authority assesses it on the price the goods were
        # sold for, so the value it works from is the correct value
        # and the duty follows from it, not from the first sale.
        return 0.0
    return max(0.0, entry.correct_duty - entry.duty_paid)


def _value_excess(entry: Entry) -> float:
    """The duty paid on an entry whose value was overstated.

    Money the business paid above what it owed. It comes back, but
    only if it is claimed.
    """
    if entry.declared_value <= entry.correct_value:
        return 0.0
    return max(0.0, entry.duty_paid - entry.correct_duty)


def _error_kinds(entry: Entry) -> list[ErrorKind]:
    """Which audit errors this entry carries.

    A rule that fires more broadly than the thing it is about is the
    defect this series keeps finding. Each rule below fires on one
    entry's own facts and nothing else.
    """
    kinds: list[ErrorKind] = []
    if _value_shortfall(entry) > 0.0:
        kinds.append(ErrorKind.VALUE_UNDERSTATED)
    if _value_excess(entry) > 0.0:
        kinds.append(ErrorKind.VALUE_OVERSTATED)
    if entry.claimed_preference and not entry.preference_entitled:
        kinds.append(ErrorKind.PREFERENCE_NOT_ENTITLED)
    if entry.part_of_split:
        kinds.append(ErrorKind.SPLIT_SHIPMENT)
    return kinds


def _penalty_for(entry: Entry, kinds: list[ErrorKind], policy: Policy) -> float:
    """What the authority would charge on top of the duty.

    A shortfall is charged a share of the money owed. An error the
    authority finds in the way the entry was made -- a preference it
    was not entitled to, a split shipment -- is charged a flat share
    of the duty on the entry, because the way the entry was made is
    itself the wrong.

    An overstatement is money owed *back*, not money owed on top, so
    it carries no penalty.
    """
    shortfall = _value_shortfall(entry)
    flat = 0.0
    if ErrorKind.PREFERENCE_NOT_ENTITLED in kinds:
        flat += entry.duty_paid * policy.flat_penalty_rate
    if ErrorKind.SPLIT_SHIPMENT in kinds:
        flat += entry.duty_paid * policy.flat_penalty_rate
    penalty = shortfall * policy.penalty_rate + flat
    return penalty


def _penalty_avoided(penalty: float, policy: Policy) -> float:
    """What looking first saves.

    If the business finds the problem itself it pays the duty owed and
    nothing more. If it waits, it pays the duty owed *and* the penalty,
    but only if the authority looks. So looking first saves the
    penalty on the entries the authority would not have looked at.

    This is the figure the self-audit decision is made on, because it
    is a certain saving, weighed against the certain cost of looking.
    """
    return penalty * (1.0 - policy.audit_rate)


def _exposure(penalty: float, policy: Policy) -> float:
    """What the exposure is.

    The penalty multiplied by the chance the authority looks. This is
    the expected cost of waiting, which is what the self-audit is
    measured against.
    """
    return penalty * policy.audit_rate


def _self_audit_cost(entry: Entry, policy: Policy) -> float:
    """What it costs the business to audit the entry itself.

    A small share of the duty on the entry. This is the business's own
    money, not a penalty, and the two are kept apart.
    """
    return entry.duty_paid * policy.self_audit_cost_rate


def _severity_for(exposure: float, risks: list[Risk], policy: Policy) -> Severity:
    """How much the entry is worth worrying about.

    Severity follows the money actually at stake, not the size of the
    entry. An entry out of time has nothing at stake on it, however
    large it is, and must not outrank an entry the authority will
    look at.

    An entry with nothing at stake and nothing wrong with it is not
    "low" -- there is nothing there at all.
    """
    if not risks:
        return Severity.NONE
    if exposure <= 0.0:
        return Severity.LOW
    if exposure >= policy.critical_value:
        return Severity.CRITICAL
    if exposure >= policy.high_value:
        return Severity.HIGH
    if exposure >= policy.medium_value:
        return Severity.MEDIUM
    return Severity.LOW


def _window_phrase(days_left: int) -> str:
    """What the authority can still do about the entry.

    Only reached for an entry inside the window: an entry out of time is
    reported as such by the caller, and must not be described as one
    the authority can look at.
    """
    return f"The authority can look at this entry for another {days_left} days."


def _risk_for(
    kind: ErrorKind,
    entry: Entry,
    days_left: int,
    policy: Policy,
) -> Risk:
    """One thing wrong with the entry, and what to do about it."""
    if kind is ErrorKind.VALUE_UNDERSTATED:
        gap = _value_shortfall(entry)
        return Risk(
            kind=RiskKind.VALUE_UNDERSTATED,
            entry_number=entry.entry_number,
            severity=Severity.NONE,
            reason_text=(
                f"The value on this entry was understated. The authority works "
                f"out the duty from {entry.correct_value:,.2f}, not the "
                f"{entry.declared_value:,.2f} that was declared, so "
                f"{gap:,.2f} of duty is owed on top of the "
                f"{entry.duty_paid:,.2f} that was paid. "
                f"{_window_phrase(days_left)}"
            ),
            action_text=(
                f"Re-assess this entry and pay the {gap:,.2f} of duty that is "
                f"owed, before the authority asks for it."
            ),
        )
    if kind is ErrorKind.VALUE_OVERSTATED:
        gap = _value_excess(entry)
        return Risk(
            kind=RiskKind.VALUE_OVERSTATED,
            entry_number=entry.entry_number,
            severity=Severity.NONE,
            reason_text=(
                f"The value on this entry was overstated. {gap:,.2f} of duty "
                f"was paid above what was owed. The money is recoverable, but "
                f"only if it is claimed."
            ),
            action_text=(
                f"Claim back the {gap:,.2f} of duty paid above what was owed "
                f"on this entry, by claiming the difference on the "
                f"{entry.entry_number} declaration."
            ),
        )
    if kind is ErrorKind.PREFERENCE_NOT_ENTITLED:
        penalty = entry.duty_paid * policy.flat_penalty_rate
        return Risk(
            kind=RiskKind.PREFERENCE_NOT_ENTITLED,
            entry_number=entry.entry_number,
            severity=Severity.NONE,
            reason_text=(
                f"This entry claimed a preferential rate it was not entitled "
                f"to. {_window_phrase(days_left)} If it finds the claim wrong "
                f"it charges a penalty of {penalty:,.2f} on top of the duty."
            ),
            action_text=(
                f"Withdraw the preferential claim on this entry and pay the "
                f"duty that is owed at the standard rate, before the authority "
                f"re-assesses it."
            ),
        )
    if kind is ErrorKind.SPLIT_SHIPMENT:
        penalty = entry.duty_paid * policy.flat_penalty_rate
        return Risk(
            kind=RiskKind.SPLIT_SHIPMENT,
            entry_number=entry.entry_number,
            severity=Severity.NONE,
            reason_text=(
                f"This entry was filed as part of a split shipment, which is "
                f"how a declaration is split to get under a threshold. If the "
                f"authority treats it as one shipment it charges a penalty of "
                f"{penalty:,.2f} on top of the duty."
            ),
            action_text=(
                f"Combine this entry with the others in the split and "
                f"re-file it as one declaration, before the authority looks."
            ),
        )
    raise ValueError(f"unknown error kind: {kind}")


def assess(book: Book) -> tuple[EntryAssessment, ...]:
    """Work out what the authority would find, and what it would cost.

    Every entry is assessed, including the clean ones: a reader needs
    to see the entries that were looked at and found sound, or the
    report cannot be trusted to have looked at all of them.
    """
    policy = book.policy
    as_at = _as_at(book)
    assessments: list[EntryAssessment] = []

    for entry in book.entries:
        days_left = _days_remaining(entry, policy, as_at)
        out_of_window = days_left < 0
        # An entry the authority has already audited is settled. It is
        # not re-audited, so it is not exposed to anything, however
        # wrong the business now thinks the entry was.
        settled = entry.already_audited
        kinds = _error_kinds(entry) if not settled else []
        risks: list[Risk] = []

        if settled:
            risks.append(
                Risk(
                    kind=RiskKind.ALREADY_AUDITED,
                    entry_number=entry.entry_number,
                    severity=Severity.NONE,
                    reason_text=(
                        f"The authority has already audited this entry. "
                        f"Whatever it found has been settled, so there is "
                        f"nothing left to be exposed on it."
                    ),
                    action_text=(
                        f"Close this entry. It has already been audited, so "
                        f"there is nothing left to do on it."
                    ),
                )
            )

        if out_of_window and not settled:
            # The authority cannot re-assess this entry, so nothing on it
            # is exposed. Reporting the errors anyway would send the
            # business to work on an entry nobody can touch, and the
            # action would contradict the reason.
            risks.append(
                Risk(
                    kind=RiskKind.OUT_OF_WINDOW,
                    entry_number=entry.entry_number,
                    severity=Severity.NONE,
                    reason_text=(
                        f"The entry fell out of the audit window "
                        f"{abs(days_left)} days ago. The authority can no "
                        f"longer re-assess it, so nothing on it is exposed."
                    ),
                    action_text=(
                        f"Leave this entry alone. It is out of time, so the "
                        f"authority cannot re-assess it and there is nothing "
                        f"to do on it."
                    ),
                )
            )
        elif not settled:
            for kind in kinds:
                risks.append(_risk_for(kind, entry, days_left, policy))

        shortfall = _value_shortfall(entry)
        excess = _value_excess(entry)

        if out_of_window or settled:
            # The authority cannot look at this entry any more, so
            # there is nothing at stake on it and nothing to spend
            # putting right. No duty is owed on it either: the whole
            # point of being out of time is that the entry cannot be
            # re-assessed, so reporting money owed would contradict the
            # zero exposure printed beside it.
            shortfall = 0.0
            excess = 0.0
            exposure = 0.0
            self_audit_cost = 0.0
            penalty_avoided = 0.0
        else:
            penalty = _penalty_for(entry, kinds, policy)
            exposure = _exposure(penalty, policy)
            self_audit_cost = _self_audit_cost(entry, policy)
            penalty_avoided = _penalty_avoided(penalty, policy)

        severity = _severity_for(exposure, risks, policy)

        assessments.append(
            EntryAssessment(
                entry=entry,
                risks=tuple(risks),
                duty_paid=entry.duty_paid,
                shortfall=shortfall,
                excess=excess,
                exposure=exposure,
                self_audit_cost=self_audit_cost,
                penalty_avoided=penalty_avoided,
                severity=severity,
                days_remaining=days_left,
            )
        )

    return tuple(assessments)


def total_exposure(assessments: tuple[EntryAssessment, ...]) -> float:
    """The money at stake across the book."""
    return sum(assessment.exposure for assessment in assessments)


def total_self_audit_cost(assessments: tuple[EntryAssessment, ...]) -> float:
    """What it would cost to audit the entries worth auditing first.

    Only the entries the tool says to look at are counted. Summing the
    cost of looking at every exposed entry would be a figure for a
    decision the tool has already made against.
    """
    return sum(
        assessment.self_audit_cost
        for assessment in assessments
        if assessment.worth_self_auditing
    )


def worst_severity(assessments: tuple[EntryAssessment, ...]) -> Severity:
    """The worst severity in the book."""
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    if not assessments:
        return Severity.NONE
    return min((assessment.severity for assessment in assessments), key=order.get)


def risk_counts(assessments: tuple[EntryAssessment, ...]) -> dict[RiskKind, int]:
    """How many of each kind of risk the book carries."""
    counts = {kind: 0 for kind in RiskKind}
    for assessment in assessments:
        for risk in assessment.risks:
            counts[risk.kind] += 1
    return counts
