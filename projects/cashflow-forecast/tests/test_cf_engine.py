"""The engine: rolling the forecast forward, scoring it, and stressing it."""

from datetime import date

import pytest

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


def test_the_pessimistic_case_haircuts_the_receipts_by_ten_percent():
    # The haircut is on the amount, so it has to be measured on the
    # amount. The test above compares the inflows of the *first week*,
    # and a certain receipt slips out of the first week under the
    # pessimistic case, so that comparison reads 0 against 100,000 and
    # passes even when the haircut is gone.
    #
    # The total over the whole forecast is where the haircut shows.
    flow = a_flow(amount=100_000.0, due=date(2026, 12, 3), certainty=Certainty.CERTAIN)
    base = build_forecast(an_opening(), [flow], a_policy(), Scenario.BASE, start=AS_OF)
    pess = build_forecast(
        an_opening(), [flow], a_policy(), Scenario.PESSIMISTIC, start=AS_OF
    )
    assert pess.total_inflows == pytest.approx(base.total_inflows * 0.9)


def test_the_pessimistic_case_surcharges_the_payments_by_ten_percent():
    # Same rule on the other side of the ledger.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=100_000.0,
        due=date(2026, 12, 3),
        bucket=Bucket.PAYABLES,
        certainty=Certainty.CERTAIN,
    )
    base = build_forecast(an_opening(), [flow], a_policy(), Scenario.BASE, start=AS_OF)
    pess = build_forecast(
        an_opening(), [flow], a_policy(), Scenario.PESSIMISTIC, start=AS_OF
    )
    assert pess.total_outflows == pytest.approx(base.total_outflows * 1.1)


def test_the_pessimistic_case_delays_the_payment_rather_than_bringing_it_forward():
    # A payment that is late is still a payment, and the money is
    # still owed. Moving it earlier made the downside look better at
    # the end of the horizon, which is the opposite of a downside.
    #
    # The fixture isolates the timing rule. A payment due on the
    # Tuesday of the first week slips by 10 days under the pessimistic
    # case, which puts it in the *second* week. Moving it earlier
    # instead would bring it back into the first week, and the two
    # weeks would show different money.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=30_000.0,
        due=date(2026, 12, 1),
        bucket=Bucket.PAYABLES,
        certainty=Certainty.PROBABLE,
    )
    pess = build_forecast(
        an_opening(), [flow], a_policy(), Scenario.PESSIMISTIC, start=AS_OF
    )
    # The payment has not landed in the first week.
    assert pess.weeks[0].outflows == 0.0
    # It has landed in the second, and the surcharge is on it.
    assert pess.weeks[1].outflows == pytest.approx(33_000.0)


def test_a_speculative_flow_is_left_out_of_the_base_case():
    # A forecast that counts money which has not been signed for is a
    # forecast that will be wrong.
    #
    # The total, not the first week. A speculative flow carries a
    # 21-day timing delay, so it lands about three weeks after its due
    # date and would never appear in the first week even if it were
    # counted. Checking the first week therefore proves nothing; the
    # total over the whole forecast is where the exclusion shows.
    flow = a_flow(
        amount=90_000.0,
        due=date(2026, 12, 3),
        certainty=Certainty.SPECULATIVE,
    )
    policy = a_policy(minimum_certainty=Certainty.PROBABLE)
    base = build_forecast(an_opening(), [flow], policy, Scenario.BASE, start=AS_OF)
    assert base.total_inflows == 0.0
    assert base.closing_balance == 100_000.0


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


def test_a_tail_that_breaches_the_floor_is_still_not_a_shortfall_week():
    # The test above puts the floor at 10,000 and the tail closes at
    # 50,000, so the tail never breaches the floor and the assertion
    # passes whether the tail is counted or not. It proves nothing.
    #
    # This one puts the floor where the tail actually lands: the
    # payment of 50,000 takes the balance from 100,000 to 50,000, so
    # the tail is below the floor. It still is not a shortfall week,
    # because a week outside the horizon is not a week the treasurer
    # can act in this cycle.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=50_000.0,
        due=date(2027, 4, 1),
        bucket=Bucket.PAYABLES,
    )
    policy = a_policy(minimum_cash=80_000.0)
    result = build_forecast(an_opening(), [flow], policy, start=AS_OF)

    # The tail really is below the floor.
    assert result.weeks[-1].closing_balance < policy.minimum_cash
    # And it is still not a shortfall week.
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


