"""What an invoice says, and what a payment says.

The merchant side of reconciliation: a sales invoice says the customer
owes a sum, and a bank payment says a sum arrived. The work is
matching one to the other and finding the ones that do not line up.

The pieces:

- `Invoice`: what was billed, to whom, and when it was due
- `Payment`: what arrived, when, and what it was said to be for
- `MatchPolicy`: the tolerances that decide when two things match
- `Reconciliation`: the pairs that matched and the ones that did not
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class MatchBasis(str, Enum):
    """How a payment and an invoice are paired."""

    REFERENCE = "reference"
    AMOUNT = "amount"


class MatchStatus(str, Enum):
    """What happened to a pair."""

    MATCHED = "matched"
    SHORT = "short"
    OVERPAID = "overpaid"
    LATE = "late"

    @property
    def is_break(self) -> bool:
        """Whether this is a finding rather than a match.

        A short payment and an overpayment are findings: money is
        wrong. A payment that arrived late is not: the money arrived
        in full, and what is wrong is when it came. The two are
        counted apart, because a merchant who chases a late customer
        for money that has arrived is chasing for the wrong reason.
        """
        return self in (MatchStatus.SHORT, MatchStatus.OVERPAID)

    @property
    def is_late(self) -> bool:
        """Whether this is a payment that arrived after the due date."""
        return self is MatchStatus.LATE


@dataclass(frozen=True)
class Invoice:
    """A sales invoice: the merchant billed for something."""

    number: str
    customer: str
    issued_on: date
    due_on: date
    amount: float
    #: The reference the customer was told to quote. Where the customer
    #: quotes it, the pairing is certain; where they do not, the
    #: amount is all there is.
    reference: str = ""

    @property
    def is_overdue(self) -> bool:
        """Whether this invoice is past its due date today."""
        return self.due_on < date.today()


@dataclass(frozen=True)
class Payment:
    """A payment into the account."""

    received_on: date
    amount: float
    #: The reference the customer quoted, if any.
    reference: str = ""
    customer: str = ""
    #: The bank's own identifier for the payment.
    reference_id: str = ""


@dataclass(frozen=True)
class MatchPolicy:
    """The tolerances that decide when two things match.

    A customer who pays 210 for a 200 invoice has not made a mistake
    worth chasing. A customer who pays six months late has, because
    the money is out of the business for six months. The policy is
    where the merchant says which of those matters.
    """

    #: A payment within this many days of the due date is on time.
    on_time_days: int = 0
    #: A payment under this is short by less than a rounding error.
    tolerance_amount: float = 0.01
    #: An invoice older than this is written off rather than chased.
    write_off_days: int = 90
    #: Payments under this are too small to chase at all.
    minimum_to_chase: float = 1.0

    def is_on_time(self, invoice: Invoice, payment: Payment) -> bool:
        """Whether the payment arrived when it was supposed to."""
        return (payment.received_on - invoice.due_on).days <= self.on_time_days

    def is_short(self, invoice: Invoice, payment: Payment) -> bool:
        """Whether the payment fell short of the invoice."""
        return payment.amount < invoice.amount - self.tolerance_amount

    def is_overpaid(self, invoice: Invoice, payment: Payment) -> bool:
        """Whether the payment came to more than the invoice."""
        return payment.amount > invoice.amount + self.tolerance_amount


@dataclass
class Match:
    """One invoice and one payment, paired."""

    invoice: Invoice
    payment: Payment
    status: MatchStatus
    #: The difference, negative when the payment fell short.
    difference: float = 0.0

    @property
    def is_break(self) -> bool:
        return self.status.is_break


@dataclass
class Chase:
    """An invoice worth chasing, and the amount owed on it."""

    invoice: Invoice
    #: What the customer still owes on this invoice. For a short
    #: payment this is the shortfall, not the invoice amount.
    amount_owed: float

    @property
    def number(self) -> str:
        return self.invoice.number

    @property
    def customer(self) -> str:
        return self.invoice.customer

    @property
    def due_on(self) -> date:
        return self.invoice.due_on


@dataclass
class Reconciliation:
    """The result of matching a set of invoices against a set of
    payments."""

    matches: list[Match] = field(default_factory=list)
    #: Invoices that no payment was found for.
    unmatched_invoices: list[Invoice] = field(default_factory=list)
    #: Payments that match no invoice.
    unmatched_payments: list[Payment] = field(default_factory=list)
    #: The invoices written off as too old to chase.
    written_off: list[Invoice] = field(default_factory=list)
    #: The date the reconciliation was run on.
    as_of: date = field(default_factory=date.today)

    @property
    def breaks(self) -> list[Match]:
        """The pairs where money is wrong.

        A short payment and an overpayment. A late payment is not
        here, because the money arrived.
        """
        return [m for m in self.matches if m.is_break]

    @property
    def late(self) -> list[Match]:
        """The payments that arrived after the due date.

        The money is all there, so these are not findings, but a
        merchant wants to know which customers are slow.
        """
        return [m for m in self.matches if m.status.is_late]

    @property
    def matched_count(self) -> int:
        return len([m for m in self.matches if m.status is MatchStatus.MATCHED])

    @property
    def total_invoiced(self) -> float:
        """Everything the merchant has billed.

        This includes the invoices that have been written off. They
        were invoiced, the money was expected, and it did not arrive,
        and a report that leaves them out makes the merchant look
        better at collecting money than they are.
        """
        return (
            sum(m.invoice.amount for m in self.matches)
            + sum(i.amount for i in self.unmatched_invoices)
            + sum(i.amount for i in self.written_off)
        )

    @property
    def total_received(self) -> float:
        return sum(m.payment.amount for m in self.matches) + sum(
            p.amount for p in self.unmatched_payments
        )

    @property
    def outstanding(self) -> float:
        """What the customer still owes.

        A written-off invoice is not outstanding: it has been given
        up on, deliberately, and saying it is still owed would mean
        the number never goes down and the merchant stops believing
        it.
        """
        return sum(
            -m.difference for m in self.matches if m.status is MatchStatus.SHORT
        ) + sum(i.amount for i in self.unmatched_invoices)

    @property
    def overpaid(self) -> float:
        """What the customers have paid beyond what was owed.

        This is money the merchant is holding that is not theirs, and
        it has to be chased back or written off to the customer.
        """
        return sum(
            m.payment.amount - m.invoice.amount
            for m in self.matches
            if m.status is MatchStatus.OVERPAID
        )

    @property
    def unidentified(self) -> float:
        """The payments that match no invoice at all.

        This is money that came in for reasons the merchant cannot
        explain, and it is not the same thing as an overpayment: an
        overpayment is known to be too much for a particular invoice,
        while this is money that matches nothing.
        """
        return sum(p.amount for p in self.unmatched_payments)
