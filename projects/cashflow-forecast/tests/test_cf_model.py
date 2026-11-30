"""The model: weeks, flows and the policy."""

from datetime import date, timedelta

import pytest

from cashflow_forecast import (
    Bucket,
    Certainty,
    ExpectedFlow,
    FlowDirection,
    ForecastPolicy,
    OpeningPosition,
    build_weeks,
    week_start,
)


def test_a_week_starts_on_the_monday():
    # The 30th of November 2026 is a Monday, so it starts its own week.
    assert week_start(date(2026, 11, 30)) == date(2026, 11, 30)


def test_a_midweek_date_rolls_back_to_the_monday():
    # A Wednesday belongs to the week that began on the Monday.
    assert week_start(date(2026, 12, 2)) == date(2026, 11, 30)


def test_a_sunday_is_in_the_week_that_began_on_the_monday():
    # Sunday is the last day of the week, not the start of the next.
    assert week_start(date(2026, 12, 6)) == date(2026, 11, 30)


def test_a_week_ends_on_the_sunday():
    week = build_weeks(date(2026, 11, 30), 1)[0]
    assert week.end == date(2026, 12, 6)


def test_a_week_contains_a_date_inside_it():
    week = build_weeks(date(2026, 11, 30), 1)[0]
    assert week.contains(date(2026, 12, 3))
    assert not week.contains(date(2026, 12, 7))


def test_the_horizon_produces_the_requested_number_of_weeks():
    weeks = build_weeks(date(2026, 11, 30), 13)
    assert len(weeks) == 13


def test_the_weeks_are_contiguous():
    weeks = build_weeks(date(2026, 11, 30), 4)
    for first, second in zip(weeks, weeks[1:]):
        assert second.start == first.start + timedelta(weeks=1)


def test_a_zero_horizon_produces_no_weeks():
    assert build_weeks(date(2026, 11, 30), 0) == []


def test_a_flow_holds_its_direction_and_amount_separately():
    # The amount is always positive and the direction says which way it
    # goes, so the two can never cancel out by accident.
    flow = ExpectedFlow(
        flow_id="INV-1",
        direction=FlowDirection.OUTFLOW,
        amount=1000.0,
        due_date=date(2026, 12, 1),
        bucket=Bucket.PAYABLES,
    )
    assert flow.amount == 1000.0
    assert flow.signed_amount == -1000.0


def test_an_inflow_signs_positive():
    flow = ExpectedFlow(
        flow_id="INV-1",
        direction=FlowDirection.INFLOW,
        amount=1000.0,
        due_date=date(2026, 12, 1),
        bucket=Bucket.RECEIVABLES,
    )
    assert flow.signed_amount == 1000.0


def test_a_flow_that_has_not_happened_is_not_realised():
    flow = ExpectedFlow(
        flow_id="INV-1",
        direction=FlowDirection.INFLOW,
        amount=1000.0,
        due_date=date(2026, 12, 1),
        bucket=Bucket.RECEIVABLES,
    )
    assert not flow.is_realised
    assert flow.delay_days == 0


def test_a_realised_flow_records_how_late_it_was():
    flow = ExpectedFlow(
        flow_id="INV-1",
        direction=FlowDirection.INFLOW,
        amount=1000.0,
        due_date=date(2026, 12, 1),
        bucket=Bucket.RECEIVABLES,
        actual_date=date(2026, 12, 5),
    )
    assert flow.is_realised
    assert flow.delay_days == 4


def test_certainty_decides_how_late_a_flow_usually_lands():
    # A certain flow happens on the day it is due. A speculative one
    # typically does not.
    assert Certainty.CERTAIN.timing_days == 0
    assert Certainty.PROBABLE.timing_days == 7
    assert Certainty.SPECULATIVE.timing_days == 21


def test_the_expected_date_adds_the_certainty_delay():
    flow = ExpectedFlow(
        flow_id="INV-1",
        direction=FlowDirection.INFLOW,
        amount=1000.0,
        due_date=date(2026, 12, 1),
        bucket=Bucket.RECEIVABLES,
        certainty=Certainty.PROBABLE,
    )
    assert flow.expected_date == date(2026, 12, 8)


def test_liquidity_is_the_cash_plus_the_facility():
    position = OpeningPosition(cash_at_bank=20_000.0, overdraft_limit=100_000.0)
    assert position.liquidity == 120_000.0


def test_a_position_with_no_facility_is_just_the_cash():
    position = OpeningPosition(cash_at_bank=20_000.0)
    assert position.liquidity == 20_000.0


def test_the_policy_carries_the_treasurers_choices():
    policy = ForecastPolicy(minimum_cash=50_000.0, horizon_weeks=13)
    assert policy.minimum_cash == 50_000.0
    assert policy.horizon_weeks == 13


def test_a_flow_id_is_unique_enough_to_be_a_key():
    # The ids are the join key to the actual movements, so they have to
    # survive a round trip through the model.
    flow = ExpectedFlow(
        flow_id="INV-4310",
        direction=FlowDirection.INFLOW,
        amount=1.0,
        due_date=date(2026, 12, 1),
        bucket=Bucket.RECEIVABLES,
    )
    assert flow.flow_id == "INV-4310"


@pytest.mark.parametrize(
    "amount,expected_sign",
    [(0.0, 1), (0.01, 1), (1_000_000.0, 1)],
)
def test_the_sign_follows_the_direction_not_the_amount(amount, expected_sign):
    flow = ExpectedFlow(
        flow_id="X",
        direction=FlowDirection.INFLOW,
        amount=amount,
        due_date=date(2026, 12, 1),
        bucket=Bucket.RECEIVABLES,
    )
    assert flow.signed_amount == amount * expected_sign
