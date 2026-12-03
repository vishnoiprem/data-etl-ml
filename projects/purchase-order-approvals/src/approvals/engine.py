"""Working out who has to approve an order, and where it is stuck.

The routing runs in three steps.

1. **The chain is worked out.** Every order goes to the budget holder
   for its department. Orders above the department limit also need
   finance. Orders above the finance limit also need the director. On
   top of that, an order from a risky supplier needs somebody senior
   however small it is, because the alternative to approving it is not
   switching supplier.

2. **Where it is** is worked out from the approvals that have already
   been given.

3. **What it is worth** is worked out. The value of the orders that are
   stuck, and the value of the ones worth chasing, kept apart.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from .model import (
    ApprovalPolicy,
    ApprovalQueue,
    ApprovalStep,
    OrderAssessment,
    PurchaseOrder,
    Supplier,
)


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"))


def _chain(order: PurchaseOrder, policy: ApprovalPolicy, supplier: Supplier | None):
    """The approvers this order needs, in the order they have to sign.

    The department budget holder is always first. Everybody else is
    added because of the size of the order or because of something
    wrong with it.
    """
    steps: list[ApprovalStep] = [
        ApprovalStep(role="budget holder")
    ]

    if order.amount > policy.department_limit:
        steps.append(ApprovalStep(role="finance"))

    if order.amount > policy.finance_limit:
        steps.append(ApprovalStep(role="director"))

    if order.amount > policy.director_limit:
        steps.append(ApprovalStep(role="board"))

    if supplier is not None and supplier.risky:
        # A supplier that has been a problem needs somebody senior to
        # look at the order. This is added last, because it is a
        # reason to be careful rather than a reason the money is big.
        if not any(step.role == "director" for step in steps):
            steps.append(ApprovalStep(role="director"))

    if supplier is not None and not supplier.approved:
        # An order for a supplier nobody has vetted needs somebody who
        # can vet them, which is not the budget holder's job.
        steps.append(ApprovalStep(role="supplier vetting"))

    return steps


def _reasons(
    order: PurchaseOrder,
    policy: ApprovalPolicy,
    supplier: Supplier | None,
) -> list[str]:
    """Why this order needs the approvers it needs."""
    reasons: list[str] = []

    if order.amount > policy.department_limit:
        reasons.append(
            f"it is {order.amount:,.2f}, over the "
            f"{policy.department_limit:,.2f} the budget holder can approve"
        )

    if order.amount > policy.finance_limit:
        reasons.append(
            f"it is over the {policy.finance_limit:,.2f} that finance can approve"
        )

    if order.amount > policy.director_limit:
        reasons.append(
            f"it is over the {policy.director_limit:,.2f} that the director "
            f"can approve"
        )

    if supplier is not None and supplier.risky:
        reasons.append(
            f"{supplier.name} has been difficult to deal with, so it needs "
            f"somebody senior"
        )

    if supplier is not None and not supplier.approved:
        reasons.append(
            f"{supplier.name} is not on the approved list, so it needs "
            f"vetting"
        )

    if order.is_split_purchase:
        reasons.append(
            "it is one of several orders for the same thing, so the "
            "spend has been split to get under the limit"
        )

    if order.is_single_quote and order.amount > policy.quote_threshold:
        reasons.append(
            f"it is over the {policy.quote_threshold:,.2f} and has been "
            f"priced from one quote only"
        )

    if order.is_rush:
        reasons.append("it has to be bought now, so it cannot wait for the normal route")

    if not reasons:
        reasons.append(
            f"it is {order.amount:,.2f}, within the "
            f"{policy.department_limit:,.2f} the budget holder can approve"
        )

    return reasons


def assess(
    order: PurchaseOrder,
    policy: ApprovalPolicy | None = None,
    as_of: date | None = None,
    supplier: Supplier | None = None,
    approvals_given: int = 0,
    rejected: bool = False,
) -> OrderAssessment:
    """Work out what has to happen to one order."""
    policy = policy or ApprovalPolicy()
    if as_of is None:
        as_of = date.today()

    chain = _chain(order, policy, supplier)

    assessment = OrderAssessment(
        order=order,
        policy=policy,
        as_of=as_of,
        chain=chain,
        reasons=_reasons(order, policy, supplier),
    )

    if rejected:
        assessment.rejected = True
        assessment.current_step = 0
        return assessment

    steps = max(0, min(approvals_given, len(chain)))
    assessment.current_step = steps
    assessment.approved = steps >= len(chain)

    return assessment


def queue(
    orders: list[PurchaseOrder],
    policy: ApprovalPolicy | None = None,
    as_of: date | None = None,
    suppliers: list[Supplier] | None = None,
    approvals_given: dict[str, int] | None = None,
    rejected: set[str] | None = None,
) -> ApprovalQueue:
    """Work out where every order in the book has got to."""
    policy = policy or ApprovalPolicy()
    if as_of is None:
        as_of = date.today()

    by_name = {s.name: s for s in (suppliers or [])}
    approvals_given = approvals_given or {}
    rejected = rejected or set()

    assessments = [
        assess(
            order,
            policy=policy,
            as_of=as_of,
            supplier=by_name.get(order.supplier),
            approvals_given=approvals_given.get(order.reference, 0),
            rejected=order.reference in rejected,
        )
        for order in orders
    ]

    return ApprovalQueue(orders=assessments, policy=policy, as_of=as_of)
