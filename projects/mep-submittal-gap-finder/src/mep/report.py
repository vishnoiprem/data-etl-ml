"""What the reader sees.

A practice manager wants three things and in this order: how much
money is at stake, which charges are the worst, and what to do about
each one. The report says those three things and nothing that
contradicts them.
"""

from __future__ import annotations

from mep import engine
from mep.model import (
    Action,
    ChargeAssessment,
    GapKind,
    Policy,
    Recoverability,
    Severity,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[ChargeAssessment, ...],
) -> list[ChargeAssessment]:
    """The charges, worst first.

    Within one severity the biggest amount at stake comes first,
    because that is the one the reader should open.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    return sorted(
        assessments,
        key=lambda assessment: (
            order[assessment.severity],
            -assessment.amount_at_stake,
            assessment.charge.charge_id,
        ),
    )


def _action_text(action: Action) -> str:
    """What to do, in a few words."""
    if action is Action.NOTHING:
        return "nothing to do"
    if action is Action.FILE_NOW:
        return "file it now"
    if action is Action.GET_THE_DOCUMENT:
        return "get the document"
    if action is Action.REQUEST_AUTHORISATION:
        return "request authorisation"
    if action is Action.REFILE_WITH_THE_RIGHT_PAYER:
        return "refile with the right payer"
    if action is Action.APPEAL:
        return "appeal it"
    if action is Action.WORK_THE_LIVE_CLAIM:
        return "work the live claim"
    return "write it off"


def _recoverability_text(recoverability: Recoverability) -> str:
    """Whether the money can still be had, in a few words."""
    if recoverability is Recoverability.CLEAN:
        return "clean"
    if recoverability is Recoverability.RECOVERABLE:
        return "recoverable"
    if recoverability is Recoverability.RECOVERABLE_BY_APPEAL:
        return "recoverable by appeal"
    return "unrecoverable"


def render_book(assessments: tuple[ChargeAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["MEP SUBMITTAL GAP FINDER"]

    charge_count = len(assessments)
    broken = engine.broken_count(assessments)
    clean = engine.clean_count(assessments)
    lines.append("")
    lines.append(f"  {charge_count} charges in the book")
    lines.append(f"  {broken} of them have something wrong with them")
    lines.append(f"  {clean} of them are clean")
    lines.append(f"  the worst of them is {engine.worst_severity(assessments).value}")
    lines.append(
        f"  {_money(engine.total_at_stake(assessments))} is what it costs to "
        f"fix the {broken} broken charges"
    )
    lines.append(
        f"  {_money(engine.total_unrecoverable(assessments))} of that is gone "
        f"for good and cannot be recovered"
    )
    lines.append(
        f"  {_money(engine.total_recoverable(assessments))} of it can still be "
        f"had if the practice gets to it"
    )
    lines.append(
        f"  {_money(engine.total_recovery_cost(assessments))} is what it will "
        f"cost the practice to do the work"
    )

    counts = engine.gap_counts(assessments)
    found = ", ".join(
        f"{count} {kind.value}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the gaps on the book are: {found}")

    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if not assessment.gaps:
            continue
        kinds = ", ".join(gap.kind.value for gap in assessment.gaps)
        lines.append(
            f"  {assessment.charge.charge_id}  "
            f"{_money(assessment.amount_at_stake)}  "
            f"{assessment.severity.value}  "
            f"{_action_text(assessment.verdict)}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.gaps:
            continue
        charge = assessment.charge
        lines.append(f"  {charge.charge_id}")
        lines.append(f"    {_action_text(assessment.verdict).capitalize()}.")
        lines.append(
            f"    Patient {charge.patient.patient_id} "
            f"({charge.patient.name}), billed to {charge.plan_id}."
        )
        for gap in assessment.gaps:
            lines.append(f"      {gap.reason_text}")
            lines.append(f"      WHAT TO DO        {gap.action_text}")

    lines.append("")
    lines.append("WHAT THE GAPS MEAN")
    for kind in GapKind:
        lines.append(f"  {kind.value:<26} {_GAP_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is behind this charge")
    lines.append("  high         a meaningful amount is behind this charge")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_charge(assessment: ChargeAssessment, policy: Policy) -> list[str]:
    """One charge's block."""
    charge = assessment.charge
    lines: list[str] = [f"  {charge.charge_id}"]
    lines.append(f"    patient         {charge.patient.patient_id} ({charge.patient.name})")
    lines.append(f"    billed          {_money(charge.charge_amount)}")
    lines.append(f"    code            {charge.procedure_code}")
    lines.append(f"    payer           {charge.plan_id}")
    lines.append(f"    date of service {charge.date_of_service.isoformat()}")
    lines.append(f"    provider        {charge.provider}")
    if assessment.claim is not None:
        lines.append(
            f"    claim           {assessment.claim.claim_id}, sent "
            f"{assessment.claim.submitted_on.isoformat()}"
        )
    else:
        lines.append("    claim           none, this charge was never filed")
    lines.append(f"    gaps            {len(assessment.gaps)}")
    if assessment.gaps:
        lines.append(f"    money at stake  {_money(assessment.amount_at_stake)}")
        lines.append(
            f"    can be recovered {_recoverability_text(assessment.recoverability_kind)}"
        )
        lines.append(f"    cost to fix     {_money(assessment.recovery_cost)}")
    else:
        # Nothing is wrong with this charge, so there is nothing to
        # spend on it and nothing to recover. Printing a figure on a
        # clean charge would put money at stake on it that is not at
        # stake, and the headline only counts the broken charges, so
        # the block would be answering a different question from the
        # one above it.
        lines.append("    money at stake  nothing at stake, this charge is clean")
        lines.append("    can be recovered clean, nothing is wrong with it")
        lines.append("    cost to fix     nothing to fix")
    lines.append(f"    verdict         {_action_text(assessment.verdict)}")

    if assessment.gaps:
        for gap in assessment.gaps:
            lines.append(f"    gap                {gap.kind.value}")
            lines.append(f"      {gap.reason_text}")
            lines.append(f"      WHAT TO DO        {gap.action_text}")
    else:
        lines.append("    gap                none")

    return lines


