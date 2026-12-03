"""The judgement: whether to get out of a contract, and what it costs.

The rules this module follows, and the reason for each:

**Sunk money is not in any comparison.** The months already paid for
are gone whichever way the business goes. "Stay" costs the *remaining*
commitment, not the whole contract. A tool that includes the sunk money
makes staying look expensive and leaving look cheap, which is a category
error rather than an arithmetic mistake.

**The contractual notice is a floor, not a target.** The business may
serve more notice than the contract requires, to avoid paying two
suppliers at once. So there is more than one way out, and the tool shows
the options rather than picking one silently.

**A gap is worse than an overlap.** An overlap costs money. A gap means
the business is without the service.

**No number is invented.** Where the business has not said what the
replacement costs, the tool reports the half it knows and says the
comparison cannot be finished.
"""

from __future__ import annotations

from datetime import date, timedelta

from .model import (
    Alternative,
    Contract,
    ExitOption,
    ExitVerdict,
    Outcome,
    Plan,
    Policy,
    Replacement,
)

DAYS_PER_MONTH = 30.0


def months_remaining(contract: Contract, as_of: date) -> float | None:
    """The months of the term that are left **from today**.

    A contract with a fixed end has whatever is left between today and
    that end. A contract without one has no end to count down to, and the
    business has to say how long it expects to stay, so this returns
    `None` in that case.

    The count is from `as_of`, not from the start of the term. A
    contract that began in January and ends in January has twelve months
    of term but none of them left on the day the term ends, and a tool
    that counted from the start would bill the whole term again as
    "remaining".
    """
    if contract.end_date is None:
        return None
    if contract.end_date <= as_of:
        return 0.0
    return (contract.end_date - as_of).days / DAYS_PER_MONTH


def stay_cost_for(contract: Contract, months: float | None) -> float:
    """What staying costs for the rest of the term.

    Only the remaining commitment. The months already paid for are
    sunk and are not part of this number.
    """
    if months is None:
        return 0.0
    return contract.monthly_cost * months


def sunk_cost_for(contract: Contract) -> float:
    """What the contract has already cost.

    Reported so the reader can see that it is not in any comparison.
    """
    return contract.monthly_cost * contract.months_used


def penalty_for(contract: Contract) -> float:
    """The money the contract charges to terminate early.

    The penalty months plus any fixed sum. A contract with no
    termination clause has no penalty, because there is nothing to pay
    to do the impossible.
    """
    if contract.penalty_months is None:
        return 0.0
    return contract.monthly_cost * contract.penalty_months + contract.penalty_amount


def notice_for(contract: Contract, policy: Policy) -> int:
    """The notice the business must serve.

    The contract's own requirement is a floor. The business also needs
    its own exit lead time on top, or it will be serving notice it has
    no time to act on.
    """
    contractual = contract.notice_days if contract.notice_days is not None else 0
    return max(contractual, policy.exit_lead_days)


def earliest_exit_date(contract: Contract, as_of: date) -> date | None:
    """The earliest date the contract can be left, when it cannot be left
    now.

    `None` when the contract can be terminated today.
    """
    if contract.can_terminate:
        return None
    if contract.end_date is None:
        return None
    return contract.end_date


def days_to_expiry(contract: Contract, as_of: date) -> int | None:
    """The days from today until the contract ends of its own accord.

    `None` when the contract has no fixed end.

    A contract with an end date needs no notice and no penalty to be
    left: it simply runs out. This is the cheapest exit there is, and it
    is available whenever the business is willing to wait.
    """
    if contract.end_date is None:
        return None
    return max(0, (contract.end_date - as_of).days)


def _option(
    contract: Contract,
    alternative: Alternative,
    policy: Policy,
    label: str,
    notice_days: int,
    as_of: date,
) -> ExitOption:
    """One way of getting out early, and what it costs.

    A notice option keeps its own notice and its own penalty. The
    business may want to terminate early even when the contract is
    about to end on its own, and that is a real choice with a real
    cost: the penalty is only worth paying when the business needs the
    service sooner than the term ends.

    The overlap is the period during which the business is paying for
    both the old supplier and the replacement at once. It is measured
    from today, because the replacement is bought from the moment the
    business starts the move, which is now.

    The old supplier is never paid beyond the end of its term. A
    notice that runs past the end date buys the supplier nothing: the
    contract has finished, and the business is not liable for it.
    """
    months = months_remaining(contract, as_of)
    stay_cost = stay_cost_for(contract, months)

    lead = alternative.lead_time_days if alternative.lead_time_days is not None else 0

    expires_in = days_to_expiry(contract, as_of)

    exit_date = as_of + timedelta(days=notice_days)
    days_paid_for = float(notice_days)
    if expires_in is not None and expires_in < notice_days:
        # The contract ends before the notice runs out, so the old
        # supplier is not paid beyond its term. The exit date stays
        # the notice date: that is when the business's notice takes
        # effect, and the penalty is still payable because the
        # business terminated rather than let the contract finish.
        days_paid_for = float(expires_in)
    penalty = penalty_for(contract)
    overlap_days = days_paid_for - lead
    served_notice = notice_days

    months_paid_for = days_paid_for / DAYS_PER_MONTH

    old_supplier_cost = contract.monthly_cost * months_paid_for

    overlap_months = overlap_days / DAYS_PER_MONTH

    replacement_monthly = alternative.effective_monthly_cost
    replacement_cost = replacement_monthly * max(0.0, overlap_months)

    total = old_supplier_cost + replacement_cost + penalty + alternative.migration_cost

    return ExitOption(
        label=label,
        exit_date=exit_date,
        notice_days=served_notice,
        months_paid_for=months_paid_for,
        old_supplier_cost=old_supplier_cost,
        overlap_months=overlap_months,
        replacement_cost=replacement_cost,
        penalty=penalty,
        migration_cost=alternative.migration_cost,
        total_cost=total,
        stay_cost=stay_cost,
    )


