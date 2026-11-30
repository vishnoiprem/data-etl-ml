"""
model.py -- accounts, their behaviour, and the signals churn predicts.

The data model for a churn scorer. An account has a plan, a revenue
figure, a history of usage, and a set of behavioural signals. The
signals are the raw observations; the score turns them into a number
and a reason.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum


class Signal(str, Enum):
    """The behavioural signals that predict churn.

    Each signal has a direction: does its presence raise or lower the
    risk? Getting the direction wrong is worse than not using the
    signal at all.
    """

    # --- Risk-raising ---
    LOGIN_FREQUENCY_DECLINING = "login_frequency_declining"
    SUPPORT_TICKETS_RISING = "support_tickets_rising"
    USAGE_DECLINING = "usage_declining"
    BILLING_COMPLAINT = "billing_complaint"
    CHURN_INTENT_SIGNAL = "churn_intent_signal"
    DOWNGRADE_INQUIRY = "downgrade_inquiry"
    NPS_DETRACTOR = "nps_detractor"
    KEY_PERSON_LEFT = "key_person_left"
    CONTRACT_NOT_RENEWING = "contract_not_renewing"

    # --- Risk-lowering ---
    EXPANSION = "expansion"
    NEW_FEATURES_ADOPTED = "new_features_adopted"
    CHAMPION_IDENTIFIED = "champion_identified"
    HIGH_ENGAGEMENT = "high_engagement"
    LONG_TENURE = "long_tenure"


#: How much each signal moves the risk score, in points.
#:
#: Positive values raise risk. The scale runs from roughly -30 to +70
#: before it is clamped into 0-100.
SIGNAL_WEIGHTS: dict[Signal, float] = {
    Signal.LOGIN_FREQUENCY_DECLINING: 14.0,
    Signal.SUPPORT_TICKETS_RISING: 12.0,
    Signal.USAGE_DECLINING: 16.0,
    Signal.BILLING_COMPLAINT: 8.0,
    Signal.CHURN_INTENT_SIGNAL: 26.0,
    Signal.DOWNGRADE_INQUIRY: 15.0,
    Signal.NPS_DETRACTOR: 7.0,
    Signal.KEY_PERSON_LEFT: 11.0,
    Signal.CONTRACT_NOT_RENEWING: 20.0,
    Signal.EXPANSION: -12.0,
    Signal.NEW_FEATURES_ADOPTED: -7.0,
    Signal.CHAMPION_IDENTIFIED: -8.0,
    Signal.HIGH_ENGAGEMENT: -10.0,
    Signal.LONG_TENURE: -6.0,
}

#: Signals that mean the customer has said, in so many words, that they
#: are thinking about leaving. These are weighted heavily because they
#: are the only ones where the customer has told you directly.
EXPLICIT_INTENT_SIGNALS: frozenset[Signal] = frozenset({
    Signal.CHURN_INTENT_SIGNAL,
    Signal.DOWNGRADE_INQUIRY,
    Signal.CONTRACT_NOT_RENEWING,
})


class Segment(str, Enum):
    """How big the account is."""

    ENTERPRISE = "enterprise"
    MID_MARKET = "mid_market"
    SMB = "smb"
    SELF_SERVE = "self_serve"


@dataclass(frozen=True)
class Account:
    """One customer account.

    Attributes:
        account_id: A stable identifier.
        name: Who they are.
        segment: How big they are.
        mrr: What they pay each month.
        tenure_months: How long they have been a customer.
        seats: How many licences they hold.
        active_seats: How many of those licences are actually used.
        signals: The behavioural signals present on this account.
        renewal_date: When the contract renews, if it has one.
        health_score: An existing health score from another system, if
            there is one. Used as a weak prior, never on its own.
    """

    account_id: str
    name: str
    segment: Segment = Segment.SMB
    mrr: float = 0.0
    tenure_months: int = 0
    seats: int = 0
    active_seats: int = 0
    signals: frozenset[Signal] = frozenset()
    renewal_date: dt.date | None = None
    health_score: float | None = None

    def __post_init__(self) -> None:
        if self.mrr < 0:
            raise ValueError("mrr cannot be negative")
        if self.tenure_months < 0:
            raise ValueError("tenure_months cannot be negative")
        if self.seats < 0:
            raise ValueError("seats cannot be negative")
        if self.active_seats < 0:
            raise ValueError("active_seats cannot be negative")
        if self.active_seats > self.seats:
            raise ValueError("active_seats cannot exceed seats")

    @property
    def seat_utilisation(self) -> float:
        """The share of licences actually in use.

        Returns 0.0 when there are no seats, since there is nothing to
        measure.
        """
        if self.seats <= 0:
            return 0.0
        return self.active_seats / self.seats

    @property
    def is_monthly_renewing(self) -> bool:
        """Whether this account renews every month."""
        return self.renewal_date is None or self.segment is Segment.SELF_SERVE

    def days_to_renewal(self, today: dt.date) -> int | None:
        """Days until renewal, if there is a renewal date."""
        if self.renewal_date is None:
            return None
        return (self.renewal_date - today).days

    def annual_value(self) -> float:
        """What the account is worth over a year."""
        return self.mrr * 12


@dataclass(frozen=True)
class ChurnScore:
    """The risk assessment for one account.

    Attributes:
        account_id: The account.
        name: Who they are.
        score: The risk score, 0 (safe) to 100 (about to leave).
        band: Which band the score falls into.
        mrr: What they pay.
        revenue_at_risk: What they would cost you over a year if they
            left. Not the same as the MRR -- a customer who leaves
            after six months costs you six months of revenue, not
            twelve.
        contribution: The score broken down by signal, so a
            human can see what drove it.
        rationale: A plain-English explanation.
        signals: The signals that were present.
    """

    account_id: str
    name: str
    score: float
    band: str
    mrr: float
    revenue_at_risk: float
    contribution: dict[Signal, float]
    rationale: str
    signals: frozenset[Signal]

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "account_id": self.account_id,
            "name": self.name,
            "score": round(self.score, 2),
            "band": self.band,
            "mrr": round(self.mrr, 2),
            "revenue_at_risk": round(self.revenue_at_risk, 2),
            "contribution": {k.value: round(v, 2) for k, v in self.contribution.items()},
            "rationale": self.rationale,
            "signals": sorted(s.value for s in self.signals),
        }
