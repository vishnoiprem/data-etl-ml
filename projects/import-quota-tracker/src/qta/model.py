"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about a quota* or a *fact about
the business*. The judgements live in `engine.py`; the reading lives
in `report.py`.

A quota is a **hard cap on a quantity**, not a price. It says: no more
than this much, in this period, under this tariff line, from this
country. When it runs out, the goods cannot be imported at all -- not
at a higher price, not later, not with more paperwork. **There is no
higher price.** That is what makes a quota different from every other
number in trade, and it is why the tool has to be careful about what it
reports.

The vocabulary:

- a **quota** is one cap: a line, a country, a period, a limit;
- a **period** is the window the quota runs over, and it has a start
  and an end;
- a **consumption** is one draw against a quota: how much, when, and
  by whom;
- a **forecast** is what the business *expects* to consume, which is
  an expectation and not a fact;
- and a **headroom** is how much is left.

The distinction the whole tool turns on: **a quota has three different
numbers in it, and they are not the same number.**

1. the **limit** -- how much the quota allows in total;
2. what **this business** has used -- its own consumption;
3. what **anyone** has used -- the whole market's draw on the same
   quota.

Only the second of those is the business's own doing. Only the third
of them tells the business whether it can get what it wants, because a
quota that is 10% used by everyone else is not available to this
business. Conflating them is the mistake this tool exists to avoid,
and it is the mistake a spreadsheet makes every time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class QuotaKind(str, Enum):
    """What kind of cap a quota is."""

    ABSOLUTE = "absolute"
    """A cap on the quantity that may be imported, in units or in
    value."""

    TARIFF_RATE = "tariff_rate"
    """A cap on the quantity that may be imported at the preferential
    rate. Goods over the cap may still be imported, but at the
    ordinary rate, so this quota costs money rather than stopping
    trade. It is a different kind of thing and the report has to say
    which kind it is dealing with."""

    COUNTRY = "country"
    """A cap on the quantity that may be imported from one country
    into the others, as a safeguard measure."""

    ANTIDUMPING = "antidumping"
    """A cap on the volume of a specific product from a specific
    country that may enter at the duty-free rate."""


#: The kinds of quota that stop the goods outright. A tariff-rate
#: quota is not one of them: goods over the cap can still be
#: imported, at the ordinary rate. Conflating the two is what makes a
#: report say "trade is stopped" when all that has happened is that
#: the preferential rate has gone.
BLOCKING_KINDS = (QuotaKind.ABSOLUTE, QuotaKind.COUNTRY, QuotaKind.ANTIDUMPING)


def blocks_trade(kind: QuotaKind) -> bool:
    """Whether a quota of this kind stops the goods outright.

    A tariff-rate quota does not. The goods over the cap are still
    importable; they just pay the ordinary rate. So the two cases are
    different problems and have to be reported differently.
    """
    return kind in BLOCKING_KINDS


class Measure(str, Enum):
    """How a quota is measured."""

    UNITS = "units"
    """A count of things: tonnes, head, pairs, items."""

    VALUE = "value"
    """A money amount: dollars of customs value."""

    WEIGHT = "weight"
    """A weight: kilograms, tonnes."""


class Status(str, Enum):
    """Where a quota stands right now."""

    CLEAR = "clear"
    """Plenty of headroom. Nothing to do."""

    WATCH = "watch"
    """The business is consuming faster than the period can carry, or
    the headroom is thin enough that the forecast will breach it."""

    TIGHT = "tight"
    """The headroom is nearly gone and the forecast will breach it
    before the period ends."""

    BREACHED = "breached"
    """The business has consumed more than the quota allows. The
    excess has to be found, not forecast around."""

    EXHAUSTED = "exhausted"
    """The quota is used up and there is nothing left to draw on."""

    UNKNOWN = "unknown"
    """It cannot be worked out."""


class Severity(str, Enum):
    """How much a quota line matters."""

    CRITICAL = "critical"
    """Trade is stopped, or is about to be."""

    HIGH = "high"
    """Trade is going to be stopped unless something changes."""

    MEDIUM = "medium"
    """Worth watching."""

    LOW = "low"
    """Worth knowing, not worth acting on."""

    NONE = "none"
    """Nothing here is wrong."""


