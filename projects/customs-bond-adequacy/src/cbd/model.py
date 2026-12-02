"""The inputs: the facilities, the goods, the bonds, and what the business knows.

A bonded warehouse lets an importer hold goods without paying duty on
them. That is the whole point of it: the duty is deferred until the
goods leave the warehouse, and if they never leave, it is never paid.

The deferral is bought with a bond. The business posts a surety bond
with customs covering the duty on the goods it has on hand, and customs
will release the goods without the duty being paid only for as long as
the bond stands behind them. The bond is the security; the goods are
the exposure.

Two things follow, and they are the whole of this tool.

**The bond has to cover what is actually in the warehouse.** A bond is
set when the business applies for it, and the goods arrive afterwards.
Goods arrive, the bond does not grow, and the exposure does.

**A shortfall is not a small problem.** If the goods on hand are worth
more duty than the bond covers, the guarantee has lapsed. Customs then
asks for the duty on the whole stock immediately, the deferral is gone
whatever the business would have liked, and the goods that have not
sold are stranded until the money is found.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class FacilityKind(str, Enum):
    """What kind of deferral scheme the facility runs under.

    The kind decides what happens when the bond does not cover the
    stock, because the schemes do not fail in the same way.
    """

    #: A bonded warehouse. The goods stay in the warehouse and the duty
    #: is paid when they are released.
    BONDED_WAREHOUSE = "bonded_warehouse"

    #: A foreign trade zone. The goods are admitted to the zone and the
    #: duty is paid when they are withdrawn.
    FOREIGN_TRADE_ZONE = "foreign_trade_zone"

    #: A duty deferral arrangement on an ordinary warehouse, where the
    #: deferral is granted against individual entries.
    DUTY_DEFERRAL = "duty_deferral"

    @property
    def name(self) -> str:
        """The name of the scheme, as a reader would say it."""
        return _FACILITY_NAMES[self]


class BondType(str, Enum):
    """How the bond runs.

    A continuous bond covers everything in the facility at once and is
    reviewed periodically. A single-entry bond covers one entry and is
    closed when that entry is discharged. The two fail differently, so
    they are told apart.
    """

    #: A bond that covers the whole facility's stock at once.
    CONTINUOUS = "continuous"

    #: A bond that covers one entry and is closed when it is done.
    SINGLE_ENTRY = "single_entry"

    @property
    def name(self) -> str:
        """The name of the bond type, as a reader would say it."""
        return _BOND_TYPE_NAMES[self]


class Severity(str, Enum):
    """How much a facility is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class Resolution(str, Enum):
    """What the business should do about a facility."""

    #: The bond covers the stock. Nothing to do.
    COVERED = "covered"

    #: The bond does not stand behind the whole duty on the stock.
    #: Put more behind it.
    INCREASE_THE_BOND = "increase_the_bond"

    #: The bond stands behind the duty but not the margin on top of
    #: it, so the business's own buffer is gone. Top the bond up.
    TOP_UP_THE_BOND = "top_up_the_bond"

    #: There is no bond behind the deferral. Pay the duty and give
    #: the deferral up.
    PAY_THE_DUTY = "pay_the_duty"

    #: The bond expires before the stock does. Renew it.
    RENEW_THE_BOND = "renew_the_bond"


@dataclass(frozen=True, slots=True)
class StockLine:
    """One line of goods on hand in a facility."""

    #: The business's own reference for the line.
    reference: str

    #: What the goods are.
    description: str

    #: The value of the goods for duty purposes, in the currency the
    #: duty is assessed on.
    duty_value: float

    #: The rate of duty on the goods, as a fraction.
    duty_rate: float

    #: The quantity on hand. Lines are counted by quantity as well as
    #: by value, because a facility has a physical capacity as well as
    #: a financial one.
    quantity: int = 1

    @property
    def duty_amount(self) -> float:
        """The duty on this line."""
        return self.duty_value * self.duty_rate


