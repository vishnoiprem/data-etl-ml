"""
support_ticket_triage -- classify, route and protect support SLAs.

Public API:
    Ticket, Assignment, RoutingRule, SlaPolicy -- the data model.
    classify_category, classify_priority, route -- the decisions.
    triage, TriageResult -- the whole desk in one pass.
    forecast_breaches, BreachForecast -- the SLA prediction.
    render_summary, render_assignments, render_breaches, render_full -- output.
"""

from .classify import (
    ANGRY_SIGNALS,
    BLOCKED_SIGNALS,
    CATEGORY_KEYWORDS,
    OUTAGE_SIGNALS,
    SECURITY_SIGNALS,
    classify_category,
    classify_priority,
    route,
)
from .model import (
    Assignment,
    Category,
    Priority,
    RoutingRule,
    SlaPolicy,
    Ticket,
    TicketChannel,
    TicketStatus,
)
from .report import (
    render_assignments,
    render_breaches,
    render_full,
    render_summary,
)
from .sla import (
    BreachForecast,
    Desk,
    SlaStatus,
    breach_summary,
    forecast_breaches,
)
from .triage import TriageResult, triage

__all__ = [
    "ANGRY_SIGNALS",
    "Assignment",
    "BLOCKED_SIGNALS",
    "BreachForecast",
    "CATEGORY_KEYWORDS",
    "Category",
    "Desk",
    "OUTAGE_SIGNALS",
    "Priority",
    "RoutingRule",
    "SECURITY_SIGNALS",
    "SlaPolicy",
    "SlaStatus",
    "Ticket",
    "TicketChannel",
    "TicketStatus",
    "TriageResult",
    "breach_summary",
    "classify_category",
    "classify_priority",
    "forecast_breaches",
    "render_assignments",
    "render_breaches",
    "render_full",
    "render_summary",
    "route",
    "triage",
]
