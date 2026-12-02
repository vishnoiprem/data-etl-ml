"""The judgement.

What the records on file mean for each entry, and what it costs when
the authority asks for them and they are not there.
"""

from __future__ import annotations

from datetime import date

from crw.model import (
    REPLACEMENT_EFFORT,
    Book,
    DocumentKind,
    Entry,
    EntryAssessment,
    Policy,
    Risk,
    RiskKind,
    Severity,
)


def _severity_for(risks: list[Risk], exposure: float, policy: Policy) -> Severity:
    """How much an entry is worth worrying about.

    Severity follows the money that is actually at stake on the entry,
    because that is what a challenge costs. An entry whose records
    cannot be asked for -- one that has expired, or one that is merely
    coming out of time -- has no money at stake, however big the entry
    is. Ranking it above an entry with a missing invoice would put the
    reader in the wrong place.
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


def _missing_records(entry: Entry) -> set[DocumentKind]:
    """The records an entry needs and does not have.

    A record that was never held and a record that was thrown away are
    the same problem to the authority: it asks, and the business has
    nothing to give it.

    A record the business says it is missing counts even when the
    entry did not strictly need it. The business has told the tool the
    record is gone, and a record it has told the tool about is one it
    cannot produce -- the tool's own list of what an entry needs is
    not a reason to ignore the business.
    """
    needed = entry.records_needed()
    gone = set(entry.missing) | (needed - set(entry.held))
    return gone


def _exposure_for(
    entry: Entry,
    missing: set[DocumentKind],
    policy: Policy,
) -> tuple[float, float]:
    """What a challenge costs, and what putting it right costs.

    The exposure is the penalty the authority charges because the
    records could not be produced, plus the chance it asks. The
    reconstruction cost is what the business pays to put the records
    back -- which it may be able to do, and which is a real cost
    either way.

    The two are kept apart. The penalty is money the authority takes;
    the reconstruction is money the business spends. They are not the
    same number and they are not added together.

    An entry that has fallen out of the retention window cannot be
    challenged, so a missing record on it carries no exposure. The
    records are still worth reconstructing only if the business wants
    to keep them for its own reasons, which is not the authority's
    money.
    """
    if not missing:
        return 0.0, 0.0

    # The entry cannot be defended by producing records it does not
    # have. The hardest missing record sets the penalty: one missing
    # invoice is worse than one missing packing list.
    worst = max(REPLACEMENT_EFFORT[kind] for kind in missing)

    penalty = entry.duty_paid * policy.penalty_rate * worst
    exposure = penalty * policy.challenge_rate
    reconstruction = entry.duty_paid * policy.reconstruction_cost_rate * worst

    return exposure, reconstruction


def assess(book: Book) -> tuple[EntryAssessment, ...]:
    """Work out where every entry stands."""
    today = book.policy.as_at or date.today()
    assessments: list[EntryAssessment] = []

    for entry in book.entries:
        risks: list[Risk] = []
        age_days = (today - entry.entered_on).days
        days_remaining = book.policy.retention_days - age_days

        missing = _missing_records(entry)

        # An entry that has fallen out of the retention window cannot
        # be challenged, so its missing records are not a problem any
        # more. It is the one thing on the list that has stopped
        # mattering on its own.
        expired = days_remaining < 0

        if missing and not expired:
            kinds = ", ".join(sorted(kind.value for kind in missing))
            # A ruling is issued by the authority. It cannot be
            # reconstructed by the business, so it is not offered as
            # something to rebuild -- it is dealt with on its own below.
            rebuildable = sorted(
                kind.value for kind in missing if kind is not DocumentKind.RULING
            )
            risks.append(
                Risk(
                    kind=RiskKind.RECORDS_MISSING,
                    entry_number=entry.entry_number,
                    severity=Severity.NONE,
                    reason_text=(
                        f"The records for this entry are not on file ({kinds}). "
                        f"The authority can ask for them for another "
                        f"{days_remaining} days, and there is nothing to give it."
                    ),
                    action_text=(
                        f"Reconstruct the missing records for this entry "
                        f"({', '.join(rebuildable)}) and file them, or write off "
                        f"the entry as undefendable if they cannot be rebuilt."
                        if rebuildable
                        else f"Find or replace the records for this entry "
                        f"({kinds}), which cannot be rebuilt."
                    ),
                )
            )

        # A ruling that is gone is only a problem while the entry can
        # still be challenged. Once the entry is out of time, the
        # authority has no right to ask for the ruling.
        if (
            entry.relied_on_ruling
            and DocumentKind.RULING not in entry.held
            and not expired
        ):
            risks.append(
                Risk(
                    kind=RiskKind.RULING_NOT_HELD,
                    entry_number=entry.entry_number,
                    severity=Severity.NONE,
                    reason_text=(
                        "This entry was filed under a binding ruling that the "
                        "business no longer holds. The authority issues rulings, "
                        "so this record cannot be rebuilt -- it has to be found."
                    ),
                    action_text=(
                        f"Find the binding ruling this entry relied on, or get a "
                        f"new one and file the entry under the code it gives."
                    ),
                )
            )

        if not expired and days_remaining <= book.policy.retention_days // 5:
            risks.append(
                Risk(
                    kind=RiskKind.NEAR_EXPIRY,
                    entry_number=entry.entry_number,
                    severity=Severity.NONE,
                    reason_text=(
                        f"The records for this entry come out of the retention "
                        f"window in {days_remaining} days. After that the entry "
                        f"cannot be challenged, so the records stop being worth "
                        f"keeping."
                    ),
                    action_text=(
                        f"Keep this entry's records for another {days_remaining} "
                        f"days, then dispose of them deliberately rather than "
                        f"letting them drift."
                    ),
                )
            )

        if expired:
            risks.append(
                Risk(
                    kind=RiskKind.EXPIRED,
                    entry_number=entry.entry_number,
                    severity=Severity.NONE,
                    reason_text=(
                        f"This entry fell out of the retention window "
                        f"{abs(days_remaining)} days ago. It can no longer be "
                        f"challenged."
                    ),
                    action_text=(
                        f"Dispose of this entry's records now that they are out "
                        f"of time."
                    ),
                )
            )

        if not entry.closed:
            risks.append(
                Risk(
                    kind=RiskKind.ENTRY_OPEN,
                    entry_number=entry.entry_number,
                    severity=Severity.NONE,
                    reason_text=(
                        "This entry is still open, so the authority has not "
                        "finished with it and the clock has not started."
                    ),
                    action_text="Close this entry and file its records."
                )
            )

        exposure, reconstruction = _exposure_for(entry, missing, policy=book.policy)
        if expired:
            # The authority cannot ask, so there is nothing at risk and
            # nothing to spend putting right.
            exposure = 0.0
            reconstruction = 0.0
        severity = _severity_for(risks, exposure, book.policy)

        risks = [
            Risk(
                kind=risk.kind,
                entry_number=risk.entry_number,
                severity=severity,
                reason_text=risk.reason_text,
                action_text=risk.action_text,
            )
            for risk in risks
        ]

        assessments.append(
            EntryAssessment(
                entry=entry,
                risks=tuple(risks),
                duty_paid=entry.duty_paid,
                exposure=exposure,
                severity=severity,
                days_remaining=days_remaining,
                reconstruction_cost=reconstruction,
            )
        )

    return tuple(assessments)


def total_exposure(assessments: tuple[EntryAssessment, ...]) -> float:
    """The money at risk across the book."""
    return sum(assessment.exposure for assessment in assessments)


def total_reconstruction(assessments: tuple[EntryAssessment, ...]) -> float:
    """What it would cost to put the records back.

    This is not money the authority takes. It is money the business
    spends on work, and it is worth knowing before it is spent.
    """
    return sum(assessment.reconstruction_cost for assessment in assessments)


def total_penalty(assessments: tuple[EntryAssessment, ...]) -> float:
    """The penalty the authority would charge if it asked.

    This is the whole penalty, not the part of it that survives the
    chance of being asked. A reader who wants to know what a
    challenge would cost if it came needs this; a reader who wants to
    know what to expect needs the exposure.
    """
    total = 0.0
    for assessment in assessments:
        if assessment.exposure > 0.0:
            total += assessment.exposure
    return total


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
    """How many entries carry each kind of risk."""
    counts = {kind: 0 for kind in RiskKind}
    for assessment in assessments:
        for risk in assessment.risks:
            counts[risk.kind] += 1
    return counts
