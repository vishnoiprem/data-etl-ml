"""The judgement: what a supplier's price increase means.

The rules this module follows, and the reason for each:

**A price increase is measured against a yardstick, and there are two
different yardsticks.** The contract cap says what the buyer is
*entitled* to pay -- enforceable. The benchmark says what is *fair* --
arguable. When both exist the lower one is the reference, because
paying the benchmark when the contract says less is still an
overpayment. When neither exists the tool says it cannot say, rather
than guessing.

**The money is ranked per line, never as an average.** A notice covers a
basket, and a basket's percentages do not spread the money evenly.

**One place decides.** The deadline, the verdict and the reason are all
worked out in `verdict_for`, against the day the book is being run. A
notice cannot be judged one way by the engine and another way by the
plan that holds the engine's results.
"""

from __future__ import annotations

from datetime import date, timedelta

from .model import (
    Line,
    LineVerdict,
    Notice,
    NoticeVerdict,
    Outcome,
    Plan,
    Policy,
    Reference,
)


def reference_for(line: Line) -> tuple[Reference, float | None]:
    """The yardstick for a line, and the increase it allows.

    The contract and the benchmark are both yardsticks, and when both
    are there the *lower* one is the reference. A buyer who pays the
    benchmark when the contract caps the increase lower is still paying
    more than they agreed to, so the benchmark cannot raise the
    reference above the cap.
    """
    cap = line.contract_cap_pct
    benchmark = line.benchmark_increase_pct

    if cap is not None and benchmark is not None:
        if cap <= benchmark:
            return Reference.CONTRACT, cap
        return Reference.BENCHMARK, benchmark
    if cap is not None:
        return Reference.CONTRACT, cap
    if benchmark is not None:
        return Reference.BENCHMARK, benchmark
    return Reference.NONE, None


def price_at(line: Line, increase_pct: float) -> float:
    """What the line costs after an increase of `increase_pct`."""
    return line.current_price * (1.0 + increase_pct / 100.0)


def excess_over(line: Line, reference_pct: float) -> float:
    """The money above what a reference allows.

    Never negative: a price below the reference is not an excess, and a
    tool that reported a negative "excess" would be inviting the reader
    to subtract it from somewhere.
    """
    return max(0.0, line.current_price * (line.requested_increase_pct - reference_pct) / 100.0)


def verdict_for_line(line: Line) -> LineVerdict:
    """What the tool worked out about one line."""
    reference, reference_pct = reference_for(line)

    requested_price = price_at(line, line.requested_increase_pct)
    increase_amount = requested_price - line.current_price

    entitled_price = (
        price_at(line, line.contract_cap_pct) if line.contract_cap_pct is not None else None
    )
    fair_price = (
        price_at(line, line.benchmark_increase_pct)
        if line.benchmark_increase_pct is not None
        else None
    )

    if reference_pct is None:
        excess = None
    else:
        excess = excess_over(line, reference_pct)

    contract_excess = (
        excess_over(line, line.contract_cap_pct) if line.contract_cap_pct is not None else None
    )
    benchmark_excess = (
        excess_over(line, line.benchmark_increase_pct)
        if line.benchmark_increase_pct is not None
        else None
    )

    return LineVerdict(
        line=line,
        requested_price=requested_price,
        entitled_price=entitled_price,
        fair_price=fair_price,
        reference=reference,
        reference_pct=reference_pct,
        excess_over_reference=excess,
        excess_over_contract=contract_excess,
        excess_over_benchmark=benchmark_excess,
        increase_amount=increase_amount,
        money_at_stake=excess if excess is not None else 0.0,
    )


def _rank_lines(verdicts: list[LineVerdict]) -> tuple[LineVerdict, ...]:
    """Rank the lines by the money at stake, not by the percentage.

    A line where a small percentage is a large amount outranks a line
    where a large percentage is a small amount, because the buyer's
    counter-offer is written per line and the money is what the
    negotiation is about.
    """
    return tuple(
        sorted(
            verdicts,
            key=lambda v: (-v.money_at_stake, -v.increase_amount, v.line.line_name),
        )
    )


def notice_was_short(notice: Notice, policy: Policy) -> bool:
    """Whether the supplier gave less notice than the contract requires.

    A factual observation, not a legal conclusion: the tool does not say
    the increase is invalid, it says the notice was short and that this
    is worth asking about.
    """
    if policy.contract_min_notice_days is None:
        return False
    return notice.notice_days < policy.contract_min_notice_days


def decision_deadline_for(notice: Notice, policy: Policy) -> date:
    """The date by which the business must decide.

    The money starts on the effective date. The decision has to be made
    before that, by however long the business says it needs.

    The deadline is never before the day the notice arrived. A business
    cannot be told to decide by a date that had already passed when the
    notice landed on its desk -- if the lead time is longer than the gap
    between receipt and effect, the business is already too late and the
    tool has to say so, not hand back a date in the past.
    """
    deadline = notice.effective_date - timedelta(days=policy.decision_lead_days)
    if deadline < notice.received_date:
        deadline = notice.received_date
    return deadline


