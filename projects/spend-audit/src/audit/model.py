"""What the merchant bought, and what they paid for it.

Every merchant buys from suppliers and pays for it. The invoices come
in, the money goes out, and in between there are a hundred ways for
the two to stop matching up.

- **A duplicate payment.** The payment run is run twice, or a batch
  is approved twice, and the supplier is paid for the same invoice
  twice. This is the one that costs real money and is the hardest to
  notice, because the money left the account and looks like it went
  where it was meant to.
- **An overpayment.** More went out than was invoiced. Sometimes a
  credit note has not been applied, sometimes it is a simple error.
- **A short payment.** Less went out than was invoiced, and the
  supplier is owed the balance.
- **A payment with no invoice behind it.** Money out that cannot be
  explained, which is either an advance, a direct debit, or a
  mistake.
- **An invoice nobody paid.** The merchant has taken the goods and
  not paid, which is a different problem from a duplicate and needs
  a different response.

The pieces:

- `Supplier`: who they buy from, and how they behave
- `SupplierInvoice`: what the supplier has billed
- `Payment`: money that went out
- `AuditPolicy`: the merchant's own rules
- `AuditResult`: what the audit found
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum


class PaymentMethod(str, Enum):
    """How the money went out."""

    BANK_TRANSFER = "bank transfer"
    DIRECT_DEBIT = "direct debit"
    CARD = "card"
    CHEQUE = "cheque"
    CREDIT_NOTE = "credit note"

    @property
    def is_reversible(self) -> bool:
        """Whether the money can be taken back.

        A card payment can usually be reversed through the card
        scheme. A bank transfer usually cannot, and by the time it
        is noticed it is gone. The reversibility of a payment decides
        how urgently it has to be chased.
        """
        return self is PaymentMethod.CARD


class InvoiceStatus(str, Enum):
    """Where an invoice has got to."""

    OPEN = "open"
    PAID = "paid"
    PART_PAID = "part paid"
    DISPUTED = "disputed"


class MatchStatus(str, Enum):
    """How an invoice and a payment line up."""

    MATCHED = "matched"
    #: Less was paid than was invoiced. The supplier is owed the rest.
    SHORT = "short paid"
    #: More was paid than was invoiced.
    OVERPAID = "overpaid"

    @property
    def is_break(self) -> bool:
        """Whether this is a finding rather than a match.

        Money going out the wrong amount is money going out wrong.
        A payment made early is not a finding: the money left and it
        left to the right place, and what is wrong is when it went.
        """
        return self in (MatchStatus.SHORT, MatchStatus.OVERPAID)

    @property
    def is_overpaid(self) -> bool:
        """Whether too much went out."""
        return self is MatchStatus.OVERPAID


@dataclass(frozen=True)
class Supplier:
    """A supplier the merchant buys from."""

    name: str
    #: How much the merchant buys from them over a year. A big
    #: supplier is worth a careful look before a payment is held.
    annual_spend: float = 0.0
    #: The supplier's account reference, which is what appears on
    #: the payment rather than the invoice number.
    account_code: str = ""
    #: Whether a duplicate payment to this supplier has happened
    #: before. Suppliers who have taken a duplicate once tend to
    #: take another.
    duplicate_risk: float = 0.0


@dataclass(frozen=True)
class SupplierInvoice:
    """A bill from a supplier."""

    number: str
    supplier: Supplier
    amount: float
    issued_on: date
    due_on: date
    #: Whether the merchant disputes the invoice.
    disputed: bool = False
    #: Whether the supplier offers a discount for paying early, and
    #: how much. Paying early is worth doing only if the discount
    #: beats the cost of the cash.
    early_payment_discount: float = 0.0
    #: How many days early the discount applies, measured back from
    #: the due date. Paying early means paying on the day that is
    #: this many days before the invoice falls due.
    early_payment_days: int = 0

    def is_due(self, as_of: date) -> bool:
        """Whether the invoice has reached its due date."""
        return as_of >= self.due_on

    def early_payment_date(self) -> date:
        """The last day the early payment discount can be taken.

        The offer runs from the due date backwards, so the last day
        to pay and still get the discount is this many days before
        the invoice falls due.

        This can land before the invoice was even issued, and it can
        land in the past. Either way the offer is gone: the merchant
        cannot pay an invoice it has not received, and cannot pay
        thirty days early on a bill that fell due five days ago.
        """
        return self.due_on - timedelta(days=self.early_payment_days)

    def early_payment_window(self, as_of: date) -> int:
        """Whether the early payment offer is still open, and how long.

        The merchant pays on the last day it can and still get the
        discount, so the cash leaves the account on that day and
        comes back into use on the due date. Those are the days it
        is out, and that is what the cost of the cash has to be
        charged over.

        Zero means the offer has already closed: the last day to pay
        early is in the past, so the merchant can still pay the
        invoice but it gets no discount for it, and there is nothing
        to decide. The window can also be negative, when the offer
        ran out before the invoice was even issued.
        """
        if self.early_payment_date() <= as_of:
            return 0
        return self.early_payment_days


@dataclass(frozen=True)
class Payment:
    """Money that went out."""

    reference: str
    supplier: Supplier
    amount: float
    paid_on: date
    method: PaymentMethod = PaymentMethod.BANK_TRANSFER
    #: The invoice number the payment was made against, where the
    #: merchant quoted one.
    invoice_number: str = ""
    #: Where the payment came from, so that two payments made on the
    #: same day to the same supplier can be told apart.
    payment_run: str = ""


@dataclass(frozen=True)
class AuditPolicy:
    """The merchant's own rules.

    These are what turn a pair of lists into findings.
    """

    #: Payments below this are not chased. A duplicate of a trivial
    #: amount is not worth the time.
    minimum_amount: float = 50.0
    #: How many days after the due date an invoice is written off as
    #: too old to chase.
    write_off_days: int = 180
    #: How close two payments have to be, in pounds, to be called a
    #: duplicate. Two payments for the same invoice are a duplicate
    #: whatever the amount, but a payment for a slightly different
    #: amount to the same supplier on the same day is not.
    duplicate_tolerance: float = 0.01
    #: How many days apart two payments have to be to be considered
    #: separate payments rather than a duplicate.
    duplicate_window_days: int = 3
    #: The cost of the cash for a year, as a share. Used to decide
    #: whether paying early is worth the discount.
    cost_of_cash: float = 0.10


@dataclass
class Match:
    """An invoice and the payment made against it."""

    invoice: SupplierInvoice
    payment: Payment | None
    status: MatchStatus
    #: The difference between what was invoiced and what was paid.
    #: Positive means too much went out.
    difference: float = 0.0

    @property
    def is_break(self) -> bool:
        """Whether this is a finding rather than a match."""
        return self.status.is_break


@dataclass
class Finding:
    """Something worth the merchant's attention."""

    kind: str
    amount: float
    detail: str
    invoice: SupplierInvoice | None = None
    payments: list[Payment] = field(default_factory=list)