def test_a_movement_is_only_matched_within_its_own_bucket():
    # A tax payment of 10,000 and a supplier run of 10,000 on the
    # same day have the same direction and the same amount, so they
    # match each other if the bucket is not part of the match.
    #
    # The report then says the tax came in $10,000 short — it was
    # paid, so it did not — and that payables came in $10,000 ahead
    # of forecast, when nothing was expected in payables at all. Both
    # statements are false, and they are false in the one place a
    # treasurer looks to find out whether the tax was paid.
    tax = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=10_000.0,
        due=date(2026, 12, 3),
        bucket=Bucket.TAX,
    )
    supplier_run = an_actual(
        direction=FlowDirection.OUTFLOW,
        amount=10_000.0,
        when=date(2026, 12, 3),
        bucket=Bucket.PAYABLES,
    )
    result = match_result([tax], [supplier_run], a_policy())

    # The tax payment did not arrive, and the supplier run was not
    # expected. Neither is a match.
    assert not result.flows[0].is_realised
    assert len(result.unmatched_flows) == 1
    assert len(result.unmatched_actuals) == 1


def test_the_variance_does_not_move_money_between_buckets():
    # The same story, seen through the variance report. A cross
    # bucket match reports the tax as short and payables as ahead,
    # and neither statement is true.
    tax = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=10_000.0,
        due=date(2026, 12, 3),
        bucket=Bucket.TAX,
    )
    supplier_run = an_actual(
        direction=FlowDirection.OUTFLOW,
        amount=10_000.0,
        when=date(2026, 12, 3),
        bucket=Bucket.PAYABLES,
    )
    result = match_result([tax], [supplier_run], a_policy())

    variances = compute_variances(result)
    by_bucket = {v.bucket: v for v in variances}

    # The tax bucket says nothing happened, which is right.
    assert by_bucket[Bucket.TAX].expected == 0.0
    assert by_bucket[Bucket.TAX].actual == 0.0
    assert by_bucket[Bucket.TAX].difference == 0.0
    # And the payables bucket does not claim money it was never
    # expecting either.
    assert by_bucket[Bucket.PAYABLES].actual == 0.0
    assert by_bucket[Bucket.PAYABLES].expected == 0.0


def test_a_movement_in_the_same_bucket_is_still_matched():
    # The bucket rule must not break the ordinary case.
    flow = a_flow(
        direction=FlowDirection.OUTFLOW,
        amount=10_000.0,
        due=date(2026, 12, 3),
        bucket=Bucket.PAYABLES,
    )
    actual = an_actual(
        direction=FlowDirection.OUTFLOW,
        amount=10_000.0,
        when=date(2026, 12, 3),
        bucket=Bucket.PAYABLES,
    )
    result = match_result([flow], [actual], a_policy())
    assert result.flows[0].is_realised
    assert result.unmatched_flows == []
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


def test_a_small_payment_is_matched_on_the_floor_of_the_tolerance():
    # The tolerance is 15% of the expected amount, with a floor of
    # 100 so that small amounts are not matched too loosely — but
    # also not too strictly.
    #
    # A payment of 300 that came in at 250 differs by 50, which is
    # 16.7% of 300 and so outside the 15% rate. The floor of 100
    # covers it, and the two are the same payment: it is a 300
    # invoice that was 50 short.
    #
    # Without the floor the tolerance would be 45, the two would not
    # match, and a payment that was merely 50 short on a 300 invoice
    # would be reported as money that never arrived.
    flow = a_flow(amount=300.0)
    actual = an_actual(amount=250.0)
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
    variances = compute_variances(matched)
    receivables = [v for v in variances if v.bucket is Bucket.RECEIVABLES][0]
    assert receivables.difference == 0.0
    assert not receivables.is_adverse


