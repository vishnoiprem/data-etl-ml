"""Assessing a dispute: is it worth defending, and is the pack ready?

The engine answers two questions about each dispute.

The first is whether to fight it at all. A dispute is only worth
defending if the money at stake beats the cost of gathering the
evidence, and if the merchant's history on that reason code says they
can win. A merchant who fights every dispute loses money on the small
ones.

The second is whether the pack is ready to file. The reason code decides
what evidence is expected; the policy says how good that evidence has to
be; and the deadline says how long there is to collect it.

Both questions have to be answered before anything is filed, because
filing a weak pack early is the same as losing.
"""

from __future__ import annotations

from datetime import date, timedelta

from .model import (
    Assessment,
    DefencePolicy,
    Dispute,
    DisputeStatus,
    Evidence,
    EvidenceQuality,
    EvidenceType,
    Outcome,
    ReasonCode,
    today,
)


#: The evidence each reason code is answered by.
#:
#: The order matters: it is the order the gaps are reported in, so the
#: most important missing evidence is named first.
REQUIRED_EVIDENCE: dict[ReasonCode, tuple[EvidenceType, ...]] = {
    ReasonCode.PRODUCT_NOT_RECEIVED: (
        EvidenceType.DELIVERY_PROOF,
        EvidenceType.ORDER_DETAILS,
        EvidenceType.AUTHENTICATION,
    ),
    ReasonCode.PRODUCT_UNSATISFACTORY: (
        EvidenceType.DELIVERY_PROOF,
        EvidenceType.ORDER_DETAILS,
        EvidenceType.CUSTOMER_COMMUNICATION,
    ),
    ReasonCode.FRAUDULENT: (
        EvidenceType.AUTHENTICATION,
        EvidenceType.CUSTOMER_HISTORY,
        EvidenceType.ORDER_DETAILS,
    ),
    ReasonCode.UNRECOGNISED: (
        EvidenceType.AUTHENTICATION,
        EvidenceType.CUSTOMER_HISTORY,
    ),
    ReasonCode.CREDIBILITY: (
        EvidenceType.CUSTOMER_COMMUNICATION,
        EvidenceType.CUSTOMER_HISTORY,
        EvidenceType.ORDER_DETAILS,
    ),
    ReasonCode.SUBSCRIPTION_CANCELLED: (
        EvidenceType.CANCELLATION_PROOF,
        EvidenceType.CUSTOMER_COMMUNICATION,
    ),
    ReasonCode.DUPLICATE: (
        EvidenceType.DUPLICATE_PROOF,
        EvidenceType.ORDER_DETAILS,
    ),
}


def required_evidence(reason_code: ReasonCode) -> tuple[EvidenceType, ...]:
    """The evidence a reason code is answered by."""
    return REQUIRED_EVIDENCE.get(reason_code, (EvidenceType.ORDER_DETAILS,))


def _acceptable(
    evidence: Evidence, dispute: Dispute, policy: DefencePolicy
) -> bool:
    """Whether a piece of evidence counts towards the pack.

    Four things disqualify it. It is too weak to be worth anything to
    the scheme. It was collected before the dispute was raised, so it
    cannot have been made in response to the dispute. It was collected
    so long after the dispute that it is an afterthought rather than a
    response to it. And it is too old to stand as proof of anything --
    a courier tracking number from two years ago is not proof of
    delivery for an order that went out last week.
    """
    if evidence.quality.points < policy.minimum_quality.points:
        return False
    if dispute.evidence_predates_dispute(evidence):
        return False
    days_after_raised = (evidence.collected_on - dispute.raised_on).days
    if days_after_raised > policy.evidence_max_days_after_raised:
        return False
    if evidence.is_stale(today(), policy.evidence_max_age_days):
        return False
    return True


def _rejected_reason(
    evidence: Evidence, dispute: Dispute, policy: DefencePolicy
) -> str:
    """Why a piece of evidence was not counted."""
    if evidence.quality.points < policy.minimum_quality.points:
        return (
            f"The {evidence.evidence_type.label.lower()} is only "
            f"{evidence.quality.label.lower()} quality, below the "
            f"{policy.minimum_quality.label.lower()} the scheme will accept."
        )
    if dispute.evidence_predates_dispute(evidence):
        return (
            f"The {evidence.evidence_type.label.lower()} was collected on "
            f"{evidence.collected_on.isoformat()}, before the dispute was "
            "raised, so it cannot have been made in response to it."
        )
    days_after_raised = (evidence.collected_on - dispute.raised_on).days
    if days_after_raised > policy.evidence_max_days_after_raised:
        return (
            f"The {evidence.evidence_type.label.lower()} was collected "
            f"{days_after_raised} days after the dispute was raised, outside "
            f"the {policy.evidence_max_days_after_raised} day window."
        )
    age = evidence.age_in_days(today())
    return (
        f"The {evidence.evidence_type.label.lower()} was collected on "
        f"{evidence.collected_on.isoformat()}, {age} days ago, which is "
        f"older than the {policy.evidence_max_age_days} day limit on the age "
        "of evidence."
    )


