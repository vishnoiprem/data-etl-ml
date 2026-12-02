"""What the reader sees.

A report that says which import entries were declared correctly, which
were not, what duty is unpaid, and what the business can claim back for
the entries it overpaid on.
"""

from __future__ import annotations

from euv.engine import (
    entries_needing_action,
    total_duty_shortfall,
    total_penalty,
    total_recoverable,
    total_remedy_cost,
    total_value_over_declared,
    worst_severity,
)
from euv.model import (
    Discrepancy,
    EntryAssessment,
    Policy,
    Resolution,
    Severity,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _units(value: float) -> str:
    """A count of things, not a sum of money.

    A quantity gap is a number of goods. Rendering it as a currency
    amount makes a hundred units read as a hundred dollars, which is
    the sort of thing a reader skims straight past.
    """
    return f"{value:,.0f}"


def _by_severity(
    assessments: tuple[EntryAssessment, ...],
) -> list[EntryAssessment]:
    """The entries, worst first.

    Within one severity the biggest amount at risk comes first, because
    that is the one the reader should open.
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
            -assessment.risk_amount,
            assessment.entry.entry_number,
        ),
    )


def _resolution_text(assessment: EntryAssessment) -> str:
    """What the business should do, in a few words."""
    if assessment.resolution is Resolution.CORRECTED:
        return "correct"
    if assessment.resolution is Resolution.AMEND_THE_ENTRY:
        return "amend the entry"
    if assessment.resolution is Resolution.REQUEST_AMENDMENT:
        return "request an amendment"
    if assessment.resolution is Resolution.LODGE_THE_ENTRY:
        return "lodge the entry"
    if assessment.resolution is Resolution.LATE_LODGEMENT:
        return "late lodgement"
    return "reassess the entry"


def _action_text(assessment: EntryAssessment, policy: Policy) -> str:
    """What the business has to do about this entry, in words."""
    entry = assessment.entry

    if assessment.resolution is Resolution.CORRECTED:
        return (
            f"The entry for {entry.entry_number} was declared at "
            f"{_money(assessment.declared_value)} against an invoice of "
            f"{_money(assessment.invoice_value)}, both on a "
            f"{entry.invoice_basis.value} basis, which is inside the "
            f"tolerance. Nothing to do."
        )

    if assessment.resolution is Resolution.LODGE_THE_ENTRY:
        return (
            f"The entry for {entry.entry_number} was due on "
            f"{entry.due_on.isoformat()} and has not been lodged, "
            f"{assessment.days_overdue} days after it was due. The "
            f"declaration itself is right, but the goods are being held "
            f"without a declaration, which is what the storage charges "
            f"and the interest on the duty accrue against. Lodge it now: "
            f"{_money(assessment.remedy_cost)} of cost has run up so far."
        )

    if assessment.resolution is Resolution.LATE_LODGEMENT:
        return (
            f"The entry for {entry.entry_number} was due on "
            f"{entry.due_on.isoformat()} and was lodged on "
            f"{entry.lodged_on.isoformat()}, "
            f"{assessment.days_overdue} days late. The declaration "
            f"itself is right, so there is nothing to amend, but the "
            f"delay is what the storage charges and the interest on the "
            f"duty accrue against: {_money(assessment.remedy_cost)} has "
            f"run up. Check what the late lodgement cost and claim it "
            f"back if it was not charged correctly."
        )

    if assessment.resolution is Resolution.REASSESS:
        recoverable = assessment.recoverable
        if recoverable > 0.0:
            return (
                f"The entry for {entry.entry_number} was declared at "
                f"{_money(assessment.declared_value)} against an invoice of "
                f"{_money(assessment.invoice_value)}, so it was declared "
                f"too high. That is {_money(recoverable)} of duty that was "
                f"overpaid and can be claimed back: ask for a reassessment "
                f"of the entry."
            )
        return (
            f"The entry for {entry.entry_number} was declared at "
            f"{_money(assessment.declared_value)} against an invoice of "
            f"{_money(assessment.invoice_value)}, so it was declared "
            f"too high. No duty can be claimed back, because the goods "
            f"carry no duty, but {_money(assessment.value_over_declared)} "
            f"of value was overstated and that is cash the business has "
            f"tied up at the border that it does not owe. Ask for a "
            f"reassessment so the entry comes down to what the invoice "
            f"says."
        )

    if assessment.discrepancy is Discrepancy.BASIS_MISMATCH:
        return (
            f"The entry for {entry.entry_number} was declared under a "
            f"different tariff code to the one on the invoice, so the "
            f"duty was assessed on the wrong rate: "
            f"{_money(assessment.duty_at_declared_codes)} was assessed "
            f"where {_money(assessment.duty_assessed)} should have been. "
            f"The value itself was right. Ask customs to amend the entry "
            f"so the code matches the goods."
        )

    if assessment.discrepancy is Discrepancy.QUANTITY_MISMATCH:
        return (
            f"The entry for {entry.entry_number} declares a quantity that "
            f"does not match the invoice, by "
            f"{_units(assessment.quantity_gap)} units. The declared total "
            f"may come to the same figure, but the entry does not describe "
            f"the goods that were invoiced, and that is what a "
            f"misdeclaration is. The goods the entry left out are worth "
            f"{_money(assessment.quantity_value_gap)} with the duty on "
            f"them. Ask customs to amend the quantity on the entry to "
            f"match the invoice."
        )

    if assessment.resolution is Resolution.REQUEST_AMENDMENT:
        return (
            f"The entry for {entry.entry_number} was declared at "
            f"{_money(assessment.declared_value)} against an invoice of "
            f"{_money(assessment.invoice_value)}. The entry has already "
            f"been accepted, so the value cannot be changed on the entry "
            f"itself: ask customs for an amendment, and expect the "
            f"shortfall of {_money(assessment.duty_shortfall)} in duty "
            f"and the penalty of {_money(assessment.penalty)} that "
            f"goes with it to be assessed."
        )

    if assessment.duty_shortfall <= 0.0:
        return (
            f"The entry for {entry.entry_number} was declared at "
            f"{_money(assessment.declared_value)} against an invoice of "
            f"{_money(assessment.invoice_value)}, which is "
            f"{_money(assessment.value_gap)} short. The duty came out "
            f"the same, because duty falls on the value of the goods "
            f"and the gap is elsewhere in the entry, so there is no "
            f"duty unpaid on this one. The declared value is still wrong "
            f"on its face, and a wrong declared value is what gets an "
            f"entry queried, so amend the entry before it is accepted."
        )

    return (
        f"The entry for {entry.entry_number} was declared at "
        f"{_money(assessment.declared_value)} against an invoice of "
        f"{_money(assessment.invoice_value)}, which is "
        f"{_money(assessment.value_gap)} short. The duty that should "
        f"have been paid is {_money(assessment.duty_assessed)} and "
        f"{_money(assessment.duty_paid)} was paid, so "
        f"{_money(assessment.duty_shortfall)} of duty was not. Amend the "
        f"entry before it is accepted: once it is accepted the duty and "
        f"the penalty of {_money(assessment.penalty)} both have to be "
        f"sought as an amendment."
    )


def render_book(
    assessments: tuple[EntryAssessment, ...],
    policy: Policy,
) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["IMPORT ENTRY VALUE ACCURACY"]

    entry_count = len(assessments)
    action = entries_needing_action(assessments)
    correct = entry_count - len(action)
    lines.append("")
    lines.append(f"  {entry_count} import entries")
    lines.append(f"  {correct} of them were declared correctly")
    lines.append(f"  {len(action)} of them need something done about them")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(sum(a.invoice_value for a in assessments))} of value "
        f"came in across the book, on a cif basis"
    )
    lines.append(
        f"  {_money(sum(a.declared_value for a in assessments))} of value "
        f"was declared"
    )
    lines.append(
        f"  {_money(total_duty_shortfall(assessments))} of duty was "
        f"declared short"
    )
    lines.append(
        f"  {_money(total_penalty(assessments))} is the penalty that "
        f"goes with it"
    )
    lines.append(
        f"  {_money(total_recoverable(assessments))} of duty was "
        f"overpaid and can be claimed back"
    )
    lines.append(
        f"  {_money(total_value_over_declared(assessments))} of value was "
        f"declared above what the invoices say"
    )
    lines.append(
        f"  {_money(total_remedy_cost(assessments))} is what it costs to "
        f"put the {len(action)} entries right"
    )

    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    lines.append("  the figures are the money at risk on each entry")
    for assessment in _by_severity(assessments):
        if assessment.discrepancy is Discrepancy.NONE:
            continue
        lines.append(
            f"  {assessment.entry.entry_number}  "
            f"{_money(assessment.risk_amount)}  "
            f"{assessment.severity.value}  "
            f"{_resolution_text(assessment)}  "
            f"{assessment.discrepancy.value}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if assessment.discrepancy is Discrepancy.NONE:
            continue
        lines.append(f"  {assessment.entry.entry_number}")
        lines.append(f"    {_action_text(assessment, policy)}")

    lines.append("")
    lines.append("WHAT CAN BE CLAIMED BACK")
    recoverable_entries = [
        a for a in _by_severity(assessments) if a.recoverable > 0.0
    ]
    if not recoverable_entries:
        lines.append(
            "  nothing: no entry was over-declared on a line that carries duty"
        )
    for assessment in recoverable_entries:
        lines.append(f"  {assessment.entry.entry_number}")
        lines.append(
            f"    The entry for {assessment.entry.entry_number} was "
            f"declared at {_money(assessment.declared_value)} against an "
            f"invoice of {_money(assessment.invoice_value)}, so "
            f"{_money(assessment.recoverable)} of duty was overpaid. "
            f"Ask for a reassessment."
        )

    lines.append("")
    lines.append("WHAT THE RESOLUTIONS MEAN")
    for resolution in Resolution:
        lines.append(f"  {resolution.value:<22} {_RESOLUTION_MEANINGS[resolution]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of duty was not paid")
    lines.append("  high         a meaningful amount of duty was not paid")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_entry(
    assessment: EntryAssessment,
    policy: Policy,
) -> list[str]:
    """One entry's block."""
    entry = assessment.entry
    lines: list[str] = [f"  {entry.entry_number}"]
    lodged_on = entry.lodged_on.isoformat() if entry.lodged_on else "not lodged"
    lines.append(f"    lodged          {lodged_on}")
    lines.append(f"    invoice basis   {entry.invoice_basis.value}")
    lines.append(f"    declared basis  {entry.basis.value}")
    lines.append(f"    invoice value   {_money(assessment.invoice_value)}")
    lines.append(f"    declared value  {_money(assessment.declared_value)}")
    lines.append(f"    value gap       {_money(assessment.value_gap)}")
    lines.append(f"    gap as a share  {assessment.value_gap_ratio:.4f}")
    lines.append(f"    quantity gap    {_units(assessment.quantity_gap)} units")
    lines.append(f"    duty assessed   {_money(assessment.duty_assessed)}")
    lines.append(
        f"    duty at codes   {_money(assessment.duty_at_declared_codes)}"
    )
    lines.append(f"    duty paid       {_money(assessment.duty_paid)}")
    lines.append(f"    duty short      {_money(assessment.duty_shortfall)}")
    lines.append(f"    penalty         {_money(assessment.penalty)}")
    lines.append(f"    recoverable     {_money(assessment.recoverable)}")
    lines.append(f"    over declared   {_money(assessment.value_over_declared)}")
    lines.append(f"    to put it right {_money(assessment.remedy_cost)}")
    lines.append(f"    tariff match    {'yes' if not assessment.tariff_mismatch else 'no'}")
    lines.append(f"    overdue         {'yes' if assessment.overdue else 'no'}")
    lines.append(f"    verdict         {_resolution_text(assessment)}")
    return lines


def render_entries(
    assessments: tuple[EntryAssessment, ...],
    policy: Policy,
) -> str:
    """Every entry's block."""
    lines: list[str] = ["THE ENTRIES"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_entry(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[EntryAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments, policy), render_entries(assessments, policy)]
    return "\n\n".join(parts)


#: What each resolution means.
_RESOLUTION_MEANINGS = {
    Resolution.CORRECTED: "the entry was declared correctly",
    Resolution.AMEND_THE_ENTRY: "the entry can still be amended",
    Resolution.REQUEST_AMENDMENT: "the entry is accepted and needs an amendment",
    Resolution.REASSESS: "the entry was declared too high",
    Resolution.LODGE_THE_ENTRY: "the entry is late and has not been lodged",
    Resolution.LATE_LODGEMENT: "the entry was lodged late",
}
