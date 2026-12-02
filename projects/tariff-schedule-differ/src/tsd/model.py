"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about a tariff schedule or a
book of trade*. The judgements live in `engine.py`; the reading lives
in `report.py`.

A tariff schedule is a list of lines. Each line carries a code, a
duty rate, sometimes a preferential rate, sometimes an additional
measure, and sometimes a restriction. A schedule changes: a rate goes
up, a rate comes down, an anti-dumping measure is added or removed, a
line is restricted, a line appears, a line disappears.

The question the tool answers: **given that the schedule has changed,
what does the change cost me?** That is not a question about the
schedule. It is a question about the schedule *and* the trade the
business actually does, and the two have to be kept apart, because a
change that costs nothing on a line the business does not import is
not a saving.

The vocabulary:

- a **schedule** is one version of the tariff: a set of lines;
- a **line** is one classification, with the rate it carries;
- a **trade line** is the volume of a business on one line: how much
  value it imports under that code and how often;
- and a **change** is one difference between two schedules.

The distinction the whole tool turns on: **a rate change is not a cost
until you know what you import under that line.** A schedule diff
tells you what changed; only the trade tells you what it is worth.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ChangeKind(str, Enum):
    """What happened to a line between the two schedules."""

    UNCHANGED = "unchanged"
    """The line is the same in both schedules."""

    RATE_UP = "rate_up"
    """The duty rate went up. This costs money."""

    RATE_DOWN = "rate_down"
    """The duty rate came down. This saves money."""

    PREFERENCE_CHANGED = "preference_changed"
    """The preferential rate changed, and so what a qualifying
    shipment pays changed."""

    MEASURE_ADDED = "measure_added"
    """An additional measure was added to the line. It is charged on
    top of the rate and a preference does not reduce it."""

    MEASURE_REMOVED = "measure_removed"
    """An additional measure was removed from the line."""

    MEASURE_CHANGED = "measure_changed"
    """The additional measure changed by an amount other than
    nothing."""

    RESTRICTED = "restricted"
    """The line was restricted. It cannot be imported without a
    licence, whatever the rate."""

    UNRESTRICTED = "unrestricted"
    """The line was released from the restricted list."""

    ADDED = "added"
    """The line is new. Nothing was imported under it before."""

    REMOVED = "removed"
    """The line is gone. Nothing can be imported under it any more."""

    DESCRIPTION_CHANGED = "description_changed"
    """The line's description changed but its rates did not. This is
    usually a renumbering, and it is worth knowing about because the
    declarations still carry the old code."""

    UNKNOWN = "unknown"
    """Nothing is known about this line."""


class Impact(str, Enum):
    """What a change means for the business."""

    COSTS_MONEY = "costs_money"
    """The change makes the business owe more."""

    SAVES_MONEY = "saves_money"
    """The change makes the business owe less."""

    NEUTRAL = "neutral"
    """The change does not move the money either way on the trade
    the business does."""

    BLOCKS = "blocks"
    """The change stops the business importing this line at all."""

    NOTHING_DOES = "nothing_does"
    """Nothing the business imports is affected."""

    UNKNOWN = "unknown"
    """It cannot be worked out."""


@dataclass(frozen=True)
class ScheduleLine:
    """One line in a tariff schedule."""

    #: The classification code.
    code: str

    #: What the line covers, for the reader.
    description: str

    #: The duty rate, as a share of the value.
    rate: float

    #: The preferential rate, when the line has one. It is None when
    #: the line has no preference at all.
    preferential_rate: float | None = None

    #: Whether the line carries an additional measure -- an
    #: anti-dumping duty, a safeguard duty, or a statistical duty.
    #: It is charged on top of the ordinary rate and is not reduced by
    #: any preference.
    additional_measure: float = 0.0

    #: Whether the line is on the restricted list.
    restricted: bool = False

    def __post_init__(self) -> None:
        if not self.code:
            raise ValueError("a tariff line needs a code")
        if not 0.0 <= self.rate <= 1.0:
            raise ValueError("a duty rate must be between 0 and 1")
        if self.preferential_rate is not None:
            if not 0.0 <= self.preferential_rate <= 1.0:
                raise ValueError("a preferential rate must be between 0 and 1")
        if not 0.0 <= self.additional_measure <= 1.0:
            raise ValueError("an additional measure must be between 0 and 1")

    @property
    def effective_rate(self) -> float:
        """The rate charged on a shipment that does not qualify for a
        preference.

        This is the rate plus any additional measure, because an
        additional measure is charged on top of the rate.
        """
        return self.rate + self.additional_measure


