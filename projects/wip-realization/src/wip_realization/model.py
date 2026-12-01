"""
model.py -- the data behind a month's work.

A project that has been signed has two sides to it: the agreement,
which says what was promised, and the timesheets, which say what
happened. This module holds both, and the rules the business works
by. It holds no judgement -- deciding what to bill is the engine's
job.

The rules that belong here are the ones that are true regardless of
the question being asked:

* a project is either fixed-price or time-and-materials, and the two
  are billed in completely different ways;
* a rate card says what a role costs and what a role bills, and the
  two are not the same number;
* a timesheet records work, and work can be billable or not;
* the seller's policy is the seller's policy, and it has to be
  internally consistent before anybody relies on it.

Money is `Decimal`, always built from a string, never from a float.
Hours are `Decimal` too, because half an hour is half an hour.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class PricingModel(str, Enum):
    """How a project is billed.

    The two models are billed in opposite ways, and getting this
    wrong is expensive in both directions.

    A fixed-price project has a number the client agreed to pay. The
    client pays that number when the milestone is earned, whatever
    the work actually took. If the seller bills hours on it, the
    client pays for the seller's inefficiency, which is not a thing
    anyone agrees to.

    A time-and-materials project is billed for the work done. The
    hours are the invoice. The risk here is the opposite: the seller
    can work on it forever without ever invoicing, and the money
    sits in the ledger unwatched.
    """

    FIXED_PRICE = "fixed-price"
    TIME_AND_MATERIALS = "time-and-materials"


class Billability(str, Enum):
    """Whether a logged hour can be charged to the client.

    An hour worked is not an hour billable. The two are different,
    and the difference is where the margin goes.
    """

    #: Work the client asked for and is paying for.
    BILLABLE = "billable"
    #: Work on the business rather than the project: sales, admin,
    #: training, the time between projects.
    OVERHEAD = "overhead"
    #: Work that was undone and redone because it was done wrong the
    #: first time. The client's money did not buy it.
    REWORK = "rework"
    #: Work the client asked for that the agreement did not cover.
    #: It is real work and it is billable, but only through a change
    #: order -- billing it against the original scope is a claim
    #: that will be disputed.
    OUT_OF_SCOPE = "out-of-scope"


@dataclass(frozen=True)
class RateCard:
    """What each role costs and what each role bills.

    The two numbers are separate on purpose. What an hour *costs* is
    the salary and the tools. What an hour *bills* is what the client
    pays for it. Putting the same number in both fields is the
    single most expensive mistake available in this code: the
    project then looks like it makes no margin, or the seller
    quietly sells the client their own overhead.
    """

    #: What an hour of each role costs to deliver, by role.
    cost_by_role: dict[str, Decimal] = field(default_factory=dict)
    #: What an hour of each role bills, by role.
    rate_by_role: dict[str, Decimal] = field(default_factory=dict)
    #: What an hour costs for a role not on the card.
    default_cost: Decimal = Decimal("0")
    #: What an hour bills for a role not on the card.
    default_rate: Decimal = Decimal("0")
    #: The share of direct cost that covers running the business:
    #: sales, admin, rent, the software.
    overhead_multiplier: Decimal = Decimal("1.35")

    def cost_for(self, role: str) -> Decimal:
        """What an hour of this role costs."""
        return self.cost_by_role.get(role, self.default_cost)

    def rate_for(self, role: str) -> Decimal:
        """What an hour of this role bills."""
        return self.rate_by_role.get(role, self.default_rate)

    def __post_init__(self) -> None:
        if self.overhead_multiplier < 1:
            raise ValueError("overhead_multiplier cannot be below 1")
        if self.default_cost < 0:
            raise ValueError("default_cost cannot be negative")
        if self.default_rate < 0:
            raise ValueError("default_rate cannot be negative")
        for role, value in self.cost_by_role.items():
            if value < 0:
                raise ValueError(f"cost for role {role} cannot be negative")
        for role, value in self.rate_by_role.items():
            if value < 0:
                raise ValueError(f"rate for role {role} cannot be negative")


@dataclass(frozen=True)
class Task:
    """One piece of work inside a project.

    A task carries the estimate and, once the work is done, the
    actual. The gap between the two is the whole subject of this
    project: it is where a fixed-price project loses its margin and
    where a time-and-materials project finds its unbilled work.
    """

    name: str
    #: The hours this task was estimated to take.
    estimated_hours: Decimal
    #: The milestone this task belongs to, if any. A task with no
    #: milestone belongs to no billable phase.
    milestone: str | None = None
    #: Whether this task was inside the signed scope. Work that was
    #: not in the scope is billable only through a change order.
    in_scope: bool = True
    #: The role planned to do this work, if the agreement says. The
    #: plan is what the seller sold, and it was sold on an estimate
    #: of who would do it. A task with no planned role is costed and
    #: billed at the card's average, which is the honest answer
    #: when nobody has said who is doing it.
    planned_role: str | None = None

    def __post_init__(self) -> None:
        if self.estimated_hours < 0:
            raise ValueError("estimated_hours cannot be negative")


@dataclass(frozen=True)
class Milestone:
    """A phase of the work that is billed as a unit.

    On a fixed-price project a milestone is worth a share of the
    price, and it is billed when it is *earned* -- not when the hours
    against it add up.
    """

    name: str
    #: The share of the project price this milestone is worth.
    share_of_payment: Decimal
    #: Whether the work in this milestone is finished. A milestone
    #: that is not finished is not billable, however many hours have
    #: been logged against it.
    complete: bool = False

    def __post_init__(self) -> None:
        if not Decimal("0") <= self.share_of_payment <= Decimal("1"):
            raise ValueError("share_of_payment must be between 0 and 1")


@dataclass(frozen=True)
class Agreement:
    """The signed deal: what was promised and for how much.

    The project price is what the client agreed to pay. The
    estimate is what the seller thought it would take. The gap
    between them is where the margin is made or lost, and it is
    only visible once the work has been done.
    """

    project: str
    client: str
    #: What the client agreed to pay for the whole project.
    contract_value: Decimal
    #: How the project is billed.
    pricing_model: PricingModel = PricingModel.TIME_AND_MATERIALS
    #: The tasks, with their estimates.
    tasks: tuple[Task, ...] = ()
    #: The milestones, with their payment shares.
    milestones: tuple[Milestone, ...] = ()
    #: The date the invoice period covers up to.
    period_end: str = ""

    @property
    def estimated_hours(self) -> Decimal:
        """The hours the whole project was estimated to take."""
        return sum((task.estimated_hours for task in self.tasks), Decimal("0"))

    @property
    def has_breakdown(self) -> bool:
        """Whether there is a breakdown to compare the actuals against."""
        return len(self.tasks) > 0

    def task(self, name: str) -> Task | None:
        """The task with this name, if there is one."""
        for task in self.tasks:
            if task.name == name:
                return task
        return None

    def milestone(self, name: str) -> Milestone | None:
        """The milestone with this name, if there is one."""
        for milestone in self.milestones:
            if milestone.name == name:
                return milestone
        return None

    def __post_init__(self) -> None:
        if self.contract_value <= 0:
            raise ValueError("contract_value must be positive")
        total_share = sum(
            (milestone.share_of_payment for milestone in self.milestones), Decimal("0")
        )
        if self.milestones and total_share > Decimal("1.000001"):
            raise ValueError("milestone payment shares cannot add up to more than 1")


@dataclass(frozen=True)
class Timesheet:
    """One person's record of work done on one task.

    A timesheet is a *claim*. It says what someone believes they
    did. The engine treats it as evidence, not as fact: a record
    that does not match the estimate, the rate card, or the plan
    needs a person to look at it.
    """

    person: str
    role: str
    task: str
    hours: Decimal
    #: When the work was done.
    worked_on: str = ""
    #: Whether the client is being charged for this hour.
    billability: Billability = Billability.BILLABLE

    def __post_init__(self) -> None:
        if self.hours < 0:
            raise ValueError("hours cannot be negative")
        if self.hours == 0:
            raise ValueError("hours must be positive")


@dataclass(frozen=True)
class WipPolicy:
    """The seller's rules about what to bill and what to write off.

    The policy is what makes the verdict a decision rather than an
    opinion. A margin of fifteen percent means something against a
    stated floor; it means nothing on its own.
    """

    #: The lowest margin the business will accept on a project.
    #: Below this the project needs a change order, a renegotiation,
    #: or a decision to stop.
    floor_margin: Decimal = Decimal("0.15")
    #: The margin the business wants on a project.
    target_margin: Decimal = Decimal("0.35")
    #: The most unbilled work-in-progress the business will carry on
    #: one project, as a share of the contract value. Past this the
    #: work is being done for free.
    max_unbilled_share: Decimal = Decimal("0.10")
    #: The hours a single person is expected to work in a week.
    #: A timesheet past the whole period's worth needs a person to
    #: look at it.
    weekly_hours_expected: Decimal = Decimal("40")
    #: How many weeks the billing period covers. The hours a person
    #: is expected to work in the period is the weekly expectation
    #: times this.
    period_weeks: Decimal = Decimal("4")
    #: The hours past which a single task's overrun is treated as an
    #: estimate error rather than as a change request. Past this the
    #: work was mis-estimated, and billing it is billing the client
    #: for the seller's mistake.
    estimate_error_hours: Decimal = Decimal("8")
    #: Whether work recorded as out-of-scope may be billed without a
    #: change order having been agreed.
    bill_out_of_scope: bool = False

    def __post_init__(self) -> None:
        if not Decimal("0") <= self.floor_margin <= self.target_margin:
            raise ValueError("floor_margin must be between 0 and target_margin")
        if self.target_margin >= 1:
            raise ValueError("target_margin must be below 1")
        if not Decimal("0") <= self.max_unbilled_share <= Decimal("1"):
            raise ValueError("max_unbilled_share must be between 0 and 1")
        if self.weekly_hours_expected <= 0:
            raise ValueError("weekly_hours_expected must be positive")
        if self.period_weeks <= 0:
            raise ValueError("period_weeks must be positive")
        if self.estimate_error_hours < 0:
            raise ValueError("estimate_error_hours cannot be negative")


@dataclass(frozen=True)
class BillingPolicy:
    """The seller's rules about invoicing.

    Kept separate from the project agreement because these rules
    are the business's, not the client's.
    """

    #: The share of the hours billed on a time-and-materials
    #: invoice that the business will carry as unbilled work before
    #: invoicing it. Carrying it costs money and the client does not
    #: owe for it until it is invoiced.
    carry_unbilled_share: Decimal = Decimal("1.00")
    #: Whether work recorded against a fixed-price milestone that is
    #: not complete may be invoiced as time-and-materials.
    bill_fixed_price_by_hour: bool = False

    def __post_init__(self) -> None:
        if not Decimal("0") <= self.carry_unbilled_share <= Decimal("1"):
            raise ValueError("carry_unbilled_share must be between 0 and 1")
