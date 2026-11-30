"""
model.py -- the data behind a proposal.

A proposal is a costed, priced, scheduled offer. This module holds the
data model and the arithmetic: how many hours a task really takes once
overhead is added, what the price has to be to hit a margin, and how
the cash arrives over the project.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum


class PricingModel(str, Enum):
    """How the price is built up."""

    FIXED = "fixed"
    HOURLY = "hourly"
    HYBRID = "hybrid"
    VALUE = "value"


class TaskStatus(str, Enum):
    """Where a task sits in the schedule."""

    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class Task:
    """One piece of work in a proposal.

    Attributes:
        name: What the task is called.
        description: What it involves.
        estimated_hours: The raw estimate, before overhead.
        role: Who does it -- used to apply the right cost rate.
        milestone: Which milestone the task belongs to.
        depends_on: Names of tasks that must finish first.
    """

    name: str
    description: str
    estimated_hours: float
    role: str = "delivery"
    milestone: str = "Milestone 1"
    depends_on: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.estimated_hours <= 0:
            raise ValueError("estimated_hours must be positive")
        if not self.name.strip():
            raise ValueError("task name cannot be empty")


@dataclass(frozen=True)
class Milestone:
    """A delivery checkpoint.

    Attributes:
        name: What it is called.
        description: What the client gets at this point.
        share_of_payment: The fraction of the total fee invoiced at
            this milestone. Shares should sum to 1.0.
        due_days: Days from project start.
        tasks: The tasks that make it up.
    """

    name: str
    description: str
    share_of_payment: float
    due_days: int
    tasks: tuple[Task, ...] = ()

    def __post_init__(self) -> None:
        if not 0.0 <= self.share_of_payment <= 1.0:
            raise ValueError("share_of_payment must be between 0 and 1")
        if self.due_days < 0:
            raise ValueError("due_days cannot be negative")

    def total_hours(self) -> float:
        """The estimated hours in this milestone."""
        return sum(t.estimated_hours for t in self.tasks)


@dataclass(frozen=True)
class RateCard:
    """What each role costs you per hour.

    These are *cost* rates, not what you charge. The price comes from
    the target margin applied on top.

    Attributes:
        cost_by_role: Cost per hour by role.
        default_cost: Used for roles not on the card.
        overhead_multiplier: Multiplies cost to cover the non-billable
            overhead of running a business -- sales, admin, tools.
    """

    cost_by_role: dict[str, float]
    default_cost: float = 100.0
    overhead_multiplier: float = 1.35

    def __post_init__(self) -> None:
        if self.default_cost <= 0:
            raise ValueError("default_cost must be positive")
        if self.overhead_multiplier < 1.0:
            raise ValueError("overhead_multiplier cannot be below 1.0")
        for role, rate in self.cost_by_role.items():
            if rate <= 0:
                raise ValueError(f"cost rate for role '{role}' must be positive")

    def cost_for(self, role: str) -> float:
        """The hourly cost rate for a role."""
        return self.cost_by_role.get(role, self.default_cost)


@dataclass(frozen=True)
class Proposal:
    """A complete proposal.

    Attributes:
        title: What the project is.
        client: Who it is for.
        summary: One paragraph on the scope.
        milestones: The delivery checkpoints.
        rate_card: What the work costs you.
        target_margin: The gross margin to aim for, as a fraction.
        start_date: When the project starts.
        currency: The currency symbol for display.
        contingency_pct: Extra percentage added to the estimate to cover
            the things nobody thought of.
        valid_until_days: How long the price is held open.
    """

    title: str
    client: str
    summary: str
    milestones: tuple[Milestone, ...]
    rate_card: RateCard
    target_margin: float = 0.45
    start_date: dt.date = field(default_factory=dt.date.today)
    currency: str = "$"
    contingency_pct: float = 0.15
    valid_until_days: int = 30

    def __post_init__(self) -> None:
        if not self.milestones:
            raise ValueError("a proposal needs at least one milestone")
        if not 0.0 <= self.target_margin < 1.0:
            raise ValueError("target_margin must be between 0 and 1 (exclusive)")
        if self.contingency_pct < 0:
            raise ValueError("contingency_pct cannot be negative")

    def all_tasks(self) -> list[Task]:
        """Every task across every milestone."""
        return [t for m in self.milestones for t in m.tasks]

    def base_hours(self) -> float:
        """Total estimated hours before contingency."""
        return sum(m.total_hours() for m in self.milestones)

    def contingency_hours(self) -> float:
        """Extra hours allowed for the unforeseen."""
        return self.base_hours() * self.contingency_pct

    def total_hours(self) -> float:
        """Total hours including contingency."""
        return self.base_hours() + self.contingency_hours()

    def cost(self) -> float:
        """What the work costs you, including overhead."""
        direct = sum(
            t.estimated_hours * self.rate_card.cost_for(t.role) for t in self.all_tasks()
        )
        direct_with_contingency = direct * (1 + self.contingency_pct)
        return direct_with_contingency * self.rate_card.overhead_multiplier

    def price_at_margin(self, margin: float | None = None) -> float:
        """The fee that delivers the target margin.

        With a margin ``m``, ``price = cost / (1 - m)``.
        """
        m = self.target_margin if margin is None else margin
        if not 0.0 <= m < 1.0:
            raise ValueError("margin must be between 0 and 1 (exclusive)")
        return self.cost() / (1 - m)

    def gross_profit(self, price: float | None = None) -> float:
        """Profit at a given price."""
        p = self.price_at_margin() if price is None else price
        return p - self.cost()

    def effective_hourly_rate(self, price: float | None = None) -> float:
        """What you actually earn per hour billed.

        This is lower than the naive ``price / hours`` because
        contingency hours are never actually worked but are still billed.
        """
        p = self.price_at_margin() if price is None else price
        hours = self.total_hours()
        return p / hours if hours > 0 else 0.0

    def naive_hourly_rate(self, price: float | None = None) -> float:
        """The rate you would quote if you ignored contingency."""
        p = self.price_at_margin() if price is None else price
        base = self.base_hours()
        return p / base if base > 0 else 0.0

    def payment_schedule(self, price: float | None = None) -> list[dict]:
        """When money arrives, one entry per milestone."""
        p = self.price_at_margin() if price is None else price
        schedule = []
        for m in sorted(self.milestones, key=lambda m: m.due_days):
            amount = p * m.share_of_payment
            due = self.start_date + dt.timedelta(days=m.due_days)
            schedule.append(
                {
                    "milestone": m.name,
                    "share": m.share_of_payment,
                    "amount": amount,
                    "due_date": due,
                    "description": m.description,
                }
            )
        return schedule

    def hours_by_role(self) -> dict[str, float]:
        """Estimated hours grouped by role."""
        totals: dict[str, float] = {}
        for t in self.all_tasks():
            totals[t.role] = totals.get(t.role, 0.0) + t.estimated_hours
        return totals

    def cost_by_role(self) -> dict[str, float]:
        """Cost grouped by role."""
        return {
            role: hours * self.rate_card.cost_for(role)
            for role, hours in self.hours_by_role().items()
        }

    def dependency_violations(self) -> list[str]:
        """Dependencies that cross a milestone boundary.

        A task cannot depend on a task in a *later* milestone -- the
        schedule would be impossible. This is the single most common
        defect in hand-written proposals and it is easy to miss by eye.
        """
        milestone_of: dict[str, str] = {}
        for m in self.milestones:
            for t in m.tasks:
                milestone_of[t.name] = m.name

        order = {m.name: i for i, m in enumerate(self.milestones)}
        violations = []
        for m in self.milestones:
            for t in m.tasks:
                for dep in t.depends_on:
                    if dep not in milestone_of:
                        violations.append(
                            f"Task '{t.name}' depends on unknown task '{dep}'"
                        )
                        continue
                    if order[milestone_of[dep]] > order[m.name]:
                        violations.append(
                            f"Task '{t.name}' in '{m.name}' depends on '{dep}' "
                            f"in the later milestone '{milestone_of[dep]}'"
                        )
        return violations

    def milestone_hours_by_date(self) -> list[tuple[dt.date, float]]:
        """Hours landing on each milestone date, for a resourcing chart."""
        result = []
        for m in sorted(self.milestones, key=lambda m: m.due_days):
            due = self.start_date + dt.timedelta(days=m.due_days)
            result.append((due, m.total_hours()))
        return result
