"""The engine: which rung, and whether to climb at all.

The judgement has two parts, and the second one matters more than
the first.

**Which rung.** The odds of an invoice being paid fall with every
step that has already been sent, and with every time the customer
has been late before. A step adds to what is left. The business is
then left with a choice: is the next step worth what it costs?

**Whether to climb at all.** This is the part that gets left out. A
step that costs 40 and brings back 35 is money burnt, and a ladder
that only goes upwards will spend it anyway. The engine works out
each step's return, and when a step stops paying for itself it says
so and stops.

The two questions are not the same. "Which rung should I try next?"
has an answer for every invoice. "Should I try anything?" does not,
and the answer is often no.

The expected recovery is worked out the honest way, which is the
difference between the odds after the step and the odds before it:

    the money a step brings back
        = the amount owed  x  (odds after the step - odds before it)

The difference, not the total. The odds before the step were already
going to bring some money in, and crediting the step with all of it
would make every step look better than it is.

A step's lift is a share of the odds that were **left**, not an
absolute addition to them:

    the odds after the step
        = the odds before  +  the lift  x  (1 - the odds before)

So a step that lifts by 30% when the odds were 55% takes them to
68.5%, not to 85%. This is what gives the ladder its diminishing
returns. The first rung is worth the most, because there is the most
left for it to take, and the last rung is worth the least, because
there is hardly anything left to take.
"""

from __future__ import annotations

from .model import (
    EscalationPlan,
    Invoice,
    LadderStep,
    Outcome,
    Policy,
    StepKind,
    StepOutcome,
)

#: Minutes in an hour, for pricing a step's time.
MINUTES_IN_HOUR = 60.0


def _pay_off_rate(invoice: Invoice, policy: Policy) -> float:
    """The odds of the invoice being paid with nothing more done.

    The customer's history is worth knowing: a customer who has been
    late three times is not the same proposition as one who has never
    paid late, and each late payment takes a slice off the odds.

    So does the chasing. Every step already sent lowers the chance
    the customer will pay, because a customer who has been chased
    three times without paying is not going to pay because of the
    fourth.
    """
    rate = policy.base_pay_off_rate
    rate -= invoice.late_history * policy.history_penalty
    rate -= invoice.steps_sent * policy.step_fatigue
    return max(0.0, min(1.0, rate))


def _step_cost(step: LadderStep, policy: Policy) -> tuple[float, float]:
    """What a step costs, in money and in minutes.

    A step that a person does costs its money **and** the time it
    takes. The time is priced at the collector's hourly rate, because
    an hour spent on one invoice is an hour not spent on another.
    """
    money = step.cost
    money += (step.minutes / MINUTES_IN_HOUR) * policy.hourly_cost
    return money, step.minutes


def _steps_to_try(invoice: Invoice, policy: Policy) -> list[LadderStep]:
    """The steps that are still on the table for this invoice.

    The steps already sent are gone. So are the steps that are not
    usable, and — once the account has been referred — so is
    everything after the referral.
    """
    if invoice.referred:
        return []
    return [step for step in policy.steps[invoice.steps_sent:] if step.usable]


