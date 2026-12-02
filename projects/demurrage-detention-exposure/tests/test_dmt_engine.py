"""What the engine works out.

The tests here pin the arithmetic and the judgement. Each one names a
rule that has to hold, because each one corresponds to a way a bill has
been read wrong in practice.
"""

from __future__ import annotations

from datetime import date

import pytest

from dmt.engine import (
    assess,
    assess_charge,
    chargeable_window,
    charges_still_running,
    charges_to_contest,
    double_counted_days,
    next_day_cost,
    tariff_amount,
    total_billed,
    total_correct,
    total_overcharge,
    total_still_running,
    total_undercharge,
    total_worth_contesting,
    weekly_exposure,
    worst_severity,
)
from dmt.model import (
    Charge,
    ChargeKind,
    Container,
    ContainerType,
    Party,
    Policy,
    Resolution,
    Severity,
    Tariff,
    TariffBand,
    TariffTable,
)

AS_AT = date(2026, 3, 31)


def make_policy(**overrides) -> Policy:
    """A policy, with whatever the test needs changed."""
    fields = {
        "as_at": AS_AT,
        "charge_back_days": 30,
        "contest_threshold": 500.0,
        "critical_value": 5_000.0,
        "high_value": 2_000.0,
        "medium_value": 500.0,
        "contest_cost": 150.0,
    }
    fields.update(overrides)
    return Policy(**fields)


def make_container(**overrides) -> Container:
    """A container, with whatever the test needs changed."""
    fields = {
        "reference": "DMTU-0000001",
        "container_type": ContainerType.DRY_40,
        "released_on": date(2026, 3, 10),
        "picked_up_on": date(2026, 3, 15),
        "returned_on": date(2026, 3, 20),
        "liable_party": Party.CONSIGNEE,
        "note": "",
    }
    fields.update(overrides)
    return Container(**fields)


def make_tariff(**overrides) -> Tariff:
    """A dry 40 foot demurrage tariff, with whatever the test changes."""
    fields = {
        "kind": ChargeKind.DEMURRAGE,
        "container_type": ContainerType.DRY_40,
        "free_days": 5,
        "bands": (
            TariffBand(from_day=1, per_day=75.0),
            TariffBand(from_day=6, per_day=150.0),
        ),
        "cap": None,
    }
    fields.update(overrides)
    return Tariff(**fields)


def make_tariffs(tariff: Tariff | None = None) -> TariffTable:
    """A table holding one tariff."""
    the_tariff = tariff if tariff is not None else make_tariff()
    return TariffTable(
        tariffs={(the_tariff.kind, the_tariff.container_type): the_tariff}
    )


def make_detention_tariff(**overrides) -> Tariff:
    """A dry 40 foot detention tariff, with whatever the test changes."""
    fields = {
        "kind": ChargeKind.DETENTION,
        "container_type": ContainerType.DRY_40,
        "free_days": 7,
        "bands": (
            TariffBand(from_day=1, per_day=50.0),
            TariffBand(from_day=6, per_day=100.0),
        ),
        "cap": None,
    }
    fields.update(overrides)
    return Tariff(**fields)


def make_detention_tariffs(**overrides) -> TariffTable:
    """A table holding a detention tariff."""
    return make_tariffs(make_detention_tariff(**overrides))


def make_both_tariffs() -> TariffTable:
    """A table holding a demurrage and a detention tariff."""
    return TariffTable(
        tariffs={
            (ChargeKind.DEMURRAGE, ContainerType.DRY_40): make_tariff(),
            (ChargeKind.DETENTION, ContainerType.DRY_40): make_detention_tariff(),
        }
    )


def make_charge(**overrides) -> Charge:
    """A charge, with whatever the test needs changed."""
    fields = {
        "container": make_container(),
        "kind": ChargeKind.DEMURRAGE,
        "from_day": date(2026, 3, 10),
        "to_day": date(2026, 3, 15),
        "billed_days": 6,
        "billed_amount": 75.0,
        "note": "",
    }
    fields.update(overrides)
    return Charge(**fields)


