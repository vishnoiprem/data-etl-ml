"""What the reader sees.

The report is the book of freight claims read as a book of money. It says
what the carriers owe, what the insurers owe, what has been lost, and what
has to be done. It does not argue: every figure in it comes out of the
assessment.
"""

from __future__ import annotations

from fcr.engine import (
    claims_needing_action,
    expiring_claims,
    total_carrier,
    total_carrier_lost,
    total_claim_cost,
    total_deductible,
    total_insurance,
    total_loss,
    total_recoverable,
    total_unrecovered,
    unmade_claims,
    worst_severity,
)
from fcr.model import (
    ClaimAssessment,
    Evidence,
    Fault,
    LossType,
    Policy,
    Regime,
    Resolution,
    Severity,
)

#: The loss types whose name starts with a vowel sound, and so take "an"
#: rather than "a".
_AN_VOWEL = ("apparent",)


def _money(amount: float) -> str:
    """A sum of money, with the separators a reader expects."""
    return f"{amount:,.2f}"


def _loss_text(loss_type: LossType) -> str:
    """The kind of loss, in words."""
    if loss_type is LossType.APPARENT_DAMAGE:
        return "apparent damage"
    if loss_type is LossType.CONCEALED_DAMAGE:
        return "concealed damage"
    if loss_type is LossType.SHORT_DELIVERY:
        return "short delivery"
    if loss_type is LossType.DELAY:
        return "delay"
    if loss_type is LossType.LOSS:
        return "loss"
    if loss_type is LossType.CONTAMINATION:
        return "contamination"
    if loss_type is LossType.TEMPERATURE:
        return "temperature"
    return loss_type.value


def _article(text: str) -> str:
    """The right article for a phrase.

    "a apparent damage claim" is wrong; "an apparent damage claim" is
    right. The kind of loss is a thing that happened, not a label.
    """
    if text.startswith(_AN_VOWEL):
        return "an"
    return "a"


def _packages(count: int) -> str:
    """The number of packages, in words."""
    if count == 1:
        return "1 package"
    return f"{count} packages"


def _fault_text(fault: Fault) -> str:
    """Whose fault the loss was, in words."""
    if fault is Fault.NONE:
        return "nobody's fault"
    if fault is Fault.SHIPPER:
        return "the shipper's own fault"
    if fault is Fault.CARRIER:
        return "the carrier's fault"
    if fault is Fault.CARRIER_WITH_PERIL:
        return "the carrier's fault with a maritime peril"
    return fault.value.replace("_", " ")


def _fault_reduction_text(assessment: ClaimAssessment) -> str:
    """Why the carrier owes less than the cap, in words.

    The shipper's own fault takes off two thirds of the carrier's
    liability. A maritime peril under the CMR takes off a half. The
    carrier's own fault takes off nothing: the burden of showing it was
    not at fault is on the carrier, and the sea conventions make its
    exoneration an exclusion rather than a reduction.

    The reason has to come from the fault, not from the size of the
    reduction. Guessing it from the size would blame the shipper for a
    loss that was the carrier's own.
    """
    if assessment.claim.fault is Fault.SHIPPER:
        return (
            "The loss was the shipper's own fault, and that takes off two "
            "thirds of the carrier's liability."
        )
    return (
        "A maritime peril is involved, and under the CMR that takes off "
        "half of the carrier's liability."
    )


def _evidence_text(evidence: Evidence) -> str:
    """How good the evidence is, in words."""
    if evidence is Evidence.NONE:
        return "none"
    if evidence is Evidence.WEAK:
        return "weak"
    return "strong"


def _severity_text(severity: Severity) -> str:
    """The band, in words."""
    if severity is Severity.CRITICAL:
        return "critical"
    if severity is Severity.HIGH:
        return "high"
    if severity is Severity.MEDIUM:
        return "medium"
    if severity is Severity.LOW:
        return "low"
    return "none"


