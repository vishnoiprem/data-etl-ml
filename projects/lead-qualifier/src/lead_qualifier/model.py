"""
model.py -- leads, signals, and what a qualification looks like.

A lead is a person at a company who might buy something. Qualifying
a lead means deciding how likely they are to buy, and how much they
are worth if they do.

The model keeps two things apart that are easy to confuse:

- **Fit** -- is this the kind of company that needs what you sell?
- **Intent** -- has this person shown signs of actively looking?

Both matter, and neither alone is enough. A perfect-fit company with
no intent is a company to nurture. A company with urgent intent that
does not need your product is a company to leave alone.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum


class CompanySize(str, Enum):
    """How big the company is."""

    STARTUP = "startup"
    SMB = "smb"
    MID_MARKET = "mid_market"
    ENTERPRISE = "enterprise"


class FitSignal(str, Enum):
    """Evidence that the company needs what you sell."""

    # Industry fit
    TARGET_INDUSTRY = "target_industry"
    ADJACENT_INDUSTRY = "adjacent_industry"
    WRONG_INDUSTRY = "wrong_industry"

    # Scale fit
    HAS_DATA_TEAM = "has_data_team"
    HAS_BUDGET_SIGNALS = "has_budget_signals"
    TOO_SMALL = "too_small"

    # Technical fit
    USES_RELEVANT_STACK = "uses_relevant_stack"
    COMPETITOR_STACK = "competitor_stack"
    NO_RELEVANT_STACK = "no_relevant_stack"

    # Timing fit
    GROWING = "growing"
    STAGNANT = "stagnant"
    SHRINKING = "shrinking"


class IntentSignal(str, Enum):
    """Evidence that the person is actively shopping."""

    # Active buying
    REQUESTED_DEMO = "requested_demo"
    REQUESTED_PRICING = "requested_pricing"
    DOWNLOADED_ASSET = "downloaded_asset"
    REPLIED_TO_OUTREACH = "replied_to_outreach"

    # Engaged, not buying
    VISITED_PRICING_PAGE = "visited_pricing_page"
    MULTIPLE_CONTACTS = "multiple_contacts"
    OPENED_EMAILS = "opened_emails"
    JOB_POSTING = "job_posting"

    # Explicit intent
    EVALUATING_ALTERNATIVES = "evaluating_alternatives"
    MENTIONED_BUDGET = "mentioned_budget"
    MENTIONED_DEADLINE = "mentioned_deadline"
    USING_COMPETITOR = "using_competitor"

    # Negative intent
    UNSUBSCRIBED = "unsubscribed"
    BOUNCED = "bounced"
    NOT_INTERESTED = "not_interested"


class Disqualifier(str, Enum):
    """Reasons to drop a lead entirely, whatever else is true."""

    OUT_OF_SCOPE_INDUSTRY = "out_of_scope_industry"
    TOO_SMALL = "too_small"
    COMPETITOR = "competitor"
    STUDENT_PROJECT = "student_project"
    NO_BUDGET = "no_budget"
    DO_NOT_CONTACT = "do_not_contact"


@dataclass(frozen=True)
class Lead:
    """One lead.

    Attributes:
        lead_id: A stable identifier.
        company: The company name.
        contact_name: Who to talk to.
        email: Where they are.
        title: Their job title.
        industry: Which industry they are in.
        size: How big the company is.
        country: Where they are.
        fit_signals: Evidence of fit.
        intent_signals: Evidence of intent.
        disqualifiers: Reasons to drop them.
        annual_revenue: What the company is worth, in dollars.
        deal_size: What a deal with them would be worth, in dollars.
        created_on: When the lead was captured.
        notes: Free text.
    """

    lead_id: str
    company: str
    contact_name: str = ""
    email: str = ""
    title: str = ""
    industry: str = ""
    size: CompanySize = CompanySize.SMB
    country: str = ""
    fit_signals: frozenset[FitSignal] = frozenset()
    intent_signals: frozenset[IntentSignal] = frozenset()
    disqualifiers: frozenset[Disqualifier] = frozenset()
    annual_revenue: float = 0.0
    deal_size: float = 0.0
    created_on: dt.date | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.lead_id.strip():
            raise ValueError("lead_id cannot be empty")
        if not self.company.strip():
            raise ValueError("company cannot be empty")

    @property
    def is_disqualified(self) -> bool:
        """Whether the lead should be dropped."""
        return bool(self.disqualifiers)

    @property
    def is_our_customer(self) -> bool:
        """Whether the lead is already a competitor's customer."""
        return IntentSignal.USING_COMPETITOR in self.intent_signals


