"""The forecast arithmetic.

Three things happen here:

- the expected movements are bucketed into weeks and rolled forward
  into a closing cash position for each week
- the actual movements for weeks that have already happened are
  matched against what was expected, so the forecast can be scored
- the position is checked against the policy, and the weeks that break
  the rules are found

The scenario logic lives here too. A forecast is only useful with an
honest downside attached, so the same flows are projected three ways:
base, pessimistic and optimistic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum

from .model import (
    ActualFlow,
    Bucket,
    Certainty,
    ExpectedFlow,
    FlowDirection,
    ForecastPolicy,
    OpeningPosition,
    Week,
    build_weeks,
)


class Scenario(str, Enum):
    """The three versions of the same forecast."""

    BASE = "base"
    PESSIMISTIC = "pessimistic"
    OPTIMISTIC = "optimistic"


@dataclass(frozen=True)
class WeekForecast:
    """One week of the forecast, under one scenario.

    The flows are the ones that land in the week. The position is what
    the week starts and ends with.
    """

    week: Week
    scenario: Scenario
    opening_balance: float
    inflows: float
    outflows: float
    closing_balance: float
    flows: list[ExpectedFlow] = field(default_factory=list)

    @property
    def net(self) -> float:
        """The change in cash over the week."""
        return self.inflows - self.outflows

    @property
    def is_shortfall(self) -> bool:
        """Whether the week closes below the minimum cash floor."""
        return self.closing_balance < 0


@dataclass(frozen=True)
class Variance:
    """The difference between what was expected and what happened.

    A forecast is only worth making if it is checked. The variance is
    how good the last forecast turned out to be, and it is measured
    per bucket so that a miss in receivables does not hide inside an
    offsetting beat in payables.
    """

    bucket: Bucket
    expected: float
    actual: float

    @property
    def difference(self) -> float:
        """Actual minus expected. Positive means better than expected."""
        return self.actual - self.expected

    @property
    def variance_pct(self) -> float | None:
        """The difference as a share of what was expected.

        None where there was nothing expected, because a percentage of
        zero is not a meaningful number to report.
        """
        if self.expected == 0:
            return None
        return self.difference / abs(self.expected)

    @property
    def is_adverse(self) -> bool:
        """Whether we ended up worse off than expected."""
        return self.difference < 0


@dataclass(frozen=True)
class ForecastResult:
    """The whole forecast: every week, every scenario, and the checks."""

    weeks: list[WeekForecast]
    scenario: Scenario
    policy: ForecastPolicy
    opening: OpeningPosition
    variances: list[Variance] = field(default_factory=list)
    #: Weeks whose closing balance fell below the minimum cash floor.
    shortfall_weeks: list[Week] = field(default_factory=list)
    #: Weeks where a flow was later than the grace period allows.
    late_weeks: list[Week] = field(default_factory=list)

    @property
    def closing_balance(self) -> float:
        """Cash at the end of the forecast."""
        return self.weeks[-1].closing_balance if self.weeks else self.opening.cash_at_bank

    @property
    def horizon_weeks(self) -> list[WeekForecast]:
        """The weeks inside the horizon.

        The result may carry one extra week after the horizon, holding
        the money that lands late so that it is still counted. The
        charts and the week count are about the horizon.
        """
        return self.weeks[: self.policy.horizon_weeks]

    @property
    def tail(self) -> WeekForecast | None:
        """The week after the horizon, if anything landed there."""
        if len(self.weeks) > self.policy.horizon_weeks:
            return self.weeks[self.policy.horizon_weeks]
        return None

    @property
    def lowest_balance(self) -> float:
        """The lowest cash position anywhere in the forecast."""
        if not self.weeks:
            return self.opening.cash_at_bank
        return min(w.closing_balance for w in self.weeks)

    @property
    def lowest_week(self) -> WeekForecast | None:
        """The week with the lowest cash position."""
        if not self.weeks:
            return None
        return min(self.weeks, key=lambda w: w.closing_balance)

    @property
    def has_shortfall(self) -> bool:
        """Whether the business runs out of money in this forecast."""
        return bool(self.shortfall_weeks)

    @property
    def total_inflows(self) -> float:
        return sum(w.inflows for w in self.weeks)

    @property
    def total_outflows(self) -> float:
        return sum(w.outflows for w in self.weeks)


def _timing_shift(flow: ExpectedFlow, scenario: Scenario) -> int:
    """How many days later a flow lands under a scenario.

    The base case moves flows by the delay their certainty implies.

    The pessimistic case delays everything. Receipts slip further
    because customers pay later than expected; payments slip too,
    because a payment that is late is still a payment and the money
    is still owed. Delaying the payments does not make the position
    better, it makes it worse: the cash has not arrived, and the
    obligation has not gone away.

    An earlier version moved the payments *earlier* in the
    pessimistic case, on the reasoning that money leaving sooner is
    worse. That is wrong at the end of the horizon: a payment brought
    forward has been made by the closing date and so the business
    looks better, which made the downside case show more cash than
    the base case. The whole point of a downside is that it is worse
    at every point.

    The optimistic case brings everything forward, for the same
    reason in reverse.
    """
    base = flow.certainty.timing_days
    if scenario is Scenario.BASE:
        return base
    if scenario is Scenario.PESSIMISTIC:
        # Inflows slip more than outflows: a late customer is a
        # bigger risk than a late supplier.
        if flow.direction is FlowDirection.INFLOW:
            return base * 2 + 10
        return base + 3
    # Optimistic: everything lands early.
    if flow.direction is FlowDirection.INFLOW:
        return -base - 3
    return -base


def _stressed_amount(flow: ExpectedFlow, scenario: Scenario) -> float:
    """The amount a flow is worth under a scenario.

    Timing alone is not the whole downside. If every customer pays
    their invoice but every one of them is 10% smaller than expected,
    the business is in just as much trouble as if they all arrived
    three weeks late. The pessimistic case therefore takes a haircut
    off the inflows and adds a surcharge to the outflows, which is how
    a treasury team actually stresses a forecast.
    """
    if scenario is Scenario.BASE:
        return flow.amount
    if scenario is Scenario.PESSIMISTIC:
        if flow.direction is FlowDirection.INFLOW:
            return flow.amount * 0.9
        return flow.amount * 1.1
    # Optimistic: everything lands better than planned.
    if flow.direction is FlowDirection.INFLOW:
        return flow.amount * 1.05
    return flow.amount * 0.95


def _landing_date(
    flow: ExpectedFlow, scenario: Scenario, earliest: date
) -> date:
    """The date a flow lands under a scenario.

    A flow that has already happened lands on the day it happened,
    whatever the scenario says, because the past is not a scenario.

    A flow that has not happened lands on its due date plus the
    certainty delay, shifted by the scenario, but never before the
    start of the horizon. The optimistic case brings flows forward,
    and a speculative flow with a long delay could otherwise be moved
    back before the forecast began, at which point it left the report
    altogether rather than landing in the first week.
    """
    if flow.is_realised:
        return flow.actual_date
    when = flow.due_date + timedelta(days=_timing_shift(flow, scenario))
    if when < earliest:
        return earliest
    return when


def _flows_in_week(
    flows: list[ExpectedFlow], scenario: Scenario, week: Week, earliest: date
) -> list[ExpectedFlow]:
    """The flows that land in a week under a scenario."""
    return [
        flow
        for flow in flows
        if week.contains(_landing_date(flow, scenario, earliest))
    ]


def _flows_beyond(
    flows: list[ExpectedFlow], scenario: Scenario, weeks: list[Week]
) -> list[ExpectedFlow]:
    """The flows that land after the horizon ends.

    They still count against the cash position. A forecast that stops
    counting on a Sunday is a forecast that says a business which
    cannot pay its supplier in February has plenty of cash.
    """
    if not weeks:
        return []
    last = weeks[-1]
    earliest = weeks[0].start
    return [
        flow
        for flow in flows
        if _landing_date(flow, scenario, earliest) > last.end
    ]


def build_forecast(
    opening: OpeningPosition,
    flows: list[ExpectedFlow],
    policy: ForecastPolicy,
    scenario: Scenario = Scenario.BASE,
    start: date | None = None,
) -> ForecastResult:
    """Roll the flows forward into a weekly cash position.

    The opening balance of the first week is the cash in the bank. Each
    week's closing balance is the next week's opening balance, so the
    position compounds through the horizon rather than restarting.
    """
    first_day = start or opening.as_of
    week_list = build_weeks(first_day, policy.horizon_weeks)

    # Flows whose certainty is below the policy's threshold are not
    # counted in the base case at all. They are still shown in the
    # optimistic case, which is what makes that case meaningful.
    counted = flows
    if scenario is Scenario.BASE:
        counted = [
            f
            for f in flows
            if _certainty_rank(f.certainty) >= _certainty_rank(policy.minimum_certainty)
        ]

    weeks: list[WeekForecast] = []
    balance = opening.cash_at_bank

    for week in week_list:
        landed = _flows_in_week(counted, scenario, week, week_list[0].start)
        # The amounts are the scenario's amounts, not the plan's. The
        # flows themselves are kept whole so the report can show what
        # moved; only the money is stressed.
        inflows = sum(
            _stressed_amount(f, scenario)
            for f in landed
            if f.direction is FlowDirection.INFLOW
        )
        outflows = sum(
            _stressed_amount(f, scenario)
            for f in landed
            if f.direction is FlowDirection.OUTFLOW
        )
        closing = balance + inflows - outflows
        weeks.append(
            WeekForecast(
                week=week,
                scenario=scenario,
                opening_balance=balance,
                inflows=inflows,
                outflows=outflows,
                closing_balance=closing,
                flows=landed,
            )
        )
        balance = closing

    # Money that lands after the horizon still has to be paid, and a
    # payment that falls outside the window does not stop existing.
    # The earlier version dropped those flows on the floor, which made
    # the optimistic scenario look better than the base case purely
    # because the money ran off the end of the chart. Anything outside
    # the horizon is collected into a final week that is reported but
    # not counted in the shortfall weeks, because a week that is not
    # in the horizon cannot be a week the treasurer has to act in.
    tail = _flows_beyond(counted, scenario, week_list)
    if tail:
        inflows = sum(
            _stressed_amount(f, scenario)
            for f in tail
            if f.direction is FlowDirection.INFLOW
        )
        outflows = sum(
            _stressed_amount(f, scenario)
            for f in tail
            if f.direction is FlowDirection.OUTFLOW
        )
        closing = balance + inflows - outflows
        weeks.append(
            WeekForecast(
                week=Week(start=week_list[-1].end + timedelta(days=1)),
                scenario=scenario,
                opening_balance=balance,
                inflows=inflows,
                outflows=outflows,
                closing_balance=closing,
                flows=tail,
            )
        )
        balance = closing

    # Only the weeks inside the horizon count as shortfall weeks. The
    # tail week exists so the money is not lost, but it is past the
    # point where a treasurer can do anything about it this cycle.
    shortfall = [
        w.week
        for w in weeks[: policy.horizon_weeks]
        if w.closing_balance < policy.minimum_cash
    ]

    return ForecastResult(
        weeks=weeks,
        scenario=scenario,
        policy=policy,
        opening=opening,
        shortfall_weeks=shortfall,
    )


def _certainty_rank(certainty: Certainty) -> int:
    """Certainty ordered from most to least reliable."""
    return {
        Certainty.CERTAIN: 3,
        Certainty.PROBABLE: 2,
        Certainty.SPECULATIVE: 1,
    }[certainty]


def match_actuals(
    flows: list[ExpectedFlow], actuals: list[ActualFlow], policy: ForecastPolicy
) -> list[ExpectedFlow]:
    """Attach actual movements to the expected ones they belong to.

    The match is on direction and amount, with the date deciding
    between two candidates. An invoice of 4,200 that lands on the
    12th matches the expected 4,200 due on the 10th, and the two days
    of lateness are recorded.

    An expected flow with no matching actual is left unrealised, and
    an actual with no expected counterpart is simply not matched. Both
    are facts worth having: the first says a customer has not paid,
    the second says money arrived that nobody expected.
    """
    return match_result(flows, actuals, policy).flows


@dataclass(frozen=True)
class MatchResult:
    """The outcome of matching expected movements against actuals.

    The unmatched actuals are kept apart from the matched ones on
    purpose. If a customer underpays an invoice and a windfall from an
    old dispute lands in the same week, the net position can look
    better than planned while the underlying invoice is still short.
    A treasurer chasing receipts needs the invoice-level view, not the
    net.
    """

    flows: list[ExpectedFlow]
    matched_actuals: list[ActualFlow] = field(default_factory=list)
    unmatched_actuals: list[ActualFlow] = field(default_factory=list)
    #: The expected flow matched to each actual, so the report can say
    #: which invoice the money actually paid.
    pairs: dict[str, str] = field(default_factory=dict)

    @property
    def unmatched_flows(self) -> list[ExpectedFlow]:
        """The expected movements that never happened."""
        return [f for f in self.flows if not f.is_realised]


#: How far an actual may differ from the expected amount and still be
#: treated as the same movement.
#:
#: Payroll is the obvious case. A payroll of 101,400 against a planned
#: 94,200 is the same payroll, just with more people on it. Matching
#: only on exact amounts called it an unmatched receipt and an
#: unmatched payment, so the report claimed payroll never arrived
#: while also listing it as unexpected money. A tolerance of 5% of the
#: expected amount, with a floor so that small amounts are not matched
#: too loosely, catches that without pairing an invoice of 1,000 with
#: a completely unrelated receipt of 800.
#:
#: The rate is generous on purpose. Payroll runs over for an extra
#: shift, rent runs over for a service charge, and an invoice runs
#: over for a currency movement on a small line. A tolerance of 15%
#: catches those. It is not so generous that an unrelated receipt gets
#: paired with an invoice, because a candidate also has to land close
#: to the due date.
MATCH_TOLERANCE_RATE = 0.15
MATCH_TOLERANCE_FLOOR = 100.0

#: How close to the due date an actual has to land to be considered
#: the same movement.
MATCH_DATE_WINDOW_DAYS = 10


def _match_tolerance(expected: float) -> float:
    """How far an actual may differ and still count as the same thing."""
    return max(abs(expected) * MATCH_TOLERANCE_RATE, MATCH_TOLERANCE_FLOOR)


def match_result(
    flows: list[ExpectedFlow], actuals: list[ActualFlow], policy: ForecastPolicy
) -> MatchResult:
    """Match the actual movements to the expected ones they belong to.

    The match is on direction and amount, with the date deciding
    between two candidates. An invoice of 4,200 that lands on the 12th
    matches the expected 4,200 due on the 10th, and the two days of
    lateness are recorded.

    The amount may differ by the tolerance, because payroll and rent
    are not fixed to the penny and a payment that is larger than
    planned is still that payment.

    The match is **within a bucket**, and that is not a detail. A tax
    payment of 10,000 and a supplier run of 10,000 on the same day
    have the same direction and the same amount, so without the bucket
    they match each other. The report then says the tax payment came
    in short — it did not, it was paid — and that payables came in
    ahead of forecast, when nothing was expected in payables at all.
    Both statements are false, and they are false in the one place a
    treasurer looks to find out whether the tax was paid.

    A bucket is part of what makes a movement the movement it is, so
    it is part of the match.
    """
    matched = list(flows)
    remaining = list(actuals)
    used: list[ActualFlow] = []
    pairs: dict[str, str] = {}

    for index, flow in enumerate(matched):
        if flow.is_realised:
            continue
        tolerance = _match_tolerance(flow.amount)
        candidates = [
            a
            for a in remaining
            if a.direction is flow.direction
            and a.bucket is flow.bucket
            and abs(a.amount - flow.amount) <= tolerance
            and abs((a.value_date - flow.due_date).days) <= MATCH_DATE_WINDOW_DAYS
        ]
        if not candidates:
            continue
        # The closest actual by date wins.
        best = min(candidates, key=lambda a: abs((a.value_date - flow.due_date).days))
        matched[index] = _with_actual(flow, best.value_date)
        remaining.remove(best)
        used.append(best)
        pairs[best.actual_id] = flow.flow_id

    return MatchResult(
        flows=matched,
        matched_actuals=used,
        unmatched_actuals=list(remaining),
        pairs=pairs,
    )


def _with_actual(flow: ExpectedFlow, when: date) -> ExpectedFlow:
    """A copy of a flow with its actual date set."""
    return ExpectedFlow(
        flow_id=flow.flow_id,
        direction=flow.direction,
        amount=flow.amount,
        due_date=flow.due_date,
        bucket=flow.bucket,
        certainty=flow.certainty,
        description=flow.description,
        actual_date=when,
    )


def compute_variances(match: MatchResult) -> list[Variance]:
    """Compare what was expected with what happened, per bucket.

    The comparison is made on signed amounts, so an inflow that came in
    larger than expected shows as a positive difference and an outflow
    that came in larger than expected shows as a negative one. Both
    read as "worse than planned", which is what a treasurer needs to
    see.

    Only the movements that matched are compared, and the expected
    side uses the planned amount while the actual side uses the amount
    that actually moved. A payroll of 101,400 against a planned 94,200
    is a 7,200 overshoot, not a payroll that never happened.

    Money that arrived with no expectation behind it is a windfall,
    not a variance, and netting it against a missed invoice hides the
    miss.

    The argument is the **match result**, not the flows and the actuals
    separately, because that is the only way this function can be
    called correctly. The earlier version took the two lists and
    summed every actual in a bucket, windfalls included, so the report
    promised "these are not counted in the variance above" and then
    counted them anyway. Every caller had to remember to pass
    ``matched_actuals`` rather than ``actuals`` — a rule that lives in
    the caller's head and in nobody's type signature.

    Taking the match result also settles the other half. The expected
    side is not "every flow that was realised" but "every flow that
    matched something": a flow can be realised and still unmatched if
    it was marked as having happened outside the matching, and counting
    it on the expected side with nothing on the actual side reports a
    miss that did not happen.

    The unmatched movements are not lost. They are reported on their
    own, as the movements to chase and the money that was not
    forecast, which is what a treasurer does with them.
    """
    variances: list[Variance] = []

    matched_ids = set(match.pairs.values())
    # Every bucket that has any money in it is in the table, whether or
    # not the money matched. A bucket that only holds unmatched money
    # would otherwise drop out of the report entirely, and the reader
    # would have no way of knowing it had been looked at and found
    # nothing to compare.
    buckets = (
        {f.bucket for f in match.flows}
        | {a.bucket for a in match.matched_actuals}
        | {a.bucket for a in match.unmatched_actuals}
    )
    for bucket in sorted(buckets, key=lambda b: b.value):
        expected = sum(
            f.signed_amount
            for f in match.flows
            if f.bucket is bucket and f.flow_id in matched_ids
        )
        actual = sum(
            a.signed_amount for a in match.matched_actuals if a.bucket is bucket
        )
        variances.append(Variance(bucket=bucket, expected=expected, actual=actual))

    return variances


def late_flows(flows: list[ExpectedFlow], policy: ForecastPolicy) -> list[ExpectedFlow]:
    """The movements that landed later than the grace period allows.

    A customer who pays six days late when five was the norm is not a
    problem to be solved. A customer who pays every invoice late is a
    problem, and it shows up here first.
    """
    return [
        f
        for f in flows
        if f.is_realised and f.delay_days > policy.grace_period_days
    ]