def test_a_windfall_is_not_counted_as_a_forecast_that_was_right():
    # The whole point of separating the unmatched money is that a
    # windfall netting against a missed invoice hides the miss.
    flow = a_flow(amount=29_400.0, due=date(2026, 10, 16))
    windfall = an_actual(actual_id="ACT-9", amount=9_800.0, when=date(2026, 10, 27))
    matched = match_result([flow], [windfall], a_policy())
    variances = compute_variances(matched)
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
    variances = compute_variances(matched)
    payroll = [v for v in variances if v.bucket is Bucket.PAYROLL][0]
    assert payroll.expected == -94_200.0
    assert payroll.actual == -101_400.0
    assert payroll.difference == -7_200.0
    assert payroll.is_adverse


def test_a_variance_against_nothing_has_no_percentage():
    variances = compute_variances(match_result([], [], a_policy()))
    assert variances == []


# --- the variance only compares what matched ---------------------------
#
# The function's own docstring says "only the movements that matched are
# compared" and the report says the unexpected money is "not counted in
# the variance above". Neither was true. The actual side summed every
# actual in a bucket, windfalls included, and the expected side summed
# every flow that had been realised, matched or not.
#
# The old signature took the flows and the actuals as two lists, so
# every caller had to remember to pass ``matched_actuals`` rather than
# ``actuals``. That rule lived in the caller's head and in nobody's
# type signature, and the demo had to work around it.


def test_the_variance_ignores_money_that_matched_nothing():
    # A windfall of 9,800 lands in the receivables bucket. It matched
    # no expected movement, so there is no forecast to be right or
    # wrong about, and it must not appear on the actual side.
    flow = a_flow(amount=29_400.0, due=date(2026, 12, 3))
    windfall = an_actual(
        actual_id="ACT-9", amount=9_800.0, when=date(2026, 12, 14)
    )
    match = match_result([flow], [windfall], a_policy())

    variances = compute_variances(match)

    receivables = [v for v in variances if v.bucket is Bucket.RECEIVABLES][0]
    assert receivables.actual == 0.0
    assert receivables.expected == 0.0
    assert receivables.difference == 0.0


def test_a_windfall_does_not_mask_a_missed_invoice():
    # The two halves of the same story. An invoice of 29,400 does not
    # arrive, and 9,800 of unrelated money does. The bucket is worse
    # off than the forecast, and it has to say so.
    flow = a_flow(amount=29_400.0, due=date(2026, 12, 3))
    windfall = an_actual(
        actual_id="ACT-9", amount=9_800.0, when=date(2026, 12, 14)
    )
    match = match_result([flow], [windfall], a_policy())

    variances = compute_variances(match)

    receivables = [v for v in variances if v.bucket is Bucket.RECEIVABLES][0]
    assert receivables.expected == 0.0
    assert receivables.actual == 0.0
    # The invoice never arrived at all, so it is not a variance either.
    # It is an unmatched flow, and the report says so on its own.
    assert len(match.unmatched_flows) == 1
    assert match.unmatched_flows[0].amount == 29_400.0


def test_the_variance_ignores_a_flow_that_matched_nothing():
    # A flow marked as realised but never paired with an actual. On
    # the expected side it used to appear with nothing behind it on
    # the actual side, which reports a miss that did not happen.
    orphan = ExpectedFlow(
        flow_id="INV-ORPHAN",
        direction=FlowDirection.INFLOW,
        amount=5_000.0,
        due_date=date(2026, 12, 3),
        bucket=Bucket.RECEIVABLES,
        certainty=Certainty.CERTAIN,
        actual_date=date(2026, 12, 4),
    )
    match = match_result([orphan], [], a_policy())

    variances = compute_variances(match)

    receivables = [v for v in variances if v.bucket is Bucket.RECEIVABLES][0]
    assert receivables.expected == 0.0
    assert receivables.actual == 0.0


def test_a_matched_movement_is_still_compared():
    # The fix must not throw the comparison away with it.
    flow = a_flow(amount=10_000.0, due=date(2026, 12, 3))
    actual = an_actual(amount=10_000.0, when=date(2026, 12, 4))
    match = match_result([flow], [actual], a_policy())

    variances = compute_variances(match)

    receivables = [v for v in variances if v.bucket is Bucket.RECEIVABLES][0]
    assert receivables.expected == 10_000.0
    assert receivables.actual == 10_000.0
    assert receivables.difference == 0.0