@dataclass(frozen=True)
class Quota:
    """One cap: a line, a country, a period and a limit."""

    #: The identifier of the quota, as the authority publishes it.
    quota_id: str

    #: What the quota covers, for the reader.
    description: str = ""

    #: The tariff line the quota is on. Several quotas can share a
    #: line, which is why the quota has its own identity.
    tariff_code: str = ""

    #: The country the quota applies to, when it applies to one.
    origin_country: str = ""

    #: What kind of cap it is.
    kind: QuotaKind = QuotaKind.ABSOLUTE

    #: How the quota is measured.
    measure: Measure = Measure.UNITS

    #: The total the quota allows over the period.
    limit: float = 0.0

    #: What the **other importers** have drawn against the quota, as
    #: the authority reports it. This is not the business's own use.
    #:
    #: The two are kept apart on purpose. "The quota is used up" and
    #: "this business has used up its share" are different facts, and
    #: a tool that runs them together cannot tell a business that is
    #: over the cap from one that is competing with everybody else
    #: for what is left.
    used_by_all: float = 0.0

    #: The day the quota period starts.
    period_start: date = date(2026, 1, 1)

    #: The day the quota period ends.
    period_end: date = date(2026, 12, 31)

    def __post_init__(self) -> None:
        if not self.quota_id:
            raise ValueError("a quota needs an id")
        if self.limit < 0:
            raise ValueError("a quota limit cannot be negative")
        if self.used_by_all < 0:
            raise ValueError("quota usage cannot be negative")
        if self.period_end <= self.period_start:
            raise ValueError("a quota period has to end after it starts")

    @property
    def days_in_period(self) -> int:
        """How long the period runs for.

        The end day counts, because a quota that runs to the 31st is
        available on the 31st.
        """
        return (self.period_end - self.period_start).days + 1

    @property
    def remaining_for_all(self) -> float:
        """How much is left for everybody.

        It cannot go below zero: once the quota is used up there is
        nothing left, and a negative number of units left would be a
        lie the rest of the tool would have to work around.
        """
        return max(0.0, self.limit - self.used_by_all)

    @property
    def share_used_by_all(self) -> float:
        """What share of the quota everybody has taken."""
        if self.limit <= 0:
            return 0.0
        return self.used_by_all / self.limit


@dataclass(frozen=True)
class Consumption:
    """One draw against a quota."""

    #: The quota it is drawn against.
    quota_id: str

    #: What was drawn, in the quota's own measure.
    quantity: float = 0.0

    #: The day it was drawn.
    on: date = date(2026, 1, 1)

    #: The value of the goods, when the quota is measured in value.
    value: float = 0.0

    def __post_init__(self) -> None:
        if self.quantity < 0:
            raise ValueError("a consumption cannot be negative")


