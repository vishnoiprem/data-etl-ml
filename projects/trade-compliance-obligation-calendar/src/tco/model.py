"""The inputs and the policy.

An obligation is something the business has to do to the authority on a
schedule: pay the deferred duty on a customs deferment account, return
bonded stock, claim back the drawback on last quarter's exports, declare the
origin of a consignment, renew a temporary admission.

Each one has a due date, and each one costs money if it is missed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class ObligationKind(str, Enum):
    """What kind of obligation this is."""

    DEFERRED_DUTY = "deferred_duty"
    BONDED_RETURN = "bonded_return"
    DRAWBACK_CLAIM = "drawback_claim"
    QUOTA_RETURN = "quota_return"
    ORIGIN_DECLARATION = "origin_declaration"
    TEMPORARY_ADMISSION = "temporary_admission"
    LICENCE_RENEWAL = "licence_renewal"


class Frequency(str, Enum):
    """How often the obligation comes round."""

    ONE_OFF = "one_off"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    ANNUAL = "annual"


class Status(str, Enum):
    """Where the obligation stands."""

    MET = "met"
    OPEN = "open"
    NOT_APPLICABLE = "not_applicable"


class Consequence(str, Enum):
    """What happens if the obligation is missed."""

    NONE = "none"
    AUTOMATIC_DUTY = "automatic_duty"
    DEMAND_FOR_SECURITY = "demand_for_security"
    LOSS_OF_CLAIM = "loss_of_claim"
    PENALTY = "penalty"
    LOSS_OF_ADMISSION = "loss_of_admission"


class Severity(str, Enum):
    """How bad it is."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class Resolution(str, Enum):
    """What to do about it."""

    NOTHING_TO_DO = "nothing_to_do"
    COMPLETE_THE_OBLIGATION = "complete_the_obligation"
    FILE_A_CLAIM = "file_a_claim"
    RENEW_THE_ADMISSION = "renew_the_admission"
    PAY_THE_DUTY = "pay_the_duty"
    PROVIDE_SECURITY = "provide_security"


@dataclass(frozen=True, slots=True)
class Obligation:
    """One obligation the business owes to the authority."""

    #: The business's own reference for the obligation.
    reference: str

    #: What kind of obligation it is.
    kind: ObligationKind

    #: When it falls due.
    due_on: date

    #: How often it comes round.
    frequency: Frequency = Frequency.ONE_OFF

    #: What happens if it is missed.
    consequence: Consequence = Consequence.NONE

    #: What it is worth: the duty at risk, the claim lost, the security
    #: that will be demanded. Zero when there is nothing at stake.
    amount_at_risk: float = 0.0

    #: What a day of delay costs on this obligation, in money.
    #:
    #: This is per obligation, not a share of what is at risk. A
    #: deferment statement that has been missed does not accrue a
    #: percentage of the duty every day; it accrues a storage charge,
    #: or an interest rate, or a flat penalty, and those are different
    #: numbers for different obligations. A policy-wide rate applied to
    #: the money at stake would be a figure nobody could stand behind.
    daily_cost: float = 0.0

    #: Whether it has been done.
    status: Status = Status.OPEN

    #: When it was actually done, for the ones that are.
    completed_on: date | None = None

    #: A note for the reader: which account, which licence, which
    #: consignment.
    note: str = ""


@dataclass(frozen=True, slots=True)
class Policy:
    """The rules the obligations are judged against."""

    #: The day the book is assessed as at.
    as_at: date

    #: How many days before the due date the obligation is due to
    #: start being worked on.
    lead_days: int = 14

    #: What a missed obligation costs, on top of the daily cost, to put
    #: right: the work of catching up.
    remedy_cost: float = 500.0

    #: The bands, cut on the money at risk.
    critical_value: float = 50_000.0
    high_value: float = 10_000.0
    medium_value: float = 1_000.0


@dataclass(frozen=True, slots=True)
class ObligationAssessment:
    """What is wrong with one obligation."""

    #: The obligation.
    obligation: Obligation

    #: How many days late it is. Zero when it is not late.
    days_overdue: int

    #: How many days there are until it falls due. Negative once it
    #: has passed.
    days_until_due: int

    #: Whether it has been missed.
    overdue: bool

    #: Whether it falls due inside the lead time.
    due_soon: bool

    #: Whether it was done late rather than missed altogether.
    completed_late: bool

    #: What it has cost to leave, so far.
    cost_so_far: float

    #: What it would cost to put right.
    remedy_cost: float

    #: What to do about it.
    resolution: Resolution

    #: How bad it is.
    severity: Severity

    @property
    def risk_amount(self) -> float:
        """The money at stake on this obligation.

        Only an obligation that has been **missed** has money at
        stake. One that is still to do is not at risk: it has time to
        be done. One that has been met, or that does not apply, has
        nothing at stake at all.
        """
        if not self.overdue:
            return 0.0
        return self.obligation.amount_at_risk + self.cost_so_far