def plan_for(invoice: Invoice, policy: Policy) -> EscalationPlan:
    """Work out what to do about one invoice.

    Every invoice gets a plan, and every plan says what to do and
    why. There is no third state where the tool works out the odds
    and then says nothing.
    """
    plan = EscalationPlan(invoice=invoice)

    if invoice.paid:
        plan.outcome = Outcome.SETTLED
        plan.outstanding = 0.0
        plan.reason = "The invoice has been paid. There is nothing to chase."
        return plan

    if invoice.referred:
        plan.outcome = Outcome.REFERRED
        # The account is somebody else's problem now, but the money is
        # not paid, so it is still at risk -- just not this team's risk.
        plan.outstanding = invoice.amount
        plan.reason = (
            "The account has been handed to a collector, so the dunning "
            "ladder has run out of rungs."
        )
        return plan

    if invoice.amount < policy.min_amount_to_chase:
        plan.outcome = Outcome.WRITE_OFF
        # Written off means the money is not coming, so all of it is
        # still at risk and none of it is coming in.
        plan.outstanding = invoice.amount
        plan.reason = (
            f"The invoice is {invoice.amount:,.2f}, which is below the "
            f"{policy.min_amount_to_chase:,.2f} threshold, so chasing it "
            "costs more than it brings back."
        )
        return plan

    rate = _pay_off_rate(invoice, policy)
    plan.starting_pay_off_rate = rate
    plan.pay_off_rate = rate

    money_spent = 0.0
    minutes_spent = 0.0

    for step in _steps_to_try(invoice, policy):
        cost, minutes = _step_cost(step, policy)

        # What the step brings back is the money that comes in
        # *because of the step*. The odds before it were already
        # going to bring something in, and that something is not the
        # step's doing.
        #
        # The lift is a share of the odds that were **left**, not an
        # absolute addition to the odds. A step that lifts by 30% when
        # the odds were 55% takes them to 55% + 30% of the remaining
        # 45%, which is 68.5% -- not to 85%. This is what gives the
        # ladder its diminishing returns: the first rung is worth the
        # most because there is the most left for it to take.
        after = min(1.0, rate + step.lift * (1.0 - rate))
        gained = invoice.amount * (after - rate)
        recovery = gained - cost

        # The limits are checked before the money, because a limit is
        # the business saying no and the money is only a calculation.
        # A step that breaks both limits is reported against the limit
        # that binds first -- the money, which is the scarcer of the two
        # in most businesses.
        over_money = money_spent + cost > policy.max_spend_per_invoice
        over_time = minutes_spent + minutes > policy.max_minutes_per_invoice

        worth = recovery > 0 and not over_money and not over_time
        if over_money:
            reason = (
                f"Chasing this invoice has already cost "
                f"{money_spent:,.2f}, and this step would take it over the "
                f"{policy.max_spend_per_invoice:,.2f} limit."
            )
        elif over_time:
            reason = (
                f"Chasing this invoice has already taken {minutes_spent:.0f} "
                f"minutes, and this step would take it over the "
                f"{policy.max_minutes_per_invoice:.0f} minute limit."
            )
        elif recovery <= 0:
            reason = (
                f"The step brings back {gained:,.2f} and costs "
                f"{cost:,.2f}, so it loses "
                f"{-recovery:,.2f}."
            )
        else:
            reason = (
                f"The step brings back {gained:,.2f} and costs "
                f"{cost:,.2f}, so it is worth {recovery:,.2f}."
            )

        outcome = StepOutcome(
            step=step,
            pay_off_rate=after,
            cost=cost,
            minutes=minutes,
            expected_recovery=gained,
            worth_taking=worth,
            reason=reason,
        )

        if not worth:
            # This step is the first one that does not pay for itself,
            # so it is the one the plan stops at. It is **not** a step
            # the plan takes, and it is not a step the plan is
            # recommending -- it is the step that ends the ladder for
            # this invoice.
            #
            # It is kept on the plan so the report can say *why* the
            # ladder stopped, which is the most useful thing in the
            # whole output.
            plan.steps.append(outcome)
            break

        plan.steps.append(outcome)
        money_spent += cost
        minutes_spent += minutes
        rate = after

    # The money the dunning is responsible for: what the steps
    # actually brought back, added up. It is not the money the invoice
    # is worth -- the odds before the first step were already going to
    # bring some in, and that is not the dunning's doing.
    #
    # The step that ended the ladder is not counted, because it is not
    # going to be taken.
    taken = [step for step in plan.steps if step.worth_taking]
    plan.expected_recovery = sum(step.expected_recovery for step in taken)
    plan.cost = money_spent
    plan.minutes = minutes_spent

    if not taken:
        plan.outcome = Outcome.WRITE_OFF
        # Nothing is coming in, so the whole invoice is still at risk.
        plan.outstanding = invoice.amount
        if plan.steps:
            plan.reason = plan.steps[0].reason
        else:
            # There was no step to try. Either the ladder has already
            # been climbed to the top, or the odds are so poor that
            # even the first rung cannot move them.
            plan.reason = (
                "There is no step left on the ladder that is worth taking, "
                "so this invoice is not worth any more chasing."
            )
        return plan

    # The step to take next is the last one worth taking. It is not
    # the step that ended the ladder.
    plan.next_step = taken[-1]
    plan.pay_off_rate = rate
    # The money still at risk once the plan has been carried out. This
    # is a sum of money, not a probability: the share of the invoice
    # that is still owed is one minus the chance of it being paid in
    # full.
    plan.outstanding = invoice.amount * (1.0 - rate)
    plan.outcome = Outcome.ESCALATE
    plan.reason = (
        f"Take the '{taken[-1].step.name}' step. "
        f"{taken[-1].reason}"
    )
    if len(plan.steps) > len(taken):
        plan.reason += (
            f" The step after it is not worth taking: "
            f"{plan.steps[-1].reason}"
        )

    return plan


