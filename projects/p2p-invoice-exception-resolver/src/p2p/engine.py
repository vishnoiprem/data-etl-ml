"""The judgement.

Which invoices are exceptions, what each one costs, and what the
business should do about it.
"""

from __future__ import annotations

from datetime import date, timedelta

from p2p.model import (
    Action,
    Book,
    Exception,
    ExceptionKind,
    GoodsReceipt,
    Invoice,
    InvoiceAssessment,
    InvoiceLine,
    Payment,
    Policy,
    PurchaseOrder,
    Severity,
    Supplier,
)

#: The kinds that mean the business should not pay yet without asking
#: the supplier something first.
_HOLD_KINDS = (
    ExceptionKind.DUPLICATE,
    ExceptionKind.NO_PO,
    ExceptionKind.NO_CONTRACT,
    ExceptionKind.WRONG_TAX,
    ExceptionKind.SHORT_RECEIPT,
)

#: The kinds where there is money to get back from the supplier.
_RECOVERABLE_KINDS = (
    ExceptionKind.DUPLICATE,
    ExceptionKind.PRICE_VARIANCE,
    ExceptionKind.WRONG_TAX,
)


def _days_between(start: date, end: date) -> int:
    """The number of days from one date to another."""
    return (end - start).days


def _review_date(book: Book) -> date:
    """The day the review is done as at.

    Every question about lateness is asked against this day and not
    against the day the code happens to run on, so the same book always
    gives the same answer.
    """
    if book.policy.as_at is not None:
        return book.policy.as_at
    if book.invoices:
        return max(invoice.due_date for invoice in book.invoices)
    return date.today()


def _ordered_line(order: PurchaseOrder, line_ref: str) -> InvoiceLine | None:
    """The line on the order with this reference, if there is one."""
    for ordered in order.lines:
        if ordered.line_ref == line_ref:
            return ordered
    return None


def _received_line(receipt: GoodsReceipt, line_ref: str) -> InvoiceLine | None:
    """The line on the receipt with this reference, if there is one."""
    for received in receipt.lines:
        if received.line_ref == line_ref:
            return received
    return None


def _agreed_price(
    supplier: Supplier | None,
    order: PurchaseOrder | None,
    line: InvoiceLine,
) -> float | None:
    """The price the business agreed to pay for this line.

    The contract price comes first, because a contract is what the
    business signed and a purchase order is only an order. The order's
    own price is used where there is no contract price. Where there is
    neither, there is no agreed price and nothing to compare against.

    A contract that has run out is not a price the business still
    holds, so it is not used here either.
    """
    if (
        supplier is not None
        and supplier.contract_price is not None
        and supplier.contract_active
    ):
        return supplier.contract_price
    if order is not None:
        ordered = _ordered_line(order, line.line_ref)
        if ordered is not None:
            return ordered.unit_price
    return None


