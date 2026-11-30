"""Who owes what, and what it is worth chasing.

A merchant with two hundred overdue invoices cannot chase all of them.
Some are worth more than they cost to collect, some are disputes that
will not be paid whatever is said, and some are customers who will
pay if you ring them once and customers you should leave alone.

The pieces:

- `Customer`: who they are, what they are worth, and how they pay
- `Debt`: an invoice that is still owed
- `CollectionPolicy`: the rules that decide what is worth chasing
- `RecoveryEstimate`: what each debt is likely to be worth
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class DisputeStatus(str, Enum):
    """Whether the customer has raised the invoice as a query."""

    NONE = "none"
    QUERY = "query"
    DISPUTED = "disputed"

    @property
    def blocks_collection(self) -> bool:
        """Whether collection should stop while this stands.

        A query is a question. The customer might pay once it is
        answered. A dispute is a refusal, and chasing a customer who
        has disputed the invoice does not make them pay it: it makes
        them escalate it.
        """
        return self is DisputeStatus.DISPUTED


class PaymentBehaviour(str, Enum):
    """How this customer has paid in the past."""

    PROMPT = "prompt"
    USUAL = "usual"
    SLOW = "slow"
    DEFAULTER = "defaulter"


@dataclass(frozen=True)
class Customer:
    """A customer the merchant bills."""

    name: str
    #: What the customer is worth over a year. A customer who is worth
    #: a lot is worth being careful with.
    annual_value: float = 0.0
    #: How many days this customer normally takes to pay.
    typical_payment_days: int = 30
    #: How they have paid in the past.
    behaviour: PaymentBehaviour = PaymentBehaviour.USUAL
    #: Whether there is a standing dispute on their account.
    dispute_status: DisputeStatus = DisputeStatus.NONE
    #: The cost of one phone call or email to this customer.
    cost_to_chase: float = 5.0

    @property
    def is_defaulter(self) -> bool:
        """Whether this customer has a history of not paying.

        A customer who has defaulted before is not chased at the same
        rate as one who has never been late, because the money is
        usually not there to be had.
        """
        return self.behaviour is PaymentBehaviour.DEFAULTER


@dataclass(frozen=True)
class Debt:
    """An invoice that is still owed."""

    invoice_number: str
    customer: Customer
    amount: float
    due_on: date
    #: Whether the customer has queried or disputed this invoice.
    dispute_status: DisputeStatus = DisputeStatus.NONE
    #: Whether the merchant has already chased this invoice. Each
    #: chase costs money and each one that fails lowers the odds.
    chases_sent: int = 0

    def days_overdue(self, as_of: date) -> int:
        """How long the invoice has been overdue, as at a given date.

        The date is passed in rather than taken from the clock, because
        a plan is worked out for a particular day and the same plan
        has to come out the same way every time it is worked out.
        """
        return max((as_of - self.due_on).days, 0)


@dataclass(frozen=True)
class CollectionPolicy:
    """The rules that decide what is worth chasing.

    These are the merchant's own rules, and they are what turns a list
    of debts into a working order.
    """

    #: Debts older than this are not chased at all.
    write_off_days: int = 180
    #: A debt worth less than this is not worth the call.
    minimum_amount: float = 10.0
    #: The odds of getting the money back from a customer who has
    #: never defaulted, and from one who has.
    recovery_rate_normal: float = 0.80
    recovery_rate_defaulter: float = 0.25
    #: The reduction in the odds for each chase already sent. A
    #: customer who has been chased three times and not paid is not
    #: going to pay because they are chased a fourth.
    decay_per_chase: float = 0.25
    #: The lowest the odds can fall to.
    minimum_recovery_rate: float = 0.05
    #: The cost of one chase.
    cost_per_chase: float = 5.0
    #: The days after which a first chase is worth making.
    days_before_first_chase: int = 7

    def recovery_rate(self, debt: Debt) -> float:
        """The odds of the money actually arriving.

        This is the number that decides whether a chase is worth
        making, and it is deliberately pessimistic. A customer who
        has defaulted before usually will not pay, and a customer who
        has been chased three times and has not paid is not going to
        start now.
        """
        if debt.customer.is_defaulter:
            rate = self.recovery_rate_defaulter
        else:
            rate = self.recovery_rate_normal

        rate -= self.decay_per_chase * debt.chases_sent
        return max(rate, self.minimum_recovery_rate)


@dataclass
class CustomerSummary:
    """One customer, one call, and what that call is worth.

    The merchant's day is made of customers, not invoices. A customer
    who owes money on four invoices is one phone call, so the summary
    of a customer is one row: what they owe, what is likely to come
    in, and how many invoices the one call covers.
    """

    customer: Customer
    #: The money expected to arrive from this customer.
    expected_recovery: float
    #: What the customer owes in total.
    outstanding: float
    #: How many invoices one call covers.
    invoice_count: int
    #: The first of this customer's estimates, in the plan's order.
    first: RecoveryEstimate
    #: The estimates for every one of this customer's invoices.
    estimates: list["RecoveryEstimate"] = field(default_factory=list)

    @property
    def name(self) -> str:
        return self.customer.name

    @property
    def cost(self) -> float:
        """What this one call costs."""
        return self.customer.cost_to_chase

    @property
    def net_value(self) -> float:
        """What the call is worth, less what it costs."""
        return self.expected_recovery - self.cost

    def oldest_days_overdue(self, as_of: date) -> int:
        """How long the oldest of this customer's invoices is late.

        When two customers are worth the same to chase, the one whose
        money has been waiting longest comes first, because it is the
        one closest to being written off.
        """
        return max((e.debt.days_overdue(as_of) for e in self.estimates), default=0)


@dataclass
class RecoveryEstimate:
    """What one debt is likely to be worth collecting."""

    debt: Debt
    #: The odds of the money arriving, as a share.
    recovery_rate: float
    #: The money expected to arrive.
    expected_recovery: float
    #: What this debt's share of the chase costs. The chase is per
    #: customer, and the cost is spread across that customer's
    #: invoices.
    cost: float
    #: The expected value of the chase: what comes in less what it
    #: costs.
    net_value: float
    #: How many invoices this chase covers.
    invoices_covered: int = 1

    @property
    def is_worth_chasing(self) -> bool:
        """Whether the chase pays for itself.

        The expected value has to be positive. A chase that brings in
        less than it costs is money the merchant throws away, and
        doing it repeatedly is how a business ends up paying to run
        its own receivables.

        This is the invoice's own share, and it is not what decides
        anything. The decision is made about the customer, because
        the call is about the customer. See `CollectionPlan`.
        """
        return self.net_value > 0

    @property
    def is_chased(self) -> bool:
        """Whether this invoice is raised on a call that is being made.

        Set when the plan is built, because it depends on the
        customer's other invoices and not on this one.
        """
        return getattr(self, "_chased", False)


@dataclass
class CollectionPlan:
    """The working order for the collection effort.

    The plan is a list of calls. A customer who owes money on four
    invoices is one call, so they are one entry, and the money is
    what that one call is expected to bring in. The invoices are
    carried on the entry so that the credit controller knows what
    they are ringing about.
    """

    #: One entry per customer, in the order to ring them.
    calls: list[CustomerSummary] = field(default_factory=list)
    #: Every debt that is being chased, for the totals.
    estimates: list[RecoveryEstimate] = field(default_factory=list)
    #: The debts that are not worth chasing, and why.
    skipped: list[tuple[Debt, str]] = field(default_factory=list)
    as_of: date = field(default_factory=date.today)

    @property
    def worth_chasing(self) -> list[RecoveryEstimate]:
        """The debts to chase, best first."""
        return [e for e in self.estimates if e.is_chased]

    @property
    def total_expected_recovery(self) -> float:
        """The money the whole plan is expected to bring in."""
        return sum(c.expected_recovery for c in self.calls)

    @property
    def total_cost(self) -> float:
        """The cost of the whole effort.

        The cost is per customer, so this is the cost of one chase
        for each customer in the plan.
        """
        return sum(c.cost for c in self.calls)

    @property
    def calls_needed(self) -> int:
        """How many calls the plan needs.

        One call covers every invoice for a customer, so this is the
        number of customers to ring, which is the number the
        merchant's day is actually made of.
        """
        return len(self.calls)

    @property
    def total_net_value(self) -> float:
        """What the whole collection effort is worth.

        This is the number that decides whether the effort is worth
        running at all, and it is what the plan is for.
        """
        return self.total_expected_recovery - self.total_cost

    @property
    def total_outstanding(self) -> float:
        """Everything that is owed, chased or not."""
        return sum(e.debt.amount for e in self.estimates) + sum(
            d.amount for d, _ in self.skipped
        )

    @property
    def customers(self) -> list[str]:
        """The customers with something worth chasing, best first."""
        return [c.name for c in self.calls]
