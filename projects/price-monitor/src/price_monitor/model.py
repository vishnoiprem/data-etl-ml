"""
model.py -- competitors, prices, plans, and what changed.

The data model for watching what competitors charge and deciding
what to do about it.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum


class Segment(str, Enum):
    """The kind of customer a price applies to."""

    SELF_SERVE = "self_serve"
    SMB = "smb"
    MID_MARKET = "mid_market"
    ENTERPRISE = "enterprise"


class ChangeType(str, Enum):
    """What happened to a price."""

    UNCHANGED = "unchanged"
    INCREASE = "increase"
    DECREASE = "decrease"
    NEW = "new"
    REMOVED = "removed"


class Severity(str, Enum):
    """How much a change matters."""

    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass(frozen=True)
class Plan:
    """One plan a competitor sells.

    Attributes:
        competitor: Which competitor.
        plan_name: What they call it.
        segment: Who it is for.
        price: What they charge, per month.
        currency: Which currency.
        annual_price: The price if you pay yearly.
        seats_included: How many seats come with it.
        features: What comes with it.
    """

    competitor: str
    plan_name: str
    segment: Segment
    price: float
    currency: str = "USD"
    annual_price: float | None = None
    seats_included: int = 0
    features: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        if not self.competitor.strip():
            raise ValueError("competitor cannot be empty")
        if not self.plan_name.strip():
            raise ValueError("plan_name cannot be empty")
        if self.price < 0:
            raise ValueError("price cannot be negative")
        if self.annual_price is not None and self.annual_price < 0:
            raise ValueError("annual_price cannot be negative")

    @property
    def key(self) -> tuple[str, str]:
        """What identifies this plan across snapshots."""
        return (self.competitor, self.plan_name)

    @property
    def monthly_equivalent(self) -> float:
        """The annual price spread over twelve months."""
        if self.annual_price is None:
            return self.price
        return self.annual_price / 12.0

    @property
    def effective_discount(self) -> float:
        """The discount for paying yearly, as a fraction.

        Zero when there is no annual price, or when the annual price
        is not actually cheaper.
        """
        if self.annual_price is None or self.price <= 0:
            return 0.0
        full_year = self.price * 12.0
        if self.annual_price >= full_year:
            return 0.0
        return (full_year - self.annual_price) / full_year


@dataclass(frozen=True)
class PricePoint:
    """One competitor's price on one day.

    Attributes:
        competitor: Which competitor.
        plan_name: Which plan.
        segment: Which segment.
        price: The monthly price.
        currency: Which currency.
        annual_price: The yearly price, if they publish one.
        seats_included: Seats included.
        features: What came with it.
        observed_on: When this was seen.
    """

    competitor: str
    plan_name: str
    segment: Segment
    price: float
    currency: str = "USD"
    annual_price: float | None = None
    seats_included: int = 0
    features: frozenset[str] = frozenset()
    observed_on: dt.date | None = None

    @property
    def key(self) -> tuple[str, str]:
        """What identifies this plan across snapshots."""
        return (self.competitor, self.plan_name)

    @property
    def monthly_equivalent(self) -> float:
        """The annual price spread over twelve months."""
        if self.annual_price is None:
            return self.price
        return self.annual_price / 12.0

    def as_plan(self) -> Plan:
        """The same observation, as a plan."""
        return Plan(
            competitor=self.competitor,
            plan_name=self.plan_name,
            segment=self.segment,
            price=self.price,
            currency=self.currency,
            annual_price=self.annual_price,
            seats_included=self.seats_included,
            features=self.features,
        )


@dataclass(frozen=True)
class PriceChange:
    """One difference between two observations.

    Attributes:
        competitor: Which competitor.
        plan_name: Which plan.
        segment: Which segment.
        change_type: What happened.
        old_price: The price before.
        new_price: The price after.
        delta: The absolute change.
        pct_change: The change as a fraction of the old price.
        observed_on: When the change was seen.
        old_features: The features before.
        new_features: The features after.
    """

    competitor: str
    plan_name: str
    segment: Segment
    change_type: ChangeType
    old_price: float | None = None
    new_price: float | None = None
    delta: float = 0.0
    pct_change: float = 0.0
    observed_on: dt.date | None = None
    old_features: frozenset[str] = frozenset()
    new_features: frozenset[str] = frozenset()

    @property
    def key(self) -> tuple[str, str]:
        """What identifies this plan."""
        return (self.competitor, self.plan_name)

    @property
    def features_added(self) -> frozenset[str]:
        """Features in the new price that were not in the old one."""
        return self.new_features - self.old_features

    @property
    def features_removed(self) -> frozenset[str]:
        """Features in the old price that are not in the new one."""
        return self.old_features - self.new_features

    @property
    def absolute_direction(self) -> str:
        """Whether the price went up or down."""
        if self.delta > 0:
            return "up"
        if self.delta < 0:
            return "down"
        return "flat"


@dataclass(frozen=True)
class OurPlan:
    """One of our own plans, for comparison.

    Attributes:
        plan_name: What we call it.
        segment: Who it is for.
        price: What we charge, per month.
        currency: Which currency.
        annual_price: The yearly price.
        seats_included: Seats included.
        features: What comes with it.
    """

    plan_name: str
    segment: Segment
    price: float
    currency: str = "USD"
    annual_price: float | None = None
    seats_included: int = 0
    features: frozenset[str] = frozenset()

    @property
    def key(self) -> tuple[str, str]:
        """What identifies this plan."""
        return ("us", self.plan_name)

    @property
    def monthly_equivalent(self) -> float:
        """The annual price spread over twelve months."""
        if self.annual_price is None:
            return self.price
        return self.annual_price / 12.0

    def as_point(self, observed_on: dt.date | None = None) -> PricePoint:
        """This plan, as a price observation."""
        return PricePoint(
            competitor="us",
            plan_name=self.plan_name,
            segment=self.segment,
            price=self.price,
            currency=self.currency,
            annual_price=self.annual_price,
            seats_included=self.seats_included,
            features=self.features,
            observed_on=observed_on,
        )


@dataclass
class MonitorResult:
    """Everything the monitor found.

    Attributes:
        changes: Every change, most important first.
        issues: Problems found along the way.
        snapshot_date: The date the snapshot was taken.
        our_position: How our prices sit against the market.
    """

    changes: list[PriceChange] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    snapshot_date: dt.date | None = None
    our_position: dict[str, float] = field(default_factory=dict)

    def by_competitor(self) -> dict[str, list[PriceChange]]:
        """Changes grouped by competitor."""
        grouped: dict[str, list[PriceChange]] = {}
        for change in self.changes:
            grouped.setdefault(change.competitor, []).append(change)
        return grouped

    def price_moves(self) -> list[PriceChange]:
        """Only the changes that moved a price."""
        return [c for c in self.changes if c.change_type != ChangeType.UNCHANGED]