@dataclass(frozen=True)
class EarlyPaymentDecision:
    """Whether one invoice is worth paying early.

    Paying early is not free. The supplier offers a discount for
    paying before the due date, and the merchant's cash is worth
    something while it is not in the supplier's account. So the
    discount has to beat the cost of the cash for the days it saves,
    and the two have to be measured on the same days.
    """

    invoice: SupplierInvoice
    #: What the discount is worth, in pounds.
    discount: float
    #: What it costs to hold the money for the days the discount
    #: saves, in pounds.
    cost_of_early: float
    #: The discount less the cost. Positive means paying early is
    #: worth doing.
    net: float
    #: The number of days early the discount is worth having.
    days_early: int

    @property
    def is_worth_it(self) -> bool:
        """Whether paying this invoice early makes the merchant better off."""
        return self.net > 0


@dataclass(frozen=True)
class ClosedOffer:
    """An early payment offer the merchant can no longer take.

    The supplier offered a discount and the deadline has passed. The
    offer is not a decision any more, but it is still something the
    merchant has been sent, and a report that leaves it out silently
    leaves the merchant thinking it is still on the table.
    """

    invoice: SupplierInvoice
    #: What the discount would have been worth, in pounds.
    discount: float
    #: The last day the merchant could have paid and still got the
    #: discount.
    closed_on: date


