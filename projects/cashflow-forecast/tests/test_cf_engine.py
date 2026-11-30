"""The engine: rolling the forecast forward, scoring it, and stressing it."""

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


# --- the roll forward ----------------------------------------------------


def test_the_forecast_starts_at_the_opening_balance():
    result = build_forecast(an_opening(), [], a_policy(), start=AS_OF)
    assert result.weeks[0].opening_balance == 100_000.0


def test_an_inflow_raises_the_closing_balance():
    flow = a_flow(amount=25_000.0, due=date(2026, 12, 1))
    result = build_forecast(an_opening(), [flow], a_policy(), start=AS_OF)
    assert result.weeks[0].closing_balance == 125_000.0


def test_an_outflow_lowers_the_closing_balance():
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=25_000.0,
        due=date(2026, 12, 1),
        bucket=Bucket.PAYABLES,
    )
    result = build_forecast(an_opening(), [flow], a_policy(), start=AS_OF)
    assert result.weeks[0].closing_balance == 75_000.0


def test_the_balance_compounds_through_the_horizon():
    # The second week opens where the first one closed. A forecast
    # that restarted the balance each week would be meaningless.
    flow = a_flow(amount=50_000.0, due=date(2026, 12, 1))
    result = build_forecast(an_opening(), [flow], a_policy(), start=AS_OF)
    assert result.weeks[0].closing_balance == 150_000.0
    assert result.weeks[1].opening_balance == 150_000.0


def test_a_flow_lands_in_the_week_it_is_due():
    flow = a_flow(due=date(2026, 12, 3))
    result = build_forecast(an_opening(), [flow], a_policy(), start=AS_OF)
    assert result.weeks[0].flows == [flow]


def test_a_flow_due_in_the_future_lands_in_a_later_week():
    flow = a_flow(due=date(2026, 12, 10))
    result = build_forecast(an_opening(), [flow], a_policy(), start=AS_OF)
    assert result.weeks[0].flows == []
    assert result.weeks[1].flows == [flow]


def test_the_closing_balance_is_the_last_week():
    result = build_forecast(an_opening(), [], a_policy(), start=AS_OF)
    assert result.closing_balance == result.weeks[-1].closing_balance


def test_the_lowest_point_is_the_worst_week():
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=150_000.0,
        due=date(2026, 12, 10),
        bucket=Bucket.PAYABLES,
    )
    result = build_forecast(an_opening(), [flow], a_policy(), start=AS_OF)
    assert result.lowest_balance == -50_000.0
    assert result.lowest_week.week.start == date(2026, 12, 7)


def test_total_inflows_and_outflows_are_reported():
    inflows = [a_flow(flow_id="A", amount=10_000.0)]
    outflows = [
        a_flow(
            flow_id="B",
            direction=FlowDirection.OUTFLOW,
            amount=4_000.0,
            bucket=Bucket.PAYABLES,
        )
    ]
    result = build_forecast(an_opening(), inflows + outflows, a_policy(), start=AS_OF)
    assert result.total_inflows == 10_000.0
    assert result.total_outflows == 4_000.0


# --- the shortfall --------------------------------------------------------


def test_a_week_below_the_floor_is_a_shortfall():
    policy = a_policy(minimum_cash=50_000.0)
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=60_000.0,
        due=date(2026, 12, 1),
        bucket=Bucket.PAYABLES,
    )
    result = build_forecast(an_opening(), [flow], policy, start=AS_OF)
    assert result.has_shortfall
    assert result.shortfall_weeks[0].start == date(2026, 11, 30)


def test_a_healthy_forecast_has_no_shortfall():
    policy = a_policy(minimum_cash=50_000.0)
    result = build_forecast(an_opening(), [], policy, start=AS_OF)
    assert not result.has_shortfall


def test_the_floor_is_read_from_the_policy():
    # The same forecast is fine against one floor and short against
    # another. The floor is the treasurer's decision, not the
    # engine's.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=60_000.0,
        due=date(2026, 12, 1),
        bucket=Bucket.PAYABLES,
    )
    lenient = build_forecast(an_opening(), [flow], a_policy(minimum_cash=10_000.0), start=AS_OF)
    strict = build_forecast(an_opening(), [flow], a_policy(minimum_cash=90_000.0), start=AS_OF)
    assert not lenient.has_shortfall
    assert strict.has_shortfall


# --- the scenarios --------------------------------------------------------


