"""What the tool works out.

Two routes to the money, and a rule that ties them together: insurance
is indemnity, so the two routes together cannot exceed the loss.
"""

from __future__ import annotations

from datetime import date, timedelta

from fcr.model import (
    CarrierRoute,
    CarrierTerms,
    Claim,
    ClaimAssessment,
    Evidence,
    Fault,
    LossType,
    Policy,
    Regime,
    Resolution,
    Severity,
)

#: The number of SDR in the sea conventions' package limit.
SDR_PER_PACKAGE = 666.67

#: The number of SDR in the sea conventions' weight limit.
SDR_PER_KILOGRAM = 2.00

#: COGSA's package limit, in dollars.
COGSA_PER_PACKAGE = 500.0

#: COGSA's weight limit, in dollars per ton.
COGSA_PER_TON = 600.0

#: The number of days in a general claim's time bar. A claim that is not
#: about damage has a year to be made, not days.
GENERAL_CLAIM_DAYS = 365

#: The days the claim must be notified within, by regime and loss type.
#: Damage has a short bar; everything else has a year.
TIME_BARS: dict[Regime, dict[LossType, int]] = {
    Regime.HAGUE_VISBY: {
        LossType.APPARENT_DAMAGE: 3,
        LossType.CONCEALED_DAMAGE: 7,
    },
    Regime.CMA: {
        LossType.APPARENT_DAMAGE: 3,
        LossType.CONCEALED_DAMAGE: 7,
    },
    Regime.COGSA: {
        LossType.APPARENT_DAMAGE: 3,
        LossType.CONCEALED_DAMAGE: 7,
    },
    Regime.CMR: {
        LossType.APPARENT_DAMAGE: 7,
        LossType.CONCEALED_DAMAGE: 14,
    },
    Regime.ENGLISH_LAW: {},
}

#: The loss types that are claims about damage, and so have a short bar.
#: Everything else is a general claim with a year to be made.
_DAMAGE_LOSSES = (LossType.APPARENT_DAMAGE, LossType.CONCEALED_DAMAGE)


def time_bar_days(claim: Claim, regime: Regime) -> int | None:
    """The days after delivery by which the claim must be notified.

    None means there is no convention time bar. English law has none: the
    limitation period applies, and that is a different thing from a
    convention bar.
    """
    if regime is Regime.ENGLISH_LAW:
        return None
    if claim.loss_type in _DAMAGE_LOSSES:
        return TIME_BARS[regime].get(claim.loss_type, GENERAL_CLAIM_DAYS)
    return GENERAL_CLAIM_DAYS


def carrier_cap(claim: Claim, policy: Policy, regime: Regime) -> float:
    """The carrier's liability limit under the convention.

    The sea conventions cap the carrier at the higher of a limit per
    package and a limit per kilogram. Which one bites depends on the
    cargo: light cargo is capped by the packages, heavy cargo by the
    weight. Using the package limit for everything under-recovers by an
    order of magnitude on heavy cargo.
    """
    if regime is Regime.ENGLISH_LAW:
        # English law has no convention cap. The carrier's liability is
        # the loss, subject to the common law of negligence.
        return claim.goods_value
    if regime is Regime.COGSA:
        per_package = COGSA_PER_PACKAGE * claim.packages
        per_ton = COGSA_PER_TON / 1000.0 * claim.weight_kg
        return max(per_package, per_ton)
    # Hague-Visby, CMA and CMR all work in the same shape. CMR is quoted
    # in gold francs rather than SDR, so it uses its own rate.
    rate = policy.gold_franc_rate if regime is Regime.CMR else policy.sdr_rate
    per_package = SDR_PER_PACKAGE * rate * claim.packages
    per_kilogram = SDR_PER_KILOGRAM * rate * claim.weight_kg
    return max(per_package, per_kilogram)


def fault_reduction(regime: Regime, fault: Fault) -> float:
    """The share of the carrier's liability that is taken off.

    Under the sea conventions and CMR the shipper's own fault reduces the
    carrier's liability by two thirds. Under CMR a carrier that is at
    fault with a maritime peril bears half. Everywhere else the carrier
    pays all of the cap.
    """
    if fault is Fault.SHIPPER:
        return 2.0 / 3.0
    if regime is Regime.CMR and fault is Fault.CARRIER_WITH_PERIL:
        return 0.5
    return 0.0


def _evidence_holds(claim: Claim) -> bool:
    """Whether the claim is supported well enough to be pressed."""
    return claim.evidence is not Evidence.NONE


