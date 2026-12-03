"""
classify.py -- work out what a ticket is about and how urgent it is.

The classifier is rule-based on purpose. It runs in milliseconds, needs
no training data, and every decision comes with the signals that drove
it, so a support lead can disagree with it and see why.

Two things are decided separately:

- **Category** -- what it is about. Driven mostly by keywords, with the
  account tier able to override the routing.
- **Priority** -- how urgent it is. Driven by three independent signals
  rather than one: how many people are affected, what it threatens in
  revenue, and whether it is a security or data-loss problem.

Blunt but explainable beats clever and opaque for a support desk.
"""

from __future__ import annotations

import re

from .model import (
    Assignment,
    Category,
    Priority,
    RoutingRule,
    Ticket,
)

#: Keyword signals per category. Order matters only for reporting.
CATEGORY_KEYWORDS: dict[Category, tuple[str, ...]] = {
    Category.BILLING: (
        "invoice", "billing", "charged", "charge", "refund", "payment",
        "subscription", "plan", "upgrade", "downgrade", "card",
    ),
    Category.BUG: (
        "error", "broken", "crash", "fails", "failure", "exception",
        "not working", "bug", "stack trace", "500", "blank",
    ),
    Category.HOW_TO: (
        "how do i", "how to", "where is", "can i", "question",
        "documentation", "help", "guide", "tutorial", "what is",
    ),
    Category.FEATURE_REQUEST: (
        "feature request", "would be great if", "can you add",
        "please add", "feature", "enhancement", "it would help if",
    ),
    Category.ACCOUNT: (
        "login", "log in", "password", "reset", "2fa", "mfa",
        "access", "locked out", "permission", "role", "sso",
    ),
    Category.INTEGRATION: (
        "api", "webhook", "integration", "sync", "zapier", "salesforce",
        "slack", "zendesk", "hubspot", "connect", "oauth",
    ),
    Category.PERFORMANCE: (
        "slow", "timeout", "timed out", "latency", "performance",
        "sluggish", "taking forever", "spinning", "load",
    ),
    Category.OTHER: (),
}

#: Phrases that signal a security or data-loss problem.
SECURITY_SIGNALS: tuple[str, ...] = (
    "data loss", "data lost", "leaked", "breach", "compromised",
    "unauthorized", "security", "breached", "hacked", "leak",
)

#: Phrases that signal the product is down for everyone.
OUTAGE_SIGNALS: tuple[str, ...] = (
    "down for everyone", "everyone is affected", "all users",
    "site is down", "api is down", "total outage", "cannot login at all",
    "nobody can", "company wide",
)

#: Phrases that signal a single user is blocked.
BLOCKED_SIGNALS: tuple[str, ...] = (
    "cannot log in", "can't log in", "unable to log in", "locked out",
    "cannot access", "can't access", "unable to access", "cannot login",
)

#: Phrases that signal the customer is angry.
ANGRY_SIGNALS: tuple[str, ...] = (
    "unacceptable", "ridiculous", "third time", "third time i",
    "still not", "very disappointed", "escalating", "legal action",
    "cancel my contract", "cancel my subscription", "worst",
)


def _contains(text: str, phrases: tuple[str, ...]) -> list[str]:
    """Which of the phrases appear in the text."""
    lowered = text.lower()
    return [p for p in phrases if p in lowered]


def classify_category(ticket: Ticket) -> tuple[Category, dict]:
    """Work out what the ticket is about.

    Returns the category and the signals behind it. The category with
    the most keyword hits wins; ties go to the order the categories are
    defined in, which puts the more specific ones first.

    Two things override the keyword vote, because a keyword vote gets
    them wrong in ways that matter:

    - **Security.** A ticket describing a leak or a breach is a
      security ticket even if it mentions webhooks or invoices. Routing
      it to the integration team wastes the time of people who cannot
      act on it.
    - **Outage.** "The site is down for everyone" contains "log in",
      which would file a full outage as a password problem and send it
      to the account queue.
    """
    text = ticket.text.lower()
    hits: dict[Category, list[str]] = {}

    for category, keywords in CATEGORY_KEYWORDS.items():
        if not keywords:
            continue
        found = [k for k in keywords if k in text]
        if found:
            hits[category] = found

    security = _contains(text, SECURITY_SIGNALS)
    outage = _contains(text, OUTAGE_SIGNALS)

    if security:
        return Category.OTHER, {
            "matched_keywords": {c.value: k for c, k in hits.items()},
            "hit_count": 0,
            "override": "security",
            "security_signals": security,
        }

    if outage:
        return Category.BUG, {
            "matched_keywords": {c.value: k for c, k in hits.items()},
            "hit_count": 0,
            "override": "outage",
            "outage_signals": outage,
        }

    if not hits:
        return Category.OTHER, {"matched_keywords": {}, "hit_count": 0}

    # A question phrased inside a bug report is still a bug.
    if Category.BUG in hits and Category.HOW_TO in hits:
        if len(hits[Category.BUG]) >= len(hits[Category.HOW_TO]):
            hits.pop(Category.HOW_TO)

    # A churn threat is a retention conversation, whatever the ticket
    # is nominally about. "This is unacceptable, we are cancelling our
    # subscription" mentions "subscription" and would otherwise be filed
    # as a billing question.
    angry = _contains(text, ANGRY_SIGNALS)
    if angry and Category.BILLING in hits:
        hits.pop(Category.BILLING)
        if not hits:
            return Category.OTHER, {
                "matched_keywords": {},
                "hit_count": 0,
                "override": "churn_risk",
                "angry_signals": angry,
            }

    best = max(hits, key=lambda c: (len(hits[c]), -list(CATEGORY_KEYWORDS).index(c)))
    return best, {
        "matched_keywords": {c.value: k for c, k in hits.items()},
        "hit_count": len(hits[best]),
    }