@dataclass(frozen=True)
class Forecast:
    """What the business expects to draw.

    This is an **expectation**, not a fact. The report has to keep the
    two apart: the quota used is a fact, the quota expected to be used
    is not.
    """

    #: The quota it is expected against.
    quota_id: str

    #: How much is expected to be drawn, in the quota's own measure.
    quantity: float = 0.0

    #: The value expected, when the quota is measured in value.
    value: float = 0.0

    #: The day the last of it is expected to arrive.
    by: date | None = None

    def __post_init__(self) -> None:
        if self.quantity < 0:
            raise ValueError("a forecast cannot be negative")


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business and its tolerances. They cannot
    be derived from a quota.
    """

    #: The share of the headroom below which the business wants to be
    #: told about a quota, even if the forecast does not breach it.
    watch_threshold: float = 0.80

    #: The share of the headroom below which the quota is tight.
    tight_threshold: float = 0.95

    #: How much notice, in days, the business needs before a quota
    #: runs out. A business that needs eight weeks to find another
    #: source cannot react to a warning that arrives in the last week
    #: of the period.
    notice_days: int = 30

    #: Whether the business wants to see the quota it has already
    #: breached. It always should, but the flag is there because some
    #: callers only want the forward-looking view.
    include_breached: bool = True

    def __post_init__(self) -> None:
        if not 0.0 <= self.watch_threshold <= 1.0:
            raise ValueError("a watch threshold must be between 0 and 1")
        if not 0.0 <= self.tight_threshold <= 1.0:
            raise ValueError("a tight threshold must be between 0 and 1")
        if self.tight_threshold < self.watch_threshold:
            raise ValueError("the tight threshold cannot be below the watch threshold")
        if self.notice_days < 0:
            raise ValueError("a notice period cannot be negative")


@dataclass(frozen=True)
class QuotaLine:
    """One quota, with everything known about it."""

    #: The quota itself.
    quota: Quota

    #: What this business has drawn against it.
    consumed: float = 0.0

    #: The business's own draws, for the burn rate.
    consumptions: tuple[Consumption, ...] = ()

    #: What the business expects to draw.
    forecast: Forecast | None = None

    #: The day the tool is being run on. It is a fact about the
    #: calculation, not about the quota, so it is passed in rather
    #: than read from the clock.
    as_of: date = date(2026, 6, 30)

    #: What the business has done about it, for the reader.
    note: str = ""

    def __post_init__(self) -> None:
        if self.consumed < 0:
            raise ValueError("consumption cannot be negative")

    @property
    def available_to_business(self) -> float:
        """What this business can still draw.

        This is the quota that is left for everybody, less what this
        business has already taken. It is the number the forecast has
        to be measured against.

        It can go negative when the business has used more than its
        share, and the report has to say that rather than clamp it to
        zero -- a negative headroom is a fact.
        """
        return self.quota.remaining_for_all - self.consumed

    @property
    def overdrawn(self) -> float:
        """How much this business has drawn over the cap on its own.

        This is the part of the deficit that belongs to the business.
        When everybody has used up a quota, the business's own draw may
        still be well inside the limit -- the quota has simply gone.
        Calling that a negative headroom would blame the business for
        the crowd's use of the quota, so the two are kept apart.

        It is zero unless the business alone has gone over the cap.
        """
        return max(0.0, self.consumed - self.quota.limit)

    @property
    def oversubscribed(self) -> float:
        """How much more has been drawn against the quota than it allows.

        This is the whole picture: the other importers' draw plus this
        business's own draw, against the limit. It can be more than the
        limit, because the business may have gone over the cap while
        the others were inside it.

        It is zero when the quota has not been over-drawn.
        """
        return max(0.0, self.quota.used_by_all + self.consumed - self.quota.limit)

    @property
    def days_left(self) -> int:
        """How many days of the period are left.

        It is zero once the period has ended. A quota whose period is
        over cannot be drawn on whatever the forecast says.
        """
        return max(0, (self.quota.period_end - self.as_of).days + 1)

    @property
    def days_elapsed(self) -> int:
        """How many days of the period have gone."""
        return max(0, (self.as_of - self.quota.period_start).days + 1)

    @property
    def share_of_quota_used(self) -> float:
        """What share of the whole quota this business has taken."""
        if self.quota.limit <= 0:
            return 0.0
        return self.consumed / self.quota.limit

    @property
    def share_of_quota_available(self) -> float:
        """What share of what was left for everyone this business has
        taken.

        This is the number that says whether the business is ahead of
        its own history. It is measured against what was available
        when the business started, which is the whole quota less what
        everybody had already taken at that point.

        The business's own history is not a share of the quota. It is a
        share of what was left.
        """
        if self.quota.limit <= 0:
            return 0.0
        return self.consumed / self.quota.limit

    @property
    def daily_burn(self) -> float:
        """What the business has been drawing, per day.

        It is measured against the days **elapsed**, not the days in
        the period. A business that has used 60% of a quota in the
        first month of a twelve-month period is on a much faster pace
        than one that used 60% over the whole period, and the burn
        rate has to say so -- otherwise the forecast is wrong.
        """
        days = self.days_elapsed
        if days <= 0:
            return 0.0
        return self.consumed / days

    @property
    def projected_at_current_pace(self) -> float:
        """What the business will have used by the end of the period,
        if it keeps going at the pace it has been going.
        """
        return self.daily_burn * self.quota.days_in_period


@dataclass(frozen=True)
class QuotaVerdict:
    """What one quota means for the business."""

    #: The line it is about.
    line: QuotaLine

    #: Where the quota stands.
    status: Status = Status.UNKNOWN

    #: How much it matters.
    severity: Severity = Severity.NONE

    #: What is left for this business to draw.
    headroom: float = 0.0

    #: How much this business has drawn over the cap on its own. It
    #: is the part of the deficit that belongs to the business; the
    #: rest belongs to everybody else who used the quota.
    overdrawn: float = 0.0

    #: How much more has been drawn against the quota in total than
    #: the quota allows -- the other importers and this business
    #: together.
    oversubscribed: float = 0.0

    #: What the business is expected to draw.
    expected: float = 0.0

    #: How much of the expected draw will not fit.
    shortfall: float = 0.0

    #: How much more of the quota the business could draw if the
    #: forecast were wrong and it kept importing anyway.
    days_of_headroom_left: float = 0.0

    #: Why this is what it is, in a sentence.
    reason_text: str = ""

    #: What to do about it.
    action_text: str = ""

    @property
    def quota(self) -> Quota:
        """The quota this verdict is about."""
        return self.line.quota

    @property
    def measure(self) -> Measure:
        """What this quota is measured in."""
        return self.quota.measure

    @property
    def is_blocking(self) -> bool:
        """Whether the quota stops trade rather than costing money.

        It depends on two things and not one. A quota that is nearly
        used up is only a problem if the kind of quota means that
        running out stops the goods. A tariff-rate quota that is
        nearly used up costs money on the goods over the cap; it does
        not stop them.
        """
        if not blocks_trade(self.quota.kind):
            return False
        return self.status in (
            Status.BREACHED,
            Status.EXHAUSTED,
            Status.TIGHT,
        )

    @property
    def costs_money(self) -> bool:
        """Whether the quota costs the business money.

        It is the opposite case: a tariff-rate quota that is used up
        means the goods over the cap are charged at the ordinary rate.
        That is money, not a stop.
        """
        if blocks_trade(self.quota.kind):
            return False
        return self.status in (
            Status.BREACHED,
            Status.EXHAUSTED,
            Status.TIGHT,
            Status.WATCH,
        )


@dataclass(frozen=True)
class Book:
    """Every quota, and what they mean together."""

    #: The quotas, with what is known about each.
    lines: tuple[QuotaLine, ...] = ()

    #: The verdicts, one per quota. They are held here rather than
    #: worked out on demand, because the verdict is the judgement and
    #: the reader should see the same one every time.
    verdicts: tuple[QuotaVerdict, ...] = ()

    #: The policy the book was run under.
    policy: Policy = field(default_factory=Policy)

    #: The day the book was run on.
    as_of: date = date(2026, 6, 30)

    @property
    def problems(self) -> tuple[QuotaVerdict, ...]:
        """The quotas that are worth telling someone about."""
        return tuple(
            v for v in self.verdicts if v.severity not in (Severity.NONE, Severity.LOW)
        )

    @property
    def blocked(self) -> tuple[QuotaVerdict, ...]:
        """The quotas that are used up or over the cap.

        Whether they *stop* trade depends on the kind of quota, so
        this is the list of quotas that are out, and `blocking` is the
        list of those that stop the goods.
        """
        return tuple(
            v for v in self.verdicts if v.status in (Status.BREACHED, Status.EXHAUSTED)
        )

    @property
    def headroom_by_measure(self) -> dict[Measure, float]:
        """The headroom, grouped by what it is measured in.

        A total across quotas in different measures is not a
        quantity. Ten thousand tonnes and two million dollars of
        headroom do not add up to anything a reader can use, so the
        totals are kept apart by measure and the report says which
        is which.
        """
        totals: dict[Measure, float] = {}
        for verdict in self.verdicts:
            totals[verdict.measure] = (
                totals.get(verdict.measure, 0.0) + verdict.headroom
            )
        return totals

    @property
    def shortfall_by_measure(self) -> dict[Measure, float]:
        """The expected shortfall, grouped by what it is measured in."""
        totals: dict[Measure, float] = {}
        for verdict in self.verdicts:
            if verdict.shortfall:
                totals[verdict.measure] = (
                    totals.get(verdict.measure, 0.0) + verdict.shortfall
                )
        return totals

    @property
    def blocking(self) -> tuple[QuotaVerdict, ...]:
        """The quotas that stop the goods outright."""
        return tuple(v for v in self.verdicts if v.is_blocking)

    @property
    def costing(self) -> tuple[QuotaVerdict, ...]:
        """The quotas that cost the business money.

        These are the ones where running out means the goods are
        charged at the ordinary rate rather than the preferential one.
        They are not blocked, and the report must not file them with
        the blocked ones.
        """
        return tuple(v for v in self.verdicts if v.costs_money)

    @property
    def worst_severity(self) -> Severity:
        """The worst severity in the book."""
        order = {
            Severity.CRITICAL: 0,
            Severity.HIGH: 1,
            Severity.MEDIUM: 2,
            Severity.LOW: 3,
            Severity.NONE: 4,
        }
        if not self.verdicts:
            return Severity.NONE
        return min(self.verdicts, key=lambda v: order[v.severity]).severity
