"""Whether the goods arrive when they are supposed to, and what it
costs when they do not.

A business buys from suppliers who promise dates. The promise is a
number: "twenty days". The delivery is a date. The gap between them
is a service failure, and it is measured every time.

**A late delivery is a one-off event. Unreliability is a permanent
condition.** That distinction is the whole of this tool.

One delivery fifteen days late is an incident: the business waits, it
might run out, the cost is what happens on that occasion. But a
supplier that is *frequently* late is something else entirely, because
the business cannot plan against a promise it knows is unreliable. It
does two things: it orders earlier than it needs to, and it carries
more stock than it needs, so that a late delivery does not stop the
works.

**That extra stock is insurance, and it is the real cost.** The
business holds it, pays for it, and gets no use out of it. It is
money tied up in the warehouse purely because the supplier cannot be
trusted to do what it said.

So the tool reports two different numbers and never mixes them:

- **What the lateness cost on the day.** The cash held over, the
  orders at risk, the one-off cost of the wait.
- **What the unreliability costs a year.** The insurance stock the
  business carries because of it, priced at the cost of money, every
  year, for as long as the supplier behaves this way.

The first is a bill for something that happened. The second is a
standing cost, and the second is the one that decides whether a
supplier is worth a conversation.

The pieces:

- `Delivery`: one order, what was promised, and what arrived
- `Supplier`: a supplier's book of deliveries, and what it adds up to
- `Funding`: what the business has, and what it costs to get more
- `Service`: the verdict on one supplier
- `Outcome`: what to do about one supplier
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum

#: Below this, a supplier's unreliability is not worth a conversation.
#: The number is a judgement, and a judgement about a phone call and a
#: follow-up, not about the arithmetic.
#:
#: It is a bar on what the unreliability costs *a year*, because that
#: is the figure a business decides on.
#:
#: The bar decides whether a supplier appears in the list worth acting
#: on. It does not decide the verdict: the verdict says how bad the
#: supplier is, and a supplier that is unreliable is unreliable
#: whether it is cheap to fix or not.
MIN_ANNUAL_COST_TO_ACT = 500.0


class Outcome(str, Enum):
    """What to do about one supplier."""

    #: Nothing to do. The supplier delivers when it says it will.
    RELIABLE = "reliable"
    #: The supplier is usually on time and occasionally not.
    WATCH = "watch"
    #: The supplier is not reliable, and there is something to do
    #: about it.
    FIX = "fix"
    #: The supplier is not reliable and nothing can be done about it.
    REPLACE = "replace"
    #: There is not enough in the book to say anything.
    NOT_ENOUGH_TO_SAY = "not_enough_to_say"


@dataclass(frozen=True)
class Delivery:
    """One order, what the supplier promised, and what arrived.

    The promise and the arrival are kept apart, because the gap
    between them is the whole measurement. A supplier that promises
    twenty days and delivers in twenty days has made no promise worth
    checking; one that promises twenty and delivers in forty has.
    """

    #: The order's own reference.
    delivery_id: str
    #: Which supplier it was bought from.
    supplier_name: str
    #: What the order is worth.
    amount: float = 0.0
    #: When the order was placed.
    order_date: date = date(2026, 1, 1)
    #: The date the supplier promised to deliver on.
    promised_date: date = date(2026, 1, 1)
    #: The date the goods actually arrived. None means it has not.
    delivered_date: date | None = None
    #: The days within which the invoice falls due.
    net_days: int = 30
    #: Whether the goods arriving late stopped the business.
    caused_stockout: bool = False

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError(f"a delivery amount cannot be negative, got {self.amount}")
        if self.net_days < 0:
            raise ValueError(f"the net term cannot be negative, got {self.net_days}")
        if self.delivered_date is not None and self.delivered_date < self.order_date:
            raise ValueError(
                "the goods cannot arrive before the order was placed: "
                f"got {self.delivered_date} and {self.order_date}"
            )

    @property
    def promised_days(self) -> int:
        """The lead time the supplier promised."""
        return (self.promised_date - self.order_date).days

    @property
    def actual_days(self) -> int | None:
        """The lead time the supplier actually took, if it has arrived."""
        if self.delivered_date is None:
            return None
        return (self.delivered_date - self.order_date).days

    @property
    def is_delivered(self) -> bool:
        """Whether the goods have arrived."""
        return self.delivered_date is not None

    @property
    def days_late(self) -> int:
        """How many days late the goods were. Zero if on time or
        early, and zero if it has not arrived yet."""
        if self.delivered_date is None:
            return 0
        return max(0, (self.delivered_date - self.promised_date).days)

    @property
    def days_early(self) -> int:
        """How many days early the goods arrived, if they did."""
        if self.delivered_date is None:
            return 0
        return max(0, (self.promised_date - self.delivered_date).days)

    @property
    def is_on_time(self) -> bool:
        """Whether the goods arrived on the day they were promised."""
        if self.delivered_date is None:
            return False
        return self.delivered_date <= self.promised_date

    @property
    def is_pending(self) -> bool:
        """Whether the goods have not arrived yet."""
        return self.delivered_date is None

    @property
    def due_date(self) -> date:
        """When the cash goes out for this order."""
        return self.promised_date + timedelta(days=self.net_days)

    @property
    def cash_tied_up(self) -> int:
        """How many days the money paid for these goods was tied up in
        goods that had not arrived.

        The business pays on the due date whether or not the goods
        have arrived, so the cash does not go out late. What happens
        is that the business has paid, and has nothing. The number of
        days between the promised date and the arrival is how long the
        money it has already committed was locked in goods it could
        not use, sell or put to work.

        This is the days that went wrong, and it is the figure the
        one-off cost is priced on. It is *not* the days past the due
        date: the payment was not late, so there is no extra interest
        to pay. The cost is the money that could not be doing anything
        else.
        """
        if self.delivered_date is None:
            return 0
        return max(0, (self.delivered_date - self.promised_date).days)

    @property
    def cash_held_over(self) -> int:
        """How many days the cash is held beyond the terms.

        This is the minority of cases: the goods arrive after the due
        date, so the business has paid for goods it does not have and
        the payment date has gone by too. It is worth knowing, because
        it is the case where the business is out of pocket on both
        counts, but it is not the common case and it is not what the
        cost is priced on.
        """
        if self.delivered_date is None:
            return 0
        return max(0, (self.delivered_date - self.due_date).days)

    def as_text(self) -> str:
        """The promise, the way a supplier writes it."""
        return f"{self.promised_days} days"


@dataclass(frozen=True)
class Funding:
    """What the business has, and what it costs to get more.

    The same shape the other working-capital tools use, because it is
    the same question: what does the business's money cost it to hold?
    """

    #: The cash the business has on hand that it could put to work.
    available_cash: float = 0.0
    #: The return the business earns on the cash it holds, as a share
    #: per year.
    cash_yield: float = 0.0
    #: The cost of borrowing, as a share per year.
    borrowing_rate: float = 0.0
    #: The carrying cost of stock, as a share per year. What it costs
    #: to hold inventory: the warehousing, the insurance, the
    #: obsolescence. This is the rate at which insurance stock is
    #: priced.
    carrying_cost: float = 0.20
    #: What one delivery that stops the business costs. A stockout is
    #: a production halt: the line waits, the shift is paid for and
    #: produces nothing, and the customer waits too.
    #:
    #: The business knows this figure and the tool cannot work it out:
    #: a day's lost output depends on what the business makes, which
    #: is not derivable from a list of delivery dates. So the business
    #: is asked for it, the same way it is asked for its cost of
    #: money.
    #:
    #: Without it, a stoppage cannot be compared with anything, and the
    #: book would rank the supplier that stopped the business twice
    #: below one that was merely late. Zero means the business has not
    #: said, and a stoppage is then counted but not priced.
    stoppage_cost: float = 0.0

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
        if not 0.0 <= self.carrying_cost <= 1.0:
            raise ValueError(
                f"a carrying cost is a share of the stock's value, "
                f"got {self.carrying_cost}"
            )
        if self.stoppage_cost < 0:
            raise ValueError(
                f"a stoppage cost cannot be negative, got {self.stoppage_cost}"
            )


@dataclass(frozen=True)
class Supplier:
    """A supplier, its book of deliveries, and what it sells.

    The demand figure is what makes the insurance stock computable.
    A supplier that is late forces the business to hold extra stock
    to cover the days it might be let down, and the size of that stock
    is the supplier's *own daily demand* times the days of lateness
    the business has to cover.

    Without the demand rate the tool can say a supplier is unreliable
    but not what that unreliability costs, and the cost is the whole
    point.
    """

    #: The supplier's name.
    supplier_name: str
    #: What the business buys from them, and what it gets.
    deliveries: tuple[Delivery, ...] = ()
    #: What the business uses from this supplier, a day. The stock
    #: cover the business needs.
    daily_demand: float = 0.0
    #: The lead time the supplier is held to. What the business
    #: promises its own customers, and what the stock cover has to be
    #: built around.
    required_lead_days: int = 0

    def __post_init__(self) -> None:
        if self.daily_demand < 0:
            raise ValueError(
                f"daily demand cannot be negative, got {self.daily_demand}"
            )
        if self.required_lead_days < 0:
            raise ValueError(
                f"the required lead time cannot be negative, "
                f"got {self.required_lead_days}"
            )

    @property
    def delivered(self) -> list[Delivery]:
        """The deliveries that have arrived."""
        return [d for d in self.deliveries if d.is_delivered]

    @property
    def pending(self) -> list[Delivery]:
        """The deliveries still to come."""
        return [d for d in self.deliveries if d.is_pending]

    @property
    def annual_spend(self) -> float:
        """What the business spends with this supplier."""
        return sum(d.amount for d in self.deliveries)

    @property
    def average_spend_per_delivery(self) -> float:
        """What one delivery is worth, on average."""
        if not self.deliveries:
            return 0.0
        return self.annual_spend / len(self.deliveries)

    def as_text(self) -> str:
        """The supplier's name and what it is bought for."""
        return self.supplier_name


