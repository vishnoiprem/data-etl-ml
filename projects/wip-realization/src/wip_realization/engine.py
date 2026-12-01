"""
engine.py -- what to invoice, and what the project is really making.

The arithmetic is straightforward. The judgement is where the mistakes
live, and there are six of them, each producing an invoice that looks
sensible and loses money.

**One. Not every hour worked is billable.** Overhead, training, sales
and the time between projects are all worked and none of them are
chargeable. Rework is worse: work that was undone and redone because
it was done wrong the first time is not something the client's money
bought. The obvious implementation converts every logged hour into an
invoice line, and an invoice that bills for the seller's own
inefficiency is not an invoice, it is a complaint waiting to happen.

**Two. A fixed-price milestone is not billed by the hour.** On a
fixed-price project the client agreed a number, and they pay it when
the milestone is earned. The hours are the seller's problem. Billing
hours on fixed-price work means the client pays for the seller's
inefficiency, which is not a thing anyone agrees to -- and the
seller who does it is the one who signs the next fixed-price
contract.

**Three. The overrun on a fixed-price project is the seller's cost.**
The hours that pushed the project past its estimate are not the
client's fault, and billing them is billing for a mistake. Work that
was genuinely out of scope is billable, but only through a change
order; billing it against the original scope is a claim that will be
disputed.

**Four. Realization is the gap between what was planned and what was
worked.** The margin on a project is not the contract value minus the
estimate. It is the value delivered minus what the work actually
cost. A project that is sixty percent done and already forty percent
over estimate still shows a healthy *booked* margin, and that is
exactly how a project loses money without anybody noticing.

**Five. Unbilled work-in-progress is an asset, and past a point it is
a loss.** Work done on a time-and-materials project that has not been
invoiced yet is money the client owes. Work done beyond the contract
on a fixed-price project is money nobody owes. Carrying it costs
money and the client does not pay for it until it is invoiced.

**Six. A timesheet over the estimate is a signal, not a number.** One
person logging sixty hours in a week is either working too much or
logging wrong, and both need a person. An engine that reports the
hours without noticing has done half the job.

Everything returned carries the numbers it was built from, so the
decision can be checked rather than trusted.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .model import (
    Agreement,
    Billability,
    BillingPolicy,
    PricingModel,
    RateCard,
    Timesheet,
    WipPolicy,
)

#: How close two money amounts have to be to count as the same.
MONEY_TOLERANCE = Decimal("0.01")


@dataclass(frozen=True)
class TaskActual:
    """One task, worked."""

    task: str
    #: The hours estimated for it.
    estimated_hours: Decimal
    #: The hours actually worked on it.
    actual_hours: Decimal
    #: The hours of that work that were billable.
    billable_hours: Decimal
    #: The hours of that work that were out of scope.
    out_of_scope_hours: Decimal
    #: The hours of that work that was rework.
    rework_hours: Decimal
    #: The hours of that work that was overhead.
    overhead_hours: Decimal
    #: What the billable work is worth at the rate card.
    billable_value: Decimal
    #: What the work actually cost, including overhead.
    actual_cost: Decimal

    @property
    def overrun_hours(self) -> Decimal:
        """The hours the task took over its estimate.

        Only the billable hours count. Overhead and rework hours
        were never going to be charged to the client, so they
        cannot be an overrun against a billable estimate -- and
        counting them makes a task that overran look like one that
        overran further than it did.
        """
        return self.billable_hours - self.estimated_hours

    @property
    def estimate_variance(self) -> Decimal:
        """The share by which the task overran its estimate.

        Negative when the task came in under.
        """
        if self.estimated_hours <= 0:
            return Decimal("0")
        return self.overrun_hours / self.estimated_hours

    @property
    def project_hours(self) -> Decimal:
        """The hours of project work on this task.

        Everything worked on the task except the overhead. The
        overhead is the business's own time; the estimate was for
        the work, not for the administration around it.
        """
        return self.actual_hours - self.overhead_hours


@dataclass(frozen=True)
class InvoiceLine:
    """One line on the invoice."""

    description: str
    hours: Decimal
    rate: Decimal
    amount: Decimal


@dataclass(frozen=True)
class WipPosition:
    """Where the project stands."""

    agreement: Agreement
    policy: WipPolicy
    billing: BillingPolicy
    #: Every task, worked.
    tasks: tuple[TaskActual, ...]
    #: The invoice lines, ready to send.
    invoice_lines: tuple[InvoiceLine, ...]
    #: What the invoice comes to.
    invoice_total: Decimal
    #: The work done on a time-and-materials project that has not
    #: been invoiced. Money the client owes once it is invoiced.
    unbilled_wip: Decimal
    #: The work done that is nobody's to invoice: beyond the
    #: contract on a fixed-price project.
    unbilled_overrun: Decimal
    #: The value delivered so far.
    earned_value: Decimal
    #: What the work has cost so far, including overhead.
    actual_cost: Decimal
    #: What the work is expected to cost in total.
    forecast_cost: Decimal
    #: The margin on the work done so far, as a share.
    realized_margin: Decimal
    #: The margin the project will make if it finishes as planned.
    forecast_margin: Decimal
    #: The margin the project was sold on.
    planned_margin: Decimal
    #: The hours still to be worked to finish the project.
    remaining_hours: Decimal
    #: Whether the project is on top of the work.
    on_track: bool
    reasons: list[str]


#: Money is rounded to the cent. A blended rate across two roles is
#: not a round number, and multiplying a repeating decimal by a
#: number of hours gives an amount of money with twenty-eight
#: significant digits. That is not money, and carrying it through a
#: share calculation compounds the error rather than rounding it.
CENT = Decimal("0.01")


def _money(amount: Decimal) -> Decimal:
    """Round an amount to the cent, away from zero.

    Rounding half away from zero is what a person doing the sum by
    hand does, and it is what an invoice has to match. Python's
    default rounding is half to even, which rounds a half cent to
    the *even* cent and makes the same computation give different
    money depending on which number happened to land on the half.
    """
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _dollars(amount: Decimal) -> str:
    """An amount of money, for a sentence.

    The sign goes inside the dollar, so a negative amount reads as
    `-$50` rather than `$-50`.
    """
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _cost_of(hours: Decimal, role: str, card: RateCard) -> Decimal:
    """What working these hours cost, with the overhead on it.

    The overhead multiplier is the *total*, not an addition to the
    direct cost. A multiplier of 1.35 means the work costs one and
    a third times what it costs directly -- the salary, the tools,
    and a third again for sales, admin, rent and the software.

    Adding the multiplier to the direct cost instead of multiplying
    by it would make every project look twice as expensive as it is,
    and every one of them look like it is losing money.
    """
    direct = hours * card.cost_for(role)
    return direct * card.overhead_multiplier


def task_actuals(
    agreement: Agreement,
    timesheets: list[Timesheet],
    card: RateCard,
) -> list[TaskActual]:
    """Work every task, against the estimate.

    The tasks in the agreement come first, so a task with no hours
    against it still shows up as zero rather than disappearing. The
    hours on a task that is not in the agreement are collected under
    their own name, because work that is not on the plan is the
    thing most likely to be missed.
    """
    by_task: dict[str, list[Timesheet]] = {}
    for sheet in timesheets:
        by_task.setdefault(sheet.task, []).append(sheet)

    names = [task.name for task in agreement.tasks]
    for name in by_task:
        if name not in names:
            names.append(name)

    results: list[TaskActual] = []
    for name in names:
        task = agreement.task(name)
        sheets = by_task.get(name, [])

        billable_hours = Decimal("0")
        out_of_scope_hours = Decimal("0")
        rework_hours = Decimal("0")
        overhead_hours = Decimal("0")
        billable_value = Decimal("0")
        actual_cost = Decimal("0")

        for sheet in sheets:
            cost = _cost_of(sheet.hours, sheet.role, card)
            actual_cost += cost

            if sheet.billability == Billability.BILLABLE:
                billable_hours += sheet.hours
                billable_value += sheet.hours * card.rate_for(sheet.role)
            elif sheet.billability == Billability.OUT_OF_SCOPE:
                out_of_scope_hours += sheet.hours
            elif sheet.billability == Billability.REWORK:
                rework_hours += sheet.hours
            else:
                overhead_hours += sheet.hours

        results.append(
            TaskActual(
                task=name,
                estimated_hours=task.estimated_hours if task else Decimal("0"),
                actual_hours=sum((sheet.hours for sheet in sheets), Decimal("0")),
                billable_hours=billable_hours,
                out_of_scope_hours=out_of_scope_hours,
                rework_hours=rework_hours,
                overhead_hours=overhead_hours,
                billable_value=billable_value,
                actual_cost=actual_cost,
            )
        )

    return results


def _fixed_price_invoice(
    agreement: Agreement,
    tasks: list[TaskActual],
) -> tuple[list[InvoiceLine], Decimal]:
    """The invoice for a fixed-price project.

    A fixed-price invoice is the milestones that have been earned.
    The hours are not on it. Billing hours on a fixed-price project is
    how a client finds out that the seller's inefficiency was their
    money.
    """
    lines: list[InvoiceLine] = []
    total = Decimal("0")

    for milestone in agreement.milestones:
        if not milestone.complete:
            continue
        amount = _money(agreement.contract_value * milestone.share_of_payment)
        lines.append(
            InvoiceLine(
                description=f"{milestone.name} (milestone complete)",
                hours=Decimal("0"),
                rate=Decimal("0"),
                amount=amount,
            )
        )
        total += amount

    return lines, _money(total)


def _time_and_materials_invoice(
    agreement: Agreement,
    tasks: list[TaskActual],
    card: RateCard,
    policy: WipPolicy,
    billing: BillingPolicy,
) -> tuple[list[InvoiceLine], Decimal, Decimal]:
    """The invoice for a time-and-materials project.

    On a time-and-materials project the client pays for the hours
    that are worked. The estimate is a planning number for the
    seller, not a limit on the invoice: capping the invoice at the
    estimate would be billing the client less than it agreed to pay
    for the work it asked for.

    So every billable hour is invoiced, including the hours past
    the estimate. Where the overrun hurts is in the *margin*, and
    that is what the realisation reports. A project that took twice
    the estimated hours is invoiced in full and shows the margin
    gone -- which is exactly what happened, and the client agreed
    to pay per hour.

    There is one exception, and it is the one the policy makes. A
    task that ran past the estimate by more than the policy allows
    was mis-estimated, and the hours past the threshold are the
    seller's own mistake. The client agreed to pay for the work it
    asked for; it did not agree to pay for the seller's bad
    estimate. Those hours are not invoiced.

    The threshold is the difference between an overrun and an
    estimate error, and the policy is where the business says where
    that line is. A tool that bills the estimate error anyway is
    laundering the seller's mistake through the invoice, and the
    margin never shows it.

    Two other things are not invoiced. Work that is not billable at
    all: overhead, and rework, which the client's money did not
    buy. And work the client asked for that the agreement did not
    cover, which is billable through a change order rather than
    against the original scope.
    """
    lines: list[InvoiceLine] = []
    total = Decimal("0")
    unbilled = Decimal("0")
    estimate_error = Decimal("0")

    for actual in tasks:
        if actual.billable_hours <= 0:
            continue

        billable_hours = actual.billable_hours
        if actual.overrun_hours > policy.estimate_error_hours:
            # The hours past the threshold were the seller's mistake.
            # The client is never going to owe for them, so they are
            # not work in progress waiting for an invoice.
            error_hours = actual.overrun_hours - policy.estimate_error_hours
            billable_hours -= error_hours
            estimate_error += _money(
                _value_of_tail(agreement, actual, card, error_hours)
            )

        if billable_hours <= 0:
            continue

        amount = _money(_value_of(agreement, actual, card, billable_hours))
        lines.append(
            InvoiceLine(
                description=actual.task,
                hours=billable_hours,
                rate=_blended_rate(actual, billable_hours),
                amount=amount,
            )
        )
        total += amount

    # Out-of-scope work is real work. It is billable when a change
    # order has been agreed, and it is unbilled otherwise -- but it
    # is unbilled *pending a change order*, not unbilled because
    # the seller estimated badly.
    for actual in tasks:
        if actual.out_of_scope_hours <= 0:
            continue
        if policy.bill_out_of_scope:
            amount = _money(
                _value_of(agreement, actual, card, actual.out_of_scope_hours)
            )
            lines.append(
                InvoiceLine(
                    description=f"{actual.task} (out of scope, change order)",
                    hours=actual.out_of_scope_hours,
                    rate=_blended_rate(actual, actual.out_of_scope_hours),
                    amount=amount,
                )
            )
            total += amount
        else:
            unbilled += _money(
                _value_of(agreement, actual, card, actual.out_of_scope_hours)
            )

    # The share of the billable work the business carries before
    # invoicing it. Carrying it costs money and the client does not
    # owe for it until it is on an invoice.
    carried = _money(total * (Decimal("1") - billing.carry_unbilled_share))
    if carried > 0:
        unbilled += carried
        total -= carried

    # Only the unbilled work-in-progress is returned. The overrun is
    # a separate thing -- it is the seller's own cost, not money the
    # client owes -- and adding the two together here would report
    # the same money twice.
    return lines, _money(total), _money(unbilled), _money(estimate_error)


def _blended_rate(actual: TaskActual, hours: Decimal) -> Decimal:
    """The rate the billable hours on a task work out at.

    One rate per task, taken over all the billable hours worked on
    it. The invoice shows one rate and one amount, which is what an
    invoice is.
    """
    if actual.billable_hours <= 0 or hours <= 0:
        return Decimal("0")
    return _money(actual.billable_value / actual.billable_hours)


def _value_of(
    agreement: Agreement,
    actual: TaskActual,
    card: RateCard,
    hours: Decimal,
) -> Decimal:
    """What some hours on a task are worth.

    The hours are taken in the order they were worked, so the value
    of the hours that fall inside the estimate is the value of the
    first hours, and the overrun is priced at the same rate.

    The rate is not rounded before it is multiplied by the hours.
    A task worked by two roles at $140 and $100 blends to
    $113.333..., and rounding that to $113.33 before multiplying by
    thirty hours charges the client ten cents less than the work
    was worth. The amount is what is rounded; the rate is only
    rounded for the invoice to show.
    """
    if actual.billable_hours <= 0:
        return Decimal("0")
    rate = actual.billable_value / actual.billable_hours
    return rate * hours


def _value_of_tail(
    agreement: Agreement,
    actual: TaskActual,
    card: RateCard,
    hours: Decimal,
) -> Decimal:
    """What the *last* hours worked on a task are worth.

    The hours that fall outside the estimate are worked last, so
    they are the tail of the task's hours rather than its head.
    """
    if actual.billable_hours <= 0:
        return Decimal("0")
    rate = actual.billable_value / actual.billable_hours
    return rate * hours


def _planned_margin(agreement: Agreement, card: RateCard) -> Decimal:
    """The margin the project was sold on.

    Each task is costed at the role the agreement plans to put on it,
    and billed at that role's rate. A task with no planned role falls
    back to the card's average on both sides.

    What the margin is measured *against* depends on how the
    project is billed, and this is the point the whole project
    turns on:

    * On a fixed-price project the client pays a number, and the
      margin is that number against the cost of the work.
    * On a time-and-materials project the client pays for hours.
      The contract value is a ceiling on the engagement, not the
      value of a defined piece of work, and dividing the estimate
      by it measures the margin on a number the client will never
      pay in full.

    Measuring the realised margin against a planned margin built
    on a different quantity makes the two incomparable: the
    realisation is a margin on value *delivered*, so the plan has
    to be a margin on value *planned*. On a time-and-materials
    project that is the estimated hours at the planned bill rate.
    """
    total_cost = Decimal("0")
    for task in agreement.tasks:
        total_cost += (
            task.estimated_hours * _plan_cost_rate(task, card) * card.overhead_multiplier
        )

    if agreement.pricing_model == PricingModel.FIXED_PRICE:
        if agreement.contract_value <= 0:
            return Decimal("0")
        return (agreement.contract_value - total_cost) / agreement.contract_value

    planned_value = Decimal("0")
    for task in agreement.tasks:
        planned_value += task.estimated_hours * _plan_bill_rate(task, card)
    if planned_value <= 0:
        return Decimal("0")
    return (planned_value - total_cost) / planned_value


def _planned_role(task: Task, card: RateCard) -> str | None:
    """The role a task is planned to be done by.

    The agreement names a role when it knows one. When it does not,
    there is no role to name and the card's average is used.
    """
    return task.planned_role or None


def _plan_cost_rate(task: Task, card: RateCard) -> Decimal:
    """What an hour of a planned task costs."""
    role = _planned_role(task, card)
    if role is None:
        return _average_rate(card, "cost")
    return card.cost_for(role)


def _plan_bill_rate(task: Task, card: RateCard) -> Decimal:
    """What an hour of a planned task bills."""
    role = _planned_role(task, card)
    if role is None:
        return _average_rate(card, "rate")
    return card.rate_for(role)


def _average_rate(card: RateCard, kind: str) -> Decimal:
    """The average rate on the card, for costing an unassigned task."""
    values = (
        list(card.cost_by_role.values())
        if kind == "cost"
        else list(card.rate_by_role.values())
    )
    if values:
        return sum(values, Decimal("0")) / len(values)
    return card.default_cost if kind == "cost" else card.default_rate


def realize(
    agreement: Agreement,
    timesheets: list[Timesheet],
    card: RateCard,
    policy: WipPolicy,
    billing: BillingPolicy | None = None,
) -> WipPosition:
    """Work out what to invoice and where the project really stands."""
    billing = billing or BillingPolicy()
    reasons: list[str] = []

    tasks = task_actuals(agreement, timesheets, card)

    if agreement.pricing_model == PricingModel.FIXED_PRICE:
        lines, total = _fixed_price_invoice(agreement, tasks)
        unbilled = Decimal("0")
        unbilled_overrun = Decimal("0")

        # On a fixed-price project the work past the estimate is the
        # seller's cost. It is not unbilled work-in-progress waiting
        # to be invoiced; it is money that was never going to be
        # there.
        total_estimated = agreement.estimated_hours
        total_worked = sum((actual.actual_hours for actual in tasks), Decimal("0"))
        if total_worked > total_estimated:
            unbilled_overrun = _value_of_overrun(tasks, card)
    else:
        lines, total, unbilled, estimate_error = _time_and_materials_invoice(
            agreement, tasks, card, policy, billing
        )
        # On a time-and-materials project the hours past the estimate
        # are billed -- the client agreed to pay per hour -- so there
        # is no unbilled money here, except for the hours that were
        # the seller's own estimate error. Those are the one kind of
        # overrun the client is never going to pay for.
        unbilled_overrun = estimate_error

    actual_cost = sum((actual.actual_cost for actual in tasks), Decimal("0"))
    total_worked = sum((actual.actual_hours for actual in tasks), Decimal("0"))

    # The value delivered so far.
    #
    # On a fixed-price project that is the milestones that have been
    # earned: the client owes the milestone, and the work behind it
    # is the seller's cost whether or not it has been invoiced.
    #
    # On a time-and-materials project it is *all* the billable work
    # done -- the work invoiced and the work still sitting on the
    # books. The client owes for both of them; the second one just
    # has not been asked for yet. Leaving the unbilled work out
    # compares the value of the work done against the cost of all
    # the work done, which makes every partly-worked project look
    # like it is losing money.
    if agreement.pricing_model == PricingModel.FIXED_PRICE:
        earned_value = total
    else:
        earned_value = sum(
            (actual.billable_value for actual in tasks), Decimal("0")
        )

    planned = _planned_margin(agreement, card)

    # The margin on the work done so far. This is the realisation,
    # and it is the number that says whether the project is making
    # what it was sold to make.
    realized_margin = Decimal("0")
    if earned_value > 0:
        realized_margin = (earned_value - actual_cost) / earned_value

    # The forecast: what the project will cost when it is finished.
    #
    # The hours still to come are worked out task by task, because
    # one task running over its estimate can hide another task that
    # has barely been started. Taking the total off the total says
    # there are no hours left as soon as the project as a whole is
    # past its estimate, and the forecast then reports a project
    # that is nowhere near finished as though it were nearly done.
    remaining_by_task = _remaining_by_task(agreement, tasks)
    remaining_hours = sum(remaining_by_task.values(), Decimal("0"))
    forecast_cost = actual_cost + _cost_of_remaining(
        agreement, tasks, card, remaining_by_task
    )

    if agreement.pricing_model == PricingModel.FIXED_PRICE:
        forecast_value = agreement.contract_value
    else:
        forecast_value = earned_value + _value_of_remaining(
            agreement, tasks, card, remaining_by_task
        )

    forecast_margin = Decimal("0")
    if forecast_value > 0:
        forecast_margin = (forecast_value - forecast_cost) / forecast_value

    on_track = forecast_margin >= policy.floor_margin

    # -- the reasons ------------------------------------------------------
    if agreement.pricing_model == PricingModel.FIXED_PRICE:
        incomplete = [
            milestone for milestone in agreement.milestones if not milestone.complete
        ]
        if incomplete:
            names = ", ".join(milestone.name for milestone in incomplete)
            reasons.append(
                f"the milestone(s) {names} are not complete, so they are not "
                "billable yet and the hours against them are the seller's cost"
            )
        if unbilled_overrun > 0:
            reasons.append(
                f"the project is {_dollars(unbilled_overrun)} over its estimate, which on a "
                "fixed-price project is the seller's cost and is not billed"
            )
    else:
        if unbilled > 0:
            reasons.append(
                f"{_dollars(unbilled)} of work-in-progress is not on an invoice, and the "
                "client does not owe for it until it is"
            )

    fixed = agreement.pricing_model == PricingModel.FIXED_PRICE

    for actual in tasks:
        if actual.overrun_hours > policy.estimate_error_hours:
            if fixed:
                reasons.append(
                    f"the task {actual.task} ran {actual.overrun_hours:.2f} hours over "
                    f"its estimate of {actual.estimated_hours:.2f}, which is more than "
                    f"the {policy.estimate_error_hours:.2f} hours that count as an "
                    "estimate error, so it needs a change order rather than an invoice"
                )
            else:
                error_hours = actual.overrun_hours - policy.estimate_error_hours
                reasons.append(
                    f"the task {actual.task} ran {actual.overrun_hours:.2f} hours over "
                    f"its estimate of {actual.estimated_hours:.2f}, which is more than "
                    f"the {policy.estimate_error_hours:.2f} hours that count as an "
                    f"estimate error, so {error_hours:.2f} hours of it are the "
                    "seller's mistake and are not on the invoice"
                )
        if actual.rework_hours > 0:
            reasons.append(
                f"{actual.rework_hours:.2f} hours on {actual.task} were rework, which "
                "the client did not ask for and is not billed"
            )
        if actual.overhead_hours > 0:
            reasons.append(
                f"{actual.overhead_hours:.2f} hours on {actual.task} were overhead, "
                "which is the business's own time and is not billed"
            )

    if realized_margin < planned:
        reasons.append(
            f"the project is making {realized_margin:.1%} so far against the "
            f"{planned:.1%} it was sold on, so "
            f"{(planned - realized_margin) * 100:.1f} points of margin have "
            "already gone"
        )

    if forecast_margin < policy.floor_margin:
        reasons.append(
            f"the forecast margin is {forecast_margin:.1%}, under the "
            f"{policy.floor_margin:.1%} floor, so this project needs a change order, "
            "a renegotiation, or a decision to stop"
        )

    # How much of the work done has not been invoiced.
    #
    # The share is taken of the *value of the work done*, not of the
    # contract value. On a time-and-materials project the contract
    # value is a ceiling on the engagement rather than the value of
    # a piece of work, and dividing by it makes the share look
    # smaller every time the project is bigger than the estimate --
    # which is exactly backwards, because the bigger the project the
    # more money is being carried.
    unbilled_share = Decimal("0")
    if earned_value > 0:
        unbilled_share = (unbilled + unbilled_overrun) / earned_value
    elif agreement.contract_value > 0:
        unbilled_share = (unbilled + unbilled_overrun) / agreement.contract_value
    if unbilled_share > policy.max_unbilled_share:
        if fixed:
            reasons.append(
                f"the work past the estimate is {unbilled_share:.1%} of the contract "
                f"value, past the {policy.max_unbilled_share:.1%} the business will "
                "carry, so the overrun is being paid for out of the seller's own "
                "margin"
            )
        else:
            reasons.append(
                f"the unbilled work is {unbilled_share:.1%} of the value of the work "
                f"done, past the {policy.max_unbilled_share:.1%} the business will "
                "carry, so the work is being done for free"
            )

    # A person who logged more hours than the period allows is either
    # working too much or logging wrong, and both need a person to
    # look at it.
    #
    # The comparison is against the whole period, not against a
    # week. A month of timesheets at forty hours a week is a
    # hundred and seventy hours and nothing is wrong with it; a
    # hundred and seventy hours against a weekly expectation would
    # flag every person on every project, and a rule that fires on
    # everything tells the seller nothing.
    period_hours = policy.weekly_hours_expected * policy.period_weeks
    for person, hours in _hours_by_person(timesheets).items():
        if hours > period_hours:
            reasons.append(
                f"{person} logged {hours:.2f} hours in the period, past the "
                f"{period_hours:.2f} hours the period allows at "
                f"{policy.weekly_hours_expected:.2f} a week, so the timesheet needs a "
                "person to look at it"
            )

    return WipPosition(
        agreement=agreement,
        policy=policy,
        billing=billing,
        tasks=tuple(tasks),
        invoice_lines=tuple(lines),
        invoice_total=total,
        unbilled_wip=unbilled,
        unbilled_overrun=unbilled_overrun,
        earned_value=earned_value,
        actual_cost=actual_cost,
        forecast_cost=forecast_cost,
        realized_margin=realized_margin,
        forecast_margin=forecast_margin,
        planned_margin=planned,
        on_track=on_track,
        remaining_hours=remaining_hours,
        reasons=reasons,
    )


def _value_of_overrun(tasks: list[TaskActual], card: RateCard) -> Decimal:
    """What the hours past the estimate on these tasks were worth."""
    total = Decimal("0")
    for actual in tasks:
        if actual.overrun_hours <= 0:
            continue
        rate = (
            _money(actual.billable_value / actual.billable_hours)
            if actual.billable_hours > 0
            else Decimal("0")
        )
        total += rate * actual.overrun_hours
    return _money(total)


def _remaining_by_task(
    agreement: Agreement,
    tasks: list[TaskActual],
) -> dict[str, Decimal]:
    """The hours still to come on each task.

    Worked out task by task. A task that is over its estimate has
    no hours left; a task that has barely been started has nearly
    all of them.

    Taking the total hours worked off the total hours estimated
    loses this: one task running twenty hours over can hide another
    task with twenty hours still to do, and the forecast then says
    the project is finished when it is not.

    Only the hours that were *project work* come off the estimate.
    Overhead -- the business's own time, worked on the task but not
    for it -- does not consume the estimate, and counting it makes a
    project look further along than it is: eight hours of overhead
    logged against a finished task would otherwise make the
    forecast say there are no hours left to do.
    """
    by_task = {actual.task: actual for actual in tasks}

    remaining: dict[str, Decimal] = {}
    for task in agreement.tasks:
        actual = by_task.get(task.name)
        worked = _project_hours(actual) if actual else Decimal("0")
        left = task.estimated_hours - worked
        remaining[task.name] = left if left > 0 else Decimal("0")

    # Hours logged against a task the agreement does not name are
    # hours that came out of the estimate somewhere. They cannot be
    # assigned back to a task, so they are carried as work still to
    # come on the project as a whole.
    logged = sum(
        (_project_hours(actual) for actual in tasks), Decimal("0")
    )
    planned = agreement.estimated_hours
    shortfall = planned - logged - sum(remaining.values(), Decimal("0"))
    if shortfall > 0:
        remaining[""] = shortfall

    return remaining


def _project_hours(actual: TaskActual) -> Decimal:
    """The hours of project work on a task.

    Everything that was worked on the task except the overhead.
    Overhead is the business's own time; rework and out-of-scope
    work are work the client asked for, or work the client will
    pay for through a change order, and both consume the estimate.
    """
    return actual.project_hours


def _value_of_remaining(
    agreement: Agreement,
    tasks: list[TaskActual],
    card: RateCard,
    remaining_by_task: dict[str, Decimal],
) -> Decimal:
    """What the remaining work is worth, if it is billed.

    The remaining hours are billed at the rate the work on that task
    has been billed at so far, and a task nobody has touched yet is
    billed at the rate the agreement plans for it.
    """
    by_task = {actual.task: actual for actual in tasks}
    plan = {task.name: task for task in agreement.tasks}

    value = Decimal("0")
    for name, hours in remaining_by_task.items():
        if hours <= 0:
            continue
        actual = by_task.get(name)
        if actual is not None and actual.billable_hours > 0:
            rate = _money(actual.billable_value / actual.billable_hours)
        elif name in plan:
            rate = _plan_bill_rate(plan[name], card)
        else:
            billed = sum(
                (a.billable_hours for a in tasks), Decimal("0")
            )
            if billed <= 0:
                continue
            rate = (
                sum((a.billable_value for a in tasks), Decimal("0")) / billed
            )
        value += rate * hours
    return value


def _cost_of_remaining(
    agreement: Agreement,
    tasks: list[TaskActual],
    card: RateCard,
    remaining_by_task: dict[str, Decimal],
) -> Decimal:
    """What the remaining work will cost when it is done.

    The remaining work is costed task by task. A task that has been
    started is costed at the rate it has actually been costing; a
    task nobody has touched yet is costed at the rate the agreement
    plans to put on it.

    Costing every remaining hour at one arbitrarily chosen role --
    whichever happened to be first on the rate card -- makes the
    forecast depend on the order of a dictionary, and makes a
    project look cheap to finish because the first role on the card
    happens to be the junior one. The forecast is the number that
    decides whether a project is still viable, so it cannot be
    allowed to depend on that.
    """
    by_task = {actual.task: actual for actual in tasks}
    plan = {task.name: task for task in agreement.tasks}

    cost = Decimal("0")
    for name, hours in remaining_by_task.items():
        if hours <= 0:
            continue
        actual = by_task.get(name)
        if actual is not None and actual.actual_hours > 0:
            rate = _money(actual.actual_cost / actual.actual_hours)
        elif name in plan:
            rate = _plan_cost_rate(plan[name], card)
        else:
            rate = _average_rate(card, "cost")
        cost += hours * rate

    return cost * card.overhead_multiplier


def _hours_by_person(timesheets: list[Timesheet]) -> dict[str, Decimal]:
    """The hours each person logged."""
    totals: dict[str, Decimal] = {}
    for sheet in timesheets:
        totals[sheet.person] = totals.get(sheet.person, Decimal("0")) + sheet.hours
    return totals
