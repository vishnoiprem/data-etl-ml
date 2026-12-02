"""What the reader sees.

The report is the book of claims read as a book of money. It says what
is recoverable, what is lost, and what has to be done. It does not
argue: every figure in it comes out of the assessment.
"""

from __future__ import annotations

from cic.engine import (
    _missing_documents,
    claims_needing_action,
    expiring_claims,
    recoverable_claims,
    total_at_stake,
    total_recoverable,
    total_remedy_cost,
    total_shortfall,
    worst_severity,
)
from cic.model import (
    Cause,
    ClaimAssessment,
    Document,
    LossKind,
    Policy,
    Resolution,
    Severity,
    Status,
)


def _money(amount: float) -> str:
    """A sum of money, with the separators a reader expects."""
    return f"{amount:,.2f}"


def _kind_text(kind: LossKind) -> str:
    """The kind of loss, in words.

    The raw value "temperature" is a label. "a temperature loss" reads
    as a thing that happened.
    """
    if kind is LossKind.DAMAGE:
        return "damage"
    if kind is LossKind.THEFT:
        return "theft"
    if kind is LossKind.LOSS:
        return "loss"
    if kind is LossKind.DELAY:
        return "delay"
    if kind is LossKind.CONTAMINATION:
        return "contamination"
    if kind is LossKind.TEMPERATURE:
        return "temperature"
    return kind.value


def _cause_text(cause: Cause) -> str:
    """What caused the loss, in words.

    The raw value "carrier_fault" is a label. "the carrier's fault" is
    a reason, and a reader can act on a reason.
    """
    if cause is Cause.CARRIER_FAULT:
        return "the carrier's own handling"
    if cause is Cause.THEFT:
        return "theft"
    if cause is Cause.STORM:
        return "a storm"
    if cause is Cause.ACCIDENT:
        return "an accident"
    if cause is Cause.NATURE:
        return "the weather"
    if cause is Cause.PACKING_ERROR:
        return "the shipper's own packing error"
    if cause is Cause.INADVERTENT_LOSS:
        return "an inadvertent loss"
    if cause is Cause.DELAY_IN_TRANSIT:
        return "delay in transit"
    if cause is Cause.STRIKE:
        return "a strike"
    if cause is Cause.UNINSURABLE:
        return "a cause no insurer covers"
    return cause.value.replace("_", " ")


def _document_text(document: Document) -> str:
    """The name of a paper, in words."""
    if document is Document.INVOICE:
        return "the invoice"
    if document is Document.PACKING_LIST:
        return "the packing list"
    if document is Document.BILL_OF_LADING:
        return "the bill of lading"
    if document is Document.POLICE_REPORT:
        return "the police report"
    if document is Document.SURVEY_REPORT:
        return "the survey report"
    if document is Document.PHOTOGRAPHS:
        return "the photographs"
    if document is Document.CUSTOMS_DOCUMENT:
        return "the customs document"
    if document is Document.LETTER_OF_CREDIT:
        return "the letter of credit"
    return document.value


def _resolution_text(resolution: Resolution) -> str:
    """What has to be done, in a phrase."""
    if resolution is Resolution.NOTHING_TO_DO:
        return "Nothing to do"
    if resolution is Resolution.PRESS_THE_CLAIM:
        return "Press the claim"
    if resolution is Resolution.FILE_WITHIN_THE_DEADLINE:
        return "File the claim before the deadline"
    if resolution is Resolution.COMPLETE_THE_EVIDENCE:
        return "Complete the evidence"
    if resolution is Resolution.RESUBMIT_THE_CLAIM:
        return "Resubmit the claim"
    if resolution is Resolution.CLAIM_FROM_THE_CARRIER:
        return "Claim from the carrier"
    if resolution is Resolution.DO_NOT_CLAIM:
        return "Do not claim"
    return resolution.value


def _instruction(resolution: Resolution) -> str:
    """The instruction, in words a reader can act on."""
    if resolution is Resolution.NOTHING_TO_DO:
        return "There is nothing to do on this one"
    if resolution is Resolution.PRESS_THE_CLAIM:
        return (
            "Press the claim with the insurer for payment. The papers are in "
            "order and the claim was filed in time, so it is ready to be paid"
        )
    if resolution is Resolution.FILE_WITHIN_THE_DEADLINE:
        return (
            "File the claim with the insurer before the deadline. After the "
            "deadline the insurer can refuse it outright"
        )
    if resolution is Resolution.COMPLETE_THE_EVIDENCE:
        return (
            "Get the missing papers and better evidence, then press the claim. "
            "The claim was filed in time, so it can still be paid"
        )
    if resolution is Resolution.RESUBMIT_THE_CLAIM:
        return (
            "Resubmit the claim. It was filed after the deadline, so it has "
            "to be put in again with the insurer's agreement."
        )
    if resolution is Resolution.CLAIM_FROM_THE_CARRIER:
        return "Claim against the carrier"
    if resolution is Resolution.DO_NOT_CLAIM:
        return (
            "Do not claim on this one. The money is not recoverable and the "
            "cost of trying would be spent for nothing"
        )
    return _resolution_text(resolution)