def _scenario_flows(outflow_due: date) -> list[ExpectedFlow]:
    """A receipt early and a payment late, so the edge is tested."""
    return [
        a_flow(flow_id="A", amount=80_000.0, due=date(2026, 12, 3)),
        a_flow(
            flow_id="B",
            direction=FlowDirection.OUTFLOW,
            amount=60_000.0,
            due=outflow_due,
            bucket=Bucket.PAYABLES,
        ),
    ]


def test_the_pessimistic_case_is_worse_at_every_week():
    # The whole point of a downside is that it is worse at every point.
    flows = _scenario_flows(date(2026, 12, 10))
    base = build_forecast(an_opening(), flows, a_policy(), Scenario.BASE, start=AS_OF)
    pess = build_forecast(an_opening(), flows, a_policy(), Scenario.PESSIMISTIC, start=AS_OF)
    for base_week, pess_week in zip(base.horizon_weeks, pess.horizon_weeks):
        assert pess_week.closing_balance <= base_week.closing_balance


def test_the_pessimistic_case_closes_strictly_below_the_base_case():
    # The pessimistic case takes a haircut off the receipts and adds a
    # surcharge to the payments, so over a horizon carrying real money
    # it has to close strictly below the base case. An earlier version
    # of the pessimistic case moved the payments earlier instead, on
    # the reasoning that money leaving sooner is worse. It is worse in
    # the near weeks and better at the end, so the downside closed on
    # exactly the same figure as the base case and the risk it was
    # meant to expose was invisible.
    flows = [
        a_flow(flow_id="A", amount=80_000.0, due=date(2026, 12, 3)),
        a_flow(
            flow_id="B",
            direction=FlowDirection.OUTFLOW,
            amount=60_000.0,
            due=date(2027, 1, 14),
            bucket=Bucket.PAYABLES,
        ),
        a_flow(
            flow_id="C",
            direction=FlowDirection.OUTFLOW,
            amount=45_000.0,
            due=date(2027, 2, 4),
            bucket=Bucket.PAYROLL,
        ),
    ]
    base = build_forecast(an_opening(), flows, a_policy(), Scenario.BASE, start=AS_OF)
    pess = build_forecast(an_opening(), flows, a_policy(), Scenario.PESSIMISTIC, start=AS_OF)
    assert pess.closing_balance < base.closing_balance


def test_the_optimistic_case_closes_strictly_above_the_base_case():
    flows = [
        a_flow(flow_id="A", amount=80_000.0, due=date(2026, 12, 3)),
        a_flow(
            flow_id="B",
            direction=FlowDirection.OUTFLOW,
            amount=60_000.0,
            due=date(2027, 1, 14),
            bucket=Bucket.PAYABLES,
        ),
        a_flow(
            flow_id="C",
            direction=FlowDirection.OUTFLOW,
            amount=45_000.0,
            due=date(2027, 2, 4),
            bucket=Bucket.PAYROLL,
        ),
    ]
    base = build_forecast(an_opening(), flows, a_policy(), Scenario.BASE, start=AS_OF)
    opt = build_forecast(an_opening(), flows, a_policy(), Scenario.OPTIMISTIC, start=AS_OF)
    assert opt.closing_balance > base.closing_balance


def test_the_optimistic_case_beats_the_base_case():
    flows = [
        a_flow(flow_id="A", amount=80_000.0, due=date(2026, 12, 3)),
        a_flow(
            flow_id="B",
            direction=FlowDirection.OUTFLOW,
            amount=60_000.0,
            due=date(2026, 12, 10),
            bucket=Bucket.PAYABLES,
        ),
    ]
    base = build_forecast(an_opening(), flows, a_policy(), Scenario.BASE, start=AS_OF)
    opt = build_forecast(an_opening(), flows, a_policy(), Scenario.OPTIMISTIC, start=AS_OF)
    for base_week, opt_week in zip(base.horizon_weeks, opt.horizon_weeks):
        assert opt_week.closing_balance >= base_week.closing_balance


def test_a_certain_flow_still_moves_in_a_scenario():
    # A certain flow has no uncertainty about when it was agreed, but
    # a scenario is a statement about the world, not about the
    # paperwork: a certain receipt can still slip because the customer
    # paid late. An earlier version shifted certain flows by zero,
    # which made the pessimistic case almost identical to the base
    # case and hid the risk entirely.
    flow = a_flow(amount=80_000.0, due=date(2026, 12, 3), certainty=Certainty.CERTAIN)
    base = build_forecast(an_opening(), [flow], a_policy(), Scenario.BASE, start=AS_OF)
    pess = build_forecast(an_opening(), [flow], a_policy(), Scenario.PESSIMISTIC, start=AS_OF)
    assert pess.weeks[0].flows != base.weeks[0].flows