def render_charges(
    assessments: tuple[ChargeAssessment, ...],
    policy: Policy,
) -> str:
    """Every charge's block."""
    lines: list[str] = ["THE CHARGES"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_charge(assessment, policy))
    return "\n".join(lines)


def render_patients(
    assessments: tuple[ChargeAssessment, ...],
) -> str:
    """What each patient has on the book.

    The figures are built out of each patient's own charges, so a
    charge belonging to one patient can never be counted against
    another patient's total.
    """
    totals = engine.patient_totals(assessments)
    counts = engine.patient_charge_count(assessments)
    if not totals:
        return "THE PATIENTS\n  every charge in the book is clean"

    names: dict[str, str] = {}
    for assessment in assessments:
        names.setdefault(
            assessment.charge.patient.patient_id,
            assessment.charge.patient.name,
        )

    lines: list[str] = ["THE PATIENTS"]
    for patient_id in sorted(totals, key=lambda key: (-totals[key], key)):
        count = counts[patient_id]
        plural = "charge" if count == 1 else "charges"
        lines.append(
            f"  {patient_id}  {_money(totals[patient_id])}  "
            f"{count} broken {plural}  {names[patient_id]}"
        )
    return "\n".join(lines)


def render_report(
    assessments: tuple[ChargeAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [
        render_book(assessments),
        render_patients(assessments),
        render_charges(assessments, policy),
    ]
    return "\n\n".join(parts)


#: What each kind of gap means.
_GAP_MEANINGS = {
    GapKind.NEVER_SUBMITTED: "the work was done and billed but never claimed",
    GapKind.MISSING_DOCUMENT: "the claim went in without a document the payer asks for",
    GapKind.LATE_FILED: "the claim went in after the payer's timely filing limit",
    GapKind.WRONG_PAYER: "the claim went to a payer that does not owe for the patient",
    GapKind.NO_PRE_AUTHORISATION: "the service was done without the authorisation the payer wants",
    GapKind.CODE_CONTRADICTS: "the paperwork does not support the code that was billed",
}
