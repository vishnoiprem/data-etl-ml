"""The reports.

Three of them:

- the weekly forecast, which is the thing a treasurer looks at on a
  Monday morning
- the scenario comparison, which is the thing a treasurer shows to a
  board that wants to know how bad it could get
- the variance report, which is the thing that says whether last
  week's forecast was worth making
"""

from __future__ import annotations

from datetime import date

from .engine import ForecastResult, Scenario, Variance, WeekForecast
from .model import Bucket, ExpectedFlow, ForecastPolicy

WIDTH = 78


def _money(value: float) -> str:
    """Money with a thousands separator and two decimals."""
    return f"{value:,.2f}"


def _bar(value: float, scale: float, width: int = 20) -> str:
    """A bar of proportional length for a value on a scale."""
    if scale <= 0:
        return ""
    filled = int(round(abs(value) / scale * width))
    return "#" * min(filled, width)


def render_week(forecast: WeekForecast, policy: ForecastPolicy) -> list[str]:
    """One week of the forecast, in full.

    The lines are the cash position first, then what moved, so the
    reader gets the answer before the working.
    """
    lines = []
    head = f"  WEEK {forecast.week.short_label} - {forecast.week.end.strftime('%d %b %Y')}"
    lines.append(head)
    lines.append("  " + "-" * (WIDTH - 2))

    flag = ""
    if forecast.closing_balance < policy.minimum_cash:
        short_by = policy.minimum_cash - forecast.closing_balance
        flag = f"  SHORT by {_money(short_by)}"
    lines.append(f"  Opening balance      {_money(forecast.opening_balance):>16}")
    lines.append(f"  Money in             {_money(forecast.inflows):>16}")
    lines.append(f"  Money out            {_money(forecast.outflows):>16}")
    lines.append(f"  Closing balance      {_money(forecast.closing_balance):>16}{flag}")

    if forecast.flows:
        lines.append("")
        lines.append("  MOVEMENTS")
        for flow in sorted(forecast.flows, key=lambda f: (f.direction.value, f.flow_id)):
            marker = "+" if flow.direction.value == "inflow" else "-"
            lines.append(
                f"    {marker} {_money(flow.amount):>14}  "
                f"{flow.bucket.value:<12} {flow.flow_id}"
            )
    return lines


def render_forecast(result: ForecastResult) -> str:
    """The full weekly forecast.

    The summary at the top is the thing that gets read. The week by
    week detail follows it.
    """
    policy = result.policy
    lines = []

    lines.append("=" * WIDTH)
    lines.append("  CASH FLOW FORECAST")
    lines.append(f"  {result.weeks[0].week.label} to {result.weeks[-1].week.end.strftime('%d %b %Y')}")
    lines.append("=" * WIDTH)

    if result.opening.overdraft_limit:
        lines.append("")
        lines.append("  POSITION")
        lines.append(f"    Cash at bank          {_money(result.opening.cash_at_bank):>16}")
        lines.append(f"    Overdraft facility   {_money(result.opening.overdraft_limit):>16}")
        lines.append(f"    Total liquidity       {_money(result.opening.liquidity):>16}")

    lines.append("")
    lines.append("  HEADLINE")
    lines.append(f"    Opening cash          {_money(result.opening.cash_at_bank):>16}")
    lines.append(f"    Closing cash          {_money(result.closing_balance):>16}")
    lines.append(f"    Lowest point          {_money(result.lowest_balance):>16}")
    if result.lowest_week is not None:
        lines.append(f"    Lowest in week of     {result.lowest_week.week.label:>16}")
    lines.append(f"    Money in              {_money(result.total_inflows):>16}")
    lines.append(f"    Money out             {_money(result.total_outflows):>16}")

    if result.has_shortfall:
        lines.append("")
        lines.append("  SHORTFALL")
        first = result.shortfall_weeks[0]
        negative = [w for w in result.weeks if w.closing_balance < 0]
        if negative:
            lines.append(
                f"    Cash goes negative in {len(negative)} week(s), "
                f"the first in the week of {negative[0].week.label}."
            )
        lines.append(
            f"    Cash falls below the {_money(policy.minimum_cash)} floor in "
            f"{len(result.shortfall_weeks)} week(s), "
            f"the first in the week of {first.label}."
        )
    else:
        lines.append("")
        lines.append(
            f"    Cash stays above the {_money(policy.minimum_cash)} floor for the whole horizon."
        )

    lines.append("")
    lines.append(f"  THE {len(result.horizon_weeks)} WEEKS")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'WEEK':<14}{'OPENING':>13}{'IN':>13}{'OUT':>13}{'CLOSING':>13}"
    )
    for week in result.horizon_weeks:
        marker = ""
        if week.closing_balance < policy.minimum_cash:
            marker = " !"
        lines.append(
            f"  {week.week.short_label:<14}"
            f"{_money(week.opening_balance):>13}"
            f"{_money(week.inflows):>13}"
            f"{_money(week.outflows):>13}"
            f"{_money(week.closing_balance):>12}{marker}"
        )

    tail = result.tail
    if tail is not None:
        lines.append(
            f"  {'after':<14}"
            f"{_money(tail.opening_balance):>13}"
            f"{_money(tail.inflows):>13}"
            f"{_money(tail.outflows):>13}"
            f"{_money(tail.closing_balance):>12}"
        )
        lines.append("")
        lines.append(
            "  The last row is after the horizon. Money that lands late still has"
        )
        lines.append("  to be paid, so it is counted rather than lost.")

    lines.append("")
    lines.append("  A ! means the week closes below the minimum cash floor.")
    return "\n".join(line.rstrip() for line in lines)


