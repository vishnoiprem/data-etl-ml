"""When the cash goes out, and how much of it is tied up.

A business places purchase orders and they sit open until the invoice
arrives and the clock starts. Then the cash goes out on a schedule:
not when the order was placed, but when the invoice falls due.

**The schedule is the whole problem.** A book of purchase orders that
looks like 500,000 of spending is not 500,000 leaving the bank this
month. It is 500,000 leaving over the next ninety days, and which
days depends on when each invoice was raised and what terms the
supplier runs on. Two books with identical totals can have completely
different cash profiles.

**Working capital is the cash that is gone but not yet spent.** For a
business, that is the money sitting in the bank that is already
committed to goods nobody has received. The tool measures it: how
much, on average, over the year.

**The question worth answering is which orders to pull forward.** If
the business needs cash in March, the answer is not "raise more
money". It is "which invoices can be brought forward, and what does
bringing them forward cost?" Bringing an invoice forward means paying
early -- and paying early is only worth it if the discount beats what
the money would have earned. Sometimes the answer is the opposite:
the business is paying too late, and pulling an order *later* releases
cash it never had.

The pieces:

- `PurchaseOrder`: one order, the supplier, the amount, and the terms
- `Recurrence`: how often an order like this one comes round again
- `Funding`: what the business has, and what it costs to get more
- `Pull`: one order, and what moving it is worth
- `Outcome`: what to do about one order
- `Plan`: the whole book, and where the cash hurts

The model holds what the business knows. The engine decides.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum


class Outcome(str, Enum):
    """What to do about one purchase order."""

    #: Nothing to do. The order is fine where it is.
    LEAVE = "leave"
    #: Pay this one early. It brings cash forward and earns a discount.
    PULL_FORWARD = "pull_forward"
    #: Pay this one later than its terms say, if the supplier allows it.
    #: It releases cash without costing a discount.
    PUSH_BACK = "push_back"
    #: The order is so large it cannot be moved at all.
    TOO_BIG = "too_big"


@dataclass(frozen=True)
class Recurrence:
    """How often an order like this one comes round again.

    A purchase order book is not a list of one-off events. A business
    that buys the same thing every month has, in truth, one decision
    repeated twelve times, and the money in it is twelve times what a
    single order looks like.

    Without this, the tool prices one order and reports it as though
    the book were that one order. Every figure would then be out by
    the number of times the purchase comes round -- twelve times for a
    monthly buy, fifty-two for a weekly one.

    So the tool asks how often each order repeats, and reports what
    the move is worth *a year*, which is the only figure a business
    decision can be made on.
    """

    #: The order comes round this many times a year.
    #: One means it is a one-off, and the year's value is the order's.
    times_per_year: int = 1

    def __post_init__(self) -> None:
        if self.times_per_year < 1:
            raise ValueError(
                "a purchase comes round at least once a year, "
                f"got {self.times_per_year}"
            )

    @property
    def is_recurring(self) -> bool:
        """Whether this purchase repeats."""
        return self.times_per_year > 1

    def as_text(self) -> str:
        """How often it comes round, in words."""
        if self.times_per_year == 1:
            return "once"
        if self.times_per_year == 12:
            return "monthly"
        if self.times_per_year == 52:
            return "weekly"
        if self.times_per_year == 4:
            return "quarterly"
        return f"{self.times_per_year} times a year"


@dataclass(frozen=True)
class Occurrence:
    """One arrival of a purchase, with its own invoice and its own cash.

    The book a business actually runs on is a list of these, not a list
    of orders. An order that comes round every month is twelve of
    them, each with its own due date, and the schedule, the working
    capital and the cash on hand are all worked out from the
    occurrences.
    """

    #: The order this arrival belongs to.
    order: PurchaseOrder
    #: Which arrival this is: the first is 0.
    index: int = 0
    #: When this arrival's invoice was raised.
    invoice_date: date = date(2026, 1, 1)

    @property
    def amount(self) -> float:
        """What this arrival is worth."""
        return self.order.amount

    @property
    def net_days(self) -> int:
        """The terms this arrival runs on."""
        return self.order.net_days

    @property
    def has_discount(self) -> bool:
        """Whether a discount is on offer for this arrival."""
        return self.order.has_discount

    @property
    def due_date(self) -> date:
        """When the cash goes out for this arrival."""
        return self.invoice_date + timedelta(days=self.order.net_days)

    @property
    def discount_date(self) -> date:
        """The last day this arrival's discount can be taken."""
        return self.invoice_date + timedelta(days=self.order.discount_days)

    @property
    def latest_date(self) -> date:
        """The latest this arrival's cash can go out."""
        return self.due_date + timedelta(days=self.order.max_delay_days)

    @property
    def discount(self) -> float:
        """What this arrival's discount is worth."""
        return self.order.discount

    def as_text(self) -> str:
        """The terms, the way a supplier writes them."""
        return self.order.as_text()


