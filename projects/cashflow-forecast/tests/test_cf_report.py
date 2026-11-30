"""The reports: what the treasurer actually reads."""

from datetime import date

from cashflow_forecast import (
    ActualFlow,
    Bucket,
    Certainty,
    ExpectedFlow,
    FlowDirection,
    ForecastPolicy,
    OpeningPosition,
    Scenario,
    build_forecast,
    compute_variances,
    late_flows,
    match_result,
    render_buckets,
    render_forecast,
    render_scenarios,
    render_variances,
    render_week,
)

AS_OF = date(2026, 11, 30)


def a_policy(**overrides) -> ForecastPolicy:
    defaults = {"minimum_cash": 0.0, "horizon_weeks": 13}
    defaults.update(overrides)
    return ForecastPolicy(**defaults)


def an_opening(cash: float = 100_000.0) -> OpeningPosition:
    return OpeningPosition(cash_at_bank=cash, as_of=AS_OF)


def a_flow(
    flow_id: str = "INV-1",
    direction: FlowDirection = FlowDirection.INFLOW,
    amount: float = 10_000.0,
    due: date = date(2026, 12, 3),
    bucket: Bucket = Bucket.RECEIVABLES,
    certainty: Certainty = Certainty.CERTAIN,
) -> ExpectedFlow:
    return ExpectedFlow(
        flow_id=flow_id,
        direction=direction,
        amount=amount,
        due_date=due,
        bucket=bucket,
        certainty=certainty,
    )


def an_actual(
    actual_id: str = "ACT-1",
    direction: FlowDirection = FlowDirection.INFLOW,
    amount: float = 10_000.0,
    when: date = date(2026, 12, 3),
    bucket: Bucket = Bucket.RECEIVABLES,
) -> ActualFlow:
    return ActualFlow(
        actual_id=actual_id,
        direction=direction,
        amount=amount,
        value_date=when,
        bucket=bucket,
    )


def test_the_forecast_report_names_the_period():
    result = build_forecast(an_opening(), [], a_policy(), start=AS_OF)
    report = render_forecast(result)
    assert "30 Nov 2026" in report
    assert "28 Feb 2027" in report


def test_the_forecast_report_leads_with_the_cash_position():
    result = build_forecast(an_opening(), [], a_policy(), start=AS_OF)
    report = render_forecast(result)
    assert "Opening cash" in report
    assert "100,000.00" in report


def test_the_forecast_report_shows_the_overdraft_as_liquidity():
    # A business with a big facility and little cash is not the same
    # as one with the cash, and the report should say so.
    opening = OpeningPosition(
        cash_at_bank=20_000.0, overdraft_limit=100_000.0, as_of=AS_OF
    )
    result = build_forecast(opening, [], a_policy(), start=AS_OF)
    report = render_forecast(result)
    assert "Overdraft facility" in report
    assert "120,000.00" in report


def test_a_healthy_forecast_says_so():
    result = build_forecast(an_opening(), [], a_policy(minimum_cash=10_000.0), start=AS_OF)
    report = render_forecast(result)
    assert "stays above" in report


def test_a_shortfall_is_reported_with_the_week_it_lands_in():
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=60_000.0,
        due=date(2026, 12, 1),
        bucket=Bucket.PAYABLES,
    )
    result = build_forecast(
        an_opening(), [flow], a_policy(minimum_cash=50_000.0), start=AS_OF
    )
    report = render_forecast(result)
    assert "SHORTFALL" in report
    assert "30 Nov 2026" in report


def test_a_negative_position_is_called_negative():
    # "Below the floor" and "out of money" are different statements,
    # and a treasurer needs to know which one is true.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=150_000.0,
        due=date(2026, 12, 1),
        bucket=Bucket.PAYABLES,
    )
    result = build_forecast(an_opening(), [flow], a_policy(minimum_cash=0.0), start=AS_OF)
    report = render_forecast(result)
    assert "goes negative" in report


