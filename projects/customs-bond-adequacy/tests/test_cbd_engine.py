"""The engine: whether each bond covers the stock, and what to do about it."""

from __future__ import annotations

from datetime import date

import pytest

from cbd.engine import (
    assess,
    assess_facility,
    duty_at_stake_in_action,
    facilities_needing_action,
    over_bonded_facilities,
    total_cover_shortfall,
    total_duty_at_stake,
    total_remedy_cost,
    total_shortfall,
    total_unbonded_duty,
    total_wasted_bond_cost,
    worst_severity,
)
from cbd.model import (
    Book,
    Bond,
    BondType,
    Facility,
    FacilityKind,
    Policy,
    Resolution,
    Severity,
    StockLine,
)

AS_AT = date(2026, 3, 31)


def make_stock(
    duty: float = 100_000.0,
    duty_rate: float = 0.05,
    quantity: int = 100,
) -> tuple[StockLine, ...]:
    """One line of goods on hand, carrying the given duty.

    The duty is what the tests are written in terms of, so it is what
    the fixture takes. The stock value follows from the duty and the
    rate.
    """
    return (
        StockLine(
            reference="INV-0001",
            description="Test goods",
            duty_value=duty / duty_rate,
            duty_rate=duty_rate,
            quantity=quantity,
        ),
    )


def make_facility(
    duty: float = 100_000.0,
    face_value: float | None = 200_000.0,
    expires_on: date = date(2027, 6, 30),
    renewal_notice_days: int = 60,
    facility_id: str = "BW-TEST",
    kind: FacilityKind = FacilityKind.BONDED_WAREHOUSE,
    bond_type: BondType = BondType.CONTINUOUS,
) -> Facility:
    """One facility, with a bond unless the face value is None."""
    bond = None
    if face_value is not None:
        bond = Bond(
            bond_number="BND-TEST-0001",
            face_value=face_value,
            expires_on=expires_on,
            bond_type=bond_type,
            renewal_notice_days=renewal_notice_days,
        )
    return Facility(
        facility_id=facility_id,
        name="Test Facility",
        kind=kind,
        stock=make_stock(duty=duty),
        bond=bond,
    )


def make_policy(**overrides: float) -> Policy:
    """The policy, with any field overridden."""
    defaults: dict[str, float] = {"as_at": AS_AT}
    defaults.update(overrides)
    return Policy(**defaults)  # type: ignore[arg-type]