@dataclass(frozen=True)
class PurchaseOrder:
    """One order, and what the supplier will do about when it is paid.

    The dates matter more than the money. An order's cash goes out on
    the invoice date plus the terms, not on the order date, so the two
    dates are kept apart.
    """

    #: The order's own reference.
    order_id: str
    #: Who the supplier is.
    supplier_name: str
    #: What the order is worth.
    amount: float = 0.0
    #: When the order was placed.
    order_date: date = date(2026, 1, 1)
    #: When the invoice was raised. The terms start here.
    invoice_date: date = date(2026, 1, 1)
    #: The days within which the invoice falls due.
    net_days: int = 30
    #: The discount for paying early, as a share of the invoice.
    discount_rate: float = 0.0
    #: The days within which the discount can be taken.
    discount_days: int = 0
    #: The most the supplier will let the business delay, in days.
    #: Zero means no flexibility.
    max_delay_days: int = 0
    #: How often a purchase like this one comes round again.
    recurrence: Recurrence = field(default_factory=Recurrence)
    #: The day the first occurrence was invoiced. Every later occurrence
    #: is spaced this far apart.
    interval_days: int = 30

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError(f"an order amount cannot be negative, got {self.amount}")
        if self.net_days < 0:
            raise ValueError(f"the net term cannot be negative, got {self.net_days}")
        if self.discount_days < 0:
            raise ValueError(
                f"a discount window cannot be negative, got {self.discount_days}"
            )
        if self.max_delay_days < 0:
            raise ValueError(
                f"a delay cannot be negative, got {self.max_delay_days}"
            )
        if self.interval_days < 1:
            raise ValueError(
                f"the gap between repeats cannot be less than a day, "
                f"got {self.interval_days}"
            )
        if not 0.0 <= self.discount_rate <= 1.0:
            raise ValueError(
                f"a discount is a share of the invoice, got {self.discount_rate}"
            )
        if self.discount_rate > 0 and self.discount_days > self.net_days:
            raise ValueError(
                "the discount window cannot run past the day the invoice is due: "
                f"got {self.discount_days} discount days and {self.net_days} net days"
            )

    def occurrences(self, horizon_days: int = 365) -> list["Occurrence"]:
        """Every time this purchase comes round inside the horizon.

        A recurring order is not one order. It is the same purchase
        arriving on a calendar -- every month, every week -- and each
        arrival is its own invoice, with its own due date and its own
        cash going out on its own day.

        So the book is worked out from occurrences, not from orders. An
        order that comes round twelve times a year puts twelve payments
        on the schedule and holds twelve invoices' worth of cash in
        working capital at the steady state, and a tool that priced it
        as a single payment would be out by the number of repeats.

        The count is the recurrence's, not the horizon's. A purchase
        that comes round four times a year comes round four times,
        whatever the gap between the repeats happens to be, and a
        purchase that comes round twelve times a year comes round
        twelve times and not once more because the thirteenth would
        fall inside the horizon.
        """
        first = self.invoice_date
        if self.recurrence.times_per_year == 1:
            return [Occurrence(order=self, index=0, invoice_date=first)]

        out: list[Occurrence] = []
        for index in range(self.recurrence.times_per_year):
            day = first + timedelta(days=index * self.interval_days)
            if (day - first).days > horizon_days:
                break
            out.append(Occurrence(order=self, index=index, invoice_date=day))
        return out

    @property
    def has_discount(self) -> bool:
        """Whether the supplier offers a discount for paying early."""
        return self.discount_rate > 0 and self.discount_days > 0

    @property
    def due_date(self) -> date:
        """When the cash goes out, if the business pays on time."""
        return self.invoice_date + timedelta(days=self.net_days)

    @property
    def discount_date(self) -> date:
        """The last day the discount can be taken."""
        return self.invoice_date + timedelta(days=self.discount_days)

    @property
    def earliest_date(self) -> date:
        """The earliest the cash can go out."""
        return self.invoice_date

    @property
    def latest_date(self) -> date:
        """The latest the cash can go out, if the supplier allows it."""
        return self.due_date + timedelta(days=self.max_delay_days)

    @property
    def discount(self) -> float:
        """What the discount is worth, in money."""
        return self.amount * self.discount_rate

    @property
    def net_amount(self) -> float:
        """What the business pays if it takes the discount."""
        return self.amount - self.discount

    def as_text(self) -> str:
        """The terms the way a supplier writes them."""
        if not self.has_discount:
            return f"net {self.net_days}"
        percent = self.discount_rate * 100
        whole = int(percent)
        fraction = percent - whole
        if abs(fraction) < 1e-9:
            return f"{whole}/{self.discount_days} net {self.net_days}"
        return f"{percent:.4f}".rstrip("0").rstrip(".") + (
            f"/{self.discount_days} net {self.net_days}"
        )