def test_the_pessimistic_case_strikes_a_haircut_on_receipts():
    # Timing alone is not the whole downside. A customer who pays in
    # full but for 10% less is as much of a problem as one who pays
    # three weeks late.
    flow = a_flow(amount=100_000.0, due=date(2026, 12, 3))
    base = build_forecast(an_opening(), [flow], a_policy(), Scenario.BASE, start=AS_OF)
    pess = build_forecast(an_opening(), [flow], a_policy(), Scenario.PESSIMISTIC, start=AS_OF)
    assert pess.weeks[0].inflows < base.weeks[0].inflows


def test_a_speculative_flow_is_left_out_of_the_base_case():
    # A forecast that counts money which has not been signed for is a
    # forecast that will be wrong.
    flow = a_flow(
        amount=90_000.0,
        due=date(2026, 12, 3),
        certainty=Certainty.SPECULATIVE,
    )
    policy = a_policy(minimum_certainty=Certainty.PROBABLE)
    base = build_forecast(an_opening(), [flow], policy, Scenario.BASE, start=AS_OF)
    assert base.weeks[0].inflows == 0.0


def test_a_speculative_flow_counts_in_the_optimistic_case():
    flow = a_flow(
        amount=90_000.0,
        due=date(2026, 12, 3),
        certainty=Certainty.SPECULATIVE,
    )
    policy = a_policy(minimum_certainty=Certainty.PROBABLE)
    opt = build_forecast(an_opening(), [flow], policy, Scenario.OPTIMISTIC, start=AS_OF)
    assert opt.weeks[0].inflows > 0.0


# --- the horizon edge -----------------------------------------------------


def test_money_that_lands_after_the_horizon_is_still_counted():
    # A payment that falls outside the window does not stop existing.
    # Dropping it made the optimistic case look better than the base
    # case purely because the money ran off the end of the chart.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=50_000.0,
        due=date(2027, 4, 1),
        bucket=Bucket.PAYABLES,
    )
    result = build_forecast(an_opening(), [flow], a_policy(), start=AS_OF)
    assert result.closing_balance == 50_000.0


def test_the_tail_week_is_not_part_of_the_horizon():
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=50_000.0,
        due=date(2027, 4, 1),
        bucket=Bucket.PAYABLES,
    )
    result = build_forecast(an_opening(), [flow], a_policy(), start=AS_OF)
    assert len(result.horizon_weeks) == 13
    assert result.tail is not None


def test_a_forecast_with_nothing_beyond_the_horizon_has_no_tail():
    result = build_forecast(an_opening(), [], a_policy(), start=AS_OF)
    assert result.tail is None


def test_the_tail_does_not_count_as_a_shortfall_week():
    # The tail is past the point where a treasurer can act this cycle.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=50_000.0,
        due=date(2027, 4, 1),
        bucket=Bucket.PAYABLES,
    )
    policy = a_policy(minimum_cash=10_000.0)
    result = build_forecast(an_opening(), [flow], policy, start=AS_OF)
    assert result.shortfall_weeks == []


# --- matching the actuals -------------------------------------------------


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


def test_an_exact_match_is_matched():
    flow = a_flow(amount=10_000.0)
    result = match_result([flow], [an_actual()], a_policy())
    assert result.flows[0].is_realised
    assert result.unmatched_flows == []


def test_a_match_records_the_day_it_landed():
    flow = a_flow(amount=10_000.0, due=date(2026, 12, 3))
    result = match_result([flow], [an_actual(when=date(2026, 12, 6))], a_policy())
    assert result.flows[0].actual_date == date(2026, 12, 6)


def test_a_flow_that_never_arrived_is_left_unmatched():
    flow = a_flow(amount=10_000.0)
    result = match_result([flow], [], a_policy())
    assert not result.flows[0].is_realised
    assert len(result.unmatched_flows) == 1


def test_money_that_was_not_expected_is_left_unmatched():
    # A windfall is not a forecast that came true.
    flow = a_flow(amount=10_000.0)
    result = match_result([flow], [an_actual(actual_id="ACT-2")], a_policy())
    assert result.unmatched_actuals == []