def make_running_container() -> Container:
    """A container that is still out with the customer.

    It has been picked up, so it is out of the terminal, but it has not
    come back. This is the case that keeps costing money.
    """
    return make_container(
        released_on=date(2026, 3, 1),
        picked_up_on=date(2026, 3, 2),
        returned_on=None,
    )


class TestTheChargeableWindow:
    """Which days can actually be charged."""

    def test_the_free_days_come_off_the_start(self):
        charge = make_charge()
        tariff = make_tariff(free_days=5)
        chargeable, _ = chargeable_window(charge, tariff, make_policy())
        # Six days present, five free, one chargeable.
        assert chargeable == 1

    def test_a_window_inside_the_free_time_charges_nothing(self):
        charge = make_charge(to_day=date(2026, 3, 12))
        tariff = make_tariff(free_days=5)
        chargeable, _ = chargeable_window(charge, tariff, make_policy())
        assert chargeable == 0

    def test_demurrage_stops_when_the_container_is_picked_up(self):
        container = make_container(picked_up_on=date(2026, 3, 12))
        charge = make_charge(container=container, to_day=date(2026, 3, 20))
        tariff = make_tariff(free_days=0)
        chargeable, _ = chargeable_window(charge, tariff, make_policy())
        # Present from the tenth to the twelfth, three days.
        assert chargeable == 3

    def test_demurrage_starts_at_the_first_day_of_the_window(self):
        # The bill is the only account of when the container arrived, so
        # the window starts where the bill says it starts.
        charge = make_charge(from_day=date(2026, 3, 10), to_day=date(2026, 3, 12))
        tariff = make_tariff(free_days=0)
        chargeable, _ = chargeable_window(charge, tariff, make_policy())
        assert chargeable == 3

    def test_detention_starts_when_the_container_was_released(self):
        container = make_container(
            released_on=date(2026, 3, 14), picked_up_on=date(2026, 3, 15)
        )
        charge = make_charge(
            container=container,
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 10),
            to_day=date(2026, 3, 16),
        )
        tariff = make_tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=0,
        )
        chargeable, _ = chargeable_window(charge, tariff, make_policy())
        # Released on the fourteenth, returned on the twentieth, so the
        # fourteenth, fifteenth and sixteenth are chargeable.
        assert chargeable == 3

    def test_detention_stops_when_the_container_goes_back(self):
        container = make_container(released_on=date(2026, 3, 10))
        charge = make_charge(
            container=container,
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 10),
            to_day=date(2026, 3, 25),
        )
        tariff = make_tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=0,
        )
        chargeable, _ = chargeable_window(charge, tariff, make_policy())
        # Out from the tenth to the twentieth, eleven days.
        assert chargeable == 11

    def test_a_window_that_ends_before_it_starts_charges_nothing(self):
        container = make_container(released_on=date(2026, 3, 20))
        charge = make_charge(
            container=container,
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 10),
            to_day=date(2026, 3, 15),
        )
        tariff = make_tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=0,
        )
        chargeable, _ = chargeable_window(charge, tariff, make_policy())
        assert chargeable == 0

    def test_a_window_of_no_days_charges_nothing(self):
        charge = make_charge(from_day=date(2026, 3, 15), to_day=date(2026, 3, 14))
        tariff = make_tariff()
        chargeable, _ = chargeable_window(charge, tariff, make_policy())
        assert chargeable == 0