def assess_dispute(dispute: Dispute, policy: DefencePolicy) -> Assessment:
    """Work out what to do about one dispute."""
    reasons: list[str] = []
    gaps: list[str] = []

    required = required_evidence(dispute.reason_code)
    max_strength = len(required) * EvidenceQuality.STRONG.points

    # The evidence in the pack, and what it adds up to.
    accepted: list[Evidence] = []
    covered: set[EvidenceType] = set()
    unusable: list[str] = []
    for item in dispute.evidence:
        if item.evidence_type not in required:
            continue
        if not _acceptable(item, dispute, policy):
            unusable.append(_rejected_reason(item, dispute, policy))
            continue
        accepted.append(item)
        covered.add(item.evidence_type)

    strength = sum(item.quality.points for item in accepted)

    # What is missing, in the order the reason code lists it.
    for evidence_type in required:
        if evidence_type in covered:
            continue
        gaps.append(f"No {evidence_type.label.lower()} in the pack.")

    evidence_complete = not gaps

    # The deadline.
    if dispute.deadline_passed:
        reasons.append(
            f"The deadline passed on {dispute.respond_by.isoformat()}. "
            "The dispute cannot be defended."
        )
        return Assessment(
            dispute=dispute,
            outcome=Outcome.EXPIRED,
            evidence_complete=evidence_complete,
            strength=strength,
            max_strength=max_strength,
            reasons=tuple(reasons),
            gaps=tuple(gaps),
            accepted=tuple(accepted),
            unusable=tuple(unusable),
        )

    # Is it worth fighting?
    if dispute.amount < policy.min_amount_to_defend:
        reasons.append(
            f"The dispute is {dispute.amount:.2f} {dispute.currency}, below the "
            f"{policy.min_amount_to_defend:.2f} worth defending. Gathering the "
            "evidence costs more than the money."
        )
        return Assessment(
            dispute=dispute,
            outcome=Outcome.ACCEPT_LOSS,
            evidence_complete=evidence_complete,
            strength=strength,
            max_strength=max_strength,
            reasons=tuple(reasons),
            gaps=tuple(gaps),
            accepted=tuple(accepted),
            unusable=tuple(unusable),
        )

    # The cost of defending it, against what it is worth.
    #
    # The cap is not a wall. A dispute that costs more than the merchant
    # normally spends is still worth fighting if the money at stake is
    # large enough that the expected gain pays for the overrun several
    # times over. Rejecting those on cost alone throws away money the
    # merchant would have made.
    expected_gain = dispute.amount * dispute.win_rate
    if dispute.defence_cost > policy.max_defence_cost:
        if expected_gain < dispute.defence_cost * policy.min_gain_multiple:
            reasons.append(
                f"The defence costs {dispute.defence_cost:.2f}, over the "
                f"{policy.max_defence_cost:.2f} the merchant will spend on one "
                f"dispute, and the expected gain of {expected_gain:.2f} does "
                "not pay for it."
            )
            return Assessment(
                dispute=dispute,
                outcome=Outcome.ACCEPT_LOSS,
                evidence_complete=evidence_complete,
                strength=strength,
                max_strength=max_strength,
                reasons=tuple(reasons),
                gaps=tuple(gaps),
                accepted=tuple(accepted),
                unusable=tuple(unusable),
            )
        reasons.append(
            f"The defence costs {dispute.defence_cost:.2f}, over the "
            f"{policy.max_defence_cost:.2f} the merchant normally spends, but "
            f"the expected gain of {expected_gain:.2f} is worth the overrun."
        )

    if dispute.win_rate < policy.min_win_rate:
        reasons.append(
            f"The merchant wins {dispute.win_rate:.0%} of these disputes, below "
            f"the {policy.min_win_rate:.0%} worth fighting."
        )
        return Assessment(
            dispute=dispute,
            outcome=Outcome.ACCEPT_LOSS,
            evidence_complete=evidence_complete,
            strength=strength,
            max_strength=max_strength,
            reasons=tuple(reasons),
            gaps=tuple(gaps),
            accepted=tuple(accepted),
            unusable=tuple(unusable),
        )

    # It is worth fighting. Say why, and say what is still missing.
    reasons.append(
        f"{dispute.amount:.2f} {dispute.currency} at stake against "
        f"{dispute.defence_cost:.2f} of defence cost, and a "
        f"{dispute.win_rate:.0%} win rate."
    )
    if evidence_complete:
        reasons.append("The pack answers the reason code in full.")
    else:
        reasons.append(
            f"{len(gaps)} piece(s) of evidence are still missing from the pack."
        )

    # A pack that is missing evidence cannot be filed yet. Saying "file
    # the evidence" on a pack that is not ready is how a deadline gets
    # spent on a filing that loses.
    outcome = Outcome.FILE if evidence_complete else Outcome.GATHER_EVIDENCE

    return Assessment(
        dispute=dispute,
        outcome=outcome,
        evidence_complete=evidence_complete,
        strength=strength,
        max_strength=max_strength,
        reasons=tuple(reasons),
        gaps=tuple(gaps),
        accepted=tuple(accepted),
        unusable=tuple(unusable),
    )


def assess_portfolio(
    disputes: tuple[Dispute, ...], policy: DefencePolicy
) -> tuple[Assessment, ...]:
    """Assess every dispute in the book."""
    return tuple(assess_dispute(dispute, policy) for dispute in disputes)


def file_evidence(assessment: Assessment) -> bool:
    """Whether the pack can be filed now.

    A pack can only be filed if the dispute is worth defending and the
    evidence answers the reason code. Filing a pack that is missing the
    delivery proof for a delivery dispute is not a partial win; it is a
    loss with the deadline spent.
    """
    return assessment.outcome is Outcome.FILE and assessment.evidence_complete