@dataclass(frozen=True)
class Schedule:
    """One version of the tariff."""

    #: The lines in the schedule.
    lines: tuple[ScheduleLine, ...]

    #: When the schedule took effect, for the reader.
    effective_from: str = ""

    def __post_init__(self) -> None:
        codes = [line.code for line in self.lines]
        if len(codes) != len(set(codes)):
            raise ValueError("a schedule cannot carry the same line twice")

    def by_code(self) -> dict[str, ScheduleLine]:
        """The lines, keyed by code."""
        return {line.code: line for line in self.lines}


@dataclass(frozen=True)
class TradeLine:
    """What the business imports under one tariff line.

    This is the fact a schedule diff on its own cannot supply: a rate
    change is worth nothing on a line the business does not use.
    """

    #: The tariff line the trade is under.
    code: str

    #: What was imported, for the reader.
    description: str = ""

    #: The total value imported under this line, over the period the
    #: schedules are being compared over.
    value: float = 0.0

    #: How many shipments were made under this line.
    shipments: int = 0

    #: Whether the shipments under this line qualify for a
    #: preferential rate. The preferential rate applies only to the
    #: shipments that do.
    qualifies: bool = False

    def __post_init__(self) -> None:
        if self.value < 0:
            raise ValueError("trade value cannot be negative")
        if self.shipments < 0:
            raise ValueError("a shipment count cannot be negative")


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    tariff schedule.
    """

    #: The value of a change below which it is not worth telling
    #: anyone about.
    material_amount: float = 100.0

    #: The share of the trade value under a line that comes from a
    #: single largest shipment. It is used to say how concentrated
    #: the exposure is.
    concentration_threshold: float = 0.50

    def __post_init__(self) -> None:
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")
        if not 0.0 <= self.concentration_threshold <= 1.0:
            raise ValueError("a concentration threshold must be between 0 and 1")


@dataclass(frozen=True)
class LineChange:
    """One difference between the two schedules."""

    #: The tariff line the change is about.
    code: str

    #: What the line was called in the old schedule.
    old_description: str = ""

    #: What the line is called in the new schedule.
    new_description: str = ""

    #: The line as it was, when it was there.
    old_line: ScheduleLine | None = None

    #: The line as it is now, when it is there.
    new_line: ScheduleLine | None = None

    #: What happened.
    kind: ChangeKind = ChangeKind.UNKNOWN

    #: The difference in the rate, in percentage points. It is
    #: positive when the rate went up.
    rate_change: float = 0.0

    #: The difference in the preferential rate, in percentage points.
    preference_change: float = 0.0

    #: The difference in the additional measure, in percentage points.
    measure_change: float = 0.0

    #: Why this is what it is, in a sentence.
    reason_text: str = ""


@dataclass(frozen=True)
class LineImpact:
    """What one change is worth to the business."""

    change: LineChange

    #: The trade the business does under this line, when it does any.
    trade: TradeLine | None = None

    #: What the change means for the business.
    impact: Impact = Impact.UNKNOWN

    #: The money it costs the business. It is positive when the
    #: change costs money and negative when it saves money.
    money: float = 0.0

    #: The duty the business paid under the old schedule.
    old_duty: float = 0.0

    #: The duty the business pays under the new schedule.
    new_duty: float = 0.0

    #: Why this impact is what it is, in a sentence.
    reason_text: str = ""


#: The impacts that do not move the money either way, and so are in
#: neither the duty totals nor the cost.
_NOT_COSTED = (Impact.BLOCKS, Impact.NEUTRAL, Impact.NOTHING_DOES)


@dataclass(frozen=True)
class Book:
    """Both schedules, the trade, and what the change is worth."""

    #: The schedule before the change.
    old_schedule: Schedule

    #: The schedule after the change.
    new_schedule: Schedule

    #: What the business imports, line by line.
    trade: tuple[TradeLine, ...]

    #: The policy the book was run under.
    policy: Policy

    #: Every line in either schedule, with the change and its impact.
    impacts: tuple[LineImpact, ...] = ()

    @property
    def changes(self) -> tuple[LineImpact, ...]:
        """The lines that changed, biggest effect first."""
        return tuple(i for i in self.impacts if i.change.kind is not ChangeKind.UNCHANGED)

    @property
    def costing(self) -> tuple[LineImpact, ...]:
        """The changes that cost the business money.

        A blocked line is not in here. It does not cost more duty;
        it stops the business importing at all, which is a different
        thing and is listed separately.
        """
        return tuple(i for i in self.changes if i.impact is Impact.COSTS_MONEY)

    @property
    def saving(self) -> tuple[LineImpact, ...]:
        """The changes that save the business money."""
        return tuple(i for i in self.changes if i.impact is Impact.SAVES_MONEY)

    @property
    def blocking(self) -> tuple[LineImpact, ...]:
        """The changes that stop the business importing a line."""
        return tuple(i for i in self.changes if i.impact is Impact.BLOCKS)

    @property
    def total_cost(self) -> float:
        """What the change costs the business.

        This is the money owed under the new schedule less the money
        owed under the old one, across every line the business
        imports. It is positive when the change costs money.
        """
        return sum(i.money for i in self.changes)

    @property
    def total_cost_of_costing(self) -> float:
        """The money the costing changes cost."""
        return sum(i.money for i in self.costing if i.impact is Impact.COSTS_MONEY)

    @property
    def total_saving(self) -> float:
        """The money the saving changes save, as a positive number."""
        return sum(-i.money for i in self.saving)

    @property
    def total_old_duty(self) -> float:
        """What the business paid under the old schedule.

        This covers the same lines as `total_cost`: the ones where
        the money moves either way. A line that has been blocked is
        in neither total, because it is not a cost -- it is a line
        the business cannot import.
        """
        return sum(i.old_duty for i in self.changes if i.impact not in _NOT_COSTED)

    @property
    def total_new_duty(self) -> float:
        """What the business pays under the new schedule.

        This covers the same lines as `total_cost`, so that a reader
        who takes the difference lands on the same number.
        """
        return sum(i.new_duty for i in self.changes if i.impact not in _NOT_COSTED)

    @property
    def net_duty(self) -> float:
        """The difference in what the business pays.

        This is the same figure as `total_cost`, worked the other way
        round. It is here because a reader who adds the old duty and
        the new duty has to be able to land on it.
        """
        return self.total_new_duty - self.total_old_duty

    @property
    def material_changes(self) -> tuple[LineImpact, ...]:
        """The changes worth telling someone about."""
        return tuple(i for i in self.changes if abs(i.money) >= self.policy.material_amount)

    @property
    def trade_under_changed_lines(self) -> float:
        """The value of the trade under the lines that changed.

        This is the share of the business's importing that the change
        touches. It is not a money figure: it says how much of the
        book the change reaches.
        """
        changed = {i.change.code for i in self.changes}
        return sum(t.value for t in self.trade if t.code in changed)

    @property
    def total_trade(self) -> float:
        """The value of the whole book of trade."""
        return sum(t.value for t in self.trade)

    @property
    def trade_under_changed_lines_share(self) -> float:
        """The share of the trade under the lines that changed."""
        if self.total_trade <= 0:
            return 0.0
        return self.trade_under_changed_lines / self.total_trade