@dataclass(frozen=True)
class Service:
    """What one supplier's record adds up to, and what to do about it.

    The two costs are kept apart because they are different kinds of
    number:

    - `late_cost` is the money lost on the days that went wrong. It
      is a bill for what happened.
    - `insurance_cost` is the money tied up in stock the business
      carries to protect itself from what will happen again. It is a
      standing cost, every year, for as long as the supplier behaves
      this way.
    """

    supplier: Supplier
    #: The verdict.
    outcome: Outcome = Outcome.RELIABLE
    #: The number of deliveries that have arrived.
    delivered_count: int = 0
    #: The number of deliveries still to come.
    pending_count: int = 0
    #: How many arrived on time.
    on_time_count: int = 0
    #: How many arrived late.
    late_count: int = 0
    #: The share of deliveries that arrived on time, by count.
    on_time_rate: float = 0.0
    #: The share of the money that arrived on time. A big order late
    #: matters more than a small one late, so this is the share that
    #: counts.
    on_time_value_rate: float = 0.0
    #: The average number of days late, over the late deliveries.
    average_days_late: float = 0.0
    #: The worst number of days late.
    worst_days_late: int = 0
    #: How many deliveries stopped the business.
    stockouts: int = 0
    #: What those stoppages cost. Zero when the business has not said
    #: what a stoppage is worth.
    stoppage_loss: float = 0.0
    #: The money lost on the days that went wrong: the cost of the
    #: money that was tied up in goods that had not arrived.
    late_cost: float = 0.0
    #: The extra stock the business carries as insurance, in money.
    insurance_stock: float = 0.0
    #: What that insurance stock costs a year.
    insurance_cost: float = 0.0
    #: The lead time the supplier's record actually supports.
    reliable_lead_days: int = 0
    #: The gap between the lead time promised and the one supported.
    promise_gap_days: int = 0
    #: Why the outcome is what it is.
    reason: str = ""

    @property
    def annual_cost(self) -> float:
        """What the supplier's unreliability costs the business a year.

        Three pieces, and they are different kinds of number:

        - **The stoppages.** What the deliveries that halted the
          business cost. These are the worst of it, and they are why a
          supplier that stops the works ranks above one that is
          merely slow.
        - **The late days.** The bill for what happened on the days
          that went wrong.
        - **The insurance stock.** The standing cost of carrying stock
          the business does not need, to protect itself from what
          will happen again.

        The business pays all three, so the total is what the
        supplier is worth fixing by.
        """
        return self.stoppage_loss + self.late_cost + self.insurance_cost

    @property
    def is_reliable(self) -> bool:
        """Whether the supplier keeps its promises."""
        return self.outcome in (Outcome.RELIABLE, Outcome.WATCH)


