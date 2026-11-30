"""
model.py -- tickets, categories, routing rules and SLAs.

The data model for a support desk: what a ticket is, what it is about,
how urgent it is, who should get it, and how long they have.
"""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from enum import Enum


class TicketStatus(str, Enum):
    """Where a ticket sits in its life."""

    NEW = "new"
    TRIAGED = "triaged"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    WAITING_ON_CUSTOMER = "waiting_on_customer"
    RESOLVED = "resolved"
    CLOSED = "closed"
    ESCALATED = "escalated"


class Priority(str, Enum):
    """How urgent a ticket is.

    Note that priority and severity are different things. A single user
    cannot log in is low severity (one person) and high priority (they
    are blocked). A server outage is both.
    """

    P1 = "p1"
    P2 = "p2"
    P3 = "p3"
    P4 = "p4"


class Category(str, Enum):
    """What the ticket is about."""

    BILLING = "billing"
    BUG = "bug"
    HOW_TO = "how_to"
    FEATURE_REQUEST = "feature_request"
    ACCOUNT = "account"
    INTEGRATION = "integration"
    PERFORMANCE = "performance"
    OTHER = "other"


class TicketChannel(str, Enum):
    """How the ticket arrived."""

    EMAIL = "email"
    CHAT = "chat"
    PHONE = "phone"
    PORTAL = "portal"
    API = "api"


@dataclass(frozen=True)
class SlaPolicy:
    """How long each priority gets.

    Attributes:
        response_hours: First-response target per priority.
        resolution_hours: Fix target per priority.
    """

    response_hours: dict[Priority, float]
    resolution_hours: dict[Priority, float]

    def response_target(self, priority: Priority) -> float:
        """First-response target in hours."""
        return self.response_hours.get(priority, 24.0)

    def resolution_target(self, priority: Priority) -> float:
        """Resolution target in hours."""
        return self.resolution_hours.get(priority, 72.0)


@dataclass(frozen=True)
class RoutingRule:
    """One rule for deciding where a ticket goes.

    Rules are evaluated in order and the first match wins.

    Attributes:
        name: What the rule is called.
        category: The category it matches.
        priority: The priority it assigns. None leaves it unchanged.
        queue: Where matching tickets go.
        tag: A tag to add.
        keywords: Words that trigger the rule. Empty matches on
            category alone.
        account_tier: Only match accounts of this tier. None matches all.
    """

    name: str
    category: Category
    queue: str
    priority: Priority | None = None
    tag: str = ""
    keywords: tuple[str, ...] = ()
    account_tier: str | None = None

    def matches(
        self,
        category: Category,
        text: str,
        tier: str | None,
    ) -> bool:
        """Whether this rule applies to a ticket."""
        if self.category is not category:
            return False
        if self.account_tier is not None and tier != self.account_tier:
            return False
        if not self.keywords:
            return True
        lowered = text.lower()
        return any(k.lower() in lowered for k in self.keywords)

    def matches_any(self, text: str) -> bool:
        """Whether this rule applies on content alone.

        Used for rules that must fire regardless of how the ticket was
        categorised -- a security leak is a security ticket even when
        the keywords say it is about webhooks.
        """
        if not self.keywords:
            return False
        lowered = text.lower()
        return any(k.lower() in lowered for k in self.keywords)


@dataclass(frozen=True)
class Ticket:
    """One support ticket.

    Attributes:
        ticket_id: A stable identifier.
        subject: The short summary.
        body: The full text.
        customer: Who raised it.
        account_tier: The customer's plan -- enterprise, pro, free.
        channel: How it arrived.
        created_at: When it arrived.
        first_response_at: When someone first replied.
        resolved_at: When it was fixed.
        status: Where it is now.
        assignee: Who is on it.
        affected_users: How many people this affects. A single user
            cannot log in and a whole company cannot log in are very
            different problems.
        revenue_at_risk: The monthly revenue this ticket threatens.
    """

    ticket_id: str
    subject: str
    body: str
    customer: str
    account_tier: str = "standard"
    channel: TicketChannel = TicketChannel.EMAIL
    created_at: dt.datetime = field(default_factory=dt.datetime.now)
    first_response_at: dt.datetime | None = None
    resolved_at: dt.datetime | None = None
    status: TicketStatus = TicketStatus.NEW
    assignee: str = ""
    affected_users: int = 1
    revenue_at_risk: float = 0.0

    def __post_init__(self) -> None:
        if self.affected_users < 0:
            raise ValueError("affected_users cannot be negative")
        if self.revenue_at_risk < 0:
            raise ValueError("revenue_at_risk cannot be negative")

    @property
    def text(self) -> str:
        """The subject and body together, for keyword matching."""
        return f"{self.subject}\n{self.body}"

    @property
    def is_open(self) -> bool:
        """Whether the ticket still needs work.

        The timestamps are checked as well as the status field. A
        ticket with a ``resolved_at`` set is closed whatever its status
        says -- otherwise a half-updated record keeps accruing SLA
        overrun forever.
        """
        if self.status in {TicketStatus.RESOLVED, TicketStatus.CLOSED}:
            return False
        return self.resolved_at is None

    @property
    def is_waiting(self) -> bool:
        """Whether the clock is stopped because we are waiting on someone.

        A ticket waiting on the customer is not the support team's
        fault, and its SLA clock should reflect that.
        """
        return self.status is TicketStatus.WAITING_ON_CUSTOMER

    def age_hours(self, now: dt.datetime) -> float:
        """How long the ticket has been open, in hours."""
        end = self.resolved_at or now
        return max(0.0, (end - self.created_at).total_seconds() / 3600.0)

    def waiting_hours(self, now: dt.datetime) -> float:
        """How much of its life was spent waiting on the customer."""
        if not self.is_waiting:
            return 0.0
        return self.age_hours(now)

    def response_time_hours(self, now: dt.datetime) -> float | None:
        """Hours until the first response, if it has been answered."""
        if self.first_response_at is None:
            return None
        return max(0.0, (self.first_response_at - self.created_at).total_seconds() / 3600.0)

    def resolution_time_hours(self, now: dt.datetime) -> float | None:
        """Hours until resolution, if it is resolved."""
        if self.resolved_at is None:
            return None
        return max(0.0, (self.resolved_at - self.created_at).total_seconds() / 3600.0)


@dataclass(frozen=True)
class Assignment:
    """The triage decision for one ticket.

    Attributes:
        ticket_id: The ticket.
        category: What it was classified as.
        priority: How urgent it is.
        queue: Where it goes.
        tags: Labels to attach.
        rationale: Why this classification, in plain words.
        signals: The evidence behind the decision.
    """

    ticket_id: str
    category: Category
    priority: Priority
    queue: str
    tags: tuple[str, ...] = ()
    rationale: str = ""
    signals: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "ticket_id": self.ticket_id,
            "category": self.category.value,
            "priority": self.priority.value,
            "queue": self.queue,
            "tags": list(self.tags),
            "rationale": self.rationale,
            "signals": self.signals,
        }
