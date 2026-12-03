"""
forecast.py -- what the receivables are worth, and what to chase first.

The central idea: not every overdue invoice is worth the same effort.
A $12,000 invoice 5 days late and a $200 invoice 90 days late look
identical in a list, but one is worth five minutes of your time and the
other is probably never going to be paid.

This module ranks invoices by expected value recovered per unit of
effort, projects the cash position forward, and reports where the
money actually is.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .model import Invoice, Portfolio, Reminder, ReminderStage
from .reminders import generate_reminders


@dataclass(frozen=True)
class PaymentCurve:
    """How quickly overdue invoices tend to get paid.

    Attributes:
        p_paid_by_stage: Probability an invoice is paid once it reaches
            each stage, as a fraction. Indexed by stage.
        days_to_pay: Expected days from issue to payment, for invoices
            that do get paid.
    """

    p_paid_by_stage: dict[ReminderStage, float]
    days_to_pay: float

    def stage_probability(self, stage: ReminderStage) -> float:
        """The chance of collection at a given stage."""
        return self.p_paid_by_stage.get(stage, 0.05)


#: A plain default curve: most invoices get paid early, a long tail does not.
DEFAULT_CURVE = PaymentCurve(
    p_paid_by_stage={
        ReminderStage.NONE: 0.85,
        ReminderStage.COURTESY: 0.55,
        ReminderStage.SECOND: 0.35,
        ReminderStage.FINAL: 0.15,
        ReminderStage.ESCALATION: 0.05,
    },
    days_to_pay=38.0,
)


@dataclass(frozen=True)
class RecoveryEstimate:
    """What one invoice is worth chasing.

    Attributes:
        invoice_id: The invoice.
        customer: Who owes it.
        amount: Its face value.
        days_overdue: How late it is.
        stage: How far up the ladder it has reached.
        probability_of_collection: Estimated chance it gets paid.
        expected_recovery: Probability multiplied by amount.
        effort_hours: An estimate of the hours to chase it.
        value_per_hour: Expected recovery divided by effort. This is the
            ranking key -- it puts a big recent invoice above a small
            hopeless one.
        reason: Why it is ranked where it is.
    """

    invoice_id: str
    customer: str
    amount: float
    days_overdue: int
    stage: ReminderStage
    probability_of_collection: float
    expected_recovery: float
    effort_hours: float
    value_per_hour: float
    reason: str

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "invoice_id": self.invoice_id,
            "customer": self.customer,
            "amount": round(self.amount, 2),
            "days_overdue": self.days_overdue,
            "stage": self.stage.value,
            "probability_of_collection": round(self.probability_of_collection, 4),
            "expected_recovery": round(self.expected_recovery, 2),
            "effort_hours": round(self.effort_hours, 2),
            "value_per_hour": round(self.value_per_hour, 2),
            "reason": self.reason,
        }


@dataclass(frozen=True)
class CashPosition:
    """The cash picture at one point in time.

    Attributes:
        as_of: The day this snapshot describes.
        outstanding: Total still owed.
        overdue: Total that is late.
        expected_next_30_days: How much of the overdue amount is
            expected to land within 30 days.
        at_risk: How much of the overdue amount should be treated as
            probably lost.
        weighted_days_outstanding: The average age of what is owed,
            weighted by value.
    """

    as_of: dt.date
    outstanding: float
    overdue: float
    expected_next_30_days: float
    at_risk: float
    weighted_days_outstanding: float


@dataclass
class ReceivablesReport:
    """The full picture of a portfolio's receivables.

    Attributes:
        portfolio: The portfolio analysed.
        cash: The cash position on the collection date.
        recoveries: Per-invoice recovery estimates, ranked.
        reminders: The reminders that would be sent.
        overdue_by_bucket: Outstanding value per age bucket.
        total_recoverable: The summed expected recovery.
        weighted_average_days_to_pay: How long paid invoices took, if any.
        on_time_rate: The share of invoices paid on time, if any.
        collection_rate: The share of invoiced value collected.
    """

    portfolio: Portfolio
    cash: CashPosition
    recoveries: list[RecoveryEstimate] = field(default_factory=list)
    reminders: list[Reminder] = field(default_factory=list)
    overdue_by_bucket: dict[str, float] = field(default_factory=dict)
    total_recoverable: float = 0.0
    weighted_average_days_to_pay: float | None = None
    on_time_rate: float | None = None
    collection_rate: float = 0.0


def _effort_hours(invoice: Invoice, stage: ReminderStage) -> float:
    """Rough hours needed to chase one invoice at a given stage.

    Early stages are nearly free -- a template. Later stages cost real
    time: a final notice needs a human to read it, an escalation needs a
    collections call.
    """
    if stage is ReminderStage.NONE:
        return 0.05
    if stage is ReminderStage.COURTESY:
        return 0.15
    if stage is ReminderStage.SECOND:
        return 0.35
    if stage is ReminderStage.FINAL:
        return 0.75
    return 1.5


def estimate_recovery(
    invoice: Invoice,
    as_of: dt.date,
    curve: PaymentCurve = DEFAULT_CURVE,
) -> RecoveryEstimate:
    """Estimate what chasing one invoice is worth.

    The probability of collection comes from the stage the invoice has
    reached: the further up the ladder it is, the less likely a payment
    is. A brand-new overdue invoice still has most of its value; one at
    the final stage is mostly gone.
    """
    days_overdue = invoice.days_overdue(as_of)

    if days_overdue == 0:
        stage = ReminderStage.NONE
    else:
        stage = ReminderStage.COURTESY
        for candidate in (
            ReminderStage.COURTESY,
            ReminderStage.SECOND,
            ReminderStage.FINAL,
            ReminderStage.ESCALATION,
        ):
            if days_overdue >= STAGE_DAY_THRESHOLDS[candidate]:
                stage = candidate

    probability = curve.stage_probability(stage)
    expected = invoice.amount * probability

    if stage is ReminderStage.NONE:
        # Not yet due. There is nothing to chase, so the effort is zero
        # and the value-per-hour figure is meaningless -- reporting a
        # huge number here would put a current invoice at the top of the
        # chase list, which is exactly backwards.
        effort = 0.0
        value_per_hour = 0.0
    else:
        effort = _effort_hours(invoice, stage)
        value_per_hour = expected / effort if effort > 0 else 0.0

    if stage is ReminderStage.NONE:
        reason = "Not yet due - no collection effort needed"
    elif stage is ReminderStage.COURTESY:
        reason = "Recently overdue - most of the value is still recoverable"
    elif stage is ReminderStage.SECOND:
        reason = "Moderately overdue - worth a firm reminder"
    elif stage is ReminderStage.FINAL:
        reason = "Long overdue - value is dropping, chase quickly or move on"
    else:
        reason = "Escalated - mostly written off in practice, escalate or drop"

    return RecoveryEstimate(
        invoice_id=invoice.invoice_id,
        customer=invoice.customer,
        amount=invoice.amount,
        days_overdue=days_overdue,
        stage=stage,
        probability_of_collection=probability,
        expected_recovery=expected,
        effort_hours=effort,
        value_per_hour=value_per_hour,
        reason=reason,
    )


#: Day thresholds for the collection-probability stages.
STAGE_DAY_THRESHOLDS: dict[ReminderStage, int] = {
    ReminderStage.COURTESY: 1,
    ReminderStage.SECOND: 8,
    ReminderStage.FINAL: 22,
    ReminderStage.ESCALATION: 46,
}


def analyse(
    portfolio: Portfolio,
    curve: PaymentCurve = DEFAULT_CURVE,
) -> ReceivablesReport:
    """Build the full receivables report for a portfolio."""
    as_of = portfolio.collected_on

    recoveries = [
        estimate_recovery(inv, as_of, curve) for inv in portfolio.open_invoices()
    ]
    # Rank by expected recovery per hour of effort. Invoices that are not
    # yet due sort last: there is no chasing to prioritise them for.
    recoveries.sort(
        key=lambda r: (
            r.stage is ReminderStage.NONE,
            -r.value_per_hour,
            -r.expected_recovery,
        )
    )

    reminders = generate_reminders(portfolio)

    buckets = portfolio.aging_buckets()
    overdue_by_bucket = {
        name: sum(i.amount for i in invs) for name, invs in buckets.items()
    }

    overdue_total = portfolio.total_overdue()

    # Expected collections within 30 days. Only invoices that are
    # overdue *and* still have a reasonable chance of being paid count;
    # an escalated invoice is not going to land this month.
    expected_30 = sum(
        r.expected_recovery
        for r in recoveries
        if r.days_overdue > 0 and r.probability_of_collection >= 0.15
    )

    # At risk: overdue value that is unlikely to be collected.
    at_risk = sum(
        r.amount for r in recoveries if r.probability_of_collection <= 0.15
    )

    open_invoices = portfolio.open_invoices()
    if open_invoices:
        total_open = sum(i.amount for i in open_invoices)
        weighted_days = (
            sum(
                i.days_since_issued(as_of) * i.amount
                for i in open_invoices
            )
            / total_open
            if total_open > 0
            else 0.0
        )
    else:
        weighted_days = 0.0

    cash = CashPosition(
        as_of=as_of,
        outstanding=portfolio.total_outstanding(),
        overdue=overdue_total,
        expected_next_30_days=expected_30,
        at_risk=at_risk,
        weighted_days_outstanding=weighted_days,
    )

    return ReceivablesReport(
        portfolio=portfolio,
        cash=cash,
        recoveries=recoveries,
        reminders=reminders,
        overdue_by_bucket=overdue_by_bucket,
        total_recoverable=sum(r.expected_recovery for r in recoveries),
        weighted_average_days_to_pay=portfolio.weighted_average_days_to_pay(),
        on_time_rate=portfolio.on_time_rate(),
        collection_rate=portfolio.collection_rate(),
    )