@dataclass(frozen=True, slots=True)
class Bond:
    """The security posted with customs.

    A bond is a promise, backed by a surety, that the duty will be
    paid. The face of the bond is what customs will accept as
    security.
    """

    #: The business's own reference for the bond.
    bond_number: str

    #: The face value of the bond.
    face_value: float

    #: The date the bond expires.
    expires_on: date

    #: How the bond runs.
    bond_type: BondType = BondType.CONTINUOUS

    #: How long the bond has left before it expires.
    renewal_notice_days: int = 60


@dataclass(frozen=True, slots=True)
class Facility:
    """One bonded place, and what is in it."""

    #: The business's own reference for the facility.
    facility_id: str

    #: The name of the facility.
    name: str

    #: What kind of deferral scheme it runs under.
    kind: FacilityKind

    #: The goods on hand.
    stock: tuple[StockLine, ...] = ()

    #: The bond in force.
    bond: Bond | None = None

    #: The date the facility's deferral was granted.
    granted_on: date | None = None

    @property
    def duty_value(self) -> float:
        """The value of the stock for duty purposes."""
        return sum(line.duty_value for line in self.stock)

    @property
    def duty_amount(self) -> float:
        """The duty on the stock on hand."""
        return sum(line.duty_amount for line in self.stock)

    @property
    def quantity(self) -> int:
        """How many units are on hand."""
        return sum(line.quantity for line in self.stock)


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers the law
    sets, and they are the numbers the report is written against.
    """

    #: How far above the duty the bond has to stand for the business
    #: to consider the facility adequately bonded.
    bond_margin: float = 0.10

    #: What a surety charges for a bond, as a fraction of its face.
    bond_cost_rate: float = 0.015

    #: What the business charges for its own time putting a bond
    #: increase through, per day it takes.
    admin_cost_per_day: float = 250.0

    #: How many days it takes to get an increase onto the bond.
    bond_increase_days: int = 14

    #: The size of a bond increase that takes the full
    #: `bond_increase_days` to put through. Anything smaller takes
    #: proportionally less time, because a small top-up is a short
    #: job and a large increase is a new bond in all but name.
    bond_increase_threshold: float = 250_000.0

    #: The penalty customs charges on duty paid late, as a fraction of
    #: the duty.
    penalty_rate: float = 0.10

    #: The cost of withdrawing goods from a facility without the
    #: deferral, per entry.
    withdrawal_cost: float = 850.0

    #: The value bands the severity is cut at. These are cut on the
    #: duty at stake, because that is the money the customs authority
    #: is asking for.
    critical_value: float = 500_000.0
    high_value: float = 200_000.0
    medium_value: float = 50_000.0

    #: How far above the duty the bond is allowed to stand before the
    #: facility counts as over-bonded. A bond set when the goods
    #: arrived is often still standing at that face long after the
    #: goods have gone, and the business keeps paying the surety's
    #: charge on the difference for nothing.
    over_bond_ratio: float = 2.0

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The facilities and the policy they are judged against."""

    facilities: tuple[Facility, ...] = ()
    policy: Policy = field(default_factory=Policy)