def render_scenarios(results: dict[Scenario, ForecastResult]) -> str:
    """The three scenarios side by side.

    The pessimistic case is the one that decides whether the business
    needs to do something, so it comes first in the summary even
    though the base case is the one that is most likely.
    """
    lines = []
    lines.append("=" * WIDTH)
    lines.append("  SCENARIOS")
    lines.append("=" * WIDTH)
    lines.append("")

    base = results.get(Scenario.BASE)
    if base is not None:
        scale = max((abs(w.closing_balance) for w in base.weeks), default=1.0) or 1.0
    else:
        scale = 1.0

    order = [Scenario.PESSIMISTIC, Scenario.BASE, Scenario.OPTIMISTIC]
    for scenario in order:
        result = results.get(scenario)
        if result is None:
            continue
        lines.append(f"  {scenario.value.upper()}")
        lines.append(f"    Closing cash          {_money(result.closing_balance):>16}")
        lines.append(f"    Lowest point          {_money(result.lowest_balance):>16}")
        shortfall = len(result.shortfall_weeks)
        if shortfall:
            lines.append(f"    Weeks below floor      {shortfall:>16}")
            lines.append(f"    First shortfall        {result.shortfall_weeks[0].label:>16}")
        else:
            lines.append(f"    Weeks below floor      {0:>16}")
        lines.append("")

    if base is not None:
        lines.append("  CLOSING CASH BY WEEK")
        lines.append("  " + "-" * (WIDTH - 2))
        header = f"  {'WEEK':<12}"
        for scenario in order:
            if scenario in results:
                header += f"{scenario.value[:4].upper():>13}"
        lines.append(header)
        horizon = base.horizon_weeks
        for index, week in enumerate(horizon):
            row = f"  {week.week.short_label:<12}"
            for scenario in order:
                result = results.get(scenario)
                if result is None:
                    continue
                other = result.horizon_weeks[index]
                marker = "!" if other.closing_balance < base.policy.minimum_cash else " "
                # Thirteen wide including the marker, matching the
                # header column, so the figures line up underneath it.
                row += f"{_money(other.closing_balance):>12}{marker}"
            lines.append(row)

    lines.append("")
    lines.append("  A ! means the week closes below the minimum cash floor.")
    return "\n".join(line.rstrip() for line in lines)


def _variance_phrase(variance: Variance) -> str:
    """A sentence saying how a bucket came out against the forecast.

    The wording depends on which way the money goes, because "under
    forecast" means two opposite things for an inflow and an outflow. An
    inflow that came in 5,000 short is 5,000 under. An outflow that
    came in 5,000 larger is 5,000 *over*, and saying it was "under"
    would tell the treasurer their spending was better than planned
    when it was worse.
    """
    amount = _money(abs(variance.difference))
    bucket = variance.bucket.value
    if variance.expected < 0:
        # An outflow. A negative difference means more went out.
        more = variance.difference < 0
        direction = "more than" if more else "less than"
        return (
            f"{bucket} came out {amount} {direction} forecast, "
            "which is worse for cash."
        )
    # An inflow. A negative difference means less came in.
    short = variance.difference < 0
    direction = "short of" if short else "ahead of"
    return f"{bucket} came in {amount} {direction} forecast."