def _is_price_variance(
    invoice_price: float,
    agreed_price: float,
    units: float,
    policy: Policy,
) -> bool:
    """Whether a price difference is worth querying.

    The business states its price tolerance as a **percentage of the
    agreed price**. That is the rule, and it is applied on its own.

    The business also has a small money tolerance, and that is a
    *rounding* allowance. Every invoice has a price that is a few
    pence out from the agreed one because of how the supplier rounds
    their price list, and the business has decided that a difference
    of that size is not worth a query. The allowance is applied
    **once**, to the same variance, and it can only ever make a
    variance *more* acceptable, never less.

    Both tests are applied to the same money: the difference across
    the line, not the difference per unit. A business that says "fifty
    pounds" means fifty pounds on the invoice, not fifty pounds on
    every unit. Testing the per-unit difference against a money
    allowance would rescue a variance of ten pounds a unit on a line
    of a hundred units -- a thousand pounds -- because ten is under
    fifty.

    The two rules are combined in one direction only. The percentage
    is what decides. The money allowance is a relief valve on the
    **excess** over the percentage: once the variance is over the
    rate, how much more than the rate is it? If the excess is a
    rounding-scale amount of money, it is rescued; if the excess is
    real money, it is queried.

    So a variance is queried when it is over the percentage tolerance
    **and** the excess over it is more than the money allowance. The
    allowance cannot make a variance that is under the rate into an
    exception, and it is not a second test that a variance has to
    pass as well. And because it applies to the excess rather than
    to the whole difference, it can never rescue a variance that is
    large in proportion: forty percent of a hundred is forty, and
    the excess over the two percent tolerance is thirty-eight, which
    is a great deal more than a fifty pound rounding allowance on a
    one-unit line would normally be. The allowance is compared with
    the money, so on a hundred units it has to cover a hundred units
    worth of excess before it rescues anything.

    The reason the rule is stated as a percentage is that a
    percentage says the same thing about a 3.75 unit and a 40.00
    unit. If the two tolerances were both applied as gates, then a
    variance of 400 on an agreed price of 20,000 -- two percent, and
    well over any sensible money allowance -- would be filed as
    clean, which is plainly not what "two percent" means.

    A price at or below the agreed price is not a variance at all,
    and it is not an exception in the business's favour. It is also
    what keeps the money on a variance positive: the difference is
    worked out on the units that arrived, so a positive difference on
    a positive quantity is positive money. Nothing downstream has to
    check the sign of the money, because nothing downstream can see a
    negative one.
    """
    if invoice_price <= agreed_price:
        return False

    difference = invoice_price - agreed_price
    rate_difference = difference / agreed_price if agreed_price else 0.0

    # Inside the percentage tolerance there is nothing to query. The
    # allowance is not a reason to query a variance either.
    if rate_difference <= policy.price_tolerance_rate:
        return False

    # Over the percentage tolerance. How much money is the excess
    # over the tolerance? The allowance covers the rounding on that
    # excess and nothing more.
    allowed_money = policy.price_tolerance_rate * agreed_price * units
    excess = difference * units - allowed_money
    return excess > policy.price_tolerance_amount


def _price_variance_exceptions(
    invoice: Invoice,
    supplier: Supplier | None,
    order: PurchaseOrder | None,
    receipt: GoodsReceipt | None,
    policy: Policy,
) -> list[Exception]:
    """Where the invoice price is not the price the business agreed to pay.

    The money is worked out on the **quantity that differs**, not on
    the whole invoice. If three units out of a hundred were billed at
    the wrong price, the business stands to lose the difference on three
    units, not on a hundred. Billing the whole invoice inflates every
    number on the book, and it does it most on the invoices where
    exactly one small line is wrong -- which is where the business most
    needs the figure to be right.
    """
    found: list[Exception] = []
    for line in invoice.lines:
        agreed = _agreed_price(supplier, order, line)
        if agreed is None:
            continue

        # Only the units that differ from what was ordered and
        # received are the business's problem. Where the supplier
        # billed more units than arrived, the extra units are the
        # short receipt's business and not this one's, so the price
        # variance is worked out on the units that actually arrived.
        billed_units = line.quantity
        if receipt is not None:
            received = _received_line(receipt, line.line_ref)
            if received is not None:
                billed_units = min(billed_units, received.quantity)

        if billed_units <= 0:
            continue

        if not _is_price_variance(line.unit_price, agreed, billed_units, policy):
            continue

        # The difference is positive because the price check has already
        # said the invoice price is above the agreed one, and the units
        # are positive because a line of no units is not a line. So the
        # money on a variance is positive, and there is no second check
        # on the money to make. If the price check let a price below
        # the agreed one through, the money would come out negative and
        # the report would print a negative amount at stake.
        difference = line.unit_price - agreed
        money = billed_units * difference

        found.append(
            Exception(
                kind=ExceptionKind.PRICE_VARIANCE,
                reason_text=(
                    f"The invoice bills {line.unit_price:,.2f} a unit on line "
                    f"{line.line_ref} and the agreed price is {agreed:,.2f}. "
                    f"The difference is {difference:,.2f} a unit on "
                    f"{billed_units:,.0f} units, so the business would pay "
                    f"{money:,.2f} more than it agreed to."
                ),
                action_text=(
                    f"Query line {line.line_ref} with the supplier and ask "
                    f"for a credit note of {money:,.2f}, or for the invoice "
                    f"to be reissued at {agreed:,.2f} a unit."
                ),
                money_at_stake=money,
                units=billed_units,
            )
        )
    return found


