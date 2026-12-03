"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from p2p.engine import (
    exception_count,
    exception_counts,
    total_discount_at_risk,
    total_exposure,
    total_recoverable,
    worst_severity,
)
from p2p.model import (
    Action,
    ExceptionKind,
    InvoiceAssessment,
    Policy,
    Severity,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[InvoiceAssessment, ...],
) -> list[InvoiceAssessment]:
    """The invoices, worst first.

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
            assessment.invoice.invoice_number,
        ),
    )


def _action_text(assessment: InvoiceAssessment) -> str:
    """What the business should do, in a few words."""
    if assessment.action is Action.PAY:
        return "pay it as it is"
    if assessment.action is Action.HOLD:
        return "hold the payment"
    if assessment.action is Action.REQUEST_CREDIT_NOTE:
        return "ask for a credit note"
    if assessment.action is Action.PAY_AND_TAKE_DISCOUNT:
        return "pay now and take the discount"
    if assessment.action is Action.RECOVER:
        return "get the money back"
    return "apply it as a credit"


def render_book(assessments: tuple[InvoiceAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["P2P INVOICE EXCEPTION RESOLVER"]

    invoice_count = len(assessments)
    clean = sum(1 for assessment in assessments if assessment.is_clean)
    hold = sum(1 for assessment in assessments if assessment.action is Action.HOLD)
    credit = sum(
        1 for assessment in assessments if assessment.action is Action.APPLY_CREDIT
    )
    recover = sum(
        1 for assessment in assessments if assessment.action is Action.RECOVER
    )
    lines.append("")
    lines.append(f"  {invoice_count} invoices in the book")
    lines.append(f"  {clean} of them are clean")
    lines.append(f"  {hold} of them need the payment held")
    lines.append(f"  {recover} of them are money to get back")
    lines.append(f"  {credit} of them are credit notes, not invoices to pay")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    covered = exception_count(assessments)
    lines.append(
        f"  {_money(total_exposure(assessments))} is what it costs to leave "
        f"the {covered} invoices with exceptions on them alone"
    )
    lines.append(
        f"  {_money(total_recoverable(assessments))} of that can be got back "
        f"from the same {covered} invoices"
    )
    lines.append(
        f"  {_money(total_discount_at_risk(assessments))} of discount is still "
        f"on the table if the business pays on time"
    )

    counts = exception_counts(assessments)
    found = ", ".join(
        f"{count} {kind.value}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the exceptions on the book are: {found}")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if not assessment.exceptions:
            continue
        kinds = ", ".join(
            sorted({exception.kind.value for exception in assessment.exceptions})
        )
        lines.append(
            f"  {assessment.invoice.invoice_number}  "
            f"{_money(assessment.amount_at_stake)}  "
            f"{assessment.severity.value}  "
            f"{_action_text(assessment)}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.exceptions:
            continue
        invoice = assessment.invoice
        lines.append(f"  {invoice.invoice_number}")
        lines.append(f"    {_action_text(assessment).capitalize()}.")
        for exception in assessment.exceptions:
            lines.append(f"      {exception.reason_text}")
            lines.append(f"      WHAT TO DO        {exception.action_text}")

    lines.append("")
    lines.append("WHAT THE EXCEPTIONS MEAN")
    for kind in ExceptionKind:
        lines.append(f"  {kind.value:<20} {_EXCEPTION_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is at stake on this one")
    lines.append("  high         a meaningful amount is at stake on this one")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_invoice(
    assessment: InvoiceAssessment,
    policy: Policy,
) -> list[str]:
    """One invoice's block."""
    invoice = assessment.invoice
    lines: list[str] = [f"  {invoice.invoice_number}"]
    lines.append(f"    supplier         {invoice.supplier_code}")
    lines.append(f"    invoice total    {_money(invoice.total)}")
    lines.append(f"    invoice date     {invoice.invoice_date.isoformat()}")
    lines.append(f"    due date         {invoice.due_date.isoformat()}")
    if invoice.po_number:
        lines.append(f"    purchase order   {invoice.po_number}")
    lines.append(f"    exceptions       {len(assessment.exceptions)}")
    lines.append(f"    money at stake   {_money(assessment.exposure)}")
    if assessment.discount_available and assessment.discount_deadline is not None:
        lines.append(
            f"    discount         {_money(assessment.discount_amount)}, "
            f"available until {assessment.discount_deadline.isoformat()}"
        )
    elif assessment.discount_amount > 0 and assessment.discount_deadline is not None:
        lines.append(
            f"    discount         {_money(assessment.discount_amount)}, "
            f"deadline was {assessment.discount_deadline.isoformat()}"
        )
    else:
        lines.append("    discount         none")
    lines.append(f"    verdict          {_action_text(assessment)}")

    if assessment.exceptions:
        for exception in assessment.exceptions:
            lines.append(f"    exception           {exception.kind.value}")
            lines.append(f"      {exception.reason_text}")
            lines.append(f"      WHAT TO DO        {exception.action_text}")
    else:
        lines.append("    exception           none")

    return lines


def render_invoices(
    assessments: tuple[InvoiceAssessment, ...],
    policy: Policy,
) -> str:
    """Every invoice's block."""
    lines: list[str] = ["THE INVOICES"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_invoice(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[InvoiceAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_invoices(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of exception means.
_EXCEPTION_MEANINGS = {
    ExceptionKind.PRICE_VARIANCE: "the invoice price is not the agreed price",
    ExceptionKind.SHORT_RECEIPT: "the goods did not all arrive",
    ExceptionKind.DUPLICATE: "the invoice has already been paid",
    ExceptionKind.PAST_DUE: "the invoice is past its payment date",
    ExceptionKind.DISCOUNT_MISSED: "the early payment discount has been missed",
    ExceptionKind.NO_PO: "the invoice has no purchase order behind it",
    ExceptionKind.NO_CONTRACT: "the supplier has no live contract",
    ExceptionKind.WRONG_TAX: "the tax is not the tax the contract says",
    ExceptionKind.CREDIT_NOTE: "it is a credit note, not an invoice to pay",
}
