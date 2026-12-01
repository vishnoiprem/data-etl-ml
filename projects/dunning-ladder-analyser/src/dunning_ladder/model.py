"""What a dunning ladder is made of.

A dunning ladder is the sequence of steps a business takes to get an
overdue invoice paid: a reminder, then a call, then a formal letter,
then a debt collector, then a court. The ladder exists because each
step costs money and each step makes the next one more likely to work.

The pieces:

- `Invoice`: what is owed, by whom, and for how long
- `LadderStep`: one rung, with what it costs and what it achieves
- `Ladder`: the rungs in order, with the policy that governs them
- `EscalationPlan`: what to do about one invoice, and why

The model holds what the business knows. The engine decides.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class StepKind(str, Enum):
    """What kind of step a rung is.

    The kind decides what the step costs and how much it moves the
    odds of the invoice being paid.
    """

    EMAIL = "email"
    CALL = "call"
    LETTER = "letter"
    COLLECTOR = "collector"
    COURT = "court"

    @property
    def is_automated(self) -> bool:
        """Whether the step is a message the system sends itself.

        An automated step costs almost nothing and can be sent to
        everybody. A step a person does costs real money and real
        time, and there are only so many hours in a day.
        """
        return self is StepKind.EMAIL


class Outcome(str, Enum):
    """What the plan says to do about an invoice."""

    #: Send the next step on the ladder.
    ESCALATE = "escalate"
    #: Do not escalate. The money is not worth the step.
    WRITE_OFF = "write_off"
    #: The invoice has been paid. Nothing to do.
    SETTLED = "settled"
    #: The customer has been referred away. Nothing more to do.
    REFERRED = "referred"


@dataclass(frozen=True)
class LadderStep:
    """One rung of the ladder.

    A step has a cost, a chance of working, and a gap it should
    leave before the next step is tried. The gap is what stops a
    business from ringing a customer about an invoice an hour after
    emailing them about it.
    """

    #: What the step is.
    kind: StepKind
    #: What it is called in the report.
    name: str
    #: What the step costs to carry out, in money.
    cost: float = 0.0
    #: What it costs in the collector's time, in minutes.
    minutes: float = 0.0
    #: How much the step adds to the chance of the invoice being
    #: paid, as a share of the chance that was left.
    lift: float = 0.0
    #: How long to wait after this step before trying the next one,
    #: in days.
    gap_days: int = 0
    #: The step is not worth doing at all.
    usable: bool = True

    def __post_init__(self) -> None:
        if self.cost < 0:
            raise ValueError(f"a step cannot cost negative money, got {self.cost}")
        if self.minutes < 0:
            raise ValueError(f"a step cannot take negative time, got {self.minutes}")
        if not 0.0 <= self.lift <= 1.0:
            raise ValueError(f"a lift is a share of what was left, got {self.lift}")


@dataclass(frozen=True)
class Invoice:
    """An invoice that is overdue."""

    invoice_id: str
    customer_id: str
    customer_name: str
    #: What is owed.
    amount: float = 0.0
    #: When it was due.
    due_on: date = date(2026, 1, 1)
    #: How many days late it is today.
    days_overdue: int = 0
    #: How many times this customer has been late before. A customer
    #: who has defaulted twice is a different proposition from one who
    #: has never paid late.
    late_history: int = 0
    #: How many steps have already been sent for this invoice.
    steps_sent: int = 0
    #: Whether the customer has already been handed to a collector.
    referred: bool = False
    #: Whether the invoice has been paid.
    paid: bool = False

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError(f"an invoice cannot be for negative money, got {self.amount}")
        if self.days_overdue < 0:
            raise ValueError(
                f"an invoice cannot be overdue by negative days, got {self.days_overdue}"
            )
        if self.steps_sent < 0:
            raise ValueError(f"a step cannot have been sent a negative number of times")


@dataclass(frozen=True)
class Policy:
    """The business's rules for dunning.

    Every one of these is a decision the business makes. A policy the
    engine ignores is worse than no policy at all, because the
    business believes it is in control and is not.
    """

    #: The steps, in the order they are tried.
    steps: tuple[LadderStep, ...] = ()
    #: The odds of an invoice being paid with no chasing at all, for a
    #: customer with no history of being late.
    base_pay_off_rate: float = 0.6
    #: What each previous late payment does to the odds. A customer
    #: who has been late three times is not the same as one who has
    #: been late once.
    history_penalty: float = 0.15
    #: What each step already sent does to the odds. Chasing a
    #: customer who has not paid lowers the chance they will.
    step_fatigue: float = 0.1
    #: The cost of the collector's time an hour. Used to price the
    #: time a step takes.
    hourly_cost: float = 45.0
    #: The most the business will spend on one invoice, in money and
    #: time together.
    max_spend_per_invoice: float = 120.0
    #: The most minutes the business will spend on one invoice.
    max_minutes_per_invoice: float = 45.0
    #: Below this, the invoice is not worth any chasing at all.
    min_amount_to_chase: float = 50.0
    #: The share of the invoice that must come back for a step to be
    #: worth taking. A step that costs more than the money it brings
    #: in is money burnt.
    min_return_multiple: float = 1.0
    #: Days after which the account is handed to a collector.
    refer_after_days: int = 90
    #: How much of a referred account the business keeps.
    referral_recovery_rate: float = 0.35

    def __post_init__(self) -> None:
        if not 0.0 <= self.base_pay_off_rate <= 1.0:
            raise ValueError(
                f"the pay-off rate is a share of invoices, got {self.base_pay_off_rate}"
            )
        if self.history_penalty < 0:
            raise ValueError(f"a history penalty cannot be negative, got {self.history_penalty}")
        if self.step_fatigue < 0:
            raise ValueError(f"step fatigue cannot be negative, got {self.step_fatigue}")
        if self.hourly_cost < 0:
            raise ValueError(f"an hour cannot cost negative money, got {self.hourly_cost}")
        if self.min_amount_to_chase < 0:
            raise ValueError(
                f"a chase threshold cannot be negative, got {self.min_amount_to_chase}"
            )


@dataclass
class StepOutcome:
    """What one rung did, on one invoice."""

    step: LadderStep
    #: The odds of the invoice being paid after this step.
    pay_off_rate: float
    #: What the step cost, in money.
    cost: float
    #: What the step cost, in minutes.
    minutes: float
    #: What the step is expected to bring in.
    expected_recovery: float
    #: Whether the step is worth taking.
    worth_taking: bool
    #: Why it is or is not worth taking.
    reason: str


@dataclass
class EscalationPlan:
    """What to do about one invoice, and why."""

    invoice: Invoice
    #: The outcome.
    outcome: Outcome = Outcome.ESCALATE
    #: The steps, and what each did.
    steps: list[StepOutcome] = field(default_factory=list)
    #: The step to take next.
    next_step: StepOutcome | None = None
    #: The odds of the invoice being paid with nothing more done --
    #: the odds before any step on the plan.
    starting_pay_off_rate: float = 0.0
    #: The odds of the invoice being paid after the plan is carried
    #: out.
    pay_off_rate: float = 0.0
    #: What is expected to come in, over the whole ladder.
    expected_recovery: float = 0.0
    #: The money still at risk after the plan.
    #:
    #: This is **not** the same as the chance the invoice is paid. The
    #: pay-off rate is a probability; this is a sum of money. A
    #: 21% chance of being paid in full on a 14,800 invoice leaves
    #: 11,622 of actual money outstanding, and a report that shows the
    #: probability where the reader expects the money will mislead
    #: them.
    outstanding: float = 0.0
    #: What the plan costs, in money and time.
    cost: float = 0.0
    #: What the plan costs in minutes.
    minutes: float = 0.0
    #: Why the plan is what it is.
    reason: str = ""

    @property
    def net_recovery(self) -> float:
        """What the plan brings in, less what it costs."""
        return self.expected_recovery - self.cost

    @property
    def is_profitable(self) -> bool:
        """Whether the plan brings in more than it costs."""
        return self.net_recovery > 0