def _evidence_text(assessment: ClaimAssessment) -> str:
    """How good the evidence is, in words."""
    evidence = assessment.claim.evidence.value
    if evidence in ("none", "weak", "partial"):
        return evidence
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


_RESOLUTION_MEANINGS = """WHAT THE RESOLUTIONS MEAN

  Press the claim
      The claim is covered, it was filed in time and the evidence holds it
      up. It is ready to be paid, and it wants chasing.

  File the claim before the deadline
      The claim is covered and has not been filed. There is still time, and
      after the deadline the insurer can refuse it outright.

  Complete the evidence
      The claim was filed in time but the papers or the evidence are not
      enough. It can still be paid once the gap is filled.

  Resubmit the claim
      The claim was filed after the deadline. It has to be put in again with
      the insurer's agreement.

  Do not claim
      The policy does not cover the loss, or the deadline has passed on a
      claim that was never filed and the money cannot be recovered. Spending
      money on it would be money spent for nothing.

  Nothing to do
      The claim is settled, it has been declined, or it does not apply to
      this business."""


_SEVERITY_MEANINGS = """WHAT THE SEVERITIES MEAN

The severity is cut on the money at stake: what the claim is worth if it
is put right. A claim that has not been filed yet recovers nothing, but it
is still worth its full value, and it is often the most urgent thing in
the book because the clock is running on it.

  critical
      More than the critical value is at stake. These have to be worked
      first.

  high
      More than the high value is at stake.

  medium
      More than the medium value is at stake.

  low
      Some money is at stake. It is worth having, and it is not worth
      urgent work.

  none
      Nothing is at stake. The claim is not covered, it has been settled,
      or it has been declined."""


def render_claim(assessment: ClaimAssessment, policy: Policy) -> str:
    """One claim, told about once.

    The prose says what happened and what to do. The block underneath
    gives the figures, so a reader who wants the arithmetic has it and a
    reader who does not can skip it.
    """
    claim = assessment.claim
    lines: list[str] = []
    kind = _kind_text(claim.kind)

    lines.append(
        f"{claim.reference}  a {kind} claim for {_money(claim.claimed_amount)}, "
        f"loss on {claim.loss_on.isoformat()}"
    )
    lines.append(f"    {claim.note}")
    if not assessment.covered:
        # A claim the policy does not cover has no deadline worth
        # talking about. There is nothing to file, so telling the reader
        # how many days are left before they must file it is nonsense.
        lines.append(
            f"    The loss was caused by {_cause_text(claim.cause)}, "
            f"and the policy does not cover it. The goods were worth "
            f"{_money(claim.goods_value)}, but there is nothing to claim on "
            f"this loss."
        )
    elif assessment.declined:
        lines.append(
            f"    The loss was caused by {_cause_text(claim.cause)}. "
            f"The goods were worth {_money(claim.goods_value)}, and the "
            f"policy covers it, but the insurer has declined the claim. It "
            f"was filed on "
            f"{claim.filed_on.isoformat() if claim.filed_on else '-'} and it "
            f"was turned down, so there is nothing more to recover on it "
            f"unless there is a reason to appeal."
        )
    else:
        lines.append(
            f"    The loss was caused by {_cause_text(claim.cause)}. "
            f"The goods were worth {_money(claim.goods_value)}, so that is "
            f"the most the claim can recover, and the policy covers it."
        )

    if not assessment.covered or assessment.declined:
        pass
    elif assessment.days_late:
        lines.append(
            f"    The claim was filed {assessment.days_late} days after the "
            f"deadline, so it was not filed in time and the insurer can "
            f"refuse it outright."
        )
    elif claim.filed_on is not None:
        lines.append(
            f"    The claim was filed on {claim.filed_on.isoformat()}, within "
            f"the {policy.filing_days} day deadline."
        )
    elif assessment.days_to_deadline < 0:
        lines.append(
            f"    The claim has not been filed and the deadline passed "
            f"{-assessment.days_to_deadline} days ago. The money cannot be "
            f"recovered now."
        )
    else:
        lines.append(
            f"    The claim has not been filed. There are "
            f"{assessment.days_to_deadline} days left before the deadline, "
            f"and after that the insurer can refuse it outright."
        )

    lines.append(f"    The evidence is {_evidence_text(assessment)}.")

    missing = _missing_documents(claim, policy)
    if missing:
        papers = ", ".join(_document_text(d) for d in missing)
        lines.append(f"    Still needed: {papers}.")

    if assessment.recoverable_amount > 0.0:
        lines.append(
            f"    What can be recovered is {_money(assessment.recoverable_amount)}. "
            f"{_instruction(assessment.resolution)}: it costs "
            f"{_money(policy.remedy_cost)} to put right."
        )
    elif assessment.amount_at_stake > 0.0:
        # The money has not been lost. It is still recoverable, but only
        # if the claim is put in. Saying it "cannot be recovered" of an
        # unfiled claim is wrong, and it is the sort of wrong that
        # stops somebody from filing it in time.
        if claim.filed_on is None:
            why = "the claim has not been filed"
        else:
            why = "the papers and the evidence are not yet in order"
        lines.append(
            f"    {_money(assessment.amount_at_stake)} is at stake and can "
            f"still be recovered. Nothing has been recovered yet because "
            f"{why}. "
            f"{_instruction(assessment.resolution)}: it costs "
            f"{_money(policy.remedy_cost)} to put right."
        )
    else:
        shortfall = assessment.shortfall_amount
        if shortfall > 0.0:
            lines.append(
                f"    {_money(shortfall)} of the money claimed cannot be "
                f"recovered. {_instruction(assessment.resolution)}."
            )
        else:
            lines.append(f"    {_instruction(assessment.resolution)}.")

    lines.append("")
    lines.append(f"    reference         {claim.reference}")
    lines.append(f"    kind             {kind}")
    lines.append(f"    cause            {_cause_text(claim.cause)}")
    lines.append(f"    loss on          {claim.loss_on.isoformat()}")
    filed = claim.filed_on.isoformat() if claim.filed_on else "-"
    lines.append(f"    filed on         {filed}")
    if assessment.covered:
        lines.append(f"    days to deadline {assessment.days_to_deadline}")
    lines.append(f"    days late        {assessment.days_late}")
    lines.append(f"    goods value      {_money(claim.goods_value)}")
    lines.append(f"    claimed          {_money(claim.claimed_amount)}")
    lines.append(f"    at stake         {_money(assessment.amount_at_stake)}")
    lines.append(f"    recoverable      {_money(assessment.recoverable_amount)}")
    lines.append(f"    shortfall        {_money(assessment.shortfall_amount)}")
    lines.append(f"    evidence         {_evidence_text(assessment)}")
    lines.append(f"    covered          {'yes' if assessment.covered else 'no'}")
    lines.append(f"    filed in time    {'yes' if assessment.filed_in_time else 'no'}")
    lines.append(f"    severity         {_severity_text(assessment.severity)}")
    lines.append(f"    resolution       {_resolution_text(assessment.resolution)}")
    return "\n".join(lines)