def _short_receipt_exceptions(
    invoice: Invoice,
    order: PurchaseOrder | None,
    receipt: GoodsReceipt | None,
) -> list[Exception]:
    """Where the goods did not all arrive.

    A short receipt is its own exception. It is not also a price
    variance, and the two must not both charge the business for the
    same money. If the supplier billed the agreed price for the units
    that arrived and then billed for units that did not, the money on
    the missing units is the short receipt's money and the price
    variance on the units that arrived is zero.

    So the short receipt charges for the **units that were billed but
    never arrived**, at the **agreed** price, and the price variance
    charges for the **units that arrived at the wrong price**. They
    cannot overlap.

    The missing units are charged at the agreed price rather than the
    price the supplier billed, because if the supplier also billed the
    wrong price on this line then that wrong price is the price
    variance's business and is worked out on the units that did
    arrive. Charging the missing units at the wrong price here would
    count the same overpayment twice.
    """
    found: list[Exception] = []
    if order is None or receipt is None:
        return found

    for line in invoice.lines:
        ordered = _ordered_line(order, line.line_ref)
        received = _received_line(receipt, line.line_ref)
        if ordered is None or received is None:
            continue

        if line.quantity <= received.quantity:
            continue

        missing = line.quantity - received.quantity
        money = missing * ordered.unit_price
        if money <= 0:
            continue

        found.append(
            Exception(
                kind=ExceptionKind.SHORT_RECEIPT,
                reason_text=(
                    f"The invoice bills {line.quantity:,.0f} units on line "
                    f"{line.line_ref} but only {received.quantity:,.0f} units "
                    f"arrived on {receipt.received_on.isoformat()}. "
                    f"{missing:,.0f} units were billed and never received, "
                    f"so {money:,.2f} would be paid for goods the business "
                    f"does not have."
                ),
                action_text=(
                    f"Hold the payment and ask the supplier to credit "
                    f"{money:,.2f} for the {missing:,.0f} units on line "
                    f"{line.line_ref} that did not arrive, or to confirm "
                    f"that they are still on their way."
                ),
                money_at_stake=money,
                units=missing,
            )
        )
    return found


def _duplicate_exceptions(
    invoice: Invoice,
    payments: tuple[Payment, ...],
) -> list[Exception]:
    """Where the invoice has been paid before.

    A duplicate that has already been paid is not money the business
    still owes. It is money the business has paid twice, and what is at
    stake is the **recovery**, not the value of the invoice. Booking
    the invoice value as exposure on a paid invoice would say the
    business owes it again, which it does not, and it would inflate
    the headline figure by the whole value of every duplicate on the
    book.
    """
    if not payments:
        return []

    found: list[Exception] = []
    for payment in payments:
        found.append(
            Exception(
                kind=ExceptionKind.DUPLICATE,
                reason_text=(
                    f"Invoice {invoice.invoice_number} was already paid "
                    f"{payment.amount:,.2f} on {payment.paid_on.isoformat()}. "
                    f"Paying it again would hand the supplier "
                    f"{payment.amount:,.2f} a second time for the same goods."
                ),
                action_text=(
                    f"Hold the payment and ask the supplier to refund "
                    f"{payment.amount:,.2f}, or to confirm that the "
                    f"{payment.paid_on.isoformat()} payment was against a "
                    f"different invoice."
                ),
                money_at_stake=payment.amount,
            )
        )
    return found


