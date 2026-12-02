"""Tests for the judgement: where a quota stands, and what it means.

The rules these pin down are the ones that are easy to get wrong:

- a quota has **three** numbers in it -- the limit, what everybody has
  used and what this business has used -- and they are not the same
  number;
- the **forecast is measured against the headroom**, which is what is
  left for this business;
- the **burn rate is measured against the days elapsed**, and a
  quota that runs out before the notice period is tight even when
  the forecast fits;
- a **tariff-rate quota does not stop trade** -- the goods over the
  cap are charged at the ordinary rate; and
- quantities in **different measures cannot be added together**.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from qta import (  # noqa: E402
    Consumption,
    Forecast,
    Measure,
    Policy,
    Quota,
    QuotaKind,
    QuotaLine,
    Severity,
    Status,
    assess,
)

POLICY = Policy(watch_threshold=0.80, tight_threshold=0.95, notice_days=30)

START = date(2026, 1, 1)
END = date(2026, 12, 31)
MID = date(2026, 6, 30)


def quota(
    quota_id: str = "Q-1",
    limit: float = 1000.0,
    used_by_all: float = 0.0,
    kind: QuotaKind = QuotaKind.ABSOLUTE,
    measure: Measure = Measure.UNITS,
    period_start: date = START,
    period_end: date = END,
) -> Quota:
    return Quota(
        quota_id=quota_id,
        description="widgets",
        tariff_code="1234",
        origin_country="Brazil",
        kind=kind,
        measure=measure,
        limit=limit,
        used_by_all=used_by_all,
        period_start=period_start,
        period_end=period_end,
    )


def line(
    quota_obj: Quota | None = None,
    consumed: float = 0.0,
    forecast_quantity: float | None = None,
    forecast_value: float | None = None,
    consumptions: tuple[Consumption, ...] = (),
    as_of: date = MID,
) -> QuotaLine:
    forecast = None
    if forecast_quantity is not None or forecast_value is not None:
        forecast = Forecast(
            quota_id=(quota_obj or quota()).quota_id,
            quantity=forecast_quantity or 0.0,
            value=forecast_value or 0.0,
        )
    # "Everybody has used" includes this business, so a fixture that
    # draws more than everybody has used is impossible data.
    return QuotaLine(
        quota=quota_obj or quota(),
        consumed=consumed,
        consumptions=consumptions,
        forecast=forecast,
        as_of=as_of,
    )


def verdict_of(one_line: QuotaLine, policy: Policy = POLICY):
    return assess((one_line,), policy).verdicts[0]


class TestTheThreeNumbers:
    def test_the_headroom_is_what_is_left_for_this_business(self):
        # The limit is 1000, everybody has used 600, this business has
        # used 200, so 400 is left -- and only 200 of it is this
        # business's to draw on.
        q = quota(limit=1000.0, used_by_all=600.0)
        one = line(q, consumed=200.0)
        assert one.available_to_business == pytest.approx(200.0)

    def test_the_headroom_is_not_the_quota_limit(self):
        q = quota(limit=1000.0, used_by_all=600.0)
        one = line(q, consumed=200.0)
        assert one.available_to_business != pytest.approx(q.limit)

    def test_the_headroom_is_not_what_is_left_for_everybody(self):
        q = quota(limit=1000.0, used_by_all=600.0)
        one = line(q, consumed=200.0)
        assert one.available_to_business != pytest.approx(q.remaining_for_all)

    def test_a_quota_used_up_by_everybody_has_nothing_left(self):
        q = quota(limit=1000.0, used_by_all=1000.0)
        assert q.remaining_for_all == pytest.approx(0.0)

    def test_the_remaining_quota_is_never_negative(self):
        # Everybody cannot have used more than the quota allows, and
        # the report must not have to work around a negative number.
        q = quota(limit=1000.0, used_by_all=1200.0)
        assert q.remaining_for_all == pytest.approx(0.0)

    def test_a_business_over_its_share_has_negative_headroom(self):
        # A negative headroom is a fact: the business is over. It has
        # to be shown, not clamped away.
        q = quota(limit=1000.0, used_by_all=900.0)
        one = line(q, consumed=300.0)
        assert one.available_to_business == pytest.approx(-200.0)


class TestTheBurnRate:
    def test_the_burn_rate_is_measured_against_the_days_elapsed(self):
        # The defect: the burn rate was measured against the days in
        # the period, so a business that used 900 units in a month
        # looked as though it was spreading them over the year.
        q = quota(limit=1000.0)
        one = line(q, consumed=900.0, as_of=date(2026, 2, 1))
        assert one.days_elapsed == 32
        assert one.daily_burn == pytest.approx(900.0 / 32)

    def test_a_business_that_is_running_out_is_not_told_it_is_clear(self):
        # The defect: the forecast fitted, so the quota was called
        # clear, even though at the current pace it runs out in four
        # days.
        #
        # The other importers have taken 900 of the 1,000, so 100 are
        # left. This business has taken 50 of them, so 50 are left for
        # it. Its forecast of 50 fits -- but it drew those 50 in five
        # days, so the 50 go in another five, well inside the 30 days
        # of notice the business needs to find another source.
        q = quota(limit=1000.0, used_by_all=900.0)
        one = line(
            q,
            consumed=50.0,
            forecast_quantity=50.0,
            as_of=date(2026, 1, 6),
        )
        verdict = verdict_of(one)
        assert verdict.status is Status.TIGHT
        assert verdict.severity is Severity.HIGH

    def test_the_reason_names_the_pace_when_the_pace_is_the_problem(self):
        q = quota(limit=1000.0, used_by_all=900.0)
        one = line(
            q,
            consumed=50.0,
            forecast_quantity=50.0,
            as_of=date(2026, 1, 6),
        )
        reason = verdict_of(one).reason_text
        assert "per day" in reason or "a day" in reason
        assert "5 days" in reason or "6 days" in reason

    def test_a_quota_with_room_to_spare_is_clear(self):
        q = quota(limit=1000.0)
        one = line(q, consumed=100.0, forecast_quantity=50.0)
        verdict = verdict_of(one)
        assert verdict.status is Status.CLEAR
        assert verdict.severity is Severity.NONE


class TestTheForecast:
    def test_the_forecast_is_measured_against_the_headroom(self):
        # 400 was left for this business and the forecast is 600, so
        # 200 of it does not fit.
        q = quota(limit=1000.0, used_by_all=400.0)
        one = line(q, consumed=200.0, forecast_quantity=600.0)
        verdict = verdict_of(one)
        assert verdict.shortfall == pytest.approx(200.0)

    def test_a_forecast_that_fits_has_no_shortfall(self):
        q = quota(limit=1000.0, used_by_all=400.0)
        one = line(q, consumed=200.0, forecast_quantity=100.0)
        assert verdict_of(one).shortfall == pytest.approx(0.0)

    def test_a_quota_measured_in_value_is_compared_in_value(self):
        # The defect: a forecast of 40,000 units was compared against a
        # headroom of 2,000,000 dollars, because the forecast was
        # always read as a quantity.
        q = quota(limit=2_000_000.0, used_by_all=1_500_000.0, measure=Measure.VALUE)
        one = line(q, consumed=400_000.0, forecast_value=450_000.0)
        verdict = verdict_of(one)
        assert verdict.expected == pytest.approx(450_000.0)
        assert verdict.headroom == pytest.approx(100_000.0)
        assert verdict.shortfall == pytest.approx(350_000.0)

    def test_a_quota_measured_in_units_is_compared_in_units(self):
        q = quota(limit=1000.0, used_by_all=400.0)
        one = line(q, consumed=200.0, forecast_quantity=600.0)
        verdict = verdict_of(one)
        assert verdict.expected == pytest.approx(600.0)
        assert verdict.shortfall == pytest.approx(200.0)


class TestTheStatus:
    def test_a_quota_that_has_been_breached_is_breached(self):
        q = quota(limit=1000.0)
        one = line(q, consumed=1200.0)
        verdict = verdict_of(one)
        assert verdict.status is Status.BREACHED
        assert verdict.severity is Severity.CRITICAL

    def test_a_quota_used_up_by_everybody_is_exhausted(self):
        q = quota(limit=1000.0, used_by_all=1000.0)
        one = line(q, consumed=100.0)
        assert verdict_of(one).status is Status.EXHAUSTED

    def test_a_quota_whose_period_has_ended_cannot_be_drawn_on(self):
        # The forecast says 200 more, but the period is over.
        q = quota(limit=1000.0, period_start=date(2026, 1, 1), period_end=date(2026, 5, 31))
        one = line(q, consumed=100.0, forecast_quantity=200.0, as_of=date(2026, 6, 30))
        verdict = verdict_of(one)
        assert verdict.status is Status.EXHAUSTED
        assert "ended" in verdict.reason_text

    def test_a_quota_needing_more_notice_than_it_has_is_watched(self):
        # The period ends in 10 days and the business needs 30 days of
        # notice to find another source.
        q = quota(limit=1000.0, period_start=date(2026, 1, 1), period_end=date(2026, 7, 10))
        one = line(q, consumed=100.0, as_of=date(2026, 7, 1))
        assert verdict_of(one).status is Status.WATCH

    def test_a_tight_quota_is_reachable(self):
        # The defect: the tight threshold was compared against a share
        # of a share, so TIGHT could never be reached.
        q = quota(limit=1000.0, used_by_all=800.0)
        one = line(q, consumed=100.0, forecast_quantity=150.0)
        assert verdict_of(one).status is Status.TIGHT


class TestTheTwoKindsOfProblem:
    def test_a_tariff_rate_quota_does_not_stop_trade(self):
        # The defect: a tariff-rate quota that was used up was filed
        # under "what stops trade", but the goods can still be
        # imported -- at the ordinary rate.
        q = quota(limit=1000.0, used_by_all=900.0, kind=QuotaKind.TARIFF_RATE)
        one = line(q, consumed=200.0)
        verdict = verdict_of(one)
        assert verdict.status is Status.EXHAUSTED
        assert verdict.is_blocking is False
        assert verdict.costs_money is True

    def test_an_absolute_quota_does_stop_trade(self):
        q = quota(limit=1000.0, used_by_all=900.0)
        one = line(q, consumed=200.0)
        verdict = verdict_of(one)
        assert verdict.is_blocking is True
        assert verdict.costs_money is False

    def test_a_tariff_rate_quota_that_is_used_up_is_not_critical(self):
        # Nothing is stopped, so it cannot be the most severe thing
        # in the book.
        q = quota(limit=1000.0, used_by_all=1000.0, kind=QuotaKind.TARIFF_RATE)
        one = line(q, consumed=100.0)
        assert verdict_of(one).severity is Severity.HIGH

    def test_a_tariff_rate_quota_says_the_rate_is_gone_not_the_goods(self):
        q = quota(limit=1000.0, used_by_all=900.0, kind=QuotaKind.TARIFF_RATE)
        one = line(q, consumed=200.0)
        reason = verdict_of(one).reason_text
        assert "preferential rate" in reason
        assert "nothing left" not in reason

    def test_the_book_separates_the_blocked_from_the_costing(self):
        blocked_q = quota("Q-A", limit=1000.0, used_by_all=900.0)
        costing_q = quota(
            "Q-B", limit=1000.0, used_by_all=900.0, kind=QuotaKind.TARIFF_RATE
        )
        the_book = assess(
            (
                line(blocked_q, consumed=200.0),
                line(costing_q, consumed=200.0),
            ),
            POLICY,
        )
        assert [v.quota.quota_id for v in the_book.blocking] == ["Q-A"]
        assert [v.quota.quota_id for v in the_book.costing] == ["Q-B"]


class TestTheTwoDraws:
    def test_the_quota_is_over_by_both_draws_together(self):
        # The other importers took 900 and this business took 1,350,
        # so 2,250 has been drawn against a quota of 1,200.
        q = quota(limit=1200.0, used_by_all=900.0)
        one = line(q, consumed=1350.0)
        assert one.oversubscribed == pytest.approx(1050.0)

    def test_a_quota_that_is_not_over_drawn_is_not_over(self):
        q = quota(limit=1000.0, used_by_all=400.0)
        one = line(q, consumed=200.0)
        assert one.oversubscribed == pytest.approx(0.0)

    def test_the_business_overdraw_is_its_own_and_not_the_crowds(self):
        # The business drew 1,350 against a limit of 1,200, so it is
        # 150 over the cap on its own account.
        q = quota(limit=1200.0, used_by_all=900.0)
        one = line(q, consumed=1350.0)
        assert one.overdrawn == pytest.approx(150.0)

    def test_a_business_inside_the_cap_is_not_overdrawn(self):
        # The others have used up the quota, but this business has not
        # gone over the cap on its own account.
        q = quota(limit=800.0, used_by_all=800.0)
        one = line(q, consumed=610.0)
        assert one.overdrawn == pytest.approx(0.0)
        assert one.oversubscribed == pytest.approx(610.0)


class TestTheTotals:
    def test_quantities_in_different_measures_are_not_added_together(self):
        # The defect: the shortfall was summed across quotas in
        # different measures, so tonnes and dollars were added
        # together into a number that meant nothing.
        units_q = quota("Q-A", limit=1000.0, used_by_all=400.0)
        value_q = quota(
            "Q-B", limit=2_000_000.0, used_by_all=1_500_000.0, measure=Measure.VALUE
        )
        the_book = assess(
            (
                line(units_q, consumed=200.0, forecast_quantity=600.0),
                line(value_q, consumed=400_000.0, forecast_value=450_000.0),
            ),
            POLICY,
        )
        by_measure = the_book.shortfall_by_measure
        assert by_measure[Measure.UNITS] == pytest.approx(200.0)
        assert by_measure[Measure.VALUE] == pytest.approx(350_000.0)

    def test_the_headroom_is_also_kept_apart_by_measure(self):
        units_q = quota("Q-A", limit=1000.0, used_by_all=400.0)
        value_q = quota(
            "Q-B", limit=2_000_000.0, used_by_all=1_500_000.0, measure=Measure.VALUE
        )
        the_book = assess(
            (
                line(units_q, consumed=200.0),
                line(value_q, consumed=400_000.0),
            ),
            POLICY,
        )
        by_measure = the_book.headroom_by_measure
        assert by_measure[Measure.UNITS] == pytest.approx(400.0)
        assert by_measure[Measure.VALUE] == pytest.approx(100_000.0)


class TestTheOrder:
    def test_the_worst_quota_comes_first(self):
        # The defect: the list was ordered by status, and the status
        # and the severity do not always agree.
        #
        # Q-TARIFF is a tariff-rate quota that has been breached. It
        # is high severity, because nothing is stopped -- the goods
        # still come in, at the ordinary rate.
        #
        # Q-ABSOLUTE is an absolute quota that has been used up. It is
        # critical, because the goods cannot come in at all.
        #
        # The status order puts the breached one first, because
        # BREACHED comes before EXHAUSTED. The severity order puts the
        # absolute one first, and the severity order is the right one:
        # the quota that stops the goods is the worse of the two.
        tariff = quota(
            "Q-TARIFF",
            limit=1000.0,
            used_by_all=0.0,
            kind=QuotaKind.TARIFF_RATE,
        )
        absolute = quota("Q-ABSOLUTE", limit=1000.0, used_by_all=1000.0)
        the_book = assess(
            (
                line(tariff, consumed=1200.0),
                line(absolute, consumed=100.0),
            ),
            POLICY,
        )
        assert the_book.verdicts[0].quota.quota_id == "Q-ABSOLUTE"
        assert the_book.verdicts[0].severity is Severity.CRITICAL

    def test_a_critical_quota_comes_before_a_high_one(self):
        # The same disagreement, without a tariff-rate quota in it.
        # The tight one is high severity and the breached one is
        # critical, so the breached one comes first even though the
        # status order would put the tight one first.
        critical = quota("Q-CRITICAL", limit=1000.0, used_by_all=0.0)
        high = quota("Q-HIGH", limit=1000.0, used_by_all=950.0)
        the_book = assess(
            (
                line(high, consumed=40.0, forecast_quantity=50.0),
                line(critical, consumed=1200.0),
            ),
            POLICY,
        )
        assert the_book.verdicts[0].quota.quota_id == "Q-CRITICAL"


class TestTheReason:
    def test_the_reason_names_the_three_numbers(self):
        q = quota(limit=1000.0, used_by_all=600.0)
        one = line(q, consumed=200.0)
        reason = verdict_of(one).reason_text
        assert "200.00" in reason

    def test_the_reason_for_a_breach_names_the_overage(self):
        q = quota(limit=1000.0)
        one = line(q, consumed=1200.0)
        reason = verdict_of(one).reason_text
        assert "200.00" in reason
        assert "over the cap" in reason

    def test_the_reason_for_a_shortfall_says_what_does_not_fit(self):
        q = quota(limit=1000.0, used_by_all=400.0)
        one = line(q, consumed=200.0, forecast_quantity=600.0)
        reason = verdict_of(one).reason_text
        assert "200.00" in reason
        assert "cannot be imported" in reason

    def test_the_reason_for_a_used_up_quota_names_both_draws(self):
        # The defect: the reason said the quota had been used up "by
        # everyone", which is wrong twice: the number is only the
        # other importers, and this business drew its own share on top.
        q = quota(limit=800.0, used_by_all=800.0)
        one = line(q, consumed=610.0)
        reason = verdict_of(one).reason_text
        assert "other importers" in reason
        assert "800.00" in reason
        assert "610.00" in reason
        assert "everyone" not in reason

    def test_the_reason_for_a_used_up_tariff_rate_quota_names_both_draws(self):
        # The defect: the reason said the business "has taken it", but
        # it took more than was left, and saying so hid the excess.
        q = quota(limit=5000.0, used_by_all=4200.0, kind=QuotaKind.TARIFF_RATE)
        one = line(q, consumed=900.0)
        reason = verdict_of(one).reason_text
        assert "other importers" in reason
        assert "900.00" in reason
        assert "has taken it" not in reason

    def test_a_clear_quota_says_so(self):
        q = quota(limit=1000.0)
        one = line(q, consumed=100.0, forecast_quantity=50.0)
        reason = verdict_of(one).reason_text
        assert "fits" in reason
