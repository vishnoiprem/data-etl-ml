"""The collection plan: what to chase, in what order, and for how much.

The plan works in three steps.

1. **What is out of scope.** A debt too old to chase, a debt too
   small to be worth a call, a debt that is disputed, and a debt that
   is not yet old enough to chase are all left out, each with a
   reason. They are reported, not silently dropped, because "we are
   not chasing this" is a decision the merchant has made and should
   be able to see.

2. **What each chase is worth.** The odds of the money arriving are
   worked out from the customer's history, and the expected money is
   that share of the debt. The net value is the expected money less
   the cost of the chase.

3. **The order.** The debts are ranked by net value, so the biggest
   wins come first. Where two debts are worth the same, the one that
   is older comes first, because it is the one that has been waiting
   longest and the one most likely to be written off soon.

The order is not by value. A 5,000 debt with a 25% chance of paying
is worth 1,250; a 900 debt with a 90% chance is worth 810, and the
900 is the better chase. Ranking by the size of the debt would put
the 5,000 first, and the merchant would chase it, get nothing, and
not get to the 900.
"""

from __future__ import annotations

from datetime import date

from .model import (
    CollectionPlan,
    CollectionPolicy,
    Customer,
    CustomerSummary,
    Debt,
    DisputeStatus,
    RecoveryEstimate,
)


def _days_overdue(debt: Debt, as_of: date) -> int:
    """How many days past the due date the debt is.

    A debt that is not yet due is zero days overdue, not a negative
    number. The age of a debt is how long it has been late, and a
    debt that is not late has not been late for any time at all.
    """
    return max((as_of - debt.due_on).days, 0)


def _skip_reason(debt: Debt, as_of: date, policy: CollectionPolicy) -> str | None:
    """Why this debt is not being chased, if it is not.

    The order of the checks matters. A disputed debt is out of scope
    whatever else is true of it, because chasing a customer who has
    disputed the invoice does not make them pay it.
    """
    dispute = debt.dispute_status
    if dispute is DisputeStatus.DISPUTED:
        return "disputed"

    customer_dispute = debt.customer.dispute_status
    if customer_dispute.blocks_collection:
        return "account on dispute"

    age = _days_overdue(debt, as_of)
    if age > policy.write_off_days:
        return "too old to chase"

    if debt.amount < policy.minimum_amount:
        return "too small to chase"

    if age < policy.days_before_first_chase:
        return "not yet due to chase"

    if debt.chases_sent and debt.chases_sent >= 3:
        return "chased three times"

    return None


def estimate(
    debt: Debt,
    as_of: date,
    policy: CollectionPolicy,
    cost: float | None = None,
    invoices_covered: int = 1,
) -> RecoveryEstimate:
    """What this debt is worth collecting.

    The cost is the customer's cost to chase, spread across the
    invoices the chase covers. A customer with four invoices is one
    call, not four.
    """
    rate = policy.recovery_rate(debt)
    expected = debt.amount * rate
    if cost is None:
        cost = debt.customer.chase_cost(policy) / invoices_covered
    return RecoveryEstimate(
        debt=debt,
        recovery_rate=rate,
        expected_recovery=expected,
        cost=cost,
        net_value=expected - cost,
        invoices_covered=invoices_covered,
    )


def build_plan(
    debts: list[Debt],
    policy: CollectionPolicy | None = None,
    as_of: date | None = None,
) -> CollectionPlan:
    """Work out what to chase, in what order."""
    policy = policy or CollectionPolicy()
    if as_of is None:
        as_of = date.today()

    plan = CollectionPlan(as_of=as_of, policy=policy)

    for debt in debts:
        reason = _skip_reason(debt, as_of, policy)
        if reason is not None:
            plan.skipped.append((debt, reason))
            continue
        plan.estimates.append(estimate(debt, as_of, policy))

    # The cost of a chase is the customer's, and one chase covers
    # every invoice that customer has in the plan. The cost is spread
    # across them, because a merchant makes one call per customer and
    # not one call per invoice.
    by_customer: dict[str, list[RecoveryEstimate]] = {}
    for item in plan.estimates:
        by_customer.setdefault(item.debt.customer.name, []).append(item)

    for items in by_customer.values():
        cost = items[0].debt.customer.chase_cost(policy)
        for item in items:
            item.cost = cost / len(items)
            item.net_value = item.expected_recovery - item.cost
            item.invoices_covered = len(items)

    # The decision to chase is made about the customer, because the
    # call is about the customer. A customer is worth ringing if the
    # money expected from the call beats what the call costs. It does
    # not matter whether any one invoice would have paid for the call
    # on its own: the call is made once either way, so every invoice
    # the customer owes is raised on it.
    chased: list[RecoveryEstimate] = []
    for items in by_customer.values():
        customer = items[0].debt.customer
        expected = sum(i.expected_recovery for i in items)
        worth_it = expected > customer.chase_cost(policy)
        for item in items:
            item._chased = worth_it
            if worth_it:
                chased.append(item)
            else:
                plan.skipped.append((item.debt, "not worth the call"))

    plan.estimates = chased

    # The order is worked out once, here. A customer is ranked by the
    # money that one call is expected to bring in, and that is the
    # customer's whole expected recovery, not any one invoice's. The
    # cost has already decided whether the chase is worth making; the
    # order is about which one to make first.
    plan.calls = group_by_customer(plan, as_of)
    plan.calls.sort(
        key=lambda c: (
            -c.expected_recovery,
            -c.oldest_days_overdue(as_of),
            c.name,
        )
    )

    # The invoices follow their customer, so that the detail report
    # and the working order cannot disagree about who comes first.
    order = {name: i for i, name in enumerate(plan.customers)}
    plan.estimates.sort(
        key=lambda e: (
            order.get(e.debt.customer.name, len(order)),
            e.debt.invoice_number,
        )
    )

    return plan


def group_by_customer(
    plan: CollectionPlan, as_of: date | None = None
) -> list[CustomerSummary]:
    """Who to ring, and what each call is worth.

    A merchant chasing a customer who owes 4,200 across three invoices
    makes one call, not three, and the cost of the call is against
    the whole of what they owe. So this is grouped by customer, and
    each row is one call.

    The rows come out in the plan's order, so the list is the working
    order and not just a summary of it.
    """
    if as_of is None:
        as_of = plan.as_of

    grouped: dict[str, CustomerSummary] = {}
    for estimate_ in plan.worth_chasing:
        name = estimate_.debt.customer.name
        summary = grouped.get(name)
        if summary is None:
            summary = CustomerSummary(
                customer=estimate_.debt.customer,
                expected_recovery=0.0,
                outstanding=0.0,
                invoice_count=0,
                first=estimate_,
            )
            grouped[name] = summary

        summary.expected_recovery += estimate_.expected_recovery
        summary.outstanding += estimate_.debt.amount
        summary.invoice_count += 1
        summary.estimates.append(estimate_)
        # The cost the plan charged, which is the customer's own cost
        # or the merchant's standard one. It is carried on the
        # summary so the report cannot show a different cost from
        # the one the plan was built on.
        summary._cost = plan.chase_cost_of(estimate_.debt.customer)

    # The plan's order, not a fresh sort. The plan already decided
    # what order to ring people in, and a second list that disagrees
    # with it is a list nobody can trust. The order comes from the
    # plan's calls, which the plan built in that order.
    order = {name: i for i, name in enumerate(plan.customers)}
    rows = list(grouped.values())
    rows.sort(key=lambda c: order.get(c.name, len(order)))
    return rows