def _past_due_exception(
    invoice: Invoice,
    supplier: Supplier | None,
    book: Book,
    already_paid: bool,
) -> list[Exception]:
    """Where the invoice has gone past its payment date.

    The days late are counted from the day the business received the
    invoice, because that is when the business could first have paid
    it. A supplier who invoices late and is then paid late has not cost
    the business anything; the clock runs from when the invoice could
    have been paid, not from the date written on it.

    A credit note is not late. There is no money owed on it, so there
    is no penalty on it, and pricing one would put a figure on a
    document that cannot incur a charge.

    An invoice that has already been paid is not late either. There is
    no money outstanding on it, so there is no penalty accruing on it.
    The money on a paid invoice is the duplicate payment, and counting
    a late penalty on top of that would put the same invoice into the
    book twice.
    """
    if invoice.is_credit_note:
        return []

    if already_paid:
        return []

    today = _review_date(book)
    start = (
        invoice.received_on
        if invoice.received_on is not None
        else invoice.invoice_date
    )

    # The clock runs from the day the business could first have paid
    # the invoice. Where the invoice turned up after it had already
    # fallen due, the business never had the chance to pay it on time
    # and the lateness is the supplier's, so there is no penalty on
    # it at all.
    if start > invoice.due_date:
        return []

    days_late = _days_between(invoice.due_date, today)
    if days_late <= 0:
        return []

    grace = book.policy.late_days_grace
    if days_late <= grace:
        return []

    rate = supplier.late_penalty_rate if supplier is not None else 0.0
    money = invoice.total * rate * days_late / 365.0

    return [
        Exception(
            kind=ExceptionKind.PAST_DUE,
            reason_text=(
                f"Invoice {invoice.invoice_number} fell due on "
                f"{invoice.due_date.isoformat()} and the review is done on "
                f"{today.isoformat()}, {days_late} days late. The business "
                f"received it on {start.isoformat()}, so it could have been "
                f"paid on time."
                + (
                    f" At {rate:.1%} a year that is {money:,.2f} of penalty."
                    if rate > 0
                    else ""
                )
            ),
            action_text=(
                f"Pay this invoice now and stop the clock."
                + (
                    f" The penalty to date is {money:,.2f}."
                    if rate > 0
                    else ""
                )
            ),
            money_at_stake=money,
        )
    ]


def _no_po_exception(
    invoice: Invoice,
    order: PurchaseOrder | None,
) -> list[Exception]:
    """Where the invoice has no purchase order behind it.

    Without an order there is nothing to check the price against and
    nothing to check the quantity against, so the whole invoice is
    unverified. That is worth a hold, and the money on it is the whole
    invoice, because every pound of it is unverified rather than only
    the part that is wrong.
    """
    if order is not None:
        return []
    return [
        Exception(
            kind=ExceptionKind.NO_PO,
            reason_text=(
                f"Invoice {invoice.invoice_number} names purchase order "
                f"{invoice.po_number or 'none'} and the business has no "
                f"record of that order. There is no agreed price and no "
                f"expected quantity to check the invoice against, so the "
                f"whole of {invoice.total:,.2f} is unverified."
            ),
            action_text=(
                f"Find the purchase order for "
                f"{invoice.po_number or 'this invoice'} and get it on the "
                f"file before paying. If there is no order, do not pay it."
            ),
            money_at_stake=invoice.total,
        )
    ]


def _no_contract_exception(
    invoice: Invoice,
    supplier: Supplier | None,
    order: PurchaseOrder | None,
) -> list[Exception]:
    """Where the supplier has no live contract.

    A contract is what the business prices against. If the supplier has
    no contract, or the contract has run out, the business has agreed
    no price for these goods and any invoice is at the supplier's
    asking.

    The money on it is the whole invoice, but only where there is no
    other reason the invoice is unverified. Where the invoice also has
    no purchase order, the missing order is the bigger hole and the
    invoice is already counted once for that; counting it a second time
    here would put the same money in the book twice.

    Where there is a purchase order, the order still carries the price
    the business agreed, so the invoice is checked against it, and the
    contract being gone is a paperwork problem rather than an
    unverified one. It still needs chasing, but it is not money the
    business is about to lose.
    """
    if supplier is None:
        return []
    if supplier.contract_price is not None and supplier.contract_active:
        return []

    # Where there is no purchase order, the missing order is the hole
    # and it is already carrying the whole invoice, so the contract
    # exception carries nothing. Where there is one, the contract
    # being gone is what puts the invoice in doubt.
    money = 0.0 if order is None else invoice.total

    return [
        Exception(
            kind=ExceptionKind.NO_CONTRACT,
            reason_text=(
                f"Supplier {supplier.name} has no live contract price, so "
                f"there is no agreed price to check the {invoice.total:,.2f} "
                f"on invoice {invoice.invoice_number} against."
            ),
            action_text=(
                f"Check that {supplier.name} is on the approved supplier list "
                f"and on current terms, and agree a price before paying."
            ),
            money_at_stake=money,
        )
    ]


