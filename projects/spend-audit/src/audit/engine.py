"""The audit: what went out, what should have gone out, and what differs.

The audit works in four steps.

1. **The duplicates are found first.** A payment run that is run
   twice produces two payments that look like one payment twice, and
   they have to be found before the matching, because a duplicate
   pair must not be matched to two different invoices. That would
   turn one duplicate into two short payments, and the merchant
   would be chasing the supplier for money they have already been
   given twice over.

2. **The invoices are matched to the payments.** A payment that
   quotes an invoice reference claims that invoice, and the claim
   holds: a payment without a reference, which can only be matched
   on the amount and the supplier, must not take an invoice that a
   referenced payment has named.

3. **What is left over is reported.** An invoice with no payment is
   unpaid, and a payment with no invoice is money that went out that
   cannot be explained.

4. **The findings are put in the order they should be dealt with.**
   A duplicate that can be reversed is worth a phone call today. A
   duplicate that has gone out on a bank transfer is a loss, and
   needs writing off rather than chasing. An overpayment to a
   supplier who does not know about it might be corrected on the next
   invoice.
"""

from __future__ import annotations

from datetime import date

from .model import (
    AuditPolicy,
    AuditResult,
    ClosedOffer,
    EarlyPaymentDecision,
    EarlyPaymentResult,
    Finding,
    Match,
    MatchStatus,
    Payment,
    SupplierInvoice,
)

#: The days in a year, for the cost of the cash.
#:
#: The cost of cash is quoted as a share for a year, so turning it
#: into a cost for a number of days means dividing by this.
DAYS_IN_YEAR = 365.0


def _reference_matches(invoice: SupplierInvoice, payment: Payment) -> bool:
    """Whether a payment is claiming this invoice.

    A reference is a claim on one specific invoice, and it holds that
    claim. The payment names the invoice and the supplier, and both
    have to agree: a reference that names an invoice belonging to a
    different supplier is not a claim on it.
    """
    if not payment.invoice_number:
        return False
    if payment.invoice_number != invoice.number:
        return False
    return payment.supplier.name == invoice.supplier.name


def find_duplicates(
    payments: list[Payment], policy: AuditPolicy
) -> list[Finding]:
    """The payments that went out twice.

    Two payments are duplicates when they are the same money going
    out twice: the same amount, to the same supplier, within a few
    days of each other. The reference is the strong signal, because
    two payments quoting the same invoice number are the same
    payment twice, whatever the amount. The amount and the supplier
    are the weaker signal, because a supplier can genuinely invoice
    the same amount twice in a week.
    """
    findings: list[Finding] = []
    claimed: set[int] = set()

    ordered = sorted(payments, key=lambda p: (p.paid_on, p.reference))

    for i, first in enumerate(ordered):
        if i in claimed:
            continue

        for j, second in enumerate(ordered):
            if j <= i or j in claimed:
                continue

            same_reference = (
                first.invoice_number
                and first.invoice_number == second.invoice_number
            )
            same_amount = abs(first.amount - second.amount) <= policy.duplicate_tolerance
            close_in_time = (
                abs((first.paid_on - second.paid_on).days) <= policy.duplicate_window_days
            )
            same_supplier = first.supplier.name == second.supplier.name

            if not (same_supplier and close_in_time):
                continue
            if not (same_reference or same_amount):
                continue

            findings.append(
                Finding(
                    kind="duplicate payment",
                    amount=first.amount,
                    detail=(
                        f"Paid twice to {first.supplier.name}: "
                        f"{first.reference} on {first.paid_on:%d %b %Y} and "
                        f"{second.reference} on {second.paid_on:%d %b %Y}"
                    ),
                    payments=[first, second],
                )
            )
            claimed.add(i)
            claimed.add(j)
            break

    return findings


def _match_invoice_to_payment(
    invoice: SupplierInvoice,
    payment: Payment,
    policy: AuditPolicy,
) -> Match:
    """How one invoice and one payment line up."""
    difference = payment.amount - invoice.amount

    if abs(difference) <= policy.duplicate_tolerance:
        return Match(
            invoice=invoice,
            payment=payment,
            status=MatchStatus.MATCHED,
            difference=0.0,
        )
    if difference > 0:
        return Match(
            invoice=invoice,
            payment=payment,
            status=MatchStatus.OVERPAID,
            difference=difference,
        )
    return Match(
        invoice=invoice,
        payment=payment,
        status=MatchStatus.SHORT,
        difference=difference,
    )