@dataclass(frozen=True)
class EarlyPaymentResult:
    """What the early payment offers came to.

    The decisions are the ones the merchant can act on. The closed
    offers are the ones it cannot, and they are carried too, because
    a report that shows only what is still open cannot tell the
    merchant that an offer it was sent has expired.
    """

    #: The live offers, worth taking first.
    decisions: list[EarlyPaymentDecision] = field(default_factory=list)
    #: The offers whose deadline has passed.
    closed: list[ClosedOffer] = field(default_factory=list)

    @property
    def worth_taking(self) -> list[EarlyPaymentDecision]:
        """The decisions that come out ahead."""
        return [d for d in self.decisions if d.is_worth_it]

    @property
    def not_worth_taking(self) -> list[EarlyPaymentDecision]:
        """The decisions that come out behind."""
        return [d for d in self.decisions if not d.is_worth_it]


@dataclass
class AuditResult:
    """What the audit found.

    The result carries the whole book: every invoice that was
    received and every payment that went out. The lists are views
    onto it. A total computed from a subset is a total of something
    else, and the report presented it as the whole.
    """

    #: Every invoice in the book.
    invoices: list[SupplierInvoice] = field(default_factory=list)
    #: Every payment that went out.
    payments: list[Payment] = field(default_factory=list)
    matches: list[Match] = field(default_factory=list)
    #: The invoices that were never paid.
    unpaid: list[SupplierInvoice] = field(default_factory=list)
    #: The payments that could not be matched to an invoice.
    unmatched_payments: list[Payment] = field(default_factory=list)
    #: The findings, in the order they should be dealt with.
    findings: list[Finding] = field(default_factory=list)
    as_of: date = field(default_factory=date.today)

    @property
    def breaks(self) -> list[Match]:
        """The matches where the wrong amount went out."""
        return [m for m in self.matches if m.is_break]

    @property
    def total_invoiced(self) -> float:
        """Everything the suppliers billed.

        Every invoice in the book, including the ones that were paid
        twice, the ones that are disputed, and the ones that have
        been written off. The book is the book, and a total that
        quietly leaves some of it out is a total of something else.
        """
        return sum(i.amount for i in self.invoices)

    @property
    def total_paid(self) -> float:
        """Everything that went out.

        Every payment, including the ones that went out twice. When
        a payment is duplicated, the money that left the account is
        twice the invoice, and this says so.
        """
        return sum(p.amount for p in self.payments)

    @property
    def total_overpaid(self) -> float:
        """The money that went out beyond what was owed."""
        return sum(m.difference for m in self.breaks if m.status is MatchStatus.OVERPAID)

    @property
    def total_short(self) -> float:
        """The money the suppliers are still owed."""
        return sum(-m.difference for m in self.breaks if m.status is MatchStatus.SHORT)

    @property
    def total_unpaid(self) -> float:
        """The invoiced money that never went out."""
        return sum(i.amount for i in self.unpaid)

    @property
    def total_duplicated(self) -> float:
        """The money paid more than once."""
        return sum(f.amount for f in self.findings if f.kind == "duplicate payment")

    @property
    def recoverable(self) -> float:
        """The money the merchant can get back.

        This is the number the whole audit exists to produce. A
        duplicate payment is worth recovering only if it can be
        reversed, so a bank transfer that has gone to the wrong
        supplier twice is a loss and not a finding worth chasing.
        """
        return sum(
            f.amount
            for f in self.findings
            if f.kind == "duplicate payment" and f.payments and f.payments[0].method.is_reversible
        )

    @property
    def unrecoverable(self) -> float:
        """The duplicate money that has already gone."""
        return self.total_duplicated - self.recoverable