def _wrong_tax_exception(
    invoice: Invoice,
    supplier: Supplier | None,
) -> list[Exception]:
    """Where the tax on the invoice is not the tax the contract says.

    The tax is worked out on the invoice's own net value. If the rate
    is wrong, the business either overpays the tax or underpays it and
    leaves itself a liability with the tax authority.
    """
    if supplier is None or supplier.contract_tax_rate is None:
        return []
    if not supplier.contract_active:
        return []
    if invoice.tax_rate == supplier.contract_tax_rate:
        return []

    difference = invoice.tax_rate - supplier.contract_tax_rate
    money = invoice.net * abs(difference)
    return [
        Exception(
            kind=ExceptionKind.WRONG_TAX,
            reason_text=(
                f"The invoice applies tax at {invoice.tax_rate:.1%} but the "
                f"contract with {supplier.name} says "
                f"{supplier.contract_tax_rate:.1%}. On {invoice.net:,.2f} of "
                f"goods that is {money:,.2f} of tax applied at the wrong rate."
            ),
            action_text=(
                f"Ask the supplier to reissue the invoice at "
                f"{supplier.contract_tax_rate:.1%} tax, or to credit the "
                f"{money:,.2f} difference."
            ),
            money_at_stake=money,
        )
    ]


def _credit_note_exception(invoice: Invoice) -> list[Exception]:
    """Where the invoice is a credit note rather than a demand for money.

    A credit note is not an exception in the sense of something being
    wrong. It is a different kind of document, and it is settled by
    reducing what the business owes rather than by paying it. It is
    flagged so that it is not swept into the totals as money owed, and
    so that nobody tries to pay it.

    It carries no money, because there is nothing to recover and
    nothing to pay.
    """
    if not invoice.is_credit_note:
        return []
    return [
        Exception(
            kind=ExceptionKind.CREDIT_NOTE,
            reason_text=(
                f"Invoice {invoice.invoice_number} is a credit note for "
                f"{invoice.total:,.2f}, not a demand for money. It reduces "
                f"what the business owes and must not be paid as though it "
                f"were an ordinary invoice."
            ),
            action_text=(
                f"Apply this credit note against what the business owes "
                f"{invoice.supplier_code} and do not pay it."
            ),
            money_at_stake=0.0,
        )
    ]


def _discount_state(
    invoice: Invoice,
    supplier: Supplier | None,
    book: Book,
) -> tuple[bool, float, date | None]:
    """Whether the early payment discount is still available.

    The discount runs from the **invoice date**, not from the day the
    invoice was received, because the discount is the supplier's
    commercial offer and the supplier dates it against its own
    invoice. A discount that is still available is money waiting to be
    saved and must not be booked as a loss.

    Where the discount has gone, the money is only lost once the
    business has missed the deadline. Before that, the discount is
    there to be taken, and the right answer is "pay now and take it".
    """
    if supplier is None:
        return False, 0.0, None
    if supplier.discount_rate <= 0 or supplier.discount_days <= 0:
        return False, 0.0, None
    if invoice.is_credit_note:
        return False, 0.0, None

    deadline = invoice.invoice_date + timedelta(days=supplier.discount_days)
    amount = invoice.total * supplier.discount_rate
    today = _review_date(book)
    if today <= deadline:
        return True, amount, deadline
    return False, amount, deadline


def _lost_discount_exception(
    invoice: Invoice,
    supplier: Supplier | None,
    book: Book,
) -> list[Exception]:
    """Where the business has missed the early payment discount.

    A discount that is still available is not a loss, so this exception
    only appears once the deadline has gone past. The money is the
    discount the business would have had.

    This is its own kind of exception rather than a late invoice. The
    two are different things: an invoice can be inside its payment
    date and still have missed the discount deadline, and an invoice
    can be past its payment date with no discount on it at all.
    Filing both under "past due" would say to the reader that the
    business had missed a discount when all it had done was pay late,
    and the counts at the top of the report would be a mixture of two
    different problems.
    """
    available, amount, deadline = _discount_state(invoice, supplier, book)
    if available or amount <= 0 or deadline is None:
        return []
    return [
        Exception(
            kind=ExceptionKind.DISCOUNT_MISSED,
            reason_text=(
                f"Invoice {invoice.invoice_number} was dated "
                f"{invoice.invoice_date.isoformat()} and the "
                f"{supplier.discount_rate:.1%} early payment discount had "
                f"to be taken by {deadline.isoformat()}. The review is done "
                f"on {_review_date(book).isoformat()}, so the discount of "
                f"{amount:,.2f} has been missed."
            ),
            action_text=(
                f"Check with the supplier whether the discount can still be "
                f"applied on this invoice. If not, this is "
                f"{amount:,.2f} that has gone."
            ),
            money_at_stake=amount,
        )
    ]