def audit(
    invoices: list[SupplierInvoice],
    payments: list[Payment],
    policy: AuditPolicy | None = None,
    as_of: date | None = None,
) -> AuditResult:
    """Audit what went out against what was owed."""
    policy = policy or AuditPolicy()
    if as_of is None:
        as_of = date.today()

    result = AuditResult(as_of=as_of)
    result.invoices = list(invoices)
    result.payments = list(payments)

    # --- the duplicates are found first ------------------------------
    # A duplicate pair must not be matched to two invoices, or one
    # duplicate becomes two short payments.
    duplicates = find_duplicates(payments, policy)
    duplicate_payments: set[int] = set()
    for finding in duplicates:
        for payment in finding.payments:
            duplicate_payments.add(id(payment))

    # An invoice that was paid, and paid twice, was paid. It is
    # reported as a duplicate and as nothing else, because an invoice
    # that was paid and is also reported as unpaid says the merchant
    # still owes the supplier, and a merchant who believes their own
    # report will pay it a third time.
    duplicated_invoices: set[str] = set()
    for finding in duplicates:
        for payment in finding.payments:
            if payment.invoice_number:
                duplicated_invoices.add(payment.invoice_number)

    # --- the invoices are matched to the payments --------------------
    unmatched_invoices = list(invoices)
    unmatched_payments = [
        p for p in payments if id(p) not in duplicate_payments
    ]

    # The payments that quote a reference go first, and they claim
    # the invoice they name.
    for payment in sorted(unmatched_payments, key=lambda p: p.paid_on):
        if not payment.invoice_number:
            continue

        candidates = [
            invoice
            for invoice in unmatched_invoices
            if _reference_matches(invoice, payment)
        ]
        if not candidates:
            continue

        invoice = min(candidates, key=lambda i: (i.due_on, i.number))
        result.matches.append(_match_invoice_to_payment(invoice, payment, policy))
        unmatched_invoices.remove(invoice)
        unmatched_payments.remove(payment)

    # The payments that do not quote a reference take what is left,
    # matched on the amount and the supplier.
    for payment in sorted(unmatched_payments, key=lambda p: p.paid_on):
        candidates = [
            invoice
            for invoice in unmatched_invoices
            if invoice.supplier.name == payment.supplier.name
            and abs(payment.amount - invoice.amount) <= policy.duplicate_tolerance
        ]
        if not candidates:
            continue

        invoice = min(candidates, key=lambda i: (i.due_on, i.number))
        result.matches.append(_match_invoice_to_payment(invoice, payment, policy))
        unmatched_invoices.remove(invoice)
        unmatched_payments.remove(payment)

    # --- what is left over -------------------------------------------
    result.unmatched_payments = unmatched_payments

    # An invoice that is too old to chase is not something the
    # merchant is going to do anything about, so it is not reported
    # as unpaid. It is not money they have saved; it is money they
    # have decided to write off.
    unpaid = []
    for invoice in unmatched_invoices:
        if invoice.number in duplicated_invoices:
            continue
        age = (as_of - invoice.due_on).days
        if invoice.disputed:
            continue
        if age > policy.write_off_days:
            continue
        unpaid.append(invoice)

    result.unpaid = unpaid

    # --- the findings ------------------------------------------------
    result.findings = _build_findings(result, duplicates, policy, as_of)

    return result


def _build_findings(
    result: AuditResult,
    duplicates: list[Finding],
    policy: AuditPolicy,
    as_of: date,
) -> list[Finding]:
    """The findings, in the order they should be dealt with.

    The order is by how much money is at stake, and then by how
    quickly it can be got back. A duplicate that can be reversed is
    worth a phone call today; a duplicate that has gone out on a bank
    transfer is money lost, and it is put with the other losses so
    that the merchant can write it off rather than chase it.
    """
    findings: list[Finding] = []

    for finding in duplicates:
        findings.append(finding)

    for match in result.breaks:
        invoice = match.invoice
        if match.status is MatchStatus.OVERPAID:
            findings.append(
                Finding(
                    kind="overpayment",
                    amount=match.difference,
                    detail=(
                        f"Paid {match.payment.amount:,.2f} for {invoice.number} "
                        f"from {invoice.supplier.name}, which billed "
                        f"{invoice.amount:,.2f}"
                    ),
                    invoice=invoice,
                    payments=[match.payment] if match.payment else [],
                )
            )
        else:
            findings.append(
                Finding(
                    kind="short payment",
                    amount=-match.difference,
                    detail=(
                        f"Paid {match.payment.amount:,.2f} for {invoice.number} "
                        f"from {invoice.supplier.name}, which billed "
                        f"{invoice.amount:,.2f}"
                    ),
                    invoice=invoice,
                    payments=[match.payment] if match.payment else [],
                )
            )

    for invoice in result.unpaid:
        findings.append(
            Finding(
                kind="unpaid invoice",
                amount=invoice.amount,
                detail=(
                    f"{invoice.number} from {invoice.supplier.name}, "
                    f"{invoice.amount:,.2f}, due {invoice.due_on:%d %b %Y}"
                ),
                invoice=invoice,
            )
        )

    for payment in result.unmatched_payments:
        findings.append(
            Finding(
                kind="payment with no invoice",
                amount=payment.amount,
                detail=(
                    f"Paid {payment.amount:,.2f} to {payment.supplier.name} "
                    f"on {payment.paid_on:%d %b %Y}, with nothing to match it to"
                ),
                payments=[payment],
            )
        )

    # The most money first, and a duplicate that can be reversed
    # before one that cannot, because it is the one worth chasing.
    def urgency(finding: Finding) -> tuple[int, int, float]:
        reversible = 1 if (finding.payments and finding.payments[0].method.is_reversible) else 0
        return (-int(finding.amount >= policy.minimum_amount), -reversible, -finding.amount)

    findings.sort(key=urgency)
    return findings


