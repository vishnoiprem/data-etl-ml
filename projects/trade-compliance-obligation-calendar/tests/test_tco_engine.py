"""The judgement: what is wrong with each obligation."""

from __future__ import annotations

from datetime import date

import pytest

from tco.engine import (
    assess,
    assess_obligation,
    due_soon_obligations,
    obligations_needing_action,
    overdue_obligations,
    total_at_risk,
    total_cost_so_far,
    total_remedy_cost,
    total_scheduled,
    worst_severity,
)
from tco.model import (
    Consequence,
    Frequency,
    Obligation,
    ObligationKind,
    Policy,
    Resolution,
    Severity,
    Status,
)

AS_AT = date(2026, 3, 31)


def make_policy(**kwargs) -> Policy:
    """The policy under test."""
    return Policy(as_at=AS_AT, **kwargs)


def make_obligation(**kwargs) -> Obligation:
    """One obligation."""
    return Obligation(
        reference=kwargs.pop("reference", "OBL-001"),
        kind=kwargs.pop("kind", ObligationKind.DEFERRED_DUTY),
        due_on=kwargs.pop("due_on", date(2026, 3, 10)),
        frequency=kwargs.pop("frequency", Frequency.MONTHLY),
        consequence=kwargs.pop("consequence", Consequence.AUTOMATIC_DUTY),
        amount_at_risk=kwargs.pop("amount_at_risk", 20_000.0),
        daily_cost=kwargs.pop("daily_cost", 100.0),
        status=kwargs.pop("status", Status.OPEN),
        completed_on=kwargs.pop("completed_on", None),
        note=kwargs.pop("note", ""),
    )


class TestTheLateness:
    """Which obligations have been missed."""

    def test_an_obligation_past_its_due_date_is_overdue(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 3, 10)), make_policy()
        )
        assert assessment.overdue is True
        assert assessment.days_overdue == 21

    def test_an_obligation_due_today_is_not_overdue(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 3, 31)), make_policy()
        )
        assert assessment.overdue is False
        assert assessment.days_overdue == 0
        assert assessment.days_until_due == 0

    def test_an_obligation_in_the_future_is_not_overdue(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 6, 30)), make_policy()
        )
        assert assessment.overdue is False
        assert assessment.days_until_due == 91

    def test_an_obligation_that_was_done_is_not_overdue(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 10),
                status=Status.MET,
                completed_on=date(2026, 3, 5),
            ),
            make_policy(),
        )
        assert assessment.overdue is False
        assert assessment.days_overdue == 0

    def test_an_obligation_that_was_done_late_records_the_delay(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 10),
                status=Status.MET,
                completed_on=date(2026, 3, 25),
            ),
            make_policy(),
        )
        assert assessment.overdue is False
        assert assessment.completed_late is True
        assert assessment.days_overdue == 15

    def test_an_obligation_that_does_not_apply_is_not_overdue(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 1, 1), status=Status.NOT_APPLICABLE),
            make_policy(),
        )
        assert assessment.overdue is False
        assert assessment.days_until_due < 0


class TestTheLeadTime:
    """Which obligations are due soon."""

    def test_one_inside_the_lead_time_is_due_soon(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 4, 10)), make_policy(lead_days=14)
        )
        assert assessment.due_soon is True
        assert assessment.days_until_due == 10

    def test_one_outside_the_lead_time_is_not_due_soon(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 4, 30)), make_policy(lead_days=14)
        )
        assert assessment.due_soon is False
        assert assessment.days_until_due == 30

    def test_one_that_is_overdue_is_not_due_soon(self) -> None:
        # It is already late. Calling it "due soon" as well would put
        # it in two lists in the report, and the wrong one first.
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 3, 1)), make_policy(lead_days=14)
        )
        assert assessment.overdue is True
        assert assessment.due_soon is False

    def test_one_that_has_been_done_is_not_due_soon(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 4, 10),
                status=Status.MET,
                completed_on=date(2026, 4, 1),
            ),
            make_policy(lead_days=14),
        )
        assert assessment.due_soon is False