def _exceptions_for(
    invoice: Invoice,
    book: Book,
) -> list[Exception]:
    """Everything wrong with one invoice."""
    supplier = book.supplier(invoice.supplier_code)
    order = book.purchase_order(invoice.po_number) if invoice.po_number else None
    receipt = book.receipt_for(invoice.po_number) if invoice.po_number else None
    payments = book.payments_for(invoice.invoice_number)

    found: list[Exception] = []
    found.extend(_no_po_exception(invoice, order))
    found.extend(_no_contract_exception(invoice, supplier, order))
    found.extend(
        _price_variance_exceptions(invoice, supplier, order, receipt, book.policy)
    )
    found.extend(_short_receipt_exceptions(invoice, order, receipt))
    found.extend(_duplicate_exceptions(invoice, payments))
    found.extend(_past_due_exception(invoice, supplier, book, bool(payments)))
    found.extend(_wrong_tax_exception(invoice, supplier))
    found.extend(_credit_note_exception(invoice))
    return found


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much an invoice is worth worrying about.

    The band is cut on the **money at stake**, which is the same figure
    the row prints. Banding on anything else -- the invoice value, a
    rate, the number of exceptions -- would put a number beside a band
    that was cut from a different measure, and the reader would be
    comparing two things under one heading.
    """
    if amount >= policy.critical_value:
        return Severity.CRITICAL
    if amount >= policy.high_value:
        return Severity.HIGH
    if amount >= policy.medium_value:
        return Severity.MEDIUM
    if amount > 0.0:
        return Severity.LOW
    return Severity.NONE


def _action_for(
    invoice: Invoice,
    exceptions: list[Exception],
    discount_available: bool,
) -> Action:
    """What the business should do about the invoice.

    The order matters, and the order is the whole judgement. The
    verdicts are not all about the same thing, and they cannot be
    ranked by how much money they are worth -- the point of a verdict
    is that it says one thing to do.

    **The order, and why it is that order.**

    1. **A credit note is settled by applying it.** It is not an
       invoice to be paid, so nothing else can be done with it. There
       is no discount to take on a credit note either, because the
       business is not paying it -- it is reducing what it owes.

    2. **An invoice that has already been paid is money to get back.**
       This comes before everything else, and it comes before the
       discount, which is the point. A duplicate means the money has
       already gone out to the supplier for goods the business has
       already paid for. Paying it a second time hands the supplier
       the money twice, and there is no discount on a second payment
       because there is no second payment to discount. The two
       verdicts say opposite things -- "pay now and take the
       discount" and "hold the payment and ask for the refund" -- and
       a report that said the first about an invoice whose own
       exception text said the second was telling the reader to do
       two incompatible things at once, and would hand the supplier
       four thousand pounds for nothing.

    3. **A live discount is worth more than anything else that is
       left.** Taking it saves money now, and every other question
       can wait a day. This is above the hold cases because a
       discount that is still on the table stops being on the table
       at a deadline, whereas a missing purchase order or a short
       receipt will still be a problem tomorrow.

    4. **A missing order, a missing contract, a wrong tax rate and a
       short receipt are reasons to hold the money** and ask the
       supplier something.

    5. **A price variance is asked about as well**, but the supplier
       has to have answered before the invoice is paid, because paying
       the wrong price and asking afterwards is how the money goes.

    6. **An invoice with nothing wrong with it is paid.**
    """
    if invoice.is_credit_note:
        return Action.APPLY_CREDIT

    kinds = {exception.kind for exception in exceptions}

    # The money has already gone out. There is nothing to pay and
    # nothing to discount, so this outranks the discount even though
    # the discount would otherwise be worth having.
    if ExceptionKind.DUPLICATE in kinds:
        return Action.RECOVER

    if discount_available:
        return Action.PAY_AND_TAKE_DISCOUNT

    if kinds & set(_HOLD_KINDS):
        return Action.HOLD

    if ExceptionKind.PRICE_VARIANCE in kinds:
        return Action.REQUEST_CREDIT_NOTE

    if not exceptions:
        return Action.PAY

    return Action.HOLD


def assess_invoice(invoice: Invoice, book: Book) -> InvoiceAssessment:
    """Work out what is wrong with an invoice and what to do about it."""
    supplier = book.supplier(invoice.supplier_code)
    exceptions = _exceptions_for(invoice, book)
    exceptions.extend(_lost_discount_exception(invoice, supplier, book))

    # The money at stake on the invoice is the sum of the money on each
    # exception. A clean invoice has nothing at stake, and a duplicate
    # has only the recovery on it.
    exposure = sum(exception.money_at_stake for exception in exceptions)

    available, discount_amount, deadline = _discount_state(invoice, supplier, book)

    action = _action_for(invoice, exceptions, available)
    worth_chasing = exposure > book.policy.chase_cost

    return InvoiceAssessment(
        invoice=invoice,
        exceptions=tuple(exceptions),
        action=action,
        exposure=exposure,
        invoice_total=invoice.total,
        discount_available=available,
        discount_amount=discount_amount,
        discount_deadline=deadline,
        severity=_severity_for(exposure, book.policy),
        worth_chasing=worth_chasing,
    )


def assess(book: Book) -> tuple[InvoiceAssessment, ...]:
    """Work out what is wrong with every invoice in the book."""
    return tuple(assess_invoice(invoice, book) for invoice in book.invoices)


def _exceptions_only(
    assessments: tuple[InvoiceAssessment, ...],
) -> tuple[InvoiceAssessment, ...]:
    """The invoices that have something wrong with them.

    A clean invoice has nothing at stake on it, so it cannot be in any
    of the money totals. A credit note is not an invoice to be paid,
    so it is not in them either: it reduces what is owed rather than
    being money at stake.
    """
    return tuple(
        assessment
        for assessment in assessments
        if assessment.exceptions and not assessment.invoice.is_credit_note
    )


def total_exposure(assessments: tuple[InvoiceAssessment, ...]) -> float:
    """What the book loses if every exception is left alone.

    This covers the same invoices as :func:`exception_count` and
    :func:`total_recoverable`, so that a reader who compares the two
    figures is comparing two answers about the same rows.
    """
    return sum(assessment.exposure for assessment in _exceptions_only(assessments))


def total_recoverable(assessments: tuple[InvoiceAssessment, ...]) -> float:
    """What the business can get back.

    This is the money on the exceptions where there is money to get
    back: a duplicate that was paid twice, an overpayment on a price
    variance, tax applied at the wrong rate. It covers the same
    invoices as :func:`total_exposure`.
    """
    total = 0.0
    for assessment in _exceptions_only(assessments):
        for exception in assessment.exceptions:
            if exception.kind in _RECOVERABLE_KINDS:
                total += exception.money_at_stake
    return total


def total_discount_at_risk(assessments: tuple[InvoiceAssessment, ...]) -> float:
    """The discount money that is still on the table.

    This is money the business has not lost yet. It is kept apart from
    the exposure figure on purpose, because a reader who adds the two
    together would be counting the same money twice: taking the
    discount costs nothing, and the exposure on an invoice with a live
    discount is the money that is still in dispute.
    """
    return sum(
        assessment.discount_amount
        for assessment in assessments
        if assessment.discount_available
    )


def exception_count(assessments: tuple[InvoiceAssessment, ...]) -> int:
    """How many invoices the money totals cover."""
    return len(_exceptions_only(assessments))


def worst_severity(assessments: tuple[InvoiceAssessment, ...]) -> Severity:
    """The worst severity in the book."""
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    if not assessments:
        return Severity.NONE
    return min((assessment.severity for assessment in assessments), key=order.get)


def exception_counts(
    assessments: tuple[InvoiceAssessment, ...],
) -> dict[ExceptionKind, int]:
    """How many of each kind of exception there are on the book."""
    counts: dict[ExceptionKind, int] = {}
    for assessment in assessments:
        for exception in assessment.exceptions:
            counts[exception.kind] = counts.get(exception.kind, 0) + 1
    return counts