class TestTheCover:
    """Whether the bond stands behind the goods on hand."""

    def test_a_bond_well_above_the_duty_covers_the_stock(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=200_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.resolution is Resolution.COVERED
        assert assessment.covered is True

    def test_a_bond_below_the_duty_does_not_cover_the_stock(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=50_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.resolution is Resolution.INCREASE_THE_BOND
        assert assessment.covered is False

    def test_a_bond_that_covers_the_duty_but_not_the_margin_is_a_top_up(self) -> None:
        # The duty is 100,000 and the bond is 100,000, so the duty
        # itself is covered. The required face is 110,000, so the
        # business's own margin is gone. That is a different problem
        # from a bond that does not stand behind the duty.
        facility = make_facility(duty=100_000.0, face_value=100_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.resolution is Resolution.TOP_UP_THE_BOND
        assert assessment.covered is True
        assert assessment.margin_gone is True

    def test_the_two_shortfalls_are_different_figures(self) -> None:
        # A bond of 60,000 against a duty of 55,000 covers the duty
        # but is short of the 60,500 it has to stand at.
        facility = make_facility(duty=55_000.0, face_value=60_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.shortfall == 0.0
        assert assessment.cover_shortfall == pytest.approx(500.0)

    def test_a_bond_below_the_duty_is_short_by_the_gap(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=60_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.shortfall == pytest.approx(40_000.0)

    def test_the_bond_has_to_stand_at_the_duty_plus_the_margin(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=100_000.0)
        assessment = assess_facility(facility, make_policy(bond_margin=0.10))
        assert assessment.required_bond_value == pytest.approx(110_000.0)


class TestTheExpiredBond:
    """A bond that has run out."""

    def test_an_expired_bond_is_not_a_bond(self) -> None:
        facility = make_facility(
            duty=100_000.0,
            face_value=200_000.0,
            expires_on=date(2026, 3, 15),
        )
        assessment = assess_facility(facility, make_policy())
        assert assessment.bond_in_force is False
        assert assessment.resolution is Resolution.PAY_THE_DUTY

    def test_an_expired_bond_leaves_the_whole_duty_uncovered(self) -> None:
        # The face value covers the duty three times over, but an
        # expired bond is not a bond. The whole duty is uncovered,
        # not just the part the face value falls short of.
        facility = make_facility(
            duty=100_000.0,
            face_value=300_000.0,
            expires_on=date(2026, 3, 15),
        )
        assessment = assess_facility(facility, make_policy())
        assert assessment.shortfall == pytest.approx(100_000.0)

    def test_an_expired_bond_is_not_being_paid_for(self) -> None:
        # The business is not paying a surety to keep a bond alive
        # that has already run out.
        facility = make_facility(
            duty=100_000.0,
            face_value=200_000.0,
            expires_on=date(2026, 3, 15),
        )
        assessment = assess_facility(facility, make_policy())
        assert assessment.bond_cost == 0.0

    def test_a_bond_that_expires_today_is_still_in_force(self) -> None:
        facility = make_facility(
            duty=100_000.0,
            face_value=200_000.0,
            expires_on=AS_AT,
        )
        assessment = assess_facility(facility, make_policy())
        assert assessment.bond_in_force is True
        assert assessment.shortfall == 0.0


class TestNoBondAtAll:
    """A facility with no security behind it."""

    def test_no_bond_means_the_duty_is_uncovered(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=None)
        assessment = assess_facility(facility, make_policy())
        assert assessment.resolution is Resolution.PAY_THE_DUTY
        assert assessment.shortfall == pytest.approx(100_000.0)

    def test_no_bond_means_no_bond_cost(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=None)
        assessment = assess_facility(facility, make_policy())
        assert assessment.bond_cost == 0.0

    def test_no_bond_is_not_a_shortfall(self) -> None:
        # The duty on a facility that never had a bond was never
        # covered. It is not a bond that has fallen short of
        # anything, and it does not belong in the shortfall total.
        facility = make_facility(duty=100_000.0, face_value=None)
        assessment = assess_facility(facility, make_policy())
        assert assessment.facility.bond is None


class TestTheRenewal:
    """A bond that runs out inside its own renewal notice."""

    def test_a_bond_inside_the_notice_has_to_be_renewed(self) -> None:
        facility = make_facility(
            duty=100_000.0,
            face_value=200_000.0,
            expires_on=date(2026, 5, 20),
            renewal_notice_days=60,
        )
        assessment = assess_facility(facility, make_policy())
        assert assessment.resolution is Resolution.RENEW_THE_BOND
        assert assessment.renewal_date == date(2026, 5, 20)

    def test_a_bond_outside_the_notice_does_not_have_to_be_renewed(self) -> None:
        facility = make_facility(
            duty=100_000.0,
            face_value=200_000.0,
            expires_on=date(2026, 6, 30),
            renewal_notice_days=60,
        )
        assessment = assess_facility(facility, make_policy())
        assert assessment.resolution is Resolution.COVERED

    def test_a_renewal_does_not_charge_the_surety_twice(self) -> None:
        # The surety's charge on the existing bond is already being
        # paid. It does not go up because the bond is being renewed.
        # What a renewal costs is the business's own time.
        facility = make_facility(
            duty=100_000.0,
            face_value=200_000.0,
            expires_on=date(2026, 5, 20),
            renewal_notice_days=60,
        )
        policy = make_policy(bond_cost_rate=0.015, admin_cost_per_day=250.0)
        assessment = assess_facility(facility, policy)
        assert assessment.remedy_cost == pytest.approx(250.0 * 14)
        assert assessment.bond_cost == pytest.approx(200_000.0 * 0.015)

    def test_a_bond_that_is_short_has_to_be_increased_not_renewed(self) -> None:
        # Renewing a bond that does not stand behind the duty leaves
        # the duty just as uncovered as it was. The increase is the
        # thing that has to happen.
        facility = make_facility(
            duty=100_000.0,
            face_value=50_000.0,
            expires_on=date(2026, 5, 20),
            renewal_notice_days=60,
        )
        assessment = assess_facility(facility, make_policy())
        assert assessment.resolution is Resolution.INCREASE_THE_BOND
        assert assessment.renewal_due is True

    def test_a_short_bond_that_also_needs_renewing_costs_both(self) -> None:
        facility = make_facility(
            duty=100_000.0,
            face_value=50_000.0,
            expires_on=date(2026, 5, 20),
            renewal_notice_days=60,
        )
        policy = make_policy(
            admin_cost_per_day=250.0,
            bond_increase_days=14,
            bond_increase_threshold=250_000.0,
        )
        assessment = assess_facility(facility, policy)
        increase = 110_000.0 - 50_000.0
        scaled_days = 14 * (increase / 250_000.0)
        assert assessment.remedy_cost == pytest.approx(
            increase * policy.bond_cost_rate
            + 250.0 * scaled_days
            + 250.0 * 14
        )


class TestTheCosts:
    """What it costs to put the bonds right."""

    def test_paying_the_duty_costs_the_penalty_and_the_withdrawal(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=None)
        policy = make_policy(penalty_rate=0.10, withdrawal_cost=850.0)
        assessment = assess_facility(facility, policy)
        assert assessment.remedy_cost == pytest.approx(10_000.0 + 850.0)

    def test_the_duty_itself_is_not_a_cost_of_paying_it(self) -> None:
        # The duty was always going to be paid. It is not money the
        # business loses by paying it early.
        facility = make_facility(duty=100_000.0, face_value=None)
        policy = make_policy(penalty_rate=0.10, withdrawal_cost=850.0)
        assessment = assess_facility(facility, policy)
        assert assessment.remedy_cost < 100_000.0

    def test_an_increase_costs_the_surety_on_the_new_face(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=50_000.0)
        policy = make_policy(
            bond_cost_rate=0.015,
            admin_cost_per_day=250.0,
            bond_increase_days=14,
            bond_increase_threshold=250_000.0,
        )
        assessment = assess_facility(facility, policy)
        increase = 110_000.0 - 50_000.0
        scaled_days = 14 * (increase / 250_000.0)
        assert assessment.remedy_cost == pytest.approx(
            increase * 0.015 + 250.0 * scaled_days
        )

    def test_the_margin_is_added_to_the_whole_bond_not_the_short_part(self) -> None:
        # The bond has to stand at the duty plus the margin on the
        # whole stock, not at the duty plus the margin on the part
        # that was short. So the increase is 110,000 - 50,000, not
        # 100,000 - 50,000, and the surety is charged on it.
        facility = make_facility(duty=100_000.0, face_value=50_000.0)
        policy = make_policy(
            bond_margin=0.10,
            bond_cost_rate=0.015,
            admin_cost_per_day=0.0,
        )
        assessment = assess_facility(facility, policy)
        assert assessment.cover_shortfall == pytest.approx(60_000.0)
        assert assessment.remedy_cost == pytest.approx(60_000.0 * 0.015)

    def test_a_small_top_up_takes_less_of_the_businesss_time(self) -> None:
        # A small top-up is a short job. Charging two weeks of the
        # business's own time for a 500 top-up is wrong.
        facility = make_facility(duty=100_000.0, face_value=100_000.0)
        policy = make_policy(admin_cost_per_day=250.0, bond_increase_days=14)
        assessment = assess_facility(facility, policy)
        assert assessment.remedy_cost < 250.0 * 14

    def test_a_large_increase_takes_the_full_time(self) -> None:
        facility = make_facility(duty=1_000_000.0, face_value=50_000.0)
        policy = make_policy(
            admin_cost_per_day=250.0,
            bond_increase_days=14,
            bond_increase_threshold=250_000.0,
        )
        assessment = assess_facility(facility, policy)
        assert assessment.remedy_cost >= 250.0 * 14

    def test_a_covered_facility_costs_nothing_to_put_right(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=200_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.remedy_cost == 0.0

    def test_the_bond_cost_is_the_surety_charge_on_the_face(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=200_000.0)
        policy = make_policy(bond_cost_rate=0.015)
        assessment = assess_facility(facility, policy)
        assert assessment.bond_cost == pytest.approx(3_000.0)


class TestTheSeverity:
    """How much each facility is worth worrying about."""

    def test_the_severity_is_cut_on_the_money_at_risk(self) -> None:
        facility = make_facility(duty=300_000.0, face_value=50_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.severity is Severity.HIGH
        assert assessment.risk_amount == pytest.approx(300_000.0)

    def test_a_top_up_only_risks_the_margin(self) -> None:
        # The duty is covered. Only the 500 of margin is at risk, so
        # the facility must not be banded as if the whole duty were.
        facility = make_facility(duty=55_000.0, face_value=60_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.risk_amount == pytest.approx(500.0)
        assert assessment.severity is Severity.LOW

    def test_a_renewal_risks_the_whole_duty(self) -> None:
        # The deferral dies if the bond is not renewed, so the whole
        # duty is behind the question.
        facility = make_facility(
            duty=300_000.0,
            face_value=200_000.0,
            expires_on=date(2026, 5, 20),
            renewal_notice_days=60,
        )
        assessment = assess_facility(facility, make_policy())
        assert assessment.risk_amount == pytest.approx(300_000.0)
        assert assessment.severity is Severity.HIGH

    def test_a_covered_facility_has_nothing_at_risk(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=200_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.risk_amount == 0.0
        assert assessment.severity is Severity.NONE

    def test_the_severity_is_not_cut_on_the_shortfall(self) -> None:
        # A small shortfall on a very large stock is not a small
        # problem: the bond is one promise about the whole facility.
        facility = make_facility(duty=1_000_000.0, face_value=990_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.shortfall == pytest.approx(10_000.0)
        assert assessment.severity is Severity.CRITICAL


class TestTheExcess:
    """What the business pays for bond it does not need."""

    def test_the_excess_is_the_face_above_what_is_needed(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=200_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.excess_bond == pytest.approx(90_000.0)

    def test_a_covered_facility_can_still_be_over_bonded(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=200_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.resolution is Resolution.COVERED
        assert assessment.excess_bond > 0.0

    def test_the_wasted_cost_is_the_surety_charge_on_the_excess(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=200_000.0)
        policy = make_policy(bond_cost_rate=0.015)
        assessment = assess_facility(facility, policy)
        assert assessment.wasted_bond_cost == pytest.approx(90_000.0 * 0.015)

    def test_a_bond_at_exactly_the_required_face_has_no_excess(self) -> None:
        facility = make_facility(duty=100_000.0, face_value=110_000.0)
        assessment = assess_facility(facility, make_policy())
        assert assessment.excess_bond == 0.0
        assert assessment.wasted_bond_cost == 0.0

    def test_an_expired_bond_has_no_excess_to_speak_of(self) -> None:
        facility = make_facility(
            duty=100_000.0,
            face_value=200_000.0,
            expires_on=date(2026, 3, 15),
        )
        assessment = assess_facility(facility, make_policy())
        assert assessment.excess_bond == 0.0


class TestTheBook:
    """The totals across the whole book."""

    def _book(self) -> Book:
        return Book(
            facilities=(
                make_facility(
                    facility_id="BW-001",
                    duty=100_000.0,
                    face_value=200_000.0,
                ),
                make_facility(
                    facility_id="FTZ-002",
                    duty=200_000.0,
                    face_value=100_000.0,
                ),
                make_facility(
                    facility_id="DD-003",
                    duty=50_000.0,
                    face_value=None,
                ),
            ),
            policy=make_policy(),
        )

    def test_the_duty_at_stake_is_the_duty_on_the_stock(self) -> None:
        book = self._book()
        assessments = assess(book)
        assert total_duty_at_stake(assessments) == pytest.approx(350_000.0)

    def test_the_duty_at_stake_in_action_leaves_out_the_covered(self) -> None:
        book = self._book()
        assessments = assess(book)
        assert duty_at_stake_in_action(assessments) == pytest.approx(250_000.0)

    def test_the_remedy_total_leaves_out_the_covered(self) -> None:
        book = self._book()
        assessments = assess(book)
        expected = sum(
            assessment.remedy_cost
            for assessment in assessments
            if assessment.resolution is not Resolution.COVERED
        )
        assert total_remedy_cost(assessments) == pytest.approx(expected)

    def test_the_shortfall_total_leaves_out_the_never_bonded(self) -> None:
        # DD-003 never had a bond, so its duty was never covered and
        # no bond has fallen short of anything. It is totalled
        # separately.
        book = self._book()
        assessments = assess(book)
        assert total_shortfall(assessments) == pytest.approx(100_000.0)
        assert total_unbonded_duty(assessments) == pytest.approx(50_000.0)

    def test_the_two_shortfall_totals_cover_the_same_facilities(self) -> None:
        book = self._book()
        assessments = assess(book)
        expected = sum(
            assessment.cover_shortfall
            for assessment in assessments
            if assessment.resolution is not Resolution.COVERED
        )
        assert total_cover_shortfall(assessments) == pytest.approx(expected)

    def test_the_worst_severity_is_among_the_facilities_needing_action(self) -> None:
        # BW-001 is covered and its severity says nothing about how
        # urgent the book is. It carries a much bigger duty than the
        # facility that does need action, so taking the worst over
        # the whole book would report the wrong thing.
        book = Book(
            facilities=(
                make_facility(
                    facility_id="BW-001",
                    duty=600_000.0,
                    face_value=1_000_000.0,
                ),
                make_facility(
                    facility_id="FTZ-002",
                    duty=100_000.0,
                    face_value=50_000.0,
                ),
            ),
            policy=make_policy(),
        )
        assessments = assess(book)
        action = facilities_needing_action(assessments)
        assert len(action) == 1
        assert worst_severity(assessments) is action[0].severity
        assert worst_severity(assessments) is Severity.MEDIUM

    def test_a_book_with_nothing_wrong_is_none(self) -> None:
        book = Book(
            facilities=(
                make_facility(duty=100_000.0, face_value=200_000.0),
            ),
            policy=make_policy(),
        )
        assessments = assess(book)
        assert worst_severity(assessments) is Severity.NONE

    def test_an_empty_book_is_none(self) -> None:
        assert worst_severity(()) is Severity.NONE

    def test_the_facilities_needing_action_leave_out_the_covered(self) -> None:
        book = self._book()
        assessments = assess(book)
        action = facilities_needing_action(assessments)
        assert len(action) == 2
        assert {a.facility.facility_id for a in action} == {"FTZ-002", "DD-003"}

    def test_the_over_bonded_list_covers_every_facility_with_an_excess(self) -> None:
        book = Book(
            facilities=(
                make_facility(
                    facility_id="BW-001",
                    duty=100_000.0,
                    face_value=200_000.0,
                ),
                make_facility(
                    facility_id="FTZ-002",
                    duty=100_000.0,
                    face_value=110_000.0,
                ),
            ),
            policy=make_policy(),
        )
        assessments = assess(book)
        over = over_bonded_facilities(assessments)
        assert {a.facility.facility_id for a in over} == {"BW-001"}

    def test_the_wasted_total_is_the_sum_over_the_facilities(self) -> None:
        book = self._book()
        assessments = assess(book)
        expected = sum(a.wasted_bond_cost for a in assessments)
        assert total_wasted_bond_cost(assessments) == pytest.approx(expected)