def render_variances(
    variances: list[Variance],
    policy: ForecastPolicy,
    late: list[ExpectedFlow],
    unmatched_flows: list[ExpectedFlow] | None = None,
    unmatched_actuals: list | None = None,
) -> str:
    """How last week's forecast compared with what happened.

    A forecast that has never been scored is a forecast that might be
    wrong in a way nobody has noticed. This is the report that notices.
    """
    lines = []
    lines.append("=" * WIDTH)
    lines.append("  FORECAST VARIANCE")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append("  EXPECTED AGAINST ACTUAL")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'BUCKET':<14}{'EXPECTED':>14}{'ACTUAL':>14}{'DIFFERENCE':>14}"
    )

    scale = max((abs(v.difference) for v in variances), default=1.0) or 1.0
    for variance in variances:
        difference = variance.difference
        marker = ""
        if variance.is_adverse:
            marker = " !"
        lines.append(
            f"  {variance.bucket.value:<14}"
            f"{_money(variance.expected):>14}"
            f"{_money(variance.actual):>14}"
            f"{_money(difference):>13}{marker}"
        )
        # The bar sits under the difference, indented to the same
        # column, so the reader can see the size of the miss against
        # the biggest miss in the report.
        if difference:
            lines.append(f"  {'':<14}{_bar(difference, scale)}")

    adverse = [v for v in variances if v.is_adverse]
    lines.append("")
    if adverse:
        lines.append("  The forecast was wrong in the following ways:")
        for variance in adverse:
            lines.append(f"    - {_variance_phrase(variance)}")
    else:
        lines.append("  Every bucket came out at or better than forecast.")

    if late:
        lines.append("")
        lines.append(f"  LATE PAYMENTS  (more than {policy.grace_period_days} days late)")
        lines.append("  " + "-" * (WIDTH - 2))
        for flow in sorted(late, key=lambda f: -f.delay_days):
            lines.append(
                f"    {flow.flow_id:<12}{_money(flow.amount):>14}  "
                f"{flow.delay_days:>3} days late"
            )
        lines.append("")
        lines.append(
            f"  {len(late)} movement(s) landed outside the grace period. "
            "These are the receipts to chase."
        )
    else:
        lines.append("")
        lines.append(
            f"  No movement landed more than {policy.grace_period_days} days late."
        )

    if unmatched_flows:
        lines.append("")
        lines.append("  DID NOT ARRIVE")
        lines.append("  " + "-" * (WIDTH - 2))
        for flow in sorted(unmatched_flows, key=lambda f: f.due_date):
            lines.append(
                f"    {flow.flow_id:<12}{_money(flow.amount):>14}  "
                f"due {flow.due_date.strftime('%d %b')}"
            )
        total = sum(f.signed_amount for f in unmatched_flows)
        lines.append("")
        lines.append(
            f"  {len(unmatched_flows)} expected movement(s) did not arrive, "
            f"worth {_money(abs(total))}. These are the ones to chase."
        )

    if unmatched_actuals:
        lines.append("")
        lines.append("  UNEXPECTED MONEY")
        lines.append("  " + "-" * (WIDTH - 2))
        for actual in sorted(unmatched_actuals, key=lambda a: a.value_date):
            lines.append(
                f"    {actual.actual_id:<12}{_money(actual.amount):>14}  "
                f"{actual.value_date.strftime('%d %b')}"
            )
        total = sum(a.signed_amount for a in unmatched_actuals)
        lines.append("")
        lines.append(
            f"  {len(unmatched_actuals)} receipt(s) arrived that were not forecast, "
            f"worth {_money(abs(total))}. These are not counted in the variance above,"
        )
        lines.append(
            "  because a windfall is not a forecast that was right."
        )

    return "\n".join(line.rstrip() for line in lines)


def render_buckets(result: ForecastResult) -> str:
    """Where the cash is going, by bucket.

    The weekly total says how much moves. This says why, which is the
    part that a treasurer can actually do something about.
    """
    totals: dict[Bucket, float] = {}
    for week in result.weeks:
        for flow in week.flows:
            totals[flow.bucket] = totals.get(flow.bucket, 0.0) + flow.signed_amount

    lines = []
    lines.append("=" * WIDTH)
    lines.append("  WHERE THE CASH GOES")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(
        f"  {'BUCKET':<16}{'MOVEMENT':>16}{'SHARE OF OUTFLOW':>20}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    outflow_total = sum(-v for v in totals.values() if v < 0) or 1.0
    for bucket in sorted(totals, key=lambda b: totals[b]):
        value = totals[bucket]
        share = ""
        if value < 0:
            share = f"{(-value / outflow_total * 100):.1f}%"
        lines.append(
            f"  {bucket.value:<16}{_money(value):>16}{share:>20}"
        )
    return "\n".join(line.rstrip() for line in lines)