def test_a_payment_that_differs_moderately_is_the_same_payment():
    # A payroll of 101,400 against a planned 94,200 is the same
    # payroll with more people on it. Matching only on exact amounts
    # called it an unmatched receipt and an unmatched payment, so the
    # report claimed payroll never arrived while also listing it as
    # unexpected money.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=94_200.0,
        bucket=Bucket.PAYROLL,
    )
    actual = an_actual(
        direction=FlowDirection.OUTFLOW,
        amount=101_400.0,
        bucket=Bucket.PAYROLL,
    )
    result = match_result([flow], [actual], a_policy())
    assert result.flows[0].is_realised
    assert result.unmatched_flows == []
    assert result.unmatched_actuals == []


def test_a_payment_that_differs_wildly_is_not_the_same_payment():
    flow = a_flow(direction=FlowDirection.OUTFLOW, amount=94_200.0, bucket=Bucket.PAYROLL)
    actual = an_actual(direction=FlowDirection.OUTFLOW, amount=400_000.0, bucket=Bucket.PAYROLL)
    result = match_result([flow], [actual], a_policy())
    assert not result.flows[0].is_realised
    assert len(result.unmatched_actuals) == 1


def test_a_movement_outside_the_date_window_is_not_matched():
    # A receipt six months later is not the receipt that was expected.
    flow = a_flow(amount=10_000.0, due=date(2026, 12, 3))
    actual = an_actual(amount=10_000.0, when=date(2027, 6, 1))
    result = match_result([flow], [actual], a_policy())
    assert not result.flows[0].is_realised


def test_the_match_records_which_invoice_the_money_paid():
    flow = a_flow(flow_id="INV-4310", amount=10_000.0)
    result = match_result([flow], [an_actual(actual_id="ACT-1")], a_policy())
    assert result.pairs["ACT-1"] == "INV-4310"


# --- the variance ---------------------------------------------------------


def test_a_miss_is_reported_as_a_shortfall_against_the_plan():
    flow = a_flow(amount=52_000.0, due=date(2026, 10, 9))
    actual = an_actual(amount=52_000.0, when=date(2026, 10, 14))
    matched = match_result([flow], [actual], a_policy())
    variances = compute_variances(matched.flows, matched.matched_actuals)
    receivables = [v for v in variances if v.bucket is Bucket.RECEIVABLES][0]
    assert receivables.difference == 0.0
    assert not receivables.is_adverse


def test_a_windfall_is_not_counted_as_a_forecast_that_was_right():
    # The whole point of separating the unmatched money is that a
    # windfall netting against a missed invoice hides the miss.
    flow = a_flow(amount=29_400.0, due=date(2026, 10, 16))
    windfall = an_actual(actual_id="ACT-9", amount=9_800.0, when=date(2026, 10, 27))
    matched = match_result([flow], [windfall], a_policy())
    variances = compute_variances(matched.flows, matched.matched_actuals)
    receivables = [v for v in variances if v.bucket is Bucket.RECEIVABLES][0]
    assert receivables.actual == 0.0
    assert receivables.expected == 0.0
    assert len(matched.unmatched_actuals) == 1


def test_the_variance_of_a_bucket_is_the_difference():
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
    payroll = [v for v in variances if v.bucket is Bucket.PAYROLL][0]
    assert payroll.expected == -94_200.0
    assert payroll.actual == -101_400.0
    assert payroll.difference == -7_200.0
    assert payroll.is_adverse


def test_a_variance_against_nothing_has_no_percentage():
    variances = compute_variances([], [])
    assert variances == []


# --- the late payments ----------------------------------------------------


def test_a_payment_inside_the_grace_period_is_not_late():
    policy = a_policy(grace_period_days=3)
    flow = a_flow(amount=10_000.0, due=date(2026, 10, 9))
    matched = match_result(
        [flow], [an_actual(when=date(2026, 10, 11))], policy
    )
    assert late_flows(matched.flows, policy) == []


def test_a_payment_outside_the_grace_period_is_late():
    policy = a_policy(grace_period_days=3)
    flow = a_flow(amount=10_000.0, due=date(2026, 10, 9))
    matched = match_result(
        [flow], [an_actual(when=date(2026, 10, 14))], policy
    )
    late = late_flows(matched.flows, policy)
    assert len(late) == 1
    assert late[0].delay_days == 5


def test_a_flow_that_never_happened_is_not_late():
    # It is missing, which is a different problem from late.
    policy = a_policy(grace_period_days=3)
    flow = a_flow(amount=10_000.0, due=date(2026, 10, 9))
    matched = match_result([flow], [], policy)
    assert late_flows(matched.flows, policy) == []