class TestTheTariff:
    """What the tariff charges."""

    def test_no_days_costs_nothing(self):
        assert tariff_amount(make_tariff(), 0) == 0.0

    def test_the_first_band_covers_the_early_days(self):
        tariff = make_tariff()
        # Five days at seventy five.
        assert tariff_amount(tariff, 5) == pytest.approx(375.0)

    def test_the_second_band_covers_the_days_after_it(self):
        tariff = make_tariff()
        # Five at seventy five, then one at a hundred and fifty.
        assert tariff_amount(tariff, 6) == pytest.approx(525.0)

    def test_the_bands_are_counted_from_the_first_chargeable_day(self):
        # A band that starts at day six applies to the sixth chargeable
        # day, not the sixth day of the window. The free time is taken
        # off before the bands are counted, so a window of fifteen days
        # with five free days is ten chargeable days: five at the first
        # rate and five at the second.
        tariff = make_tariff(free_days=5)
        container = make_container(picked_up_on=date(2026, 3, 24))
        chargeable, _ = chargeable_window(
            make_charge(
                container=container,
                from_day=date(2026, 3, 10),
                to_day=date(2026, 3, 24),
                billed_days=15,
            ),
            tariff,
            make_policy(),
        )
        assert chargeable == 10
        assert tariff_amount(tariff, chargeable) == pytest.approx(5 * 75.0 + 5 * 150.0)

    def test_the_cap_stops_the_charge(self):
        tariff = make_tariff(cap=1_000.0)
        assert tariff_amount(tariff, 100) == 1_000.0

    def test_the_cap_does_not_cut_a_charge_below_it(self):
        tariff = make_tariff(cap=1_000.0)
        assert tariff_amount(tariff, 2) == pytest.approx(150.0)

    def test_a_tariff_with_no_cap_keeps_going(self):
        tariff = make_tariff()
        assert tariff_amount(tariff, 1000) > 1_000.0


class TestTheNextDayCost:
    """What tomorrow costs."""

    def test_a_charge_inside_the_free_time_costs_nothing_tomorrow(self):
        tariff = make_tariff(free_days=5)
        # Two days in, there are still three free days left, so
        # tomorrow costs nothing.
        assert next_day_cost(tariff, 2) == 0.0

    def test_the_day_after_the_free_time_costs_the_first_rate(self):
        tariff = make_tariff(free_days=5)
        # Five days in, the free time is used up, so tomorrow is the
        # first chargeable day.
        assert next_day_cost(tariff, 5) == 75.0

    def test_a_charge_that_has_started_costs_the_first_rate(self):
        tariff = make_tariff(free_days=0)
        assert next_day_cost(tariff, 0) == 75.0

    def test_a_charge_past_the_first_band_costs_the_second_rate(self):
        tariff = make_tariff(free_days=0)
        assert next_day_cost(tariff, 5) == 150.0

    def test_a_tariff_with_no_bands_costs_nothing(self):
        tariff = make_tariff(bands=())
        assert next_day_cost(tariff, 3) == 0.0


class TestTheWeeklyExposure:
    """What another week costs."""

    def test_a_week_at_one_rate_costs_seven_times_the_rate(self):
        tariff = make_tariff(free_days=0, bands=(TariffBand(from_day=1, per_day=50.0),))
        assert weekly_exposure(tariff, 0) == pytest.approx(350.0)

    def test_a_week_that_crosses_a_band_costs_more(self):
        # Five days at fifty, then two at a hundred: 450, not 350.
        tariff = make_tariff(
            free_days=0,
            bands=(
                TariffBand(from_day=1, per_day=50.0),
                TariffBand(from_day=6, per_day=100.0),
            ),
        )
        assert weekly_exposure(tariff, 0) == pytest.approx(450.0)

    def test_the_free_time_comes_off_the_week(self):
        # Two days in with five free days, so three free days are left
        # and four of the next seven are charged: four at seventy five.
        tariff = make_tariff(free_days=5)
        assert weekly_exposure(tariff, 2) == pytest.approx(4 * 75.0)

    def test_a_capped_charge_cannot_cost_more_than_the_cap(self):
        tariff = make_tariff(
            free_days=0,
            bands=(TariffBand(from_day=1, per_day=500.0),),
            cap=1_000.0,
        )
        assert weekly_exposure(tariff, 0) == pytest.approx(1_000.0)