def _regime_text(regime: Regime) -> str:
    """The convention, in words."""
    if regime is Regime.HAGUE_VISBY:
        return "the Hague-Visby rules"
    if regime is Regime.CMA:
        return "CMA 1993"
    if regime is Regime.COGSA:
        return "COGSA"
    if regime is Regime.CMR:
        return "the CMR"
    if regime is Regime.ENGLISH_LAW:
        return "English law"
    return regime.value


def _resolution_text(resolution: Resolution) -> str:
    """What has to be done, in a phrase."""
    if resolution is Resolution.NOTHING_TO_DO:
        return "Nothing to do"
    if resolution is Resolution.PRESS_THE_CARRIER:
        return "Press the carrier"
    if resolution is Resolution.CLAIM_BEFORE_THE_TIME_BAR:
        return "Claim before the time bar"
    if resolution is Resolution.CLAIM_THE_CARRIER:
        return "Claim the carrier"
    if resolution is Resolution.COMPLETE_THE_EVIDENCE:
        return "Complete the evidence"
    if resolution is Resolution.CLAIM_ON_THE_INSURER:
        return "Claim on the insurer"
    if resolution is Resolution.CLAIM_ON_THE_INSURER_AFTER_THE_BAR:
        return "Claim on the insurer after the bar"
    if resolution is Resolution.DO_NOT_CLAIM:
        return "Do not claim"
    return resolution.value


def _instruction(assessment: ClaimAssessment) -> str:
    """The instruction, in words a reader can act on.

    The instruction has to name the party to be pressed. On a claim that
    ran out of time there is no carrier claim left to bring, so telling
    the reader to "press the carrier" would send them to a door that
    will not open.
    """
    resolution = assessment.resolution
    if resolution is Resolution.NOTHING_TO_DO:
        return "There is nothing to do on this one"
    if resolution is Resolution.PRESS_THE_CARRIER:
        if assessment.time_bar_on is None:
            # English law sets no convention bar, so the claim cannot be
            # described as in time. Saying it was made in time would be a
            # statement the tool cannot support.
            return (
                "Press the carrier for payment. The claim is supported, and "
                "English law sets no convention time bar, so the limitation "
                "period is what has to be checked"
            )
        return (
            "Press the carrier for payment. The claim is supported and it "
            "was made in time, so it is ready to be paid"
        )
    if resolution is Resolution.CLAIM_BEFORE_THE_TIME_BAR:
        if assessment.claim.evidence is not Evidence.STRONG:
            return (
                "Get the evidence in order, then claim the carrier before the "
                "time bar. After it the carrier can refuse the claim outright"
            )
        return (
            "Claim the carrier before the time bar. After it the carrier can "
            "refuse the claim outright"
        )
    if resolution is Resolution.CLAIM_THE_CARRIER:
        if assessment.claim.evidence is not Evidence.STRONG:
            return (
                "Get the evidence in order, then claim the carrier. The claim "
                "has not been made yet, and English law sets no convention "
                "time bar, so the limitation period is what has to be checked"
            )
        return (
            "Claim the carrier. The claim has not been made yet, and English "
            "law sets no convention time bar, so the limitation period is "
            "what has to be checked"
        )
    if resolution is Resolution.COMPLETE_THE_EVIDENCE:
        if assessment.time_bar_missed:
            return (
                "Get the evidence in order, then claim on the insurer. The "
                "claim against the carrier ran out of time, so the insurer "
                "is the only route to the money"
            )
        if assessment.claim.notified_on is None:
            if assessment.time_bar_on is None:
                return (
                    "Get the evidence in order, then claim the carrier. The "
                    "claim has not been made yet, and English law sets no "
                    "convention time bar, so the limitation period is what "
                    "has to be checked"
                )
            return (
                "Get the evidence in order, then claim the carrier before the "
                "time bar. The claim has not been made yet, and after the bar "
                "the carrier can refuse it outright"
            )
        if assessment.time_bar_on is None:
            return (
                "Get the evidence in order, then press the carrier. English "
                "law sets no convention time bar, so the limitation period "
                "is what has to be checked"
            )
        return (
            "Get the evidence in order, then press the carrier. The claim "
            "was made in time, so it can still be paid"
        )
    if resolution is Resolution.CLAIM_ON_THE_INSURER:
        return (
            "Claim on the insurer for the whole loss. The carrier's cap is "
            "too low to cover it"
        )
    if resolution is Resolution.CLAIM_ON_THE_INSURER_AFTER_THE_BAR:
        if assessment.claim.evidence is not Evidence.STRONG:
            return (
                "Get the evidence in order, then claim on the insurer for "
                "the whole loss. The claim against the carrier ran out of "
                "time, so the carrier's share is lost and there is nothing "
                "to bring"
            )
        return (
            "Claim on the insurer for the whole loss. The claim against the "
            "carrier ran out of time, so the carrier's share is lost and "
            "there is nothing to bring"
        )
    if resolution is Resolution.DO_NOT_CLAIM:
        return (
            "Do not claim on this one. The money is not recoverable and the "
            "cost of trying would be spent for nothing"
        )
    return _resolution_text(resolution)


