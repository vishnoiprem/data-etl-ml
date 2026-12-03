"""
model.py -- the things lifetime value is made of.

The types here are deliberately plain. A customer, a payment, a
cohort, a spend. The judgement lives in the engine; this file only
holds the data and the few rules that are true regardless of the
question being asked.

Two rules that are true regardless of the question:

1. **A payment is a payment, not a promise.** Every payment carries
   the month it belongs to, so a cohort's value can be built up month
   by month and a partial cohort is visible as partial.

2. **Gross is not net.** Every amount of revenue knows the cost of
   serving it. A customer paying $100 that costs $80 to serve has made
   $20, and every number in this project says so.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

#: What a customer can be doing at the end of a period.
class Status(Enum):
    ACTIVE = "active"
    CHURNED = "churned"
    PAUSED = "paused"


@dataclass(frozen=True)
class Customer:
    """One customer, and when they arrived."""

    customer_id: str
    cohort: str
    started_on: dt.date
    status: Status = Status.ACTIVE
    #: The month the customer churned, if they have.
    churned_on: dt.date | None = None

    @property
    def is_churned(self) -> bool:
        return self.status is Status.CHURNED


@dataclass(frozen=True)
class Payment:
    """One payment, in one month, for one customer."""

    customer_id: str
    month: str
    revenue: Decimal
    #: What it cost to serve this payment: support, hosting, payment
    #: fees, the human who handled the ticket.
    cost_to_serve: Decimal = Decimal("0")

    @property
    def margin(self) -> Decimal:
        """What this payment actually earned.

        Negative is possible and important. A payment that costs more
        to serve than it brings in is a loss, and a lifetime value that
        hides that is worse than no lifetime value.
        """
        return self.revenue - self.cost_to_serve


@dataclass(frozen=True)
class AcquisitionSpend:
    """What one customer cost to acquire."""

    customer_id: str
    cohort: str
    spend: Decimal


@dataclass(frozen=True)
class Discount:
    """A discount given to a customer, and what it cost."""

    customer_id: str
    cohort: str
    amount: Decimal
    #: The month the discount was applied. A discount outside the
    #: measured window is not counted against the cohort.
    month: str


@dataclass
class Cohort:
    """Every customer who arrived in the same month."""

    name: str
    customers: list[Customer] = field(default_factory=list)

    @property
    def size(self) -> int:
        return len(self.customers)


@dataclass(frozen=True)
class Plan:
    """How much to spend acquiring a customer, and what to compare it to.

    The plan exists so the verdict is not a free-floating opinion.
    A payback period of three months means something against a target;
    it means nothing on its own.
    """

    #: The most the company is willing to spend to acquire one customer.
    max_cac: Decimal
    #: The longest it will take to get the money back.
    max_payback_months: int
    #: The least a customer must be worth for acquisition to be allowed.
    min_ltv: Decimal

    def __post_init__(self) -> None:
        if self.max_cac <= 0:
            raise ValueError("max_cac must be positive")
        if self.max_payback_months <= 0:
            raise ValueError("max_payback_months must be positive")