class TestTheOvercharge:
    """What the carrier has billed too much."""

    def test_a_correct_charge_has_no_overcharge(self):
        charge = make_charge(billed_amount=75.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.overcharge == 0.0

    def test_a_charge_inside_the_free_time_is_an_overcharge(self):
        charge = make_charge(
            from_day=date(2026, 3, 10),
            to_day=date(2026, 3, 12),
            billed_amount=300.0,
        )
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.correct_amount == 0.0
        assert assessment.overcharge == pytest.approx(300.0)

    def test_a_charge_billed_under_the_tariff_is_an_undercharge(self):
        charge = make_charge(billed_amount=30.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.overcharge == pytest.approx(-45.0)


class TestTheWrongDays:
    """Days the carrier billed that were not chargeable."""

    def test_billing_more_days_than_are_chargeable_is_wrong(self):
        charge = make_charge(billed_days=10)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.wrong_days_billed is True

    def test_billing_the_chargeable_days_is_not_wrong(self):
        charge = make_charge(billed_days=1)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.wrong_days_billed is False

    def test_the_correct_days_are_the_chargeable_days(self):
        charge = make_charge(billed_days=10)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.correct_days == assessment.chargeable_days

    def test_the_money_can_be_right_while_the_days_are_wrong(self):
        # The carrier billed fifteen days but at a rate that comes to
        # the right figure. The money is right and the days are not.
        container = make_container(picked_up_on=date(2026, 3, 24))
        charge = make_charge(
            container=container,
            from_day=date(2026, 3, 10),
            to_day=date(2026, 3, 24),
            billed_days=15,
            billed_amount=1_125.0,
        )
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.overcharge == 0.0
        assert assessment.wrong_days_billed is True


class TestTheChargeBack:
    """Whether the bill can still be charged to the other party."""

    def test_a_bill_inside_the_window_can_still_be_charged_back(self):
        charge = make_charge(to_day=date(2026, 3, 20))
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.charge_back_expired is False

    def test_a_bill_past_the_window_cannot_be_charged_back(self):
        charge = make_charge(to_day=date(2026, 1, 1))
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.charge_back_expired is True

    def test_the_window_is_measured_from_the_bill(self):
        policy = make_policy(charge_back_days=30)
        # Exactly thirty days before the as-at date is still inside.
        charge = make_charge(to_day=date(2026, 3, 1))
        assessment = assess_charge(charge, make_tariffs(), policy)
        assert assessment.charge_back_expired is False


class TestTheResolution:
    """What has to be done about the charge."""

    def test_a_correct_charge_is_to_be_paid(self):
        charge = make_charge(billed_amount=75.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.resolution is Resolution.PAY_IT

    def test_a_big_overcharge_is_to_be_contested(self):
        charge = make_charge(billed_amount=1_000.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.resolution is Resolution.CONTEST_IT

    def test_a_small_overcharge_is_still_paid(self):
        charge = make_charge(billed_amount=80.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.overcharge == pytest.approx(5.0)
        assert assessment.resolution is Resolution.PAY_IT

    def test_a_running_charge_is_to_have_the_container_moved(self):
        charge = make_charge(
            container=make_running_container(),
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
            billed_amount=600.0,
        )
        assessment = assess_charge(
            charge, make_detention_tariffs(), make_policy()
        )
        assert assessment.resolution is Resolution.GET_THE_CONTAINER_OUT

    def test_a_running_and_overbilled_charge_still_has_to_be_contested(self):
        # Getting the container out stops the charge growing. It does
        # not recover the overcharge already billed, so the overcharge
        # is still contestable.
        charge = make_charge(
            container=make_running_container(),
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
            billed_amount=1_000.0,
        )
        assessment = assess_charge(
            charge, make_detention_tariffs(), make_policy()
        )
        # Twelve days present, seven free, five chargeable at fifty.
        assert assessment.correct_amount == pytest.approx(250.0)
        assert assessment.overcharge == pytest.approx(750.0)
        assert assessment.resolution is Resolution.GET_THE_CONTAINER_OUT
        assert assessment.worth_contesting is True

    def test_a_returned_container_is_not_running(self):
        charge = make_charge(to_day=AS_AT)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.still_running is False

    def test_a_charge_that_ended_before_the_as_at_date_is_not_running(self):
        charge = make_charge(to_day=date(2026, 3, 20))
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.still_running is False


class TestTheRunningMoney:
    """What a running charge is costing."""

    def test_a_stopped_charge_has_no_next_day_cost(self):
        charge = make_charge()
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.next_day_cost == 0.0

    def test_a_stopped_charge_has_no_weekly_exposure(self):
        charge = make_charge()
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.weekly_exposure == 0.0

    def test_a_running_charge_costs_the_next_day(self):
        charge = make_charge(
            container=make_running_container(),
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
        )
        assessment = assess_charge(
            charge, make_detention_tariffs(), make_policy()
        )
        # Twelve days present, seven free, five chargeable, so tomorrow
        # is the sixth chargeable day. The second band starts there.
        assert assessment.next_day_cost == 100.0

    def test_a_running_charge_costs_more_over_a_week(self):
        # A week of days that are all in the second band costs exactly
        # seven times the day's rate, so the figure has to cross a band
        # to be worth more than that.
        charge = make_charge(
            container=make_running_container(),
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 24),
            to_day=AS_AT,
        )
        assessment = assess_charge(
            charge, make_detention_tariffs(), make_policy()
        )
        # Eight days present, seven free, one chargeable. Tomorrow is
        # the second chargeable day and the week runs into the third
        # band, so the week costs more than seven times the day.
        assert assessment.next_day_cost == 50.0
        assert assessment.weekly_exposure > assessment.next_day_cost * 7

    def test_the_running_amount_is_what_it_has_cost_plus_the_week(self):
        charge = make_charge(
            container=make_running_container(),
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
        )
        assessment = assess_charge(
            charge, make_detention_tariffs(), make_policy()
        )
        expected = assessment.correct_amount + assessment.weekly_exposure
        assert assessment.running_amount == pytest.approx(expected)

    def test_a_capped_running_charge_stops_growing(self):
        tariff = make_tariff(
            free_days=0,
            bands=(TariffBand(from_day=1, per_day=500.0),),
            cap=1_000.0,
        )
        container = make_container(picked_up_on=None)
        charge = make_charge(container=container, to_day=AS_AT)
        assessment = assess_charge(charge, make_tariffs(tariff), make_policy())
        # The cap has been reached, so another week costs nothing.
        assert assessment.correct_amount == pytest.approx(1_000.0)
        assert assessment.weekly_exposure == 0.0


class TestTheSeverity:
    """The band, cut on the money at stake."""

    def test_a_charge_with_nothing_at_stake_is_none(self):
        charge = make_charge(billed_amount=75.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.severity is Severity.NONE

    def test_a_charge_below_the_medium_value_is_low(self):
        charge = make_charge(billed_amount=200.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.severity is Severity.LOW

    def test_a_charge_over_the_medium_value_is_medium(self):
        charge = make_charge(billed_amount=1_000.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.severity is Severity.MEDIUM

    def test_a_charge_over_the_high_value_is_high(self):
        charge = make_charge(billed_amount=3_000.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.severity is Severity.HIGH

    def test_a_charge_over_the_critical_value_is_critical(self):
        charge = make_charge(billed_amount=6_000.0)
        assessment = assess_charge(charge, make_tariffs(), make_policy())
        assert assessment.severity is Severity.CRITICAL

    def test_a_running_charge_is_banded_on_the_week_not_the_day(self):
        # The money at stake in a running charge is the week it would
        # cost, not the single day. A day is 150, which is low; the
        # week is 700, which is medium. The band has to follow the
        # week, or a container left for a week looks like a minor
        # problem.
        container = make_container(returned_on=None, picked_up_on=date(2026, 3, 2))
        charge = make_charge(
            container=container,
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
            billed_amount=250.0,
        )
        assessment = assess_charge(
            charge, make_detention_tariffs(), make_policy()
        )
        assert assessment.next_day_cost == 100.0
        assert assessment.weekly_exposure == pytest.approx(700.0)
        assert assessment.severity is Severity.MEDIUM


class TestTheNoTariff:
    """A charge that cannot arise."""

    def test_a_charge_with_no_tariff_is_refused(self):
        charge = make_charge(container=make_container(container_type=ContainerType.TANK_20))
        tariffs = make_tariffs()
        with pytest.raises(ValueError):
            assess_charge(charge, tariffs, make_policy())


class TestTheTotals:
    """The figures the report is built from."""

    def _book(self):
        charges = (
            make_charge(billed_amount=1_000.0),
            make_charge(billed_amount=75.0),
        )
        return assess(charges, make_tariffs(), make_policy())

    def test_the_billed_total_is_what_the_carrier_charged(self):
        assessments = self._book()
        assert total_billed(assessments) == pytest.approx(1_075.0)

    def test_the_correct_total_is_what_the_tariff_allows(self):
        assessments = self._book()
        assert total_correct(assessments) == pytest.approx(150.0)

    def test_the_overcharge_total_ignores_undercharges(self):
        assessments = self._book()
        assert total_overcharge(assessments) == pytest.approx(925.0)

    def test_the_undercharge_total_ignores_overcharges(self):
        assessments = self._book()
        assert total_undercharge(assessments) == pytest.approx(0.0)

    def test_the_worth_contesting_total_matches_the_list(self):
        # The headline figure and the list have to agree. A reader who
        # adds up the list has to arrive at the headline. The running
        # overcharge has to be in here, or the rule is never reached:
        # a running charge is also on the still-running list.
        container = make_running_container()
        charges = (
            make_charge(billed_amount=1_000.0),
            make_charge(
                container=container,
                kind=ChargeKind.DETENTION,
                from_day=date(2026, 3, 20),
                to_day=AS_AT,
                billed_amount=1_000.0,
            ),
        )
        assessments = assess(charges, make_both_tariffs(), make_policy())
        listed = sum(a.overcharge for a in charges_to_contest(assessments))
        assert total_worth_contesting(assessments) == pytest.approx(listed)
        assert len(charges_to_contest(assessments)) == 2

    def test_the_still_running_total_matches_the_list(self):
        container = make_container(returned_on=None, picked_up_on=None)
        charges = (
            make_charge(container=container, to_day=AS_AT),
            make_charge(),
        )
        assessments = assess(charges, make_tariffs(), make_policy())
        listed = sum(a.weekly_exposure for a in charges_still_running(assessments))
        assert total_still_running(assessments) == pytest.approx(listed)

    def test_a_running_overcharge_is_in_the_contest_list(self):
        # Getting the container out stops the charge growing. It does
        # not recover the overcharge, so the overcharge must still be
        # listed for contesting.
        charge = make_charge(
            container=make_running_container(),
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
            billed_amount=1_000.0,
        )
        assessments = assess((charge,), make_detention_tariffs(), make_policy())
        assert charges_to_contest(assessments) == assessments

    def test_the_worst_severity_is_the_worst_band(self):
        charges = (
            make_charge(billed_amount=100.0),
            make_charge(billed_amount=3_000.0),
        )
        assessments = assess(charges, make_tariffs(), make_policy())
        assert worst_severity(assessments) is Severity.HIGH

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_wrong_days_list_holds_the_charges_billed_for_them(self):
        charges = (
            make_charge(billed_days=10),
            make_charge(billed_days=1),
        )
        assessments = assess(charges, make_tariffs(), make_policy())
        assert len(double_counted_days(assessments)) == 1


class TestTheWholeBook:
    """The totals are the sum of the parts."""

    def test_the_billed_total_is_the_sum_of_the_billed_amounts(self):
        charges = (
            make_charge(billed_amount=1_000.0),
            make_charge(billed_amount=75.0),
            make_charge(billed_amount=500.0),
        )
        assessments = assess(charges, make_tariffs(), make_policy())
        expected = sum(a.billed_amount for a in assessments)
        assert total_billed(assessments) == pytest.approx(expected)

    def test_the_correct_total_is_the_sum_of_the_correct_amounts(self):
        charges = (
            make_charge(billed_amount=1_000.0),
            make_charge(billed_amount=75.0),
            make_charge(billed_amount=500.0),
        )
        assessments = assess(charges, make_tariffs(), make_policy())
        expected = sum(a.correct_amount for a in assessments)
        assert total_correct(assessments) == pytest.approx(expected)
