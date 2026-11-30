"""The data a cash forecast is built from.

A forecast is a set of expected cash movements over the next thirteen
weeks, plus the cash position that starts them. Everything else in this
package is either arithmetic on those things or a report of the result.

The vocabulary here is deliberately the treasury one:

- a **flow** is money moving in or out
- a **week** is the reporting bucket, and it is identified by the date
  it starts on
- the **opening balance** is cash on hand at the start of the week
- the **closing balance** is what is left at the end of it

The two ideas that catch people out, and that this package handles
explicitly, are:

**Timing is a guess, not a fact.** An invoice due on the 30th of the
month may be paid on the 30th, or two weeks later, or not at all. A
forecast that treats every invoice as certain is a forecast that is
wrong in the way that matters. So every expected flow carries a
confidence, and the engine can produce a pessimistic and an optimistic
version of the same week.

**A forecast that never disagrees with reality is not a forecast.** The
actual movements for a week that has already happened are known, and
comparing them with what was expected is the only way to find out
whether the forecast can be trusted. That comparison is a **variance**.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum


class FlowDirection(str, Enum):
    """Which way the money moves."""

    INFLOW = "inflow"
    OUTFLOW = "outflow"

    @property
    def sign(self) -> int:
        """+1 for money arriving, -1 for money leaving."""
        return 1 if self is FlowDirection.INFLOW else -1


class Bucket(str, Enum):
    """Which part of the business a movement comes from.

    The bucket matters because a cash position is not the only thing
    that matters. Cash is only useful if it is in the right place at
    the right time, so a forecast has to say not just whether the
    company runs out of money but when and why.
    """

    RECEIVABLES = "receivables"
    PAYABLES = "payables"
    PAYROLL = "payroll"
    TAX = "tax"
    INVENTORY = "inventory"
    DEBT = "debt"
    CAPEX = "capex"
    OTHER = "other"


class Certainty(str, Enum):
    """How confident we are that a movement happens as expected.

    This drives the pessimistic and optimistic scenarios. A movement
    that is already contracted is certain. A movement that depends on
    a customer paying an invoice on time is probable. A movement that
    depends on a forecast winning new business is speculative.
    """

    CERTAIN = "certain"
    PROBABLE = "probable"
    SPECULATIVE = "speculative"

    @property
    def timing_days(self) -> int:
        """How many days late this kind of movement typically lands.

        A certain movement happens on the date it is scheduled. A
        probable one usually happens on the date. A speculative one
        rarely happens exactly when you want it to.
        """
        return {
            Certainty.CERTAIN: 0,
            Certainty.PROBABLE: 7,
            Certainty.SPECULATIVE: 21,
        }[self]


@dataclass(frozen=True)
class ExpectedFlow:
    """A movement of cash that is expected to happen.

    `amount` is always positive. The direction says which way it goes,
    so there is no ambiguity about a negative amount and no chance of
    the two cancelling out by mistake.
    """

    flow_id: str
    direction: FlowDirection
    amount: float
    due_date: date
    bucket: Bucket
    certainty: Certainty = Certainty.PROBABLE
    description: str = ""
    #: How far past the due date this one actually landed, in days.
    #: Filled in when the movement is matched against reality.
    actual_date: date | None = None

    @property
    def signed_amount(self) -> float:
        """The amount with the direction folded in."""
        return self.amount * self.direction.sign

    @property
    def is_realised(self) -> bool:
        """Whether this movement has actually happened."""
        return self.actual_date is not None

    @property
    def expected_date(self) -> date:
        """When we expect it to land, allowing for the certainty."""
        return self.due_date + timedelta(days=self.certainty.timing_days)

    @property
    def delay_days(self) -> int:
        """How many days late it landed. Zero if it has not landed."""
        if self.actual_date is None:
            return 0
        return (self.actual_date - self.due_date).days


@dataclass(frozen=True)
class ActualFlow:
    """A movement of cash that actually happened.

    Actual movements come from the bank, not from a plan. They are
    matched to expected movements so the two can be compared.
    """

    actual_id: str
    direction: FlowDirection
    amount: float
    value_date: date
    bucket: Bucket
    description: str = ""

    @property
    def signed_amount(self) -> float:
        return self.amount * self.direction.sign


@dataclass(frozen=True)
class OpeningPosition:
    """Where the cash position starts.

    This is cash in the bank at the start of the forecast horizon, plus
    any facility that can be drawn on. The facility matters because
    available cash is not the same as cash: a business with a 500,000
    overdraft and 20,000 in the bank is not in the same position as one
    with 500,000 in the bank, and the forecast should say so.
    """

    cash_at_bank: float
    overdraft_limit: float = 0.0
    as_of: date = field(default_factory=date.today)

    @property
    def liquidity(self) -> float:
        """Cash plus the headroom on the facility."""
        return self.cash_at_bank + self.overdraft_limit


@dataclass(frozen=True)
class ForecastPolicy:
    """The rules the forecast is run against.

    These are the treasurer's decisions, not the engine's. The engine
    reads them; it does not choose them.
    """

    #: The minimum cash the business wants to hold at all times.
    minimum_cash: float = 0.0
    #: Weeks ahead the forecast runs.
    horizon_weeks: int = 13
    #: How many days before the forecast is rebuilt.
    refresh_interval_days: int = 7
    #: How long a movement may be delayed and still be counted as on
    #: time rather than as late.
    grace_period_days: int = 3
    #: Flows with less confidence than this are not counted at all in
    #: the base case.
    minimum_certainty: Certainty = Certainty.PROBABLE

    def weeks(self) -> list[date]:
        """The start dates of the weeks in the horizon."""
        return []  # replaced by the engine, which knows the start date


@dataclass(frozen=True)
class Week:
    """One week of the forecast.

    Identified by the date it starts. The dates are Mondays, because
    a treasury week that starts on a Sunday is a week that nobody
    signs off.
    """

    start: date

    @property
    def end(self) -> date:
        """The Sunday that closes the week."""
        return self.start + timedelta(days=6)

    @property
    def label(self) -> str:
        """A readable name for the week."""
        return self.start.strftime("%d %b %Y")

    def contains(self, when: date) -> bool:
        """Whether a date falls inside this week."""
        return self.start <= when <= self.end

    @property
    def short_label(self) -> str:
        """A compact label for tables."""
        return self.start.strftime("%d %b")


def week_start(when: date) -> date:
    """The Monday of the week a date falls in.

    Weeks start on Monday and end on Sunday, so the start of the week
    containing a date is that date's Monday.
    """
    return when - timedelta(days=when.weekday())


def build_weeks(start: date, horizon_weeks: int) -> list[Week]:
    """The weeks of a forecast running from `start` for the horizon.

    The first week is the one containing `start`, so a forecast built
    on a Wednesday covers that Wednesday, and the cash position given
    is as of that Wednesday.
    """
    if horizon_weeks <= 0:
        return []
    first = week_start(start)
    return [Week(start=first + timedelta(weeks=i)) for i in range(horizon_weeks)]