@dataclass
class Plan:
    """The whole book of suppliers, and where the money is going.

    The point is the ranking. A business buys from thirty suppliers
    and cannot fix all of them. The question worth answering is which
    two or three are worth a conversation, and the answer is the ones
    whose unreliability is costing the most money.
    """

    #: The verdict on each supplier.
    services: list[Service] = field(default_factory=list)
    #: What the business has, and what it costs to get more.
    funding: Funding = Funding()
    #: The money tied up in goods that have not arrived.
    goods_in_flight: float = 0.0
    #: The money the business has paid for and does not have: the
    #: goods that were promised, were paid for, and arrived late.
    #:
    #: This is a stock of money, not a cost. The cost of the lateness
    #: is `Service.late_cost`, and the two must not be confused: this
    #: figure says how much of the balance sheet is locked in goods
    #: nobody can use, and that figure says what that lock-up cost
    #: for the days it lasted.
    paid_for_nothing: float = 0.0
    #: Why the plan is what it is.
    reason: str = ""

    @property
    def worth_fixing(self) -> list[Service]:
        """The suppliers worth a conversation, most expensive first.

        Three rules, and the order matters.

        **A supplier that stopped the business comes first, whatever
        the money says.** A stoppage is a production halt, and it is
        not comparable with a few days of interest: there is no point
        negotiating a lead time with a supplier that has already cost
        the business a shift. So a stoppage outranks a supplier that
        is only slow.

        **A supplier that costs less than the bar is not on the list.**
        Being unreliable is not the same as being worth a phone call.
        The bar is on the annual cost, because that is the figure the
        business decides on.

        Within the same severity, the bigger cost comes first.
        """
        return sorted(
            (
                s
                for s in self.services
                if s.outcome in (Outcome.FIX, Outcome.REPLACE)
                and s.annual_cost >= MIN_ANNUAL_COST_TO_ACT
            ),
            key=lambda s: (s.stockouts > 0, s.annual_cost),
            reverse=True,
        )

    @property
    def total_annual_cost(self) -> float:
        """What the whole book's unreliability costs a year."""
        return sum(s.annual_cost for s in self.services)

    @property
    def total_stockouts(self) -> int:
        """How many deliveries across the book stopped the business."""
        return sum(s.stockouts for s in self.services)
