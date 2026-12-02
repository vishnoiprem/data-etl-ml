"""
sla.py -- track the clocks and forecast the breaches.

Two things happen here:

- **SLA status** -- for each ticket, is it inside the response and
  resolution targets, and by how much.
- **Breach forecast** -- for each ticket still open, when will it
  breach if nothing changes? This is the actionable part: a ticket with
  6 hours left on a P1 is a different problem from one with 6 hours
  left on a P4.

The forecast needs a capacity estimate: how many tickets can one person
actually close in an hour. Without it, every ticket looks equally
doable, which is not true.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .model import Assignment, Priority, SlaPolicy, Ticket


@dataclass(frozen=True)
class SlaStatus:
    """Where one ticket stands against its targets.

    Attributes:
        ticket_id: The ticket.
        priority: Its priority.
        response_target_hours: Target for the first response.
        resolution_target_hours: Target for the fix.
        response_breached: Whether the first response missed the target.
        resolution_breached: Whether the fix missed the target.
        response_hours_used: Hours since creation, if still unanswered.
        resolution_hours_used: Hours since creation, if still open.
        hours_to_breach: Hours until the resolution target passes. None
            if it has already passed.
    """

    ticket_id: str
    priority: Priority
    response_target_hours: float
    resolution_target_hours: float
    response_breached: bool
    resolution_breached: bool
    response_hours_used: float | None
    resolution_hours_used: float | None
    hours_to_breach: float | None

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "ticket_id": self.ticket_id,
            "priority": self.priority.value,
            "response_target_hours": self.response_target_hours,
            "resolution_target_hours": self.resolution_target_hours,
            "response_breached": self.response_breached,
            "resolution_breached": self.resolution_breached,
            "response_hours_used": self.response_hours_used,
            "resolution_hours_used": self.resolution_hours_used,
            "hours_to_breach": self.hours_to_breach,
        }


@dataclass(frozen=True)
class BreachForecast:
    """A predicted breach.

    Attributes:
        ticket_id: The ticket.
        priority: Its priority.
        hours_to_breach: Hours until it breaches. Negative means it has
            already breached.
        customer: Who raised it.
        revenue_at_risk: What it threatens.
        queue: Where it sits.
        reason: Why it is at risk.
    """

    ticket_id: str
    priority: Priority
    hours_to_breach: float
    customer: str
    revenue_at_risk: float
    queue: str
    reason: str

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "ticket_id": self.ticket_id,
            "priority": self.priority.value,
            "hours_to_breach": round(self.hours_to_breach, 2),
            "customer": self.customer,
            "revenue_at_risk": round(self.revenue_at_risk, 2),
            "queue": self.queue,
            "reason": self.reason,
        }


@dataclass
class Desk:
    """A support desk and the work in front of it.

    Attributes:
        tickets: Every ticket on the desk.
        assignments: The triage decisions, keyed by ticket id.
        sla: The SLA policy.
        staffed_hours_per_day: How many hours a day the desk can work.
        headcount: How many people are on it.
        tickets_per_agent_hour: How many tickets one person closes in an
            hour. This is the number that turns a countdown into a
            prediction.
    """

    tickets: list[Ticket] = field(default_factory=list)
    assignments: dict[str, Assignment] = field(default_factory=dict)
    sla: SlaPolicy = field(
        default_factory=lambda: SlaPolicy(
            response_hours={
                Priority.P1: 1.0,
                Priority.P2: 4.0,
                Priority.P3: 8.0,
                Priority.P4: 24.0,
            },
            resolution_hours={
                Priority.P1: 4.0,
                Priority.P2: 8.0,
                Priority.P3: 24.0,
                Priority.P4: 72.0,
            },
        )
    )
    staffed_hours_per_day: float = 8.0
    headcount: int = 3
    tickets_per_agent_hour: float = 2.0

    def daily_capacity(self) -> float:
        """How many tickets the desk can close in a day."""
        return self.staffed_hours_per_day * self.headcount * self.tickets_per_agent_hour

    def open_tickets(self) -> list[Ticket]:
        """Every ticket still needing work."""
        return [t for t in self.tickets if t.is_open]

    def status_for(self, ticket: Ticket, now: dt.datetime) -> SlaStatus:
        """Work out where one ticket stands against its targets."""
        priority = (
            self.assignments[ticket.ticket_id].priority
            if ticket.ticket_id in self.assignments
            else Priority.P3
        )
        response_target = self.sla.response_target(priority)
        resolution_target = self.sla.resolution_target(priority)

        response_time = ticket.response_time_hours(now)
        resolution_time = ticket.resolution_time_hours(now)

        if response_time is not None:
            response_breached = response_time > response_target
            response_used: float | None = response_time
        else:
            response_breached = False
            response_used = ticket.age_hours(now)

        if resolution_time is not None:
            resolution_breached = resolution_time > resolution_target
            resolution_used: float | None = resolution_time
        else:
            resolution_breached = False
            resolution_used = ticket.age_hours(now)

        if ticket.is_open:
            hours_to_breach = resolution_target - resolution_used
        else:
            hours_to_breach = None

        return SlaStatus(
            ticket_id=ticket.ticket_id,
            priority=priority,
            response_target_hours=response_target,
            resolution_target_hours=resolution_target,
            response_breached=response_breached,
            resolution_breached=resolution_breached,
            response_hours_used=response_used,
            resolution_hours_used=resolution_used,
            hours_to_breach=hours_to_breach,
        )


def forecast_breaches(
    desk: Desk,
    now: dt.datetime,
    horizon_hours: float = 72.0,
) -> list[BreachForecast]:
    """Predict which open tickets will breach, soonest first.

    A ticket's ticket gets through the queue ahead of it. If the desk
    closes tickets in priority order, then a ticket with N tickets
    ahead of it waits roughly ``N / daily_capacity`` days before anyone
    starts on it. A ticket that has already had some work done moves up.
    """
    open_tickets = desk.open_tickets()

    def priority_of(t: Ticket) -> Priority:
        if t.ticket_id in desk.assignments:
            return desk.assignments[t.ticket_id].priority
        return Priority.P3

    def queue_of(t: Ticket) -> str:
        if t.ticket_id in desk.assignments:
            return desk.assignments[t.ticket_id].queue
        return "general"

    # Work is done queue by queue. Each queue is worked independently,
    # so the wait for a ticket is the number of tickets ahead of it *in
    # its own queue* -- not across the whole desk. Counting across the
    # whole desk would make a ticket in a busy queue look more
    # endangered than it is, and a ticket in an empty one look safer
    # than it is.
    queues: dict[str, list[Ticket]] = {}
    for ticket in open_tickets:
        queues.setdefault(queue_of(ticket), []).append(ticket)

    for tickets in queues.values():
        tickets.sort(key=lambda t: (list(Priority).index(priority_of(t)), t.created_at))

    # Each queue gets an equal share of the desk's capacity.
    capacity = desk.daily_capacity()
    queue_count = max(1, len(queues))
    hours_per_ticket = 24.0 / (capacity / queue_count) if capacity > 0 else 24.0

    forecasts: list[BreachForecast] = []

    for queue, queue_tickets in queues.items():
        for position, ticket in enumerate(queue_tickets):
            status = desk.status_for(ticket, now)
            if status.hours_to_breach is None:
                continue

            priority = status.priority

            # Queue time: how long until someone picks this up.
            queue_hours = position * hours_per_ticket

            # How long the work itself should take. Higher priority
            # tickets get attention, so they are assumed to be worked
            # faster.
            effort_factor = {
                Priority.P1: 0.5,
                Priority.P2: 0.75,
                Priority.P3: 1.0,
                Priority.P4: 1.25,
            }[priority]
            work_hours = hours_per_ticket * effort_factor

            total_hours = queue_hours + work_hours
            margin = status.hours_to_breach - total_hours

            if margin >= 0:
                continue

            if queue_hours > status.hours_to_breach:
                reason = (
                    f"Waiting in the '{queue}' queue behind {position} other "
                    f"ticket{'s' if position != 1 else ''} -- it will not even "
                    f"be started before the target passes"
                )
            else:
                reason = (
                    f"About {work_hours:.1f} hours of work left, and the "
                    f"{status.resolution_target_hours:.0f}-hour target leaves "
                    f"{status.hours_to_breach:.1f} hours"
                )

            forecasts.append(
                BreachForecast(
                    ticket_id=ticket.ticket_id,
                    priority=priority,
                    hours_to_breach=margin,
                    customer=ticket.customer,
                    revenue_at_risk=ticket.revenue_at_risk,
                    queue=queue,
                    reason=reason,
                )
            )

    forecasts.sort(key=lambda f: f.hours_to_breach)
    return forecasts


def breach_summary(forecasts: list[BreachForecast]) -> dict:
    """A summary of the forecast, by priority."""
    summary: dict = {
        "total": len(forecasts),
        "revenue_at_risk": sum(f.revenue_at_risk for f in forecasts),
        "by_priority": {},
    }
    for p in Priority:
        matching = [f for f in forecasts if f.priority is p]
        if matching:
            summary["by_priority"][p.value] = {
                "count": len(matching),
                "revenue_at_risk": sum(f.revenue_at_risk for f in matching),
            }
    return summary