def render_report(assessments: tuple[ClaimAssessment, ...], policy: Policy) -> str:
    """The whole book."""
    lines: list[str] = []
    recoverable = recoverable_claims(assessments)
    shortfall = total_shortfall(assessments)
    remedy = total_remedy_cost(assessments, policy)
    worst = worst_severity(assessments)

    lines.append("THE BOOK OF CARGO INSURANCE CLAIMS")
    lines.append(f"Read as at {policy.as_at.isoformat()}")
    lines.append("")

    at_stake = total_at_stake(assessments)
    recoverable_total = total_recoverable(assessments)

    lines.append(
        f"{_money(at_stake)} is at stake in this book. "
        f"{_money(recoverable_total)} of it can be recovered now. "
        f"{_money(shortfall)} has been lost for good. "
        f"Putting the claims worth money right costs {_money(remedy)}."
    )
    lines.append("")

    lines.append("WHAT THE BOOK LOOKS LIKE")
    lines.append(f"    claims in the book     {len(assessments)}")
    lines.append(f"    money at stake         {_money(at_stake)}")
    lines.append(f"    money recoverable      {_money(recoverable_total)}")
    lines.append(f"    money lost for good    {_money(shortfall)}")
    lines.append(f"    cost of putting right  {_money(remedy)}")
    lines.append(f"    worst severity         {_severity_text(worst)}")
    lines.append("")

    expiring = expiring_claims(assessments, policy)
    if expiring:
        lines.append("WHAT FALLS DUE SOON")
        for a in expiring:
            lines.append(
                f"    {a.claim.reference}  {_money(a.amount_at_stake)}  "
                f"{a.days_to_deadline} days left"
            )
        lines.append("")

    if recoverable:
        lines.append("WHAT CAN BE RECOVERED")
        for a in sorted(recoverable, key=lambda x: -x.recoverable_amount):
            lines.append(render_claim(a, policy))
            lines.append("")

    lines.append("WHAT STILL NEEDS WORK")
    for a in assessments:
        if (
            a.recoverable_amount <= 0.0
            and a.claim.status is not Status.PAID
            and a.claim.status is not Status.DECLINED
        ):
            lines.append(render_claim(a, policy))
            lines.append("")

    declined = [a for a in assessments if a.claim.status is Status.DECLINED]
    if declined:
        lines.append("WHAT THE INSURER DECLINED")
        for a in declined:
            lines.append(render_claim(a, policy))
            lines.append("")

    paid = [a for a in assessments if a.claim.status is Status.PAID]
    if paid:
        lines.append("WHAT HAS BEEN SETTLED")
        for a in paid:
            lines.append(
                f"    {a.claim.reference}  paid {_money(a.claim.paid_amount)} "
                f"on {a.claim.paid_on.isoformat() if a.claim.paid_on else '-'}"
            )
        lines.append("")

    lines.append(_RESOLUTION_MEANINGS)
    lines.append("")
    lines.append(_SEVERITY_MEANINGS)

    return "\n".join(lines)


def claims_needing_action_report(
    assessments: tuple[ClaimAssessment, ...],
) -> list[ClaimAssessment]:
    """The claims that still need work."""
    return claims_needing_action(assessments)