class TestTheMoneyAtStake:
    """What is at risk, and what is merely coming."""

    def test_an_overdue_obligation_has_its_value_at_stake(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 3, 1), amount_at_risk=20_000.0),
            make_policy(),
        )
        assert assessment.risk_amount == pytest.approx(20_000.0 + 30 * 100.0)

    def test_an_obligation_that_is_still_to_do_has_nothing_at_stake(self) -> None:
        # It has time to be done. Calling it at risk would put the
        # whole future book on the headline number.
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 6, 30), amount_at_risk=20_000.0),
            make_policy(),
        )
        assert assessment.risk_amount == pytest.approx(0.0)

    def test_an_obligation_that_was_done_has_nothing_at_stake(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1),
                amount_at_risk=20_000.0,
                status=Status.MET,
                completed_on=date(2026, 3, 2),
            ),
            make_policy(),
        )
        assert assessment.risk_amount == pytest.approx(0.0)

    def test_an_obligation_that_does_not_apply_has_nothing_at_stake(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 1, 1),
                amount_at_risk=20_000.0,
                status=Status.NOT_APPLICABLE,
            ),
            make_policy(),
        )
        assert assessment.risk_amount == pytest.approx(0.0)

    def test_the_book_at_risk_is_only_the_overdue_ones(self) -> None:
        book = (
            make_obligation(
                reference="OBL-001", due_on=date(2026, 3, 1), amount_at_risk=20_000.0
            ),
            make_obligation(
                reference="OBL-002", due_on=date(2026, 9, 1), amount_at_risk=90_000.0
            ),
        )
        assessments = assess(book, make_policy())
        assert total_at_risk(assessments) == pytest.approx(
            20_000.0 + 30 * 100.0
        )

    def test_the_scheduled_value_is_reported_separately(self) -> None:
        book = (
            make_obligation(
                reference="OBL-001", due_on=date(2026, 3, 1), amount_at_risk=20_000.0
            ),
            make_obligation(
                reference="OBL-002", due_on=date(2026, 9, 1), amount_at_risk=90_000.0
            ),
        )
        assessments = assess(book, make_policy())
        assert total_scheduled(assessments) == pytest.approx(90_000.0)


class TestTheCostOfTheDelay:
    """What the delay costs."""

    def test_it_accrues_by_the_day(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 3, 1), daily_cost=100.0),
            make_policy(),
        )
        assert assessment.days_overdue == 30
        assert assessment.cost_so_far == pytest.approx(3_000.0)

    def test_it_stops_when_the_obligation_is_done(self) -> None:
        # A late completion cost what it cost. It does not keep
        # running after the work was done.
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1),
                daily_cost=100.0,
                status=Status.MET,
                completed_on=date(2026, 3, 20),
            ),
            make_policy(),
        )
        assert assessment.cost_so_far == pytest.approx(0.0)

    def test_it_does_not_run_before_the_due_date(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 6, 30), daily_cost=100.0),
            make_policy(),
        )
        assert assessment.cost_so_far == pytest.approx(0.0)

    def test_it_is_the_obligation_own_daily_cost_and_not_a_share_of_the_value(self) -> None:
        # A deferment statement that has been missed does not accrue a
        # percentage of the duty every day. The daily cost is what the
        # delay actually costs: a storage charge, an interest rate, a
        # flat penalty.
        big = assess_obligation(
            make_obligation(due_on=date(2026, 3, 1), amount_at_risk=500_000.0),
            make_policy(),
        )
        small = assess_obligation(
            make_obligation(due_on=date(2026, 3, 1), amount_at_risk=1_000.0),
            make_policy(),
        )
        assert big.cost_so_far == pytest.approx(small.cost_so_far)

    def test_the_cost_is_added_up_across_the_book(self) -> None:
        book = (
            make_obligation(
                reference="OBL-001", due_on=date(2026, 3, 1), daily_cost=100.0
            ),
            make_obligation(
                reference="OBL-002", due_on=date(2026, 3, 21), daily_cost=50.0
            ),
        )
        assessments = assess(book, make_policy())
        assert total_cost_so_far(assessments) == pytest.approx(3_000.0 + 500.0)