def test_the_week_count_follows_the_horizon():
    result = build_forecast(an_opening(), [], a_policy(horizon_weeks=8), start=AS_OF)
    report = render_forecast(result)
    assert "THE 8 WEEKS" in report


def test_the_weekly_table_has_one_row_per_week():
    result = build_forecast(an_opening(), [], a_policy(horizon_weeks=13), start=AS_OF)
    report = render_forecast(result)
    # Thirteen week labels, each appearing in the table.
    for week in result.horizon_weeks:
        assert week.week.short_label in report


def test_a_week_below_the_floor_is_flagged():
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=60_000.0,
        due=date(2026, 12, 1),
        bucket=Bucket.PAYABLES,
    )
    result = build_forecast(
        an_opening(), [flow], a_policy(minimum_cash=50_000.0), start=AS_OF
    )
    report = render_forecast(result)
    assert "!" in report


def test_the_single_week_report_shows_the_movements():
    flow = a_flow(flow_id="INV-4310", amount=52_000.0)
    result = build_forecast(an_opening(), [flow], a_policy(), start=AS_OF)
    week = render_week(result.weeks[0], a_policy())
    text = "\n".join(week)
    assert "MOVEMENTS" in text
    assert "INV-4310" in text


# --- the scenario report --------------------------------------------------


def test_the_scenario_report_shows_all_three():
    flows = [a_flow(amount=80_000.0)]
    results = {
        scenario: build_forecast(an_opening(), flows, a_policy(), scenario, start=AS_OF)
        for scenario in (Scenario.BASE, Scenario.PESSIMISTIC, Scenario.OPTIMISTIC)
    }
    report = render_scenarios(results)
    assert "PESSIMISTIC" in report
    assert "BASE" in report
    assert "OPTIMISTIC" in report


def test_the_scenario_report_puts_the_downside_first():
    # The pessimistic case is the one that decides whether to act, so
    # it comes first even though it is the least likely.
    flows = [a_flow(amount=80_000.0)]
    results = {
        scenario: build_forecast(an_opening(), flows, a_policy(), scenario, start=AS_OF)
        for scenario in (Scenario.BASE, Scenario.PESSIMISTIC, Scenario.OPTIMISTIC)
    }
    report = render_scenarios(results)
    assert report.index("PESSIMISTIC") < report.index("OPTIMISTIC")


def test_the_scenario_report_shows_the_worst_point_of_each():
    flows = [a_flow(amount=80_000.0)]
    results = {
        scenario: build_forecast(an_opening(), flows, a_policy(), scenario, start=AS_OF)
        for scenario in (Scenario.BASE, Scenario.PESSIMISTIC, Scenario.OPTIMISTIC)
    }
    report = render_scenarios(results)
    assert "Lowest point" in report


# --- the bucket report ----------------------------------------------------


def test_the_bucket_report_says_where_the_money_goes():
    flows = [
        a_flow(flow_id="A", amount=80_000.0),
        a_flow(
            flow_id="B",
            direction=FlowDirection.OUTFLOW,
            amount=30_000.0,
            bucket=Bucket.PAYROLL,
        ),
    ]
    result = build_forecast(an_opening(), flows, a_policy(), start=AS_OF)
    report = render_buckets(result)
    assert "payroll" in report
    assert "receivables" in report


def test_the_bucket_report_gives_the_share_of_the_outflow():
    flows = [
        a_flow(flow_id="A", amount=80_000.0),
        a_flow(
            flow_id="B",
            direction=FlowDirection.OUTFLOW,
            amount=30_000.0,
            bucket=Bucket.PAYROLL,
        ),
    ]
    result = build_forecast(an_opening(), flows, a_policy(), start=AS_OF)
    report = render_buckets(result)
    assert "100.0%" in report


# --- the variance report --------------------------------------------------


