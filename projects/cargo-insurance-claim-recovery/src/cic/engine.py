"""The judgement.

For each claim: is the loss covered, was the claim filed in time, does
the evidence hold it up, what can be recovered, and what has to
happen.

Four rules do most of the work.

**The cause decides whether the policy covers it.** A packing error is
the shipper's own mistake and no insurer pays for it. A storm at sea
is the carrier's fault and the insurer's cover. A tool that does not
separate the two promises money that is not there.

**The filing deadline is the hard edge.** After it, the insurer can
refuse the claim outright, and the money is not recoverable at all.
This is different from a claim that is merely weak: a weak claim can
be made stronger, a late one cannot be made timely.

**The evidence decides whether a filed claim survives.** An insurer
pays on proof. A theft with no police report is not a theft that will
be paid for.

**The goods value is the ceiling.** A claim cannot recover more than
the goods were worth. A claim for twice the value of the cargo is
either a mistake or an attempt, and either way the recoverable
amount stops at the value.
"""

from __future__ import annotations

from dataclasses import replace

from cic.model import (
    Cause,
    Claim,
    ClaimAssessment,
    Document,
    Evidence,
    LossKind,
    Policy,
    Resolution,
    Severity,
    Status,
)


def _days_between(later, earlier) -> int:
    """The days from one date to the other."""
    return (later - earlier).days


def _severity_for(at_stake: float, policy: Policy) -> Severity:
    """The band, cut on what is at stake.

    It is cut on the money at stake and not on what has been recovered
    so far. A claim that has not been filed yet recovers nothing, but it
    is still worth its full value: it is the biggest thing in the book
    and it has to be worked first. Cutting the band on what is already
    recoverable would make every unfiled claim invisible.

    A claim for a million that the policy will not cover is not a
    million problem, because an uncovered claim has nothing at stake.
    """
    if at_stake <= 0.0:
        return Severity.NONE
    if at_stake >= policy.critical_value:
        return Severity.CRITICAL
    if at_stake >= policy.high_value:
        return Severity.HIGH
    if at_stake >= policy.medium_value:
        return Severity.MEDIUM
    return Severity.LOW


def _required_documents(claim: Claim, policy: Policy) -> tuple[Document, ...]:
    """The papers this kind of loss needs.

    The policy says which papers each kind of loss needs. A claim of
    a kind the policy says nothing about needs the common papers: the
    invoice, the packing list and the bill of lading.
    """
    for kind, documents in policy.required_documents:
        if kind is claim.kind:
            return documents
    return (Document.INVOICE, Document.PACKING_LIST, Document.BILL_OF_LADING)


def _missing_documents(claim: Claim, policy: Policy) -> tuple[Document, ...]:
    """The papers the claim has not got."""
    required = _required_documents(claim, policy)
    return tuple(d for d in required if d not in claim.documents)


def _covered(claim: Claim, policy: Policy) -> bool:
    """Whether the policy covers the cause of the loss.

    Two things make a cause uncovered: the policy excludes it by
    name, and the cause is one no insurer pays for at all.
    """
    if claim.cause in policy.excluded_causes:
        return False
    if claim.cause is Cause.UNINSURABLE:
        return False
    if claim.cause is Cause.PACKING_ERROR:
        return False
    return True


def _evidence_holds(claim: Claim, policy: Policy) -> bool:
    """Whether the evidence would stand up.

    A claim with the papers it needs and evidence that establishes
    the loss is one an insurer pays. A claim that is missing papers
    is one that has to be made stronger.
    """
    if _missing_documents(claim, policy):
        return False
    return claim.evidence in (Evidence.PARTIAL, Evidence.STRONG)


