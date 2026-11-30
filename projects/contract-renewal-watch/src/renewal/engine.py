"""Working out what has to be decided, by when, and what it is worth.

The assessment runs in four steps.

1. **The deadline is worked out.** The notice has to be given before
   the renewal, and how long before is the notice period. If the
   deadline has already passed, the contract has renewed itself and
   the only thing left to do is to ask for the next one to be
   shorter.

2. **What happens if nothing is done** is worked out. The supplier's
   increase at renewal, applied to the current cost. This is the
   number the whole exercise is about, because it is the number that
   gets paid without anybody deciding to pay it.

3. **What the buyer should be arguing for** is worked out. The market
   price for the same service, and where there is no market price the
   increase the market would have given.

4. **What to do** is worked out from those three: the deadline, the
   money, and whether the contract can be left in time.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from .model import (
    Contract,
    RenewalAssessment,
    RenewalPolicy,
    RenewalWatch,
    Urgency,
)


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"))


def _days(count: int) -> str:
    """A number of days, with the right plural on it."""
    return "1 day" if count == 1 else f"{count} days"


def _urgency(contract: Contract, policy: RenewalPolicy, as_of: date) -> Urgency:
    """When the decision has to be made.

    The deadline is the renewal date less the notice period. If the
    contract has no notice period at all, the deadline is the
    renewal date itself, because on the day it renews is the day it
    has been renewed.
    """
    deadline = contract.renews_on - timedelta(days=contract.notice_days)
    target = contract.renews_on - timedelta(days=policy.target_decision_days)
    days = (deadline - as_of).days
    return Urgency(
        notice_deadline=deadline,
        days_to_deadline=days,
        overdue=days < 0,
        target_date=target,
    )


def assess(
    contract: Contract,
    policy: RenewalPolicy | None = None,
    as_of: date | None = None,
) -> RenewalAssessment:
    """Work out what has to be done about one contract."""
    policy = policy or RenewalPolicy()
    if as_of is None:
        as_of = date.today()

    urgency = _urgency(contract, policy, as_of)

    # --- what happens if nothing is done ------------------------------
    increase = contract.expected_increase
    renewal_cost = _money(contract.current_annual_cost * (Decimal("1") + increase))

    assessment = RenewalAssessment(
        contract=contract,
        policy=policy,
        urgency=urgency,
        renewal_cost=renewal_cost,
        increase=increase,
    )

    # --- what the buyer should be arguing for ------------------------
    if contract.market_price is not None:
        target_cost = _money(contract.market_price)
        assessment.market_gap = _money(renewal_cost - contract.market_price)
    else:
        # There is no market price to argue against, so the argument
        # is against the increase itself, at the rate the market
        # would have given.
        target_cost = _money(
            contract.current_annual_cost * (Decimal("1") + policy.acceptable_over_market)
        )
        # The target is what the buyer should be arguing for, and it
        # is never worse than what the supplier has already offered.
        # A target above the renewal price is not a target, it is a
        # worse deal dressed up as a position to negotiate from.
        target_cost = min(target_cost, renewal_cost)
    assessment.target_cost = target_cost

    assessment.reasons = _reasons(assessment)
    assessment.action = _action(assessment)
    return assessment


def _reasons(assessment: RenewalAssessment) -> list[str]:
    """Why this contract is what it is."""
    contract = assessment.contract
    policy = assessment.policy
    reasons: list[str] = []

    if assessment.urgency.overdue:
        reasons.append(
            f"the notice deadline passed on "
            f"{assessment.urgency.notice_deadline:%d %b %Y}, "
            f"{_days(assessment.urgency.days_late)} ago, so the price is "
            f"already committed"
        )
    elif assessment.urgency.days_to_deadline <= 30:
        reasons.append(
            f"the notice deadline is "
            f"{_days(assessment.urgency.days_to_deadline)} away, on "
            f"{assessment.urgency.notice_deadline:%d %b %Y}"
        )

    if assessment.annual_increase > 0:
        reasons.append(
            f"it renews at {assessment.increase * 100:.1f}% more, which is "
            f"{assessment.annual_increase:,.2f} a year"
        )

    if assessment.market_gap > 0:
        reasons.append(
            f"which is {assessment.market_gap:,.2f} above the market price "
            f"of {contract.market_price:,.2f}"
        )

    if contract.switching_days and contract.switching_days > assessment.urgency.days_to_deadline:
        days_left = max(assessment.urgency.days_to_deadline, 0)
        if days_left == 0:
            reasons.append(
                f"it takes {_days(contract.switching_days)} to move to another "
                f"supplier and there is no time left to do it in"
            )
        else:
            reasons.append(
                f"it takes {_days(contract.switching_days)} to move to another "
                f"supplier and there are only {_days(days_left)} to do it in"
            )

    if not contract.can_exit:
        reasons.append("the contract cannot be left at the end of the term")

    if contract.exit_cost > 0:
        reasons.append(f"leaving it would cost {contract.exit_cost:,.2f}")

    if not assessment.is_actionable:
        reasons.append(
            f"it is below the {policy.minimum_value:,.2f} worth spending time on"
        )

    if not reasons:
        reasons.append("nothing to raise")

    return reasons


def _action(assessment: RenewalAssessment) -> str:
    """What to do about this contract.

    The order matters. A contract that cannot be left is a contract
    to be renegotiated, whatever else is true of it, and a contract
    whose notice window has closed is one whose price is already
    committed. The money decides how much effort goes into it.
    """
    contract = assessment.contract
    urgency = assessment.urgency

    if urgency.overdue:
        # The notice window has closed. The contract has not renewed
        # yet, but the price is committed and the only thing left is
        # to make the next term cheaper.
        return "price committed"

    if not contract.can_exit:
        return "renegotiate"

    # The contract renews before a replacement could be put in place,
    # so the choice is not really available and the only thing to do
    # is to negotiate the price.
    if contract.switching_days and contract.switching_days > urgency.days_to_deadline:
        return "renegotiate"

    if not assessment.is_actionable:
        return "note"

    if assessment.market_gap > 0:
        return "renegotiate"

    if assessment.increase > policy_acceptable(assessment):
        return "renegotiate"

    if urgency.days_to_deadline <= 30:
        return "decide now"

    return "monitor"


def policy_acceptable(assessment: RenewalAssessment) -> Decimal:
    """The increase the buyer will accept without arguing."""
    return assessment.policy.acceptable_over_market


def watch(
    contracts: list[Contract],
    policy: RenewalPolicy | None = None,
    as_of: date | None = None,
) -> RenewalWatch:
    """Assess every contract in the book."""
    policy = policy or RenewalPolicy()
    if as_of is None:
        as_of = date.today()

    assessments = [assess(c, policy, as_of) for c in contracts]
    return RenewalWatch(contracts=assessments, policy=policy, as_of=as_of)