def test_the_variance_report_compares_expected_with_actual():
    flow = a_flow(amount=52_000.0, due=date(2026, 10, 9))
    actual = an_actual(amount=52_000.0, when=date(2026, 10, 14))
    matched = match_result([flow], [actual], a_policy())
    variances = compute_variances(matched.flows, matched.matched_actuals)
    report = render_variances(variances, a_policy(), [])
    assert "EXPECTED AGAINST ACTUAL" in report
    assert "receivables" in report


def test_an_overspent_bucket_says_it_came_out_over_forecast():
    # "Under forecast" for an outflow means the spending was better
    # than planned, which is the opposite of what happened.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=94_200.0,
        due=date(2026, 10, 16),
        bucket=Bucket.PAYROLL,
    )
    actual = an_actual(
        direction=FlowDirection.OUTFLOW,
        amount=101_400.0,
        when=date(2026, 10, 16),
        bucket=Bucket.PAYROLL,
    )
    matched = match_result([flow], [actual], a_policy())
    variances = compute_variances(matched.flows, matched.matched_actuals)
    report = render_variances(variances, a_policy(), [])
    assert "more than forecast" in report
    assert "worse for cash" in report


def test_a_healthy_variance_says_every_bucket_was_fine():
    flow = a_flow(amount=52_000.0, due=date(2026, 10, 9))
    actual = an_actual(amount=52_000.0, when=date(2026, 10, 9))
    matched = match_result([flow], [actual], a_policy())
    variances = compute_variances(matched.flows, matched.matched_actuals)
    report = render_variances(variances, a_policy(), [])
    assert "at or better than forecast" in report


def test_the_variance_report_lists_what_did_not_arrive():
    flow = a_flow(flow_id="INV-4311", amount=29_400.0, due=date(2026, 10, 16))
    matched = match_result([flow], [], a_policy())
    variances = compute_variances(matched.flows, matched.matched_actuals)
    report = render_variances(
        variances, a_policy(), [], unmatched_flows=matched.unmatched_flows
    )
    assert "DID NOT ARRIVE" in report
    assert "INV-4311" in report


def test_the_variance_report_lists_unexpected_money_separately():
    # A windfall is not a forecast that came true, and it must not be
    # allowed to hide a missed invoice inside a netted total.
    flow = a_flow(flow_id="INV-4311", amount=29_400.0, due=date(2026, 10, 16))
    windfall = an_actual(actual_id="ACT-9007", amount=9_800.0, when=date(2026, 10, 27))
    matched = match_result([flow], [windfall], a_policy())
    variances = compute_variances(matched.flows, matched.matched_actuals)
    report = render_variances(
        variances,
        a_policy(),
        [],
        unmatched_flows=matched.unmatched_flows,
        unmatched_actuals=matched.unmatched_actuals,
    )
    assert "UNEXPECTED MONEY" in report
    assert "ACT-9007" in report
    assert "not counted in the variance" in report


def test_the_variance_report_lists_the_late_receipts():
    flow = a_flow(amount=52_000.0, due=date(2026, 10, 9))
    actual = an_actual(amount=52_000.0, when=date(2026, 10, 14))
    policy = a_policy(grace_period_days=3)
    matched = match_result([flow], [actual], policy)
    variances = compute_variances(matched.flows, matched.matched_actuals)
    late = late_flows(matched.flows, policy)
    report = render_variances(variances, policy, late)
    assert "LATE PAYMENTS" in report
    assert "5 days late" in report


def test_the_variance_report_says_when_nothing_was_late():
    flow = a_flow(amount=52_000.0, due=date(2026, 10, 9))
    actual = an_actual(amount=52_000.0, when=date(2026, 10, 10))
    policy = a_policy(grace_period_days=3)
    matched = match_result([flow], [actual], policy)
    variances = compute_variances(matched.flows, matched.matched_actuals)
    report = render_variances(variances, policy, [])
    assert "No movement landed more than 3 days late" in report