def _resolution_for(
    claim: Claim,
    policy: Policy,
    covered: bool,
    filed_in_time: bool,
    evidence_holds: bool,
) -> Resolution:
    """What has to be done about the claim.

    The order matters. A claim that was never filed and is now too
    late to file is not "file the claim" -- that deadline has gone.
    """
    if claim.status is Status.PAID:
        return Resolution.NOTHING_TO_DO
    if claim.status is Status.NOT_APPLICABLE:
        return Resolution.NOTHING_TO_DO
    if claim.status is Status.DECLINED:
        # The insurer has already refused it. There is nothing left to
        # do about this claim unless there is a fresh reason to appeal,
        # and the tool has no way of knowing that.
        return Resolution.NOTHING_TO_DO

    if not covered:
        return Resolution.DO_NOT_CLAIM

    if claim.filed_on is None:
        deadline = claim.loss_on.toordinal() + policy.filing_days
        if deadline < policy.as_at.toordinal():
            # The window has closed. The money is not recoverable,
            # whatever else is true of the claim.
            return Resolution.DO_NOT_CLAIM
        return Resolution.FILE_WITHIN_THE_DEADLINE

    if not filed_in_time:
        return Resolution.RESUBMIT_THE_CLAIM

    if not evidence_holds:
        return Resolution.COMPLETE_THE_EVIDENCE

    return Resolution.PRESS_THE_CLAIM


def assess_claim(claim: Claim, policy: Policy) -> ClaimAssessment:
    """Work out what is wrong with one claim."""
    deadline = claim.loss_on.toordinal() + policy.filing_days
    days_to_deadline = deadline - policy.as_at.toordinal()

    covered = _covered(claim, policy)
    evidence_holds = _evidence_holds(claim, policy)

    filed_in_time = False
    days_late = 0
    if claim.filed_on is not None:
        filed_in_time = claim.filed_on.toordinal() <= deadline
        if not filed_in_time:
            days_late = claim.filed_on.toordinal() - deadline

    declined = claim.status is Status.DECLINED

    # What the claim would recover if everything were in order. The
    # ceiling is the value of the goods: a claim cannot recover more
    # than the cargo was worth.
    ceiling = min(claim.claimed_amount, claim.goods_value)
    if ceiling < 0.0:
        ceiling = 0.0

    # What is at stake. This is what the business gains if the claim is
    # put right, and what it loses if the claim is dropped. It is the
    # money the claim is about, whether or not the paperwork is done.
    #
    # A claim that is not covered has nothing at stake: there is no
    # money on the other side of it. A claim whose deadline has passed
    # has nothing at stake either, because the money cannot be
    # recovered now.
    at_stake = ceiling if covered else 0.0
    if claim.status is Status.NOT_APPLICABLE:
        # The claim does not apply to this business. There is nothing
        # behind it and nothing to be gained on it.
        at_stake = 0.0
    elif claim.status is Status.PAID:
        # The claim was settled. The money came in. There is nothing
        # left at stake on it and nothing left to do.
        at_stake = 0.0
    elif declined:
        # The insurer has refused this one. Nothing is at stake on it:
        # the claim was made and it was turned down.
        at_stake = 0.0
    elif claim.filed_on is None:
        deadline = claim.loss_on.toordinal() + policy.filing_days
        if deadline < policy.as_at.toordinal():
            at_stake = 0.0
    elif not filed_in_time:
        at_stake = 0.0

    # What can be recovered right now. This is zero for a claim that
    # has not been filed, because the insurer cannot pay a claim it has
    # not been given.
    #
    # It is also zero for a claim whose evidence does not hold it up.
    # The insurer pays on proof, and a claim that is waiting on a
    # police report is a claim that is waiting, not a claim that is
    # going to be paid at that figure next week.
    recoverable = 0.0
    if (
        covered
        and filed_in_time
        and not declined
        and evidence_holds
        and claim.status is not Status.PAID
        and claim.status is not Status.NOT_APPLICABLE
    ):
        recoverable = ceiling

    # What has been lost for good. This is money that will never come
    # in, from any of three directions:
    #
    #   - a claim on a loss the policy does not cover. The money was
    #     never recoverable and no amount of work will change that.
    #   - a claim that was filed after the deadline, or that was
    #     declined. The claim was made and it failed.
    #   - a claim whose deadline has passed without being filed. The
    #     money was recoverable and it was let go.
    #
    # A claim that has not been filed and still has time is none of
    # these. Its money is at stake, not lost: it can still be had.
    #
    # A claim that was paid has lost nothing. It was made, it was
    # honoured, and the money came in.
    shortfall = 0.0
    if claim.status is not Status.PAID:
        if not covered:
            # Not covered: the whole claim is written off.
            shortfall = max(0.0, claim.claimed_amount)
        elif declined:
            # Declined by the insurer: the whole claim is written off.
            shortfall = max(0.0, claim.claimed_amount)
        elif claim.filed_on is not None and not filed_in_time:
            # Filed late: the insurer can refuse it outright.
            shortfall = max(0.0, claim.claimed_amount - recoverable)
        elif (
            claim.filed_on is None
            and claim.loss_on.toordinal() + policy.filing_days < policy.as_at.toordinal()
        ):
            # The window has closed without the claim being made.
            shortfall = max(0.0, claim.claimed_amount)

    resolution = _resolution_for(
        claim,
        policy,
        covered,
        filed_in_time,
        evidence_holds,
    )

    assessment = ClaimAssessment(
        claim=claim,
        occurred=True,
        covered=covered,
        filed_in_time=filed_in_time,
        days_to_deadline=days_to_deadline,
        days_late=days_late,
        recoverable_amount=recoverable,
        amount_at_stake=at_stake,
        shortfall_amount=shortfall,
        declined=declined,
        resolution=resolution,
        severity=Severity.NONE,
    )
    return replace(assessment, severity=_severity_for(assessment.amount_at_stake, policy))