def outcome_for(
    lines: tuple[LineVerdict, ...],
    policy: Policy,
    deadline: date,
    short_notice: bool,
    as_of: date,
) -> tuple[Outcome, str]:
    """The verdict on the notice, and why.

    The order of the tests matters.

    A notice whose date for deciding has passed is TOO_LATE whatever the
    price, because the question "should we accept this" has been
    overtaken by "can we still stop it".

    A notice with no yardstick on any of its lines cannot be judged on
    the price, so it says so rather than guessing.

    A short notice is only worth raising when there is something to
    raise it against. A notice that is short *and* within the cap is
    not worth an argument about the price, but the notice itself may
    still be worth asking about -- so that is checked after the price.

    The order is: too late, no reference, then the price, then the
    notice.
    """
    total_excess = sum(v.money_at_stake for v in lines)
    capped = [v for v in lines if v.reference is Reference.CONTRACT]
    benchmarked = [v for v in lines if v.reference is Reference.BENCHMARK]
    contract_gap = sum(
        v.excess_over_contract for v in lines if v.excess_over_contract is not None
    )

    # The yardstick the money actually came from. When every line was
    # measured the same way it is simple; when the notice mixes lines
    # with a contract cap and lines with only a benchmark, the yardstick
    # named is the one that produced most of the money in dispute.
    contract_stake = sum(v.money_at_stake for v in capped)
    benchmark_stake = sum(v.money_at_stake for v in benchmarked)
    if contract_stake >= benchmark_stake:
        yardstick = "the contract"
    else:
        yardstick = "the market"

    if deadline < as_of:
        return (
            Outcome.TOO_LATE,
            "the date for deciding has passed, so this can no longer be prevented",
        )

    if not capped and not benchmarked:
        return (
            Outcome.NO_REFERENCE,
            "nothing was said about what this is worth, so there is no way to say "
            "whether the increase is fair",
        )

    if total_excess <= 0:
        if short_notice:
            return (
                Outcome.CHALLENGE,
                "the ask is within what the contract says, but the notice was shorter "
                "than the contract requires, which is worth asking about",
            )
        return (
            Outcome.ACCEPT,
            f"the ask is at or below what {yardstick} says, so there is nothing to argue about",
        )

    if short_notice:
        if contract_gap > 0:
            return (
                Outcome.CHALLENGE,
                "the ask is above what the contract says, and the notice was "
                "shorter than the contract requires",
            )
        return (
            Outcome.CHALLENGE,
            "the ask is above what the market says, and the notice was shorter than "
            "the contract requires",
        )

    if total_excess < policy.material_amount:
        return (
            Outcome.ACCEPT,
            f"the ask is above what {yardstick} says, but only by "
            f"{total_excess:.2f}, which is not worth the effort of arguing about",
        )

    return (
        Outcome.PUSH,
        f"the ask is above what {yardstick} says, by {total_excess:.2f}",
    )


def verdict_for(notice: Notice, policy: Policy, as_of: date) -> NoticeVerdict:
    """What the tool worked out about one supplier's notice.

    This is the only place the verdict is decided. The plan holds the
    results; it does not decide anything.
    """
    line_verdicts = [verdict_for_line(line) for line in notice.lines]
    ranked = _rank_lines(line_verdicts)

    short_notice = notice_was_short(notice, policy)
    deadline = decision_deadline_for(notice, policy)

    total_increase = sum(v.increase_amount for v in ranked)

    enforceable = (
        sum(v.excess_over_contract for v in ranked if v.excess_over_contract is not None)
        if any(v.excess_over_contract is not None for v in ranked)
        else None
    )
    arguable = (
        sum(v.excess_over_benchmark for v in ranked if v.excess_over_benchmark is not None)
        if any(v.excess_over_benchmark is not None for v in ranked)
        else None
    )
    disputed = sum(v.money_at_stake for v in ranked)

    outcome, reason = outcome_for(ranked, policy, deadline, short_notice, as_of)

    return NoticeVerdict(
        notice=notice,
        outcome=outcome,
        lines=ranked,
        increase_amount=total_increase,
        enforceable_excess=enforceable,
        arguable_excess=arguable,
        disputed_excess=disputed,
        decision_deadline=None if outcome is Outcome.TOO_LATE else deadline,
        notice_was_short=short_notice,
        overspend_vs_budget=notice.overspend_vs_budget,
        reason=reason,
    )


def _rank_verdicts(verdicts: list[NoticeVerdict]) -> tuple[NoticeVerdict, ...]:
    """Rank the notices by what is at stake, most first.

    A notice that has been served badly is worth more than one that is
    merely expensive, because the notice argument is the stronger one
    and because it may still be open when the price argument is not.
    """
    severity = {
        Outcome.CHALLENGE: 3,
        Outcome.PUSH: 2,
        Outcome.TOO_LATE: 1,
        Outcome.NO_REFERENCE: 0,
        Outcome.ACCEPT: 0,
    }
    return tuple(
        sorted(
            verdicts,
            key=lambda v: (
                -severity[v.outcome],
                -(v.enforceable_excess or 0.0),
                -(v.arguable_excess or 0.0),
                v.notice.supplier_name,
            ),
        )
    )


def plan(notices: list[Notice], policy: Policy, as_of: date) -> Plan:
    """Work out what to do about every notice in the book."""
    verdicts = [verdict_for(notice, policy, as_of) for notice in notices]
    return Plan(verdicts=_rank_verdicts(verdicts), policy=policy, as_of=as_of)