def _severity_for(amount: float, policy: Policy) -> Severity:
    """The band, cut on the money that can still be recovered."""
    if amount <= 0.0:
        return Severity.NONE
    if amount >= policy.critical_value:
        return Severity.CRITICAL
    if amount >= policy.high_value:
        return Severity.HIGH
    if amount >= policy.medium_value:
        return Severity.MEDIUM
    return Severity.LOW


def _resolution_for(
    claim: Claim,
    policy: Policy,
    terms: CarrierTerms,
    carrier_recovery: float,
    insurance_recovery: float,
    time_bar_missed: bool,
    evidence_holds: bool,
    has_time_bar: bool,
) -> Resolution:
    """What has to be done about the claim."""
    if carrier_recovery <= 0.0 and insurance_recovery <= 0.0:
        return Resolution.DO_NOT_CLAIM
    if time_bar_missed:
        if insurance_recovery > 0.0:
            # The carrier claim is dead. The reason matters to the reader:
            # a claim that ran out of time is a different mistake from a
            # claim the carrier's cap could not cover. The evidence still
            # has to hold the claim up, whoever it is against.
            if not evidence_holds:
                return Resolution.COMPLETE_THE_EVIDENCE
            return Resolution.CLAIM_ON_THE_INSURER_AFTER_THE_BAR
        return Resolution.DO_NOT_CLAIM
    if claim.notified_on is None:
        # The claim has not been made yet. There is no carrier to press:
        # the claim has to be made first.
        if not evidence_holds:
            return Resolution.COMPLETE_THE_EVIDENCE
        if not has_time_bar:
            # There is no convention bar to race. English law works on
            # the limitation period instead, and this tool does not know
            # what that period is. The claim still has to be made; what
            # it does not have is a deadline to be told about.
            return Resolution.CLAIM_THE_CARRIER
        # The clock is running, and the bar is the more urgent of the
        # two gaps, because once it has passed there is nothing to press
        # about.
        return Resolution.CLAIM_BEFORE_THE_TIME_BAR
    if not evidence_holds:
        return Resolution.COMPLETE_THE_EVIDENCE
    if carrier_recovery <= 0.0:
        return Resolution.CLAIM_ON_THE_INSURER
    return Resolution.PRESS_THE_CARRIER


def assess_claim(
    claim: Claim,
    policy: Policy,
    terms: CarrierTerms | None = None,
) -> ClaimAssessment:
    """Work out what one claim is worth and what to do about it."""
    the_terms = terms or CarrierTerms()
    regime = the_terms.regime
    loss = claim.goods_value

    # The time bar comes first, because it decides whether the carrier
    # owes anything at all.
    bar_days = time_bar_days(claim, regime)
    if bar_days is None:
        # There is no convention bar. English law works on the
        # limitation period instead, and that is a different thing.
        # Nothing is invented here: the claim has no bar date and no
        # days remaining, and the report says so.
        time_bar_on = None
        days_to_bar = None
        time_bar_missed = False
    else:
        time_bar_on = claim.delivered_on + timedelta(days=bar_days)
        days_to_bar = time_bar_on.toordinal() - policy.as_at.toordinal()
        time_bar_missed = (
            claim.notified_on is None
            and days_to_bar < 0
        ) or (
            claim.notified_on is not None
            and claim.notified_on.toordinal() > time_bar_on.toordinal()
        )

    # The carrier's liability, before the shipper's fault is taken off.
    if the_terms.route is CarrierRoute.UNLIMITED or the_terms.cap_waived:
        cap = loss
    else:
        cap = carrier_cap(claim, policy, regime)

    reduction = fault_reduction(regime, claim.fault)
    after_fault = cap * (1.0 - reduction)

    # The carrier pays no more than the loss.
    would_pay = min(after_fault, loss)

    # A claim that has run out of time is a claim the carrier can refuse
    # outright, so the carrier owes nothing. What the carrier would have
    # paid is money the shipper has lost, and it is shown as lost rather
    # than as owed.
    if time_bar_missed:
        carrier_recovery = 0.0
        carrier_lost = would_pay
    else:
        carrier_recovery = would_pay
        carrier_lost = 0.0

    # Insurance is indemnity. The insurer makes the shipper whole for the
    # part of the loss the carrier has not already made good, less the
    # deductible. This is the rule the two routes are tied together by:
    # the two of them together can never exceed the loss.
    if policy.insured and policy.covers_loss:
        insurance_recovery = max(0.0, min(loss - carrier_recovery, loss) - policy.deductible)
    else:
        insurance_recovery = 0.0

    total = carrier_recovery + insurance_recovery

    # The deductible is money the shipper chose to keep. It is not lost.
    deductible_retained = min(policy.deductible, max(0.0, loss - total))

    # What is lost for good: the carrier's share on a claim that has run
    # out of time, and the part of the loss neither route reaches.
    unrecovered = max(0.0, loss - total - deductible_retained)

    evidence_holds = _evidence_holds(claim)
    resolution = _resolution_for(
        claim,
        policy,
        the_terms,
        carrier_recovery,
        insurance_recovery,
        time_bar_missed,
        evidence_holds,
        bar_days is not None,
    )

    # The band is cut on what is still recoverable. A claim that cannot
    # be pressed any more is worth nothing, however big it was.
    at_stake = total
    if time_bar_missed and insurance_recovery <= 0.0:
        at_stake = 0.0
    severity = _severity_for(at_stake, policy)

    return ClaimAssessment(
        claim=claim,
        terms=the_terms,
        policy=policy,
        cap=cap,
        fault_reduction=reduction,
        carrier_recovery=carrier_recovery,
        carrier_lost=carrier_lost,
        insurance_recovery=insurance_recovery,
        total_recovered=total,
        deductible_retained=deductible_retained,
        unrecovered=unrecovered,
        days_to_time_bar=days_to_bar,
        time_bar_on=time_bar_on,
        time_bar_missed=time_bar_missed,
        evidence_holds=evidence_holds,
        resolution=resolution,
        severity=severity,
    )