class TestTheResolution:
    """What has to be done about it."""

    def test_an_overdue_deferment_statement_is_to_be_paid(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1), consequence=Consequence.AUTOMATIC_DUTY
            ),
            make_policy(),
        )
        assert assessment.resolution is Resolution.PAY_THE_DUTY

    def test_an_overdue_bonded_return_needs_security(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1), consequence=Consequence.DEMAND_FOR_SECURITY
            ),
            make_policy(),
        )
        assert assessment.resolution is Resolution.PROVIDE_SECURITY

    def test_an_overdue_claim_has_to_be_filed(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1), consequence=Consequence.LOSS_OF_CLAIM
            ),
            make_policy(),
        )
        assert assessment.resolution is Resolution.FILE_A_CLAIM

    def test_an_overdue_admission_has_to_be_renewed(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1), consequence=Consequence.LOSS_OF_ADMISSION
            ),
            make_policy(),
        )
        assert assessment.resolution is Resolution.RENEW_THE_ADMISSION

    def test_a_claim_that_is_not_due_yet_still_has_to_be_filed(self) -> None:
        # The claim does not stop needing filing because it has not
        # gone past its date. The urgency is carried by how close it
        # is, not by the answer changing.
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 4, 30), consequence=Consequence.LOSS_OF_CLAIM
            ),
            make_policy(),
        )
        assert assessment.resolution is Resolution.FILE_A_CLAIM

    def test_an_obligation_that_was_done_has_nothing_to_do(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1),
                status=Status.MET,
                completed_on=date(2026, 3, 2),
            ),
            make_policy(),
        )
        assert assessment.resolution is Resolution.NOTHING_TO_DO

    def test_an_obligation_that_does_not_apply_has_nothing_to_do(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 3, 1), status=Status.NOT_APPLICABLE),
            make_policy(),
        )
        assert assessment.resolution is Resolution.NOTHING_TO_DO


class TestTheRemedyCost:
    """What it costs to put right."""

    def test_an_overdue_obligation_costs_the_remedy_cost(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 3, 1)), make_policy(remedy_cost=750.0)
        )
        assert assessment.remedy_cost == pytest.approx(750.0)

    def test_an_obligation_that_is_not_overdue_costs_nothing_yet(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 6, 30)), make_policy(remedy_cost=750.0)
        )
        assert assessment.remedy_cost == pytest.approx(0.0)

    def test_an_obligation_that_was_done_costs_nothing(self) -> None:
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1),
                status=Status.MET,
                completed_on=date(2026, 3, 2),
            ),
            make_policy(remedy_cost=750.0),
        )
        assert assessment.remedy_cost == pytest.approx(0.0)

    def test_the_remedy_cost_is_added_up_across_the_book(self) -> None:
        book = (
            make_obligation(reference="OBL-001", due_on=date(2026, 3, 1)),
            make_obligation(reference="OBL-002", due_on=date(2026, 3, 5)),
        )
        assessments = assess(book, make_policy(remedy_cost=750.0))
        assert total_remedy_cost(assessments) == pytest.approx(1_500.0)