def options_for(
    contract: Contract,
    alternative: Alternative,
    policy: Policy,
    as_of: date,
) -> tuple[ExitOption, ...]:
    """The ways of getting out early, cheapest first.

    There is always the contractual notice. There may also be a longer
    notice that avoids paying two suppliers at once, and that is only
    worth offering when the replacement needs longer to stand up than
    the contract's notice asks for.

    Letting the contract run out is *not* one of these options. It is
    not a way out: it is staying. The business pays the old supplier
    for the whole remaining term either way, so the run-out costs
    exactly what staying costs, and offering it as a "way out" would
    let the comparison be settled by a tie that means nothing. The
    question the reader has is whether to get out *sooner*, and only
    an early exit answers it.
    """
    contractual = contract.notice_days if contract.notice_days is not None else 0
    minimum = notice_for(contract, policy)

    options = [
        _option(contract, alternative, policy, "the contractual notice", minimum, as_of)
    ]

    lead = alternative.lead_time_days if alternative.lead_time_days is not None else 0
    if lead > minimum:
        options.append(
            _option(
                contract,
                alternative,
                policy,
                "enough notice for the replacement to be ready",
                lead,
                as_of,
            )
        )
    elif contractual > 0 and minimum > contractual:
        options.append(
            _option(
                contract,
                alternative,
                policy,
                "the business's own exit lead time",
                minimum,
                as_of,
            )
        )

    return tuple(sorted(options, key=lambda o: (o.total_cost, o.notice_days)))


def outcome_for(
    contract: Contract,
    alternative: Alternative,
    options: tuple[ExitOption, ...],
    earliest: date | None,
    as_of: date,
    policy: Policy,
) -> tuple[Outcome, str]:
    """The verdict, and why.

    The order of the tests matters.

    A contract the business cannot leave is CANNOT_LEAVE whatever the
    money says, because there is no decision to make. And this is the
    most valuable thing the tool can say: it stops somebody serving
    notice on a contract that cannot be terminated.

    A contract with no alternative costed is NOT_ENOUGH_TO_SAY. The tool
    reports the half it knows and does not guess the rest.
    """
    if earliest is not None:
        return (
            Outcome.CANNOT_LEAVE,
            f"this contract cannot be terminated before {earliest.isoformat()}",
        )

    if not alternative.knows_the_cost:
        if alternative.replacement is Replacement.NONE:
            return (
                Outcome.NOT_ENOUGH_TO_SAY,
                "no alternative has been costed, so the two ways cannot be compared",
            )
        return (
            Outcome.NOT_ENOUGH_TO_SAY,
            "what the replacement costs has not been said, so the two ways "
            "cannot be compared",
        )

    if not options:
        return (
            Outcome.NOT_ENOUGH_TO_SAY,
            "there is no way of leaving this contract to compare against staying",
        )

    best = options[0]
    difference = best.difference

    if difference > policy.material_amount:
        return (
            Outcome.STAY,
            f"staying is cheaper by {difference:.2f} over the rest of the term",
        )
    if difference < -policy.material_amount:
        return (
            Outcome.LEAVE,
            f"leaving is cheaper by {-difference:.2f} over the rest of the term",
        )
    if difference == 0:
        return (
            Outcome.STAY,
            "leaving and staying cost exactly the same",
        )
    return (
        Outcome.STAY,
        f"the two ways are within {abs(difference):.2f} of each other",
    )


def verdict_for(
    contract: Contract,
    alternative: Alternative,
    policy: Policy,
    as_of: date,
) -> ExitVerdict:
    """What the tool worked out about one contract."""
    months = months_remaining(contract, as_of)
    stay_cost = stay_cost_for(contract, months)
    sunk = sunk_cost_for(contract)
    earliest = earliest_exit_date(contract, as_of)

    if earliest is None:
        options = options_for(contract, alternative, policy, as_of)
    else:
        # A contract that cannot be terminated has no ways out. Building
        # them anyway would put a leaving cost on a contract the
        # business cannot leave, and the report would have to hide them.
        options = ()

    outcome, reason = outcome_for(
        contract, alternative, options, earliest, as_of, policy
    )

    return ExitVerdict(
        contract=contract,
        alternative=alternative,
        policy=policy,
        outcome=outcome,
        options=options,
        stay_cost=stay_cost,
        months_remaining=months if months is not None else 0.0,
        sunk_cost=sunk,
        earliest_exit_date=earliest,
        days_until_expiry=days_to_expiry(contract, as_of),
        reason=reason,
    )


def _rank_verdicts(verdicts: list[ExitVerdict]) -> tuple[ExitVerdict, ...]:
    """Rank the contracts by what is at stake.

    A contract the business cannot leave comes first, because it is the
    one that needs action soonest even though there is nothing to
    decide about it yet. Then the ones where leaving saves money.
    """
    severity = {
        Outcome.CANNOT_LEAVE: 3,
        Outcome.LEAVE: 2,
        Outcome.NOT_ENOUGH_TO_SAY: 1,
        Outcome.STAY: 0,
    }
    return tuple(
        sorted(
            verdicts,
            key=lambda v: (
                -severity[v.outcome],
                -(v.best_difference or 0.0),
                v.contract.supplier_name,
            ),
        )
    )


def plan(
    contracts: list[tuple[Contract, Alternative]],
    policy: Policy,
    as_of: date,
) -> Plan:
    """Work out what to do about every contract in the book."""
    verdicts = [verdict_for(c, a, policy, as_of) for c, a in contracts]
    return Plan(verdicts=_rank_verdicts(verdicts), policy=policy, as_of=as_of)