@dataclass(frozen=True)
class Funding:
    """What the business has, and what it costs to get more.

    The same shape the early-payment analyser uses, because it is the
    same question: what does the business's money cost it to hold?
    """

    #: The cash the business has on hand that it could put to work.
    available_cash: float = 0.0
    #: The return the business earns on the cash it holds, as a share
    #: per year.
    cash_yield: float = 0.0
    #: The cost of borrowing, as a share per year.
    borrowing_rate: float = 0.0
    #: The business's own payment cycle, in days. What the business
    #: does when nobody has terms.
    standard_net_days: int = 30

    def __post_init__(self) -> None:
        if self.available_cash < 0:
            raise ValueError(
                f"available cash cannot be negative, got {self.available_cash}"
            )
        if self.cash_yield < 0:
            raise ValueError(f"a cash yield cannot be negative, got {self.cash_yield}")
        if self.borrowing_rate < 0:
            raise ValueError(
                f"a borrowing rate cannot be negative, got {self.borrowing_rate}"
            )
        if self.standard_net_days < 0:
            raise ValueError(
                f"the payment cycle cannot be negative, got {self.standard_net_days}"
            )


@dataclass(frozen=True)
class Pull:
    """One order, and what moving it is worth.

    "Pulling forward" means paying earlier than the terms ask.
    "Pushing back" means paying later, if the supplier allows it. Both
    move the same money at different times, and both are measured
    against the same thing: what the business's money is worth over
    the days moved.
    """

    order: PurchaseOrder
    #: The outcome.
    outcome: Outcome = Outcome.LEAVE
    #: When the cash goes out now.
    current_date: date = date(2026, 1, 1)
    #: When the cash would go out if this order is moved.
    moved_date: date = date(2026, 1, 1)
    #: The days the cash moved by. Positive means earlier.
    days_moved: int = 0
    #: What the move is worth for this one occurrence, in money.
    #: Positive means the business gains.
    value_per_occurrence: float = 0.0
    #: What the move is worth a year, once the purchase is counted as
    #: many times as it comes round.
    annual_value: float = 0.0
    #: What the discount is worth, in money, if it is taken.
    discount_captured: float = 0.0
    #: Why the outcome is what it is.
    reason: str = ""

    @property
    def is_worth_moving(self) -> bool:
        """Whether there is money in moving this order."""
        return self.outcome in (Outcome.PULL_FORWARD, Outcome.PUSH_BACK)


@dataclass
class Plan:
    """The whole book, and where the cash hurts.

    The schedule is the point. A business whose book of orders runs
    out to 500,000 of cash in a month it cannot afford is in a
    different position from one whose book runs smoothly, and the
    two look identical on a list of orders.
    """

    #: The orders, and what moving each one is worth.
    pulls: list[Pull] = field(default_factory=list)
    #: What the business has, and what it costs to get more.
    funding: Funding = Funding()
    #: The cash going out, day by day, over the period.
    schedule: dict[date, float] = field(default_factory=dict)
    #: The cash tied up in the book, day by day.
    working_capital_series: dict[date, float] = field(default_factory=dict)
    #: The cash the business has left, day by day, once it has paid
    #: everything falling due.
    cash_series: dict[date, float] = field(default_factory=dict)
    #: The peak amount of cash tied up in the book.
    peak_working_capital: float = 0.0
    #: The day the peak falls on.
    peak_date: date = date(2026, 1, 1)
    #: The average amount of cash tied up over the period.
    average_working_capital: float = 0.0
    #: The day the business runs out of money, if it does.
    shortfall_date: date | None = None
    #: How deep the hole gets: the worst the balance ever goes, as a
    #: positive number. This is the size of the hole, not the size of
    #: the hole on the first bad day -- a book that goes short and
    #: keeps going is short by more every month, and reporting the
    #: first day's figure would name the smallest number in the
    #: series.
    shortfall: float = 0.0
    #: The first day the business has no cash left, if any.
    first_breach_date: date | None = None
    #: The day the balance is at its lowest, whether or not it is below
    #: zero.
    lowest_date: date = date(2026, 1, 1)
    #: The lowest the balance ever gets. Negative means the business
    #: is short that day.
    lowest_balance: float = 0.0
    #: The cash the book sends out over the year.
    total_outflow: float = 0.0
    #: The heaviest day in the schedule.
    peak_payment_day: date = date(2026, 1, 1)
    #: What lands on that day.
    peak_payment: float = 0.0
    #: Why the plan is what it is.
    reason: str = ""

    @property
    def worth_moving(self) -> list[Pull]:
        """The orders worth moving, most valuable first."""
        return sorted(
            (p for p in self.pulls if p.is_worth_moving),
            key=lambda p: p.annual_value,
            reverse=True,
        )

    @property
    def total_annual_value(self) -> float:
        """What moving all of them would be worth a year."""
        return sum(p.annual_value for p in self.worth_moving)

    @property
    def has_shortfall(self) -> bool:
        """Whether the business runs out of money inside the period."""
        return self.shortfall_date is not None