_RESOLUTION_MEANINGS = """WHAT THE RESOLUTIONS MEAN

  Press the carrier
      The claim is supported and it was made in time, or there is no
      convention bar to miss. The carrier owes money and wants chasing.

  Claim before the time bar
      The claim has not been notified to the carrier yet. There is still
      time, and after the bar the carrier can refuse it outright. There
      is no carrier to press until the claim is made.

  Claim the carrier
      The claim has not been notified to the carrier yet, and there is no
      convention bar to race. English law sets no time bar; the
      limitation period applies instead, and it has to be checked.

  Complete the evidence
      The evidence does not hold the claim up. It can still be paid once
      the gap is filled. On a claim that ran out of time the money is
      claimed from the insurer instead.

  Claim on the insurer
      The carrier's liability is capped too low to cover the loss. The
      insurer covers the rest.

  Claim on the insurer after the bar
      The claim against the carrier ran out of time, so the carrier's
      share is lost and there is nothing left to bring. The insurer
      covers the whole loss.

  Do not claim
      Neither route pays. Spending money on it would be money spent for
      nothing.

  Nothing to do
      The claim is settled, or it does not apply to this business."""


_SEVERITY_MEANINGS = """WHAT THE SEVERITIES MEAN

The severity is cut on the money that can still be recovered. A claim
whose time bar has passed recovers nothing from the carrier, but it is
still worth its value if it goes to the insurer instead, and it is often
the most urgent thing in the book because the clock is running on it.

  critical
      More than the critical value can be recovered. These have to be
      worked first.

  high
      More than the high value can be recovered.

  medium
      More than the medium value can be recovered.

  low
      Some money can be recovered. It is worth having, and it is not worth
      urgent work.

  none
      Nothing can be recovered. The claim cannot be pressed and the
      insurer does not cover it."""


