"""The inputs and the rules of a commission plan.

The plan is a *contract with a seller*: it says what they will be paid if
they do a number of things. This module holds what that contract says and
what happened in the period. It holds no opinions about what the contract
means -- that is the engine's job.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

#: Money is rounded to the cent.
CENT = Decimal("0.01")


class PlanType(str, Enum):
    """How the plan pays."""

    FLAT = "flat"
    ON_TARGET = "on-target"
    ACCELERATOR = "accelerator"
    TIERED = "tiered"


class GuaranteeType(str, Enum):
    """What the plan guarantees when the seller falls short."""

    NONE = "none"
    #: A floor on the payout, regardless of what was sold.
    DRAW = "draw"
    #: A floor that is *repaid* from the next period's earnings.
    SALARY_DRAW = "salary-draw"


class ClawbackType(str, Enum):
    """What happens when a booked deal does not stick."""

    NONE = "none"
    #: The commission is repaid out of the next payout.
    NEXT_PAYOUT = "next-payout"
    #: The commission is repaid out of the next payout, but only up to a cap.
    CAPPED = "capped"


class DealStage(str, Enum):
    """Where a deal is."""

    PROSPECT = "prospect"
    PROPOSAL = "proposal"
    WON = "won"
    LOST = "lost"


@dataclass(frozen=True)
class RateBand:
    """One band of a tiered or accelerator plan.

    Attributes:
        threshold: The quota attainment (as a multiple of quota) at or
            above which this band applies.
        rate: The rate that applies from that threshold up.
    """

    threshold: Decimal
    rate: Decimal

    def __post_init__(self) -> None:
        if self.threshold < 0:
            raise ValueError("threshold cannot be negative")
        if not 0 <= self.rate <= 1:
            raise ValueError("rate must be between 0 and 1")


@dataclass(frozen=True)
class Guarantee:
    """The floor under the seller's payout.

    A draw is money the business has already paid and will take back if
    the seller does not sell. That is not a floor -- it is a loan, and it
    is the single most misread thing on a commission plan.

    Attributes:
        kind: Whether there is a guarantee and what sort.
        amount: The total drawn in the period.
        repaid: How much of the draw has already been repaid.
    """

    kind: GuaranteeType = GuaranteeType.NONE
    amount: Decimal = Decimal("0")
    repaid: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("amount cannot be negative")
        if self.repaid < 0:
            raise ValueError("repaid cannot be negative")
        if self.repaid > self.amount:
            raise ValueError("repaid cannot exceed amount")
        if self.kind == GuaranteeType.NONE and self.amount > 0:
            raise ValueError("a guarantee with no kind has no amount")

    @property
    def outstanding(self) -> Decimal:
        """The draw still to be repaid."""
        return self.amount - self.repaid


@dataclass(frozen=True)
class Clawback:
    """What is owed back because a deal did not stick.

    Attributes:
        kind: Whether there is a clawback and what sort.
        amount: The commission already paid on deals that unwound.
        cap: The most that can be clawed back in one period, for a
            capped clawback.
    """

    kind: ClawbackType = ClawbackType.NONE
    amount: Decimal = Decimal("0")
    cap: Decimal | None = None

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError("amount cannot be negative")
        if self.cap is not None and self.cap < 0:
            raise ValueError("cap cannot be negative")
        if self.kind == ClawbackType.NONE and self.amount > 0:
            raise ValueError("a clawback with no kind has no amount")

    @property
    def payable(self) -> Decimal:
        """The clawback actually applied this period."""
        if self.kind == ClawbackType.NONE:
            return Decimal("0")
        if self.cap is not None and self.amount > self.cap:
            return self.cap
        return self.amount


@dataclass(frozen=True)
class CommissionPlan:
    """The rules of the plan.

    Attributes:
        name: What the plan is called.
        plan_type: How it pays.
        quota: The number of bookings the period expects.
        base_rate: The rate on the first dollar, under a flat or
            on-target plan.
        on_target_rate: The rate once the quota is met.
        accelerator_bands: The bands of an accelerator or tiered plan.
        guarantee: The floor under the payout.
        clawback: What is owed back.
        period_end: The last day of the period.
    """

    name: str
    plan_type: PlanType = PlanType.FLAT
    quota: Decimal = Decimal("0")
    base_rate: Decimal = Decimal("0")
    on_target_rate: Decimal = Decimal("0")
    accelerator_bands: tuple[RateBand, ...] = ()
    guarantee: Guarantee = field(default_factory=Guarantee)
    clawback: Clawback = field(default_factory=Clawback)
    period_end: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name cannot be empty")
        if self.quota < 0:
            raise ValueError("quota cannot be negative")
        for name in ("base_rate", "on_target_rate"):
            value = getattr(self, name)
            if not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1")
        for band in self.accelerator_bands:
            if not 0 <= band.rate <= 1:
                raise ValueError("band rate must be between 0 and 1")
        thresholds = [band.threshold for band in self.accelerator_bands]
        if thresholds != sorted(thresholds):
            raise ValueError("accelerator bands must be in ascending order")
        if self.plan_type == PlanType.ON_TARGET and self.on_target_rate == 0:
            raise ValueError("an on-target plan needs an on-target rate")
        if self.plan_type == PlanType.ACCELERATOR and not self.accelerator_bands:
            raise ValueError("an accelerator plan needs bands")


@dataclass(frozen=True)
class Deal:
    """One deal booked in the period.

    Attributes:
        deal_id: A stable identifier.
        name: What the deal is.
        company: Who it is with.
        stage: Where it is.
        booked_value: The value that counts toward quota and is paid on.
        basis_value: The value the rate is applied to. This is not
            always the booked value -- a plan can pay on first-year
            revenue while quota is measured on total contract value.
        salesperson: Who sold it.
        closed: Whether the deal actually closed in the period.
    """

    deal_id: str
    name: str
    company: str
    stage: DealStage
    booked_value: Decimal
    basis_value: Decimal
    salesperson: str
    closed: bool = True

    def __post_init__(self) -> None:
        if not self.deal_id.strip():
            raise ValueError("deal_id cannot be empty")
        if self.booked_value < 0:
            raise ValueError("booked_value cannot be negative")
        if self.basis_value < 0:
            raise ValueError("basis_value cannot be negative")


@dataclass(frozen=True)
class RateCard:
    """What an hour of selling costs, and what it bills.

    Attributes:
        cost_by_role: What an hour costs, by role.
        rate_by_role: What an hour bills, by role.
        default_cost: The cost of an hour for a role not on the card.
        default_rate: The bill rate for a role not on the card.
        overhead_multiplier: The **total** multiplier on direct cost.
            A multiplier of 1.35 means the work costs one and a third
            times what it costs directly -- the salary, the tools, and a
            third again for rent, admin and software. Adding it instead
            of multiplying by it doubles the cost of every hour.
    """

    cost_by_role: dict[str, Decimal] = field(default_factory=dict)
    rate_by_role: dict[str, Decimal] = field(default_factory=dict)
    default_cost: Decimal = Decimal("0")
    default_rate: Decimal = Decimal("0")
    overhead_multiplier: Decimal = Decimal("1")

    def __post_init__(self) -> None:
        if self.overhead_multiplier < 1:
            raise ValueError("overhead_multiplier must be at least 1")
        for table in (self.cost_by_role, self.rate_by_role):
            for value in table.values():
                if value < 0:
                    raise ValueError("a rate cannot be negative")

    def cost_for(self, role: str) -> Decimal:
        """What an hour of this role costs."""
        return self.cost_by_role.get(role, self.default_cost)

    def rate_for(self, role: str) -> Decimal:
        """What an hour of this role bills."""
        return self.rate_by_role.get(role, self.default_rate)


@dataclass(frozen=True)
class SellerCost:
    """What the seller's time costs the business.

    A commission pays for selling. The hours a seller spends selling are
    the business's cost whether or not they land a deal, and a plan that
    looks generous on paper can be paying below the seller's own cost.

    Attributes:
        hours_per_week: The hours the seller works.
        weeks_in_period: The weeks in the period.
        cost_per_hour: What an hour of their time costs.
    """

    hours_per_week: Decimal = Decimal("40")
    weeks_in_period: Decimal = Decimal("4")
    cost_per_hour: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        if self.hours_per_week < 0:
            raise ValueError("hours_per_week cannot be negative")
        if self.weeks_in_period < 0:
            raise ValueError("weeks_in_period cannot be negative")
        if self.cost_per_hour < 0:
            raise ValueError("cost_per_hour cannot be negative")

    @property
    def period_hours(self) -> Decimal:
        """The hours the seller works in the period."""
        return self.hours_per_week * self.weeks_in_period

    @property
    def period_cost(self) -> Decimal:
        """What the seller's time costs over the period."""
        return self.period_hours * self.cost_per_hour