@dataclass(frozen=True, slots=True)
class FacilityAssessment:
    """What the tool worked out about one facility."""

    facility: Facility

    #: What the business should do about this facility.
    resolution: Resolution

    #: The duty on the stock on hand.
    duty_amount: float

    #: The bond in force.
    bond_face_value: float

    #: How much the bond falls short of covering the duty.
    shortfall: float

    #: How much the bond falls short of the face it has to stand at,
    #: which is the duty plus the business's own margin on top.
    cover_shortfall: float

    #: What the bond costs to keep in force for a year, at the
    #: business's own renewal date.
    bond_cost: float

    #: What it costs to put the bond right.
    remedy_cost: float

    #: Whether the bond is in force at all.
    bond_in_force: bool

    #: How much a credit the business has on the facility is worth.
    severity: Severity

    #: The date the bond has to be renewed by, where there is one.
    renewal_date: date | None = None

    #: The face the bond has to stand behind to cover the duty with
    #: the business's own margin on top.
    required_bond_value: float = 0.0

    #: What the surety charges for the bond, as a fraction of its face.
    bond_cost_rate: float = 0.0

    #: How far above the required face the bond may stand before the
    #: facility counts as over-bonded.
    over_bond_ratio: float = 2.0

    #: Whether the bond has to be renewed as well as increased. A
    #: bond that runs out inside its own renewal notice has to be
    #: renewed whatever the stock is doing.
    renewal_due: bool = False

    @property
    def covered(self) -> bool:
        """Whether the bond covers the duty on the stock on hand.

        A facility is covered when the bond stands behind the whole
        duty on the stock. Whether it also carries the business's own
        margin on top is a separate question, answered by
        `cover_shortfall`.
        """
        if not self.bond_in_force:
            return False
        if self.shortfall <= 0.0:
            return True
        return False

    @property
    def margin_gone(self) -> bool:
        """Whether the bond covers the duty but not the margin on it.

        Nothing is at risk in the way a shortfall puts the deferral in
        question: customs has the duty covered. What is gone is the
        business's own buffer, so a good that arrives before the next
        review leaves the facility uncovered.
        """
        return self.covered and self.cover_shortfall > 0.0

    @property
    def risk_amount(self) -> float:
        """How much money is actually behind this facility's problem.

        For a facility whose bond does not stand behind the whole
        duty, or whose bond is not in force at all, the whole duty on
        the stock is at risk: customs can ask for it the moment the
        deferral is given up.

        For a facility whose bond stands behind the duty but has lost
        the margin on top, only the margin is at risk. The duty on
        the goods that are actually in the facility is covered, and
        that is what the business would have to find if the goods
        arrived between one review and the next.

        For a covered facility, nothing is at risk.
        """
        if self.resolution is Resolution.TOP_UP_THE_BOND:
            return self.cover_shortfall
        if self.resolution is Resolution.COVERED:
            return 0.0
        return self.duty_amount

    @property
    def duty_at_stake(self) -> float:
        """The money the customs authority is asking for.

        This is the duty on the stock on hand. It is not the shortfall
        and it is not the remedy: it is the whole amount that would
        have to be found if the deferral were given up, which is what
        the business is exposed to.
        """
        return self.duty_amount

    @property
    def excess_bond(self) -> float:
        """The part of the bond that stands behind nothing.

        This is the face of the bond that is not needed to cover the
        duty on the stock. It is not a problem in the way a shortfall
        is -- nothing is at risk, the customs authority is satisfied --
        but the business is paying the surety's charge on it, and
        that is money for nothing.
        """
        if not self.bond_in_force:
            return 0.0
        return max(0.0, self.bond_face_value - self.required_bond_value)

    @property
    def over_bonded(self) -> bool:
        """Whether the bond is standing well above what it has to.

        The bond has to cover the duty with the margin on top. A bond
        many times that size is not doing any more work: it is just
        costing the business the surety's charge on the difference.
        """
        if not self.bond_in_force:
            return False
        if self.required_bond_value <= 0.0:
            return False
        return self.bond_face_value > self.required_bond_value * self.over_bond_ratio

    @property
    def wasted_bond_cost(self) -> float:
        """What the business pays a year for the part of the bond
        that stands behind nothing.

        This is the surety's charge on the excess, and it is money
        that buys no cover at all.
        """
        return self.excess_bond * self.bond_cost_rate


#: The names of the facility schemes.
_FACILITY_NAMES = {
    FacilityKind.BONDED_WAREHOUSE: "bonded warehouse",
    FacilityKind.FOREIGN_TRADE_ZONE: "foreign trade zone",
    FacilityKind.DUTY_DEFERRAL: "duty deferral",
}

#: The names of the bond types.
_BOND_TYPE_NAMES = {
    BondType.CONTINUOUS: "continuous bond",
    BondType.SINGLE_ENTRY: "single-entry bond",
}