@dataclass(frozen=True)
class FitProfile:
    """What a good customer looks like.

    Attributes:
        target_industries: Industries that need the product.
        adjacent_industries: Industries that might.
        min_size: The smallest company worth selling to.
        preferred_stack: Technologies that signal a fit.
        competitor_stacks: Technologies that signal they already have
            a solution.
        max_annual_revenue: Above this, they are handled by
            enterprise sales.
    """

    target_industries: frozenset[str] = frozenset()
    adjacent_industries: frozenset[str] = frozenset()
    min_size: CompanySize = CompanySize.SMB
    preferred_stack: frozenset[str] = frozenset()
    competitor_stacks: frozenset[str] = frozenset()
    max_annual_revenue: float = 0.0

    def size_rank(self, size: CompanySize) -> int:
        """How a company size ranks, smallest first."""
        order = [
            CompanySize.STARTUP,
            CompanySize.SMB,
            CompanySize.MID_MARKET,
            CompanySize.ENTERPRISE,
        ]
        return order.index(size)


@dataclass(frozen=True)
class ScoringWeights:
    """How much each signal is worth.

    Attributes:
        fit: Weights for the fit signals.
        intent: Weights for the intent signals.
        base: The score a lead starts with.
        max_score: The score is capped here.
    """

    fit: dict[FitSignal, float] = field(default_factory=dict)
    intent: dict[IntentSignal, float] = field(default_factory=dict)
    base: float = 0.0
    max_score: float = 100.0


@dataclass(frozen=True)
class ScoreBreakdown:
    """One lead's score, and why.

    Attributes:
        lead_id: Whose score this is.
        fit_score: The fit contribution.
        intent_score: The intent contribution.
        total: The final score.
        fit_contributions: Which fit signals moved it, and by how much.
        intent_contributions: Which intent signals moved it, and by
            how much.
        disqualified: Whether the lead was dropped.
        disqualifiers: Why.
    """

    lead_id: str
    fit_score: float = 0.0
    intent_score: float = 0.0
    total: float = 0.0
    fit_contributions: tuple[tuple[FitSignal, float], ...] = ()
    intent_contributions: tuple[tuple[IntentSignal, float], ...] = ()
    disqualified: bool = False
    disqualifiers: tuple[Disqualifier, ...] = ()

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "lead_id": self.lead_id,
            "fit_score": round(self.fit_score, 1),
            "intent_score": round(self.intent_score, 1),
            "total": round(self.total, 1),
            "fit_contributions": [
                [s.value, round(v, 1)] for s, v in self.fit_contributions
            ],
            "intent_contributions": [
                [s.value, round(v, 1)] for s, v in self.intent_contributions
            ],
            "disqualified": self.disqualified,
            "disqualifiers": [d.value for d in self.disqualifiers],
        }


@dataclass(frozen=True)
class Action:
    """What to do about a lead.

    Attributes:
        lead_id: Which lead.
        action: What to do.
        reason: Why.
        priority: Higher is more urgent.
        revenue: What a deal is worth.
    """

    lead_id: str
    action: str
    reason: str
    priority: float = 0.0
    revenue: float = 0.0


@dataclass
class QualificationResult:
    """The whole run.

    Attributes:
        scores: Every lead's score.
        actions: What to do, in priority order.
        total_pipeline: The revenue of every actionable lead.
        weighted_pipeline: The revenue of every actionable lead,
            weighted by how likely it is to close.
        disqualified: How many leads were dropped, and why.
    """

    scores: list[ScoreBreakdown] = field(default_factory=list)
    actions: list[Action] = field(default_factory=list)
    total_pipeline: float = 0.0
    weighted_pipeline: float = 0.0
    disqualified: dict[Disqualifier, int] = field(default_factory=dict)

    def by_lead(self) -> dict[str, ScoreBreakdown]:
        """Scores keyed by lead id."""
        return {s.lead_id: s for s in self.scores}