def assess(
    claims: tuple[Claim, ...],
    policy: Policy,
    terms: CarrierTerms | None = None,
) -> tuple[ClaimAssessment, ...]:
    """Work out every claim in the book."""
    return tuple(assess_claim(claim, policy, terms) for claim in claims)


def total_recoverable(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What the book can recover between the two routes."""
    return sum(a.total_recovered for a in assessments)


def total_loss(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What the book lost in the first place."""
    return sum(a.claim.goods_value for a in assessments)


def total_unrecovered(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What the book cannot recover at all."""
    return sum(a.unrecovered for a in assessments)


def total_deductible(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What the book keeps under its deductibles.

    This is not lost. The shipper chose to carry it, and saying it was
    lost would be telling the business it had lost money it still has.
    """
    return sum(a.deductible_retained for a in assessments)


def total_carrier(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What the carriers owe between them."""
    return sum(a.carrier_recovery for a in assessments)


def total_carrier_lost(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What the carriers would have paid if the claims had been made in time."""
    return sum(a.carrier_lost for a in assessments)


def total_insurance(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What the insurers owe between them."""
    return sum(a.insurance_recovery for a in assessments)


def total_claim_cost(assessments: tuple[ClaimAssessment, ...]) -> float:
    """What it costs to bring the carrier claims worth bringing."""
    return sum(
        a.policy.claim_cost
        for a in assessments
        if a.carrier_recovery > 0.0 and a.resolution is not Resolution.DO_NOT_CLAIM
    )


def worst_severity(assessments: tuple[ClaimAssessment, ...]) -> Severity:
    """The worst band in the book."""
    order = [
        Severity.NONE,
        Severity.LOW,
        Severity.MEDIUM,
        Severity.HIGH,
        Severity.CRITICAL,
    ]
    if not assessments:
        return Severity.NONE
    return max((a.severity for a in assessments), key=order.index)


def expiring_claims(
    assessments: tuple[ClaimAssessment, ...],
    policy: Policy,
) -> tuple[ClaimAssessment, ...]:
    """The claims whose time bar is close.

    Only claims that have not been notified yet. A claim already notified
    has been made; the clock has stopped.
    """
    out = [
        a
        for a in assessments
        if a.claim.notified_on is None
        and a.days_to_time_bar is not None
        and a.days_to_time_bar >= 0
        and a.days_to_time_bar <= policy.lead_days
        and a.carrier_recovery > 0.0
    ]
    return tuple(sorted(out, key=lambda a: a.days_to_time_bar))


def claims_needing_action(
    assessments: tuple[ClaimAssessment, ...],
) -> tuple[ClaimAssessment, ...]:
    """The claims that still need work."""
    return tuple(
        a
        for a in assessments
        if a.resolution
        not in (Resolution.NOTHING_TO_DO, Resolution.DO_NOT_CLAIM)
    )


def unmade_claims(
    assessments: tuple[ClaimAssessment, ...],
) -> tuple[ClaimAssessment, ...]:
    """The claims that have never been made and have no bar to race.

    These are the claims that would otherwise be invisible. A claim
    under a convention appears in the falling due list because it has
    a bar to count down to. A claim under English law has no bar, so it
    appears in no urgent list -- but it still has to be made, and the
    reader has to be told which ones those are.
    """
    out = [
        a
        for a in assessments
        if a.claim.notified_on is None
        and a.days_to_time_bar is None
        and a.carrier_recovery > 0.0
    ]
    return tuple(sorted(out, key=lambda a: a.total_recovered, reverse=True))