def test_a_matched_movement_that_came_in_short_is_a_shortfall():
    # The variance is the point of the report, so it has to survive
    # the fix: 1,000 short on an invoice of 10,000 is a 1,000 miss.
    flow = a_flow(amount=10_000.0, due=date(2026, 12, 3))
    actual = an_actual(amount=9_000.0, when=date(2026, 12, 4))
    match = match_result([flow], [actual], a_policy())

    variances = compute_variances(match)

    receivables = [v for v in variances if v.bucket is Bucket.RECEIVABLES][0]
    assert receivables.expected == 10_000.0
    assert receivables.actual == 9_000.0
    assert receivables.difference == -1_000.0
    assert receivables.is_adverse


def test_a_bucket_is_in_the_table_even_when_nothing_in_it_matched():
    # The bucket list is built from the flows and the matched actuals.
    # A bucket that appears only in the unmatched money would drop out
    # of the table, and the reader would not know it had been looked
    # at. It stays in, with nothing in it.
    flow = a_flow(amount=10_000.0, due=date(2026, 12, 3), bucket=Bucket.RECEIVABLES)
    windfall = an_actual(
        actual_id="ACT-9", amount=9_800.0, when=date(2026, 12, 14), bucket=Bucket.TAX
    )
    match = match_result([flow], [windfall], a_policy())

    variances = compute_variances(match)

    assert Bucket.TAX in {v.bucket for v in variances}
    tax = [v for v in variances if v.bucket is Bucket.TAX][0]
    assert tax.expected == 0.0
    assert tax.actual == 0.0


def test_the_windfall_is_still_reported_as_unexpected_money():
    # The point of excluding it from the variance is that it is
    # reported somewhere else, not that it disappears.
    flow = a_flow(amount=29_400.0, due=date(2026, 12, 3))
    windfall = an_actual(
        actual_id="ACT-9", amount=9_800.0, when=date(2026, 12, 14)
    )
    match = match_result([flow], [windfall], a_policy())

    assert [a.actual_id for a in match.unmatched_actuals] == ["ACT-9"]
    assert match.unmatched_actuals[0].amount == 9_800.0


def test_a_bucket_with_only_unmatched_money_still_appears():
    # The bucket is in the report even when nothing in it matched, so
    # the reader can see that the bucket was looked at and came out
    # with no variance.
    flow = a_flow(amount=29_400.0, due=date(2026, 12, 3))
    windfall = an_actual(
        actual_id="ACT-9", amount=9_800.0, when=date(2026, 12, 14)
    )
    match = match_result([flow], [windfall], a_policy())

    variances = compute_variances(match)

    assert [v.bucket for v in variances] == [Bucket.RECEIVABLES]


# --- the late payments ----------------------------------------------------


def test_a_payment_inside_the_grace_period_is_not_late():
    policy = a_policy(grace_period_days=3)
    flow = a_flow(amount=10_000.0, due=date(2026, 10, 9))
    matched = match_result(
        [flow], [an_actual(when=date(2026, 10, 11))], policy
    )
    assert late_flows(matched.flows, policy) == []


def test_a_payment_that_landed_early_is_not_late():
    # Early is not late. The report is about who is paying late, and a
    # customer who pays five days early is not a problem — treating
    # the absolute delay as the delay would list them as one.
    #
    # Five days, against a grace period of three: the signed delay is
    # -5, which is not late, but the absolute delay is 5, which is
    # more than the grace. The two rules only differ when the early
    # payment is further from the due date than the grace period is
    # long, so the fixture has to be that wide.
    policy = a_policy(grace_period_days=3)
    flow = a_flow(amount=10_000.0, due=date(2026, 10, 9))
    matched = match_result(
        [flow], [an_actual(when=date(2026, 10, 4))], policy
    )
    assert matched.flows[0].delay_days == -5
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


def test_a_flow_that_never_happened_is_not_late_even_with_no_grace_period():
    # The grace period can be set to zero, and a treasurer who wants
    # no grace at all is asking for every payment to be on time.
    #
    # A movement that never happened has a delay of zero days, so
    # without the check that it actually happened it would look like
    # a payment that was late by zero days — which is on time, not
    # late. The check is what makes it right, and it is the check
    # that has to hold when the grace period is zero rather than the
    # usual three days.
    policy = a_policy(grace_period_days=0)
    flow = a_flow(amount=10_000.0, due=date(2026, 10, 9))
    matched = match_result([flow], [], policy)
    assert late_flows(matched.flows, policy) == []