def render_claim(assessment: ClaimAssessment) -> str:
    """One claim, told about once.

    The prose says what happened and what to do. The block underneath
    gives the figures, so a reader who wants the arithmetic has it and a
    reader who does not can skip it.

    The claim is described against the policy it was assessed against.
    A book can hold claims read against different policies -- an insured
    shipment and one that was never insured -- and the report has to
    describe each of them as it was actually read.
    """
    claim = assessment.claim
    the_policy = assessment.policy
    lines: list[str] = []
    kind = _loss_text(claim.loss_type)

    lines.append(
        f"{claim.reference}  {_article(kind)} {kind} claim for "
        f"{_money(claim.goods_value)}, delivered on "
        f"{claim.delivered_on.isoformat()}"
    )
    lines.append(f"    {claim.note}")
    lines.append(
        f"    The loss was {_fault_text(claim.fault)}. The goods were worth "
        f"{_money(claim.goods_value)} and were carried in "
        f"{_packages(claim.packages)} weighing {_money(claim.weight_kg)} kg, "
        f"under {_regime_text(assessment.terms.regime)}."
    )

    if assessment.time_bar_missed:
        lines.append(
            f"    The time bar has passed. The claim has to be notified to "
            f"the carrier by {assessment.time_bar_on.isoformat()}, and that "
            f"date is behind us, so the carrier can refuse it outright."
        )
    elif assessment.time_bar_on is None:
        # English law sets no convention bar. The claim may still be
        # made late -- the limitation period applies instead, and that is
        # a different thing from a convention bar. The report must not
        # invent a deadline that does not exist, and must not imply that
        # a claim made now is in time, because nothing here can say.
        if claim.notified_on is not None:
            lines.append(
                f"    The claim was notified on "
                f"{claim.notified_on.isoformat()}. English law sets no "
                f"convention time bar; the limitation period applies "
                f"instead."
            )
        else:
            lines.append(
                f"    The claim has not been notified to the carrier yet. "
                f"English law sets no convention time bar; the limitation "
                f"period applies instead, so the deadline has to be "
                f"checked against it."
            )
    elif claim.notified_on is not None:
        lines.append(
            f"    The claim was notified on {claim.notified_on.isoformat()}, "
            f"within the time bar."
        )
    else:
        lines.append(
            f"    The claim has not been notified to the carrier yet. The "
            f"time bar is {assessment.time_bar_on.isoformat()}, which is "
            f"{assessment.days_to_time_bar} days away."
        )

    if assessment.time_bar_missed:
        # The carrier owes nothing, whatever the cap. A carrier that has
        # waived its limit still has the right to refuse a claim that was
        # made too late, so the waiver cannot rescue a barred claim.
        lines.append(
            f"    Under this convention the carrier's liability would have "
            f"been {_money(assessment.cap)} at most. Because the claim has "
            f"run out of time, that money is lost."
        )
    elif assessment.terms.cap_waived:
        lines.append(
            f"    The carrier has agreed to waive its limit, so the cap does "
            f"not apply and the carrier owes the whole loss."
        )
    elif assessment.terms.regime is Regime.ENGLISH_LAW:
        lines.append(
            f"    English law sets no convention limit on the carrier's "
            f"liability, so the carrier owes "
            f"{_money(assessment.carrier_recovery)}."
        )
    else:
        if assessment.fault_reduction > 0.0:
            # The cap and the amount owed are different numbers, and the
            # reader has to be told why. Saying "limited to X, so the
            # carrier owes Y" with no explanation leaves the gap
            # unexplained.
            lines.append(
                f"    Under this convention the carrier's liability is "
                f"limited to {_money(assessment.cap)}. {_fault_reduction_text(assessment)} "
                f"The carrier owes {_money(assessment.carrier_recovery)}."
            )
        else:
            lines.append(
                f"    Under this convention the carrier's liability is limited "
                f"to {_money(assessment.cap)}, so the carrier owes "
                f"{_money(assessment.carrier_recovery)}."
            )

    if the_policy.insured and the_policy.covers_loss:
        if assessment.carrier_recovery >= claim.goods_value:
            # The carrier is making good the whole loss, so the insurer is
            # not being asked for anything. Saying "the insurer owes
            # 0.00" reads as a shortfall rather than as a fact.
            lines.append(
                f"    The carrier is making good the whole loss, so there is "
                f"nothing for the insurer to pay."
            )
        elif assessment.insurance_recovery > 0.0 and assessment.carrier_recovery > 0.0:
            lines.append(
                f"    The insurer owes {_money(assessment.insurance_recovery)} "
                f"for the rest of the loss. The two between them cannot "
                f"exceed the loss, because insurance is indemnity."
            )
        elif assessment.insurance_recovery > 0.0:
            # There is no carrier claim to make good part of the loss, so
            # the insurer is being asked for all of it. Saying "the rest of
            # the loss" here would be wrong: there is no first part.
            lines.append(
                f"    The insurer owes {_money(assessment.insurance_recovery)} "
                f"for the whole loss, less the deductible."
            )
        else:
            # The carrier has paid what it can, and what is left is below
            # the deductible. The money is not lost: the shipper keeps it.
            # Saying "the insurer owes 0.00 for the rest of the loss"
            # would read as a shortfall when nothing is short.
            lines.append(
                f"    The carrier owes {_money(assessment.carrier_recovery)}. "
                f"What is left of the loss is below the deductible, so the "
                f"insurer is not asked for anything and the "
                f"{_money(assessment.deductible_retained)} is kept."
            )
    elif the_policy.insured:
        # The policy is in force but does not cover this loss.
        lines.append(
            f"    The policy does not cover this loss, so the carrier is the "
            f"only route to the money."
        )
    else:
        lines.append(
            f"    There is no cargo insurance on this shipment, so the "
            f"carrier is the only route to the money."
        )

    if claim.evidence is Evidence.STRONG:
        lines.append(f"    The evidence is {_evidence_text(claim.evidence)}.")
    else:
        # The gap in the evidence matters whoever the claim is against. A
        # reader who is told the evidence is weak and then told to claim
        # on the insurer, without being told the evidence has to be put
        # in order first, is being sent to the wrong place.
        lines.append(
            f"    The evidence is {_evidence_text(claim.evidence)}, and it "
            f"will not hold a claim up on its own. It has to be put in "
            f"order before the money can be claimed."
        )

    if assessment.unrecovered > 0.0:
        lines.append(
            f"    {_money(assessment.unrecovered)} cannot be recovered by "
            f"either route. {_instruction(assessment)}."
        )
    elif assessment.carrier_recovery > 0.0:
        lines.append(
            f"    {_money(assessment.total_recovered)} of the loss can be "
            f"recovered. {_instruction(assessment)}: it costs "
            f"{_money(the_policy.claim_cost)} to bring the carrier claim."
        )
    else:
        # There is no carrier claim left to bring. Quoting the cost of
        # bringing one would be quoting a cost the reader will not incur.
        lines.append(
            f"    {_money(assessment.total_recovered)} of the loss can be "
            f"recovered. {_instruction(assessment)}."
        )

    lines.append("")
    lines.append(f"    reference         {claim.reference}")
    lines.append(f"    loss              {kind}")
    lines.append(f"    fault             {_fault_text(claim.fault)}")
    lines.append(f"    regime            {_regime_text(assessment.terms.regime)}")
    lines.append(f"    delivered on      {claim.delivered_on.isoformat()}")
    notified = claim.notified_on.isoformat() if claim.notified_on else "-"
    lines.append(f"    notified on       {notified}")
    if assessment.time_bar_on is None:
        # There is no bar to print. Printing today's date here would
        # invent a deadline that the convention does not set.
        lines.append("    time bar on       none")
        lines.append("    days to time bar  -")
    else:
        lines.append(f"    time bar on       {assessment.time_bar_on.isoformat()}")
        lines.append(f"    days to time bar  {assessment.days_to_time_bar}")
    lines.append(f"    packages          {claim.packages}")
    lines.append(f"    weight kg         {_money(claim.weight_kg)}")
    lines.append(f"    goods value       {_money(claim.goods_value)}")
    lines.append(f"    carrier cap       {_money(assessment.cap)}")
    lines.append(f"    carrier owes      {_money(assessment.carrier_recovery)}")
    lines.append(f"    carrier lost      {_money(assessment.carrier_lost)}")
    lines.append(f"    insurer owes      {_money(assessment.insurance_recovery)}")
    lines.append(f"    total recovered   {_money(assessment.total_recovered)}")
    lines.append(f"    deductible kept   {_money(assessment.deductible_retained)}")
    lines.append(f"    unrecovered       {_money(assessment.unrecovered)}")
    lines.append(f"    evidence          {_evidence_text(claim.evidence)}")
    lines.append(f"    severity          {_severity_text(assessment.severity)}")
    lines.append(f"    resolution        {_resolution_text(assessment.resolution)}")
    return "\n".join(lines)


