"""
triage.py -- run the whole desk through triage.

This is the orchestration: classify every ticket, route it, work out
where it stands against the SLA, forecast the breaches, and report the
shape of the queue.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .classify import route
from .model import Assignment, Category, Priority, RoutingRule, SlaPolicy, Ticket
from .sla import BreachForecast, Desk, SlaStatus, breach_summary, forecast_breaches


@dataclass
class TriageResult:
    """Everything the desk produced from one triage pass.

    Attributes:
        desk: The desk, now carrying its assignments.
        assignments: Every triage decision, keyed by ticket id.
        statuses: The SLA status of every ticket.
        forecasts: The predicted breaches, soonest first.
        now: The moment triage ran.
    """

    desk: Desk
    assignments: dict[str, Assignment]
    statuses: dict[str, SlaStatus]
    forecasts: list[BreachForecast]
    now: dt.datetime

    def by_queue(self) -> dict[str, list[Assignment]]:
        """Assignments grouped by the queue they went to."""
        grouped: dict[str, list[Assignment]] = {}
        for a in self.assignments.values():
            grouped.setdefault(a.queue, []).append(a)
        return grouped

    def by_category(self) -> dict[Category, int]:
        """How many tickets of each category."""
        counts: dict[Category, int] = {}
        for a in self.assignments.values():
            counts[a.category] = counts.get(a.category, 0) + 1
        return counts

    def by_priority(self) -> dict[Priority, int]:
        """How many tickets of each priority."""
        counts: dict[Priority, int] = {}
        for a in self.assignments.values():
            counts[a.priority] = counts.get(a.priority, 0) + 1
        return counts

    def untriaged(self) -> list[Ticket]:
        """Tickets that never got a decision."""
        return [t for t in self.desk.tickets if t.ticket_id not in self.assignments]


def triage(
    desk: Desk,
    rules: tuple[RoutingRule, ...] = (),
    now: dt.datetime | None = None,
) -> TriageResult:
    """Classify, route, and forecast for every ticket on the desk.

    Args:
        desk: The desk to triage.
        rules: The routing rules, evaluated in order.
        now: The moment to measure against. Defaults to now.

    Returns:
        A ``TriageResult`` with the decisions, the SLA statuses and the
        breach forecast.
    """
    moment = now or dt.datetime.now()

    assignments: dict[str, Assignment] = {}
    for ticket in desk.tickets:
        assignments[ticket.ticket_id] = route(ticket, rules)

    desk.assignments = assignments

    statuses = {t.ticket_id: desk.status_for(t, moment) for t in desk.tickets}
    forecasts = forecast_breaches(desk, moment)

    return TriageResult(
        desk=desk,
        assignments=assignments,
        statuses=statuses,
        forecasts=forecasts,
        now=moment,
    )