def expected_recovery(invoice: Invoice, policy: Policy) -> float:
    """What the whole ladder would bring in, if every rung were tried.

    This is the money that comes in **because of the dunning**, over
    the whole ladder, and it is not the same as the money that comes
    in at all. The odds before the first step were already going to
    bring something in, and crediting the dunning with all of it
    would make the dunning look better than it is.

    It is also not the same as what the plan brings in. The plan
    stops when a step stops paying for itself, and on most invoices
    that is well before the bottom of the ladder. This function is the
    ceiling; `plan_for` is what actually happens.
    """
    rate = _pay_off_rate(invoice, policy)
    starting = rate
    for step in _steps_to_try(invoice, policy):
        rate = min(1.0, rate + step.lift * (1.0 - rate))
    return max(0.0, invoice.amount * (rate - starting))


def _referral_recovery(invoice: Invoice, policy: Policy) -> float:
    """What a referred account brings back.

    A referral is not free and it is not certain. The business keeps
    a share of what the collector recovers, and the collector recovers
    a share of the invoice.
    """
    return invoice.amount * policy.referral_recovery_rate


def should_refer(invoice: Invoice, policy: Policy) -> bool:
    """Whether the account should be handed to a collector.

    The age of the invoice decides it. The worth of it decides
    whether it is worth the fee the collector charges, and the
    recovery rate decides how much comes back.
    """
    if invoice.paid or invoice.referred:
        return False
    if invoice.days_overdue < policy.refer_after_days:
        return False
    if invoice.amount < policy.min_amount_to_chase:
        return False
    return _referral_recovery(invoice, policy) > 0


def plan_portfolio(
    invoices: list[Invoice], policy: Policy
) -> list[EscalationPlan]:
    """A plan for every invoice.

    The order is by the money expected to come in, most first, so the
    best use of the collector's day is at the top.
    """
    plans = [plan_for(invoice, policy) for invoice in invoices]
    plans.sort(key=lambda p: p.expected_recovery, reverse=True)
    return plans


def portfolio_summary(plans: list[EscalationPlan]) -> dict:
    """The headline numbers for a book of invoices.

    The expected recovery is the money the dunning brings in, not the
    money that comes in at all. The two are different numbers and
    conflating them is how a collections team ends up believing its
    dunning is worth more than it is.
    """
    total_billed = sum(plan.invoice.amount for plan in plans)
    total_recovered = sum(plan.expected_recovery for plan in plans)
    total_cost = sum(plan.cost for plan in plans)
    total_minutes = sum(plan.minutes for plan in plans)
    escalating = [p for p in plans if p.outcome is Outcome.ESCALATE]
    writing_off = [p for p in plans if p.outcome is Outcome.WRITE_OFF]
    return {
        "invoices": len(plans),
        "total_billed": total_billed,
        "total_recovered": total_recovered,
        "total_cost": total_cost,
        "total_minutes": total_minutes,
        "net_recovery": total_recovered - total_cost,
        "escalating": len(escalating),
        "writing_off": len(writing_off),
    }