def early_payment_opportunities(
    invoices: list[SupplierInvoice],
    policy: AuditPolicy | None = None,
    as_of: date | None = None,
) -> EarlyPaymentResult:
    """Which invoices are worth paying early, and which are not.

    This is a different question from the audit. The audit asks what
    went out and whether it should have; this asks what has not gone
    out yet and whether it should go earlier. A merchant who pays
    every invoice the day it lands has given away the use of its cash
    for nothing, and one who takes every early payment discount is
    paying to borrow money it already has.

    The discount is worth having only if it beats the cost of the
    cash for the days it saves, and the two have to be measured over
    the same days or the comparison is meaningless. The discount is
    offered for paying ``early_payment_days`` early, so that is the
    number of days the cash is tied up, and that is the number of
    days the cost of the cash is charged over.

    Two things have to be true before there is a decision to make.
    The offer has to still be open: the last day to pay and still
    get the discount is the due date less the window, and if that
    day has passed then the merchant gets no discount and there is
    nothing to weigh. And the invoice has to still be payable, which
    rules out the disputed ones and the ones so old they have been
    written off.

    The two cancel, because both scale with the size of the invoice.
    What decides the answer is the discount against the cost of the
    cash for the same number of days, and the invoice amount only
    scales the result up or down. That is worth knowing: it means a
    merchant can tell whether an offer is worth taking without doing
    the arithmetic on each invoice separately.
    """
    policy = policy or AuditPolicy()
    if as_of is None:
        as_of = date.today()

    decisions: list[EarlyPaymentDecision] = []
    closed: list[ClosedOffer] = []

    for invoice in invoices:
        # An invoice with no early payment offer has nothing to
        # decide. A window of zero days is caught by the window
        # check below, because an offer to pay on the due date is
        # not an early payment.
        if invoice.early_payment_discount <= 0:
            continue

        # The invoice has to still be payable. One that is already
        # paid, or disputed, or written off as too old to chase, is
        # not a decision anybody can take.
        if invoice.disputed:
            continue
        age = (as_of - invoice.due_on).days
        if age > policy.write_off_days:
            continue

        # The offer has to still be open. A supplier who offers a
        # discount for paying thirty days early on a bill that falls
        # due in five days has closed that offer before the invoice
        # even arrived: there is no day on which the merchant can
        # pay thirty days early. Telling the merchant to take a
        # discount it can no longer take is worse than saying
        # nothing, because the report is what the merchant acts on.
        window = invoice.early_payment_window(as_of)
        if window <= 0:
            # The offer is gone, but the merchant was sent it and
            # will go looking for it. Saying that it closed, and
            # when, is more useful than leaving it out.
            closed.append(
                ClosedOffer(
                    invoice=invoice,
                    discount=invoice.amount * invoice.early_payment_discount,
                    closed_on=invoice.early_payment_date(),
                )
            )
            continue

        discount = invoice.amount * invoice.early_payment_discount
        cost_of_early = (
            invoice.amount
            * policy.cost_of_cash
            * (window / DAYS_IN_YEAR)
        )

        decisions.append(
            EarlyPaymentDecision(
                invoice=invoice,
                discount=discount,
                cost_of_early=cost_of_early,
                net=discount - cost_of_early,
                days_early=window,
            )
        )

    # The ones worth doing first, because a decision worth taking is
    # worth taking soon, and then the ones that are not, because a
    # discount that does not pay for itself is worth putting down.
    decisions.sort(key=lambda d: (-d.net, d.invoice.due_on, d.invoice.number))
    closed.sort(key=lambda c: (c.closed_on, c.invoice.number))
    return EarlyPaymentResult(decisions=decisions, closed=closed)