def assess(
    claims: tuple[Claim, ...],
    policy: Policy,
) -> tuple[ClaimAssessment, ...]:
    """Work out what is wrong with every claim in the book."""
    return tuple(assess_claim(c, policy) for c in claims)


def claims_needing_action(
    assessments: tuple[ClaimAssessment, ...],
) -> list[ClaimAssessment]:
    """The claims that have not been settled."""
    return [a for a in assessments if a.claim.status is Status.OPEN]


def recoverable_claims(
    assessments: tuple[ClaimAssessment, ...],
) -> list[ClaimAssessment]:
    """The claims that will pay something."""
    return [a for a in assessments if a.recoverable_amount > 0.0]


def expiring_claims(
    assessments: tuple[ClaimAssessment, ...],
    policy: Policy,
) -> list[ClaimAssessment]:
    """The claims whose filing deadline is close.

    How close is the policy's business: how far ahead to look for
    claims that need action. It is read from the policy and not written
    down here, because a number written down here is a number that
    stops matching the policy.
    """
    return [
        a
        for a in assessments
        if a.claim.filed_on is None
        and a.covered
        and 0 <= a.days_to_deadline <= policy.lead_days
    ]


def total_recoverable(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What the book will pay out."""
    return sum(a.recoverable_amount for a in assessments)


def total_at_stake(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What the book is worth if every claim is put right.

    This is the money that is recoverable in principle. It is larger
    than what is recoverable now, because some claims have not been
    filed yet, and it is the size of the job.
    """
    return sum(a.amount_at_stake for a in assessments)


def total_shortfall(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What has been lost that cannot be recovered.

    This is the money that was claimed and will not be paid: claims
    that are not covered, claims filed too late, claims that have been
    declined, and claims for more than the goods were worth.
    """
    return sum(a.shortfall_amount for a in assessments)


def total_remedy_cost(
    assessments: tuple[ClaimAssessment, ...],
    policy: Policy,
) -> float:
    """What it costs to put the book right.

    Only the claims that still have money at stake are worth putting
    right. Spending money on a claim the insurer will refuse, or on one
    whose deadline has gone, is money spent for nothing.

    A claim that has not been filed yet is worth putting right: that is
    the work that saves the money.
    """
    return sum(policy.remedy_cost for a in assessments if a.amount_at_stake > 0.0)


def worst_severity(assessments: tuple[ClaimAssessment, ...]) -> Severity:
    """The worst thing in the book the business can still do something
    about.

    It is taken over the claims that still have money at stake. A claim
    that is not covered, or whose deadline has gone, says nothing about
    how urgent the book is: nothing can be done about it.

    A claim that has not been filed yet has money at stake and does
    count. It is often the most urgent thing in the book, because the
    clock is running on it.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    action = [a for a in assessments if a.amount_at_stake > 0.0]
    if not action:
        return Severity.NONE
    return min((a.severity for a in action), key=order.get)