class TestTheSeverity:
    """The band."""

    def test_it_is_cut_on_the_money_at_stake(self) -> None:
        # The value alone is 45,000, which is under the critical band.
        # The money at stake is 45,000 plus thirty days of the
        # obligation's own daily cost, which is 51,000, and that is
        # over it. The band is cut on the money at stake, so the delay
        # is what makes this the worst thing on the calendar.
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1), amount_at_risk=45_000.0, daily_cost=200.0
            ),
            make_policy(critical_value=50_000.0),
        )
        assert assessment.risk_amount == pytest.approx(51_000.0)
        assert assessment.severity is Severity.CRITICAL

    def test_a_small_miss_is_low(self) -> None:
        # The daily cost is zero, so the risk is exactly the value:
        # 100, which is under the medium band.
        assessment = assess_obligation(
            make_obligation(
                due_on=date(2026, 3, 1), amount_at_risk=100.0, daily_cost=0.0
            ),
            make_policy(medium_value=1_000.0),
        )
        assert assessment.severity is Severity.LOW

    def test_an_obligation_with_nothing_at_stake_is_none(self) -> None:
        assessment = assess_obligation(
            make_obligation(due_on=date(2026, 6, 30), amount_at_risk=500_000.0),
            make_policy(),
        )
        assert assessment.severity is Severity.NONE

    def test_the_worst_is_taken_over_the_overdue_ones(self) -> None:
        # An obligation that is not due yet has time to be done. It
        # cannot be the worst thing on the calendar.
        book = (
            make_obligation(
                reference="OBL-001",
                due_on=date(2026, 6, 30),
                amount_at_risk=900_000.0,
                daily_cost=0.0,
            ),
            make_obligation(
                reference="OBL-002",
                due_on=date(2026, 3, 1),
                amount_at_risk=2_000.0,
                daily_cost=0.0,
            ),
        )
        assessments = assess(book, make_policy(critical_value=50_000.0))
        assert worst_severity(assessments) is Severity.MEDIUM

    def test_a_book_with_nothing_overdue_has_no_worst_severity(self) -> None:
        book = (
            make_obligation(reference="OBL-001", due_on=date(2026, 6, 30)),
        )
        assessments = assess(book, make_policy())
        assert worst_severity(assessments) is Severity.NONE


class TestTheBook:
    """The whole calendar."""

    def test_every_obligation_is_assessed(self) -> None:
        book = (
            make_obligation(reference="OBL-001"),
            make_obligation(reference="OBL-002", due_on=date(2026, 6, 30)),
        )
        assessments = assess(book, make_policy())
        assert [a.obligation.reference for a in assessments] == ["OBL-001", "OBL-002"]

    def test_the_overdue_ones_are_found(self) -> None:
        book = (
            make_obligation(reference="OBL-001", due_on=date(2026, 3, 1)),
            make_obligation(reference="OBL-002", due_on=date(2026, 6, 30)),
            make_obligation(
                reference="OBL-003",
                due_on=date(2026, 3, 1),
                status=Status.MET,
                completed_on=date(2026, 3, 2),
            ),
        )
        assessments = assess(book, make_policy())
        assert [a.obligation.reference for a in overdue_obligations(assessments)] == [
            "OBL-001"
        ]

    def test_the_due_soon_ones_are_found(self) -> None:
        book = (
            make_obligation(reference="OBL-001", due_on=date(2026, 4, 5)),
            make_obligation(reference="OBL-002", due_on=date(2026, 9, 30)),
        )
        assessments = assess(book, make_policy(lead_days=14))
        assert [a.obligation.reference for a in due_soon_obligations(assessments)] == [
            "OBL-001"
        ]

    def test_the_ones_still_to_do_are_found(self) -> None:
        book = (
            make_obligation(reference="OBL-001", due_on=date(2026, 3, 1)),
            make_obligation(
                reference="OBL-002",
                due_on=date(2026, 3, 1),
                status=Status.MET,
                completed_on=date(2026, 3, 2),
            ),
            make_obligation(reference="OBL-003", status=Status.NOT_APPLICABLE),
        )
        assessments = assess(book, make_policy())
        assert [a.obligation.reference for a in obligations_needing_action(assessments)] == [
            "OBL-001"
        ]

    def test_the_frequency_is_carried_through(self) -> None:
        book = (
            make_obligation(reference="OBL-001", frequency=Frequency.QUARTERLY),
        )
        assessments = assess(book, make_policy())
        assert assessments[0].obligation.frequency is Frequency.QUARTERLY

    def test_the_note_is_carried_through(self) -> None:
        book = (make_obligation(reference="OBL-001", note="March deferment"),)
        assessments = assess(book, make_policy())
        assert assessments[0].obligation.note == "March deferment"
