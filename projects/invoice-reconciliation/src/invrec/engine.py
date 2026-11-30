"""The reconciliation: matching invoices against payments.

Two things have to be got right here, and both are easy to get wrong:

- **The pairing.** A customer who pays without quoting a reference has
  to be matched on the amount, and where several invoices have the
  same amount the one that is due soonest is the one that was paid.
  Matching on the amount alone and taking the first invoice that fits
  puts payments against the wrong invoices whenever a customer has two
  invoices for the same amount.

- **The findings.** A payment that falls short, a payment that comes
  to more than was owed, and a payment that arrived after the due
  date are all different problems, and they are reported differently.
  A late payment that was the right amount is not a break in the
  sense that a short payment is: the money arrived, the merchant just
  had it late.
"""

from __future__ import annotations

from datetime import date

from .model import (
    Chase,
    Invoice,
    Match,
    MatchPolicy,
    MatchStatus,
    Payment,
    Reconciliation,
)


def _reference_matches(invoice: Invoice, payment: Payment) -> bool:
    """Whether the customer quoted the right reference.

    The comparison ignores case and the spaces people put in
    references, because a customer who wrote "INV 1042" when the
    invoice said "INV-1042" has quoted the reference.
    """
    if not invoice.reference or not payment.reference:
        return False
    return _normalise(invoice.reference) == _normalise(payment.reference)


def _normalise(reference: str) -> str:
    """A reference reduced to the characters that carry meaning."""
    return "".join(ch for ch in reference.upper() if ch.isalnum())


def _status(invoice: Invoice, payment: Payment, policy: MatchPolicy) -> MatchStatus:
    """What happened to this pair.

    A late payment is reported as late even when the amount is right,
    because the two problems are different. A payment that is both
    short and late is reported as short: the money that is missing
    matters more than the days it was late.
    """
    if policy.is_short(invoice, payment):
        return MatchStatus.SHORT
    if policy.is_overpaid(invoice, payment):
        return MatchStatus.OVERPAID
    if not policy.is_on_time(invoice, payment):
        return MatchStatus.LATE
    return MatchStatus.MATCHED


def _match_invoice_to_payment(
    invoice: Invoice, payment: Payment, policy: MatchPolicy
) -> Match:
    """The pair, and what is wrong with it."""
    status = _status(invoice, payment, policy)
    return Match(
        invoice=invoice,
        payment=payment,
        status=status,
        difference=payment.amount - invoice.amount,
    )


def reconcile(
    invoices: list[Invoice],
    payments: list[Payment],
    policy: MatchPolicy | None = None,
    as_of: date | None = None,
) -> Reconciliation:
    """Match the invoices against the payments.

    Payments that quote a reference are matched first, because the
    reference is certain. The rest are matched on the amount, taking
    the invoice that was due soonest, because that is the one the
    customer was most likely paying.
    """
    policy = policy or MatchPolicy()
    if as_of is None:
        as_of = date.today()

    result = Reconciliation(as_of=as_of)

    unmatched_invoices = list(invoices)
    unmatched_payments = list(payments)

    # The invoices that have been written off are taken out before
    # anything is matched. An invoice that is older than the
    # write-off window has been written off deliberately, and a
    # payment that happens to be the right amount is not that
    # invoice being paid. Leaving them in means a written-off
    # invoice gets matched, and the report then says the customer
    # paid late on an invoice they never paid.
    write_offs = [
        invoice
        for invoice in unmatched_invoices
        if not _worth_chasing(invoice, as_of, policy)
    ]
    for invoice in write_offs:
        unmatched_invoices.remove(invoice)
    result.written_off = write_offs

    # --- the payments that quote a reference ------------------------

    # These go first, and they claim the invoice they name. A
    # reference is a claim on one specific invoice, and it holds that
    # claim: a payment without a reference, which can only be matched
    # on the amount, must not take an invoice that a referenced
    # payment has named.
    for payment in sorted(unmatched_payments, key=lambda p: p.received_on):
        if not payment.reference:
            continue

        candidates = [
            invoice
            for invoice in unmatched_invoices
            if _reference_matches(invoice, payment)
        ]
        if not candidates:
            continue

        # Where several invoices carry the same reference, which is
        # unusual but happens with a re-issued invoice, the one that
        # is due soonest is the one paid.
        invoice = min(candidates, key=lambda i: (i.due_on, i.number))
        result.matches.append(_match_invoice_to_payment(invoice, payment, policy))
        unmatched_invoices.remove(invoice)
        unmatched_payments.remove(payment)

    # --- the payments that do not quote a reference -----------------

    # These are matched on the amount alone, against the invoices
    # that nothing has claimed.
    for payment in sorted(unmatched_payments, key=lambda p: p.received_on):
        if payment.reference:
            continue

        candidates = [
            invoice
            for invoice in unmatched_invoices
            if abs(payment.amount - invoice.amount) <= policy.tolerance_amount
        ]
        if not candidates:
            continue

        # The invoice that was due soonest is the one that was paid.
        # A customer with two invoices for the same amount pays the
        # older one first, and matching on the wrong one makes the
        # report say an invoice is unpaid when it is not.
        invoice = min(candidates, key=lambda i: (i.due_on, i.number))
        result.matches.append(_match_invoice_to_payment(invoice, payment, policy))
        unmatched_invoices.remove(invoice)
        unmatched_payments.remove(payment)

    result.unmatched_invoices = unmatched_invoices
    result.unmatched_payments = unmatched_payments

    return result


def chase_list(
    result: Reconciliation, policy: MatchPolicy | None = None
) -> list[Chase]:
    """The invoices worth chasing, and what is owed on each.

    An invoice is worth chasing when the customer owes money on it and
    it is not so old that it has to be written off. An invoice that
    was paid late is not chased for the money, because the money
    arrived; it is chased for the interest if there is any.

    The amount carried is what is owed, which for a short payment is
    the shortfall. Chasing a customer for the whole invoice when they
    have already paid most of it is how a merchant loses them.
    """
    policy = policy or MatchPolicy()

    chase: list[Chase] = []

    for invoice in result.unmatched_invoices:
        if _worth_chasing(invoice, result.as_of, policy):
            chase.append(Chase(invoice=invoice, amount_owed=invoice.amount))

    for match in result.matches:
        if match.status is MatchStatus.SHORT:
            if _worth_chasing(match.invoice, result.as_of, policy):
                chase.append(
                    Chase(invoice=match.invoice, amount_owed=-match.difference)
                )

    return chase


def _worth_chasing(invoice: Invoice, as_of: date, policy: MatchPolicy) -> bool:
    """Whether an invoice is still worth chasing.

    An invoice that is too old has to be written off. A write-off is
    not a failure to chase; it is a decision that chasing it no
    longer pays, and it is taken deliberately rather than by letting
    the invoice sit.
    """
    if invoice.amount < policy.minimum_to_chase:
        return False
    age = (as_of - invoice.due_on).days
    return age <= policy.write_off_days