def classify_priority(ticket: Ticket, category: Category) -> tuple[Priority, dict]:
    """Work out how urgent the ticket is.

    Three independent signals, each able to raise the priority on its
    own:

    - **Blast radius** -- how many people are affected.
    - **Money** -- what the ticket threatens in revenue.
    - **Gravity** -- security, data loss, or a full outage.

    Signals raise the priority; nothing lowers it. A ticket that looks
    small but is a security problem should not be filed as P4.
    """
    text = ticket.text.lower()
    signals: dict = {}

    security = _contains(text, SECURITY_SIGNALS)
    outage = _contains(text, OUTAGE_SIGNALS)
    blocked = _contains(text, BLOCKED_SIGNALS)
    angry = _contains(text, ANGRY_SIGNALS)

    signals["security_signals"] = security
    signals["outage_signals"] = outage
    signals["blocked_signals"] = blocked
    signals["angry_signals"] = angry
    signals["affected_users"] = ticket.affected_users
    signals["revenue_at_risk"] = ticket.revenue_at_risk

    priority = Priority.P4

    # --- Gravity ---
    if security:
        priority = Priority.P1
    elif outage:
        priority = Priority.P1
    elif category is Category.BUG and ticket.affected_users > 10:
        priority = Priority.P2
    elif blocked:
        priority = Priority.P2

    # --- Blast radius ---
    if ticket.affected_users >= 100:
        priority = _raise_to(priority, Priority.P1)
    elif ticket.affected_users >= 10:
        priority = _raise_to(priority, Priority.P2)

    # --- Money ---
    if ticket.revenue_at_risk >= 10000:
        priority = _raise_to(priority, Priority.P1)
    elif ticket.revenue_at_risk >= 1000:
        priority = _raise_to(priority, Priority.P2)

    # --- Categories that are always at least P2 ---
    if category is Category.PERFORMANCE and ticket.affected_users > 1:
        priority = _raise_to(priority, Priority.P2)

    # --- An angry customer is not more urgent, but it is louder ---
    # It gets a tag rather than a priority change.

    signals["final_priority"] = priority.value
    return priority, signals


#: Ordering from most to least urgent.
_PRIORITY_ORDER: tuple[Priority, ...] = (
    Priority.P1,
    Priority.P2,
    Priority.P3,
    Priority.P4,
)


def _raise_to(current: Priority, target: Priority) -> Priority:
    """Raise a priority, never lower it."""
    if _PRIORITY_ORDER.index(target) < _PRIORITY_ORDER.index(current):
        return target
    return current


def route(ticket: Ticket, rules: tuple[RoutingRule, ...]) -> Assignment:
    """Classify a ticket and decide where it goes.

    The first matching rule wins. If none match, the ticket goes to the
    general queue at its classified priority.
    """
    category, category_signals = classify_category(ticket)
    priority, priority_signals = classify_priority(ticket, category)

    tags: list[str] = []
    queue = "general"
    rationale_parts: list[str] = []

    # Security rules are checked first and match on content alone. A
    # leak that mentions webhooks is still a security ticket, and the
    # integration team cannot act on it.
    security_rule = None
    for rule in rules:
        if rule.tag == "security" and rule.matches_any(ticket.text):
            security_rule = rule
            break

    matched_rule = security_rule
    if matched_rule is None:
        for rule in rules:
            if rule.matches(category, ticket.text, ticket.account_tier):
                matched_rule = rule
                break

    if matched_rule is not None:
        queue = matched_rule.queue
        if matched_rule.priority is not None:
            priority = _raise_to(priority, matched_rule.priority)
        if matched_rule.tag and matched_rule.tag not in tags:
            tags.append(matched_rule.tag)
        rationale_parts.append(f"matched rule '{matched_rule.name}'")
    else:
        rationale_parts.append("no routing rule matched; sent to the general queue")

    # A ticket that mentions security gets tagged regardless of category.
    if priority_signals.get("security_signals"):
        if "security" not in tags:
            tags.append("security")
    if priority_signals.get("angry_signals"):
        if "churn-risk" not in tags:
            tags.append("churn-risk")

    rationale = (
        f"Classified as {category.value} with "
        f"{category_signals.get('hit_count', 0)} keyword signal(s); "
        f"priority {priority.value}. "
        + "; ".join(rationale_parts)
    )

    return Assignment(
        ticket_id=ticket.ticket_id,
        category=category,
        priority=priority,
        queue=queue,
        tags=tuple(tags),
        rationale=rationale,
        signals={"category": category_signals, "priority": priority_signals},
    )