def render_report(
    assessments: tuple[ClaimAssessment, ...],
    policy: Policy,
) -> str:
    """The whole book."""
    lines: list[str] = []
    recoverable = total_recoverable(assessments)
    loss = total_loss(assessments)
    unrecovered = total_unrecovered(assessments)
    deductible = total_deductible(assessments)
    carrier = total_carrier(assessments)
    carrier_lost = total_carrier_lost(assessments)
    insurance = total_insurance(assessments)
    cost = total_claim_cost(assessments)
    worst = worst_severity(assessments)

    lines.append("THE BOOK OF FREIGHT CLAIMS")
    lines.append(f"Read as at {policy.as_at.isoformat()}")
    lines.append("")

    lines.append(
        f"The book lost {_money(loss)}. {_money(recoverable)} of it can be "
        f"recovered: {_money(carrier)} from the carriers and "
        f"{_money(insurance)} from the insurers. "
        f"{_money(unrecovered)} cannot be recovered by either route. "
        f"{_money(deductible)} is kept under the deductibles, and "
        f"{_money(carrier_lost)} was lost because claims were made after "
        f"the time bar. Bringing the carrier claims worth bringing costs "
        f"{_money(cost)}."
    )
    lines.append("")

    lines.append("WHAT THE BOOK LOOKS LIKE")
    lines.append(f"    claims in the book     {len(assessments)}")
    lines.append(f"    money lost             {_money(loss)}")
    lines.append(f"    money recoverable      {_money(recoverable)}")
    lines.append(f"    owed by carriers       {_money(carrier)}")
    lines.append(f"    owed by insurers       {_money(insurance)}")
    lines.append(f"    lost on late claims     {_money(carrier_lost)}")
    lines.append(f"    kept under deductible  {_money(deductible)}")
    lines.append(f"    money unrecovered      {_money(unrecovered)}")
    lines.append(f"    cost of bringing them  {_money(cost)}")
    lines.append(f"    worst severity         {_severity_text(worst)}")
    lines.append("")

    expiring = expiring_claims(assessments, policy)
    if expiring:
        lines.append("WHAT FALLS DUE SOON")
        for a in expiring:
            # The whole recoverable amount, not just the carrier's share
            # of it. The list is a list of what is at stake, and the
            # insurer's money is at stake on the claim as much as the
            # carrier's.
            lines.append(
                f"    {a.claim.reference}  {_money(a.total_recovered)}  "
                f"{a.days_to_time_bar} days left"
            )
        lines.append("")

    unmade = unmade_claims(assessments)
    if unmade:
        # These have no bar, so they are in no falling due list. Without
        # this section a claim that still has to be made can be
        # invisible to anyone who reads the book by its headings.
        lines.append("WHAT STILL NEEDS MAKING")
        for a in unmade:
            lines.append(
                f"    {a.claim.reference}  {_money(a.total_recovered)}  "
                f"no convention bar, so the limitation period has to be "
                f"checked"
            )
        lines.append("")

    lines.append("THE CLAIMS")
    for a in assessments:
        lines.append(render_claim(a))
        lines.append("")

    lines.append(_RESOLUTION_MEANINGS)
    lines.append("")
    lines.append(_SEVERITY_MEANINGS)

    return "\n".join(lines)


def claims_needing_action_report(
    assessments: tuple[ClaimAssessment, ...],
) -> tuple[ClaimAssessment, ...]:
    """The claims that still need work."""
    return claims_needing_action(assessments)
