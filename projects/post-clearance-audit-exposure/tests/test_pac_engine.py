"""The judgement.

Every test here pins a rule the tool follows. A test that cannot fail
on the broken code is not guarding anything, so each one is written
against the exact figure the rule produces.
"""

from __future__ import annotations

from datetime import date

import pytest

from pac import Basis, Book, Entry, Policy, assess
from pac.engine import (
    risk_counts,
    total_exposure,
    total_self_audit_cost,
    worst_severity,
)
from pac.model import ErrorKind, RiskKind, Severity

AS_AT = date(2025, 12, 1)


def make_policy(**overrides: object) -> Policy:
    """A policy, with the given fields changed."""
    settings: dict[str, object] = {
        "audit_window_days": 1095,
        "audit_rate": 0.10,
        "penalty_rate": 0.50,
        "flat_penalty_rate": 0.10,
        "self_audit_cost_rate": 0.08,
        "critical_value": 5_000.0,
        "high_value": 2_000.0,
        "medium_value": 500.0,
        "as_at": AS_AT,
    }
    settings.update(overrides)
    return Policy(**settings)  # type: ignore[arg-type]


def make_entry(**overrides: object) -> Entry:
    """An entry inside the window, with the given fields changed."""
    settings: dict[str, object] = {
        "entry_number": "CE-2025-0001",
        "released_on": date(2025, 1, 1),
        "duty_paid": 100_000.0,
        "declared_value": 1_000_000.0,
        "correct_value": 1_000_000.0,
        "correct_duty": 100_000.0,
    }
    settings.update(overrides)
    return Entry(**settings)  # type: ignore[arg-type]


def assess_one(entry: Entry, policy: Policy | None = None):
    """Assess one entry and return its assessment."""
    book = Book(entries=(entry,), policy=policy or make_policy())
    return assess(book)[0]


class TestTheUnderstatedValue:
    """A value declared too low is duty owed."""

    def test_an_understated_value_is_a_risk(self):
        entry = make_entry(
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert RiskKind.VALUE_UNDERSTATED in {risk.kind for risk in assessment.risks}

    def test_the_shortfall_is_the_gap_between_the_duties(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.shortfall == pytest.approx(50_000.0)

    def test_a_correct_value_is_not_a_risk(self):
        entry = make_entry()
        assessment = assess_one(entry)
        assert assessment.risks == ()
        assert assessment.shortfall == pytest.approx(0.0)

    def test_the_action_says_to_pay_the_duty_owed(self):
        entry = make_entry(
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        action = next(
            risk.action_text
            for risk in assessment.risks
            if risk.kind is RiskKind.VALUE_UNDERSTATED
        )
        assert "50,000.00" in action
        assert "pay" in action

    def test_a_first_sale_entry_is_not_understated(self):
        # The value on a first-sale entry is not the price paid, so
        # the gap between the two values is not a gap in the duty.
        entry = make_entry(
            basis=Basis.FIRST_SALE,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.shortfall == pytest.approx(0.0)
        assert RiskKind.VALUE_UNDERSTATED not in {
            risk.kind for risk in assessment.risks
        }


class TestTheOverstatedValue:
    """A value declared too high is money owed back."""

    def test_an_overstated_value_is_a_risk(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_500_000.0,
            correct_value=1_000_000.0,
            correct_duty=80_000.0,
        )
        assessment = assess_one(entry)
        assert RiskKind.VALUE_OVERSTATED in {risk.kind for risk in assessment.risks}

    def test_the_excess_is_the_gap_between_the_duties(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_500_000.0,
            correct_value=1_000_000.0,
            correct_duty=80_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.excess == pytest.approx(20_000.0)

    def test_an_overstatement_carries_no_exposure(self):
        # The authority does not charge a penalty on money it gives back.
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_500_000.0,
            correct_value=1_000_000.0,
            correct_duty=80_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.exposure == pytest.approx(0.0)

    def test_the_action_says_to_claim_the_money_back(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_500_000.0,
            correct_value=1_000_000.0,
            correct_duty=80_000.0,
        )
        assessment = assess_one(entry)
        action = next(
            risk.action_text
            for risk in assessment.risks
            if risk.kind is RiskKind.VALUE_OVERSTATED
        )
        assert "Claim back" in action
        assert "20,000.00" in action

    def test_the_action_claims_on_one_declaration_not_several(self):
        entry = make_entry(
            entry_number="CE-2023-0452",
            duty_paid=100_000.0,
            declared_value=1_500_000.0,
            correct_value=1_000_000.0,
            correct_duty=80_000.0,
        )
        assessment = assess_one(entry)
        action = next(
            risk.action_text
            for risk in assessment.risks
            if risk.kind is RiskKind.VALUE_OVERSTATED
        )
        assert "CE-2023-0452 declaration" in action
        assert "entries" not in action


class TestThePreference:
    """A preference claimed without the right to it."""

    def test_a_preference_claimed_without_entitlement_is_a_risk(self):
        entry = make_entry(claimed_preference=True, preference_entitled=False)
        assessment = assess_one(entry)
        assert RiskKind.PREFERENCE_NOT_ENTITLED in {
            risk.kind for risk in assessment.risks
        }

    def test_a_preference_claimed_with_entitlement_is_not_a_risk(self):
        entry = make_entry(claimed_preference=True, preference_entitled=True)
        assessment = assess_one(entry)
        assert RiskKind.PREFERENCE_NOT_ENTITLED not in {
            risk.kind for risk in assessment.risks
        }

    def test_no_preference_claimed_is_not_a_risk(self):
        entry = make_entry(claimed_preference=False, preference_entitled=False)
        assessment = assess_one(entry)
        assert RiskKind.PREFERENCE_NOT_ENTITLED not in {
            risk.kind for risk in assessment.risks
        }

    def test_the_penalty_is_a_flat_share_of_the_duty(self):
        entry = make_entry(
            duty_paid=100_000.0,
            claimed_preference=True,
            preference_entitled=False,
        )
        assessment = assess_one(entry)
        # 100,000 * 0.10 flat penalty, then 10% chance of an audit.
        assert assessment.exposure == pytest.approx(1_000.0)

    def test_the_action_says_to_withdraw_the_claim(self):
        entry = make_entry(claimed_preference=True, preference_entitled=False)
        assessment = assess_one(entry)
        action = next(
            risk.action_text
            for risk in assessment.risks
            if risk.kind is RiskKind.PREFERENCE_NOT_ENTITLED
        )
        assert "Withdraw" in action

    def test_the_penalty_is_named_in_the_reason(self):
        entry = make_entry(
            duty_paid=100_000.0,
            claimed_preference=True,
            preference_entitled=False,
        )
        assessment = assess_one(entry)
        reason = next(
            risk.reason_text
            for risk in assessment.risks
            if risk.kind is RiskKind.PREFERENCE_NOT_ENTITLED
        )
        assert "10,000.00" in reason


class TestTheSplitShipment:
    """An entry split to get under a threshold."""

    def test_a_split_shipment_is_a_risk(self):
        entry = make_entry(part_of_split=True)
        assessment = assess_one(entry)
        assert RiskKind.SPLIT_SHIPMENT in {risk.kind for risk in assessment.risks}

    def test_an_ordinary_entry_is_not_a_split(self):
        entry = make_entry(part_of_split=False)
        assessment = assess_one(entry)
        assert RiskKind.SPLIT_SHIPMENT not in {risk.kind for risk in assessment.risks}

    def test_the_penalty_is_a_flat_share_of_the_duty(self):
        entry = make_entry(duty_paid=100_000.0, part_of_split=True)
        assessment = assess_one(entry)
        assert assessment.exposure == pytest.approx(1_000.0)

    def test_the_action_says_to_combine_the_entries(self):
        entry = make_entry(part_of_split=True)
        assessment = assess_one(entry)
        action = next(
            risk.action_text
            for risk in assessment.risks
            if risk.kind is RiskKind.SPLIT_SHIPMENT
        )
        assert "Combine" in action

    def test_a_split_shipment_on_its_own_is_a_risk(self):
        # The split belongs to the entry it is on, not to the whole
        # book, so a split on one entry does not appear on another.
        book = Book(
            entries=(
                make_entry(entry_number="CE-2025-0001", part_of_split=True),
                make_entry(entry_number="CE-2025-0002"),
            ),
            policy=make_policy(),
        )
        assessments = {a.entry.entry_number: a for a in assess(book)}
        kinds = {risk.kind for risk in assessments["CE-2025-0001"].risks}
        assert RiskKind.SPLIT_SHIPMENT in kinds
        assert assessments["CE-2025-0002"].risks == ()


class TestTheExposure:
    """What an audit would cost."""

    def test_the_exposure_is_the_penalty_times_the_chance(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        # 50,000 shortfall * 0.50 penalty = 25,000 * 0.10 chance = 2,500
        assert assessment.exposure == pytest.approx(2_500.0)

    def test_the_whole_book_is_the_sum_of_the_entries(self):
        book = Book(
            entries=(
                make_entry(
                    entry_number="CE-2025-0001",
                    duty_paid=100_000.0,
                    declared_value=1_000_000.0,
                    correct_value=1_500_000.0,
                    correct_duty=150_000.0,
                ),
                make_entry(
                    entry_number="CE-2025-0002",
                    duty_paid=50_000.0,
                    claimed_preference=True,
                    preference_entitled=False,
                ),
            ),
            policy=make_policy(),
        )
        assessments = assess(book)
        assert total_exposure(assessments) == pytest.approx(
            sum(a.exposure for a in assessments)
        )

    def test_two_errors_on_one_entry_add_together(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
            claimed_preference=True,
            preference_entitled=False,
        )
        assessment = assess_one(entry)
        # 50,000 * 0.50 = 25,000 shortfall penalty
        # + 100,000 * 0.10 = 10,000 flat penalty
        # = 35,000 * 0.10 = 3,500
        assert assessment.exposure == pytest.approx(3_500.0)


class TestTheAuditWindow:
    """An entry out of time cannot be audited."""

    def test_an_entry_out_of_time_carries_no_exposure(self):
        entry = make_entry(
            released_on=date(2018, 1, 1),
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.exposure == pytest.approx(0.0)

    def test_an_entry_out_of_time_owes_no_duty(self):
        # The point of being out of time is that the entry cannot be
        # re-assessed, so no duty is owed on it either.
        entry = make_entry(
            released_on=date(2018, 1, 1),
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.shortfall == pytest.approx(0.0)

    def test_an_entry_out_of_time_carries_no_self_audit_cost(self):
        entry = make_entry(released_on=date(2018, 1, 1))
        assessment = assess_one(entry)
        assert assessment.self_audit_cost == pytest.approx(0.0)

    def test_an_entry_out_of_time_is_reported_as_such(self):
        entry = make_entry(released_on=date(2018, 1, 1))
        assessment = assess_one(entry)
        kinds = {risk.kind for risk in assessment.risks}
        assert RiskKind.OUT_OF_WINDOW in kinds

    def test_an_entry_out_of_time_reports_no_audit_error(self):
        # The errors on it are not exposed, so they are not reported.
        entry = make_entry(
            released_on=date(2018, 1, 1),
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        kinds = {risk.kind for risk in assessment.risks}
        assert RiskKind.VALUE_UNDERSTATED not in kinds

    def test_the_days_remaining_goes_negative(self):
        entry = make_entry(released_on=date(2018, 1, 1))
        assessment = assess_one(entry)
        assert assessment.days_remaining < 0

    def test_an_entry_inside_the_window_is_not_out_of_time(self):
        entry = make_entry(released_on=date(2025, 1, 1))
        assessment = assess_one(entry)
        kinds = {risk.kind for risk in assessment.risks}
        assert RiskKind.OUT_OF_WINDOW not in kinds
        assert assessment.days_remaining > 0

    def test_the_action_on_an_out_of_time_entry_says_to_leave_it_alone(self):
        entry = make_entry(released_on=date(2018, 1, 1))
        assessment = assess_one(entry)
        action = next(
            risk.action_text
            for risk in assessment.risks
            if risk.kind is RiskKind.OUT_OF_WINDOW
        )
        assert "Leave this entry alone" in action

    def test_the_reason_does_not_say_the_authority_can_look(self):
        entry = make_entry(released_on=date(2018, 1, 1))
        assessment = assess_one(entry)
        reason = next(
            risk.reason_text
            for risk in assessment.risks
            if risk.kind is RiskKind.OUT_OF_WINDOW
        )
        assert "can no longer re-assess" in reason
        assert "can look at this entry" not in reason


class TestTheAlreadyAudited:
    """An entry the authority has already looked at is settled."""

    def test_an_already_audited_entry_is_reported(self):
        entry = make_entry(already_audited=True)
        assessment = assess_one(entry)
        assert RiskKind.ALREADY_AUDITED in {risk.kind for risk in assessment.risks}

    def test_an_already_audited_entry_carries_no_exposure(self):
        entry = make_entry(
            already_audited=True,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.exposure == pytest.approx(0.0)

    def test_an_already_audited_entry_reports_no_audit_error(self):
        # The authority has already looked at this entry, so it is not
        # going to look at it again.
        entry = make_entry(
            already_audited=True,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        kinds = {risk.kind for risk in assessment.risks}
        assert RiskKind.VALUE_UNDERSTATED not in kinds

    def test_an_already_audited_entry_owes_no_duty(self):
        entry = make_entry(
            already_audited=True,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.shortfall == pytest.approx(0.0)

    def test_an_already_audited_entry_does_not_also_say_to_leave_it_alone(self):
        # One entry, one instruction. An entry that is both settled and
        # out of time must not be given two actions.
        entry = make_entry(already_audited=True, released_on=date(2018, 1, 1))
        assessment = assess_one(entry)
        kinds = [risk.kind for risk in assessment.risks]
        assert RiskKind.OUT_OF_WINDOW not in kinds
        assert kinds == [RiskKind.ALREADY_AUDITED]


class TestTheSelfAudit:
    """Whether looking first is cheaper than waiting."""

    def test_a_big_shortfall_is_worth_looking_at(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.worth_self_auditing is True

    def test_a_small_shortfall_is_not_worth_looking_at(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=1_010_000.0,
            correct_duty=101_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.worth_self_auditing is False

    def test_the_verdict_is_not_made_on_the_exposure(self):
        # The exposure is the penalty weighted by the chance of an
        # audit. Comparing it against the certain cost of looking
        # would answer "wait" almost every time, and the answer would
        # be wrong: looking avoids the penalty on every entry the
        # authority would not have looked at.
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.exposure < assessment.self_audit_cost
        assert assessment.worth_self_auditing is True

    def test_the_penalty_avoided_is_the_penalty_less_the_chance(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        # 25,000 penalty * (1 - 0.10) = 22,500
        assert assessment.penalty_avoided == pytest.approx(22_500.0)

    def test_the_verdict_is_the_penalty_avoided_against_the_cost(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.worth_self_auditing == (
            assessment.penalty_avoided > assessment.self_audit_cost > 0.0
        )

    def test_an_entry_with_nothing_on_it_is_not_worth_looking_at(self):
        entry = make_entry()
        assessment = assess_one(entry)
        assert assessment.worth_self_auditing is False

    def test_the_cost_of_looking_is_a_share_of_the_duty(self):
        entry = make_entry(duty_paid=100_000.0)
        assessment = assess_one(entry)
        assert assessment.self_audit_cost == pytest.approx(8_000.0)

    def test_the_cost_of_looking_covers_only_the_entries_worth_looking_at(self):
        book = Book(
            entries=(
                make_entry(
                    entry_number="CE-2025-0001",
                    duty_paid=100_000.0,
                    declared_value=1_000_000.0,
                    correct_value=1_500_000.0,
                    correct_duty=150_000.0,
                ),
                make_entry(
                    entry_number="CE-2025-0002",
                    duty_paid=100_000.0,
                    declared_value=1_000_000.0,
                    correct_value=1_010_000.0,
                    correct_duty=101_000.0,
                ),
            ),
            policy=make_policy(),
        )
        assessments = assess(book)
        assert total_self_audit_cost(assessments) == pytest.approx(8_000.0)


class TestTheSeverity:
    """Severity follows the money at stake."""

    def test_a_large_exposure_is_critical(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=5_000_000.0,
            correct_duty=500_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.severity is Severity.CRITICAL

    def test_a_medium_exposure_is_medium(self):
        entry = make_entry(
            duty_paid=100_000.0,
            declared_value=1_000_000.0,
            correct_value=1_300_000.0,
            correct_duty=130_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.severity is Severity.MEDIUM

    def test_a_clean_entry_is_none(self):
        entry = make_entry()
        assessment = assess_one(entry)
        assert assessment.severity is Severity.NONE

    def test_an_out_of_time_entry_is_low(self):
        # Nothing is at stake on it, so it must not outrank an entry
        # the authority will actually look at.
        entry = make_entry(released_on=date(2018, 1, 1))
        assessment = assess_one(entry)
        assert assessment.severity is Severity.LOW

    def test_the_severity_follows_the_exposure_and_not_the_duty(self):
        # A big entry with a small error is not a critical entry.
        entry = make_entry(
            duty_paid=1_000_000.0,
            declared_value=10_000_000.0,
            correct_value=10_010_000.0,
            correct_duty=1_001_000.0,
        )
        assessment = assess_one(entry)
        assert assessment.severity is Severity.LOW

    def test_the_worst_severity_in_the_book_is_reported(self):
        book = Book(
            entries=(
                make_entry(entry_number="CE-2025-0001"),
                make_entry(
                    entry_number="CE-2025-0002",
                    duty_paid=100_000.0,
                    declared_value=1_000_000.0,
                    correct_value=5_000_000.0,
                    correct_duty=500_000.0,
                ),
            ),
            policy=make_policy(),
        )
        assert worst_severity(assess(book)) is Severity.CRITICAL

    def test_an_empty_book_has_no_severity(self):
        book = Book(entries=(), policy=make_policy())
        assert worst_severity(assess(book)) is Severity.NONE


class TestTheRiskCounts:
    """How many of each kind of risk the book carries."""

    def test_each_error_counts_once(self):
        book = Book(
            entries=(
                make_entry(
                    entry_number="CE-2025-0001",
                    declared_value=1_000_000.0,
                    correct_value=1_500_000.0,
                    correct_duty=150_000.0,
                ),
                make_entry(
                    entry_number="CE-2025-0002",
                    declared_value=1_000_000.0,
                    correct_value=1_500_000.0,
                    correct_duty=150_000.0,
                ),
            ),
            policy=make_policy(),
        )
        counts = risk_counts(assess(book))
        assert counts[RiskKind.VALUE_UNDERSTATED] == 2

    def test_a_clean_book_carries_no_risks(self):
        book = Book(
            entries=(make_entry(),),
            policy=make_policy(),
        )
        counts = risk_counts(assess(book))
        assert all(count == 0 for count in counts.values())


class TestTheErrorKinds:
    """Which errors the engine finds."""

    def test_an_understated_value_is_found(self):
        entry = make_entry(
            declared_value=1_000_000.0,
            correct_value=1_500_000.0,
            correct_duty=150_000.0,
        )
        from pac.engine import _error_kinds

        assert ErrorKind.VALUE_UNDERSTATED in _error_kinds(entry)

    def test_an_overstated_value_is_found(self):
        entry = make_entry(
            declared_value=1_500_000.0,
            correct_value=1_000_000.0,
            correct_duty=80_000.0,
        )
        from pac.engine import _error_kinds

        assert ErrorKind.VALUE_OVERSTATED in _error_kinds(entry)

    def test_a_correct_entry_has_no_errors(self):
        from pac.engine import _error_kinds

        assert _error_kinds(make_entry()) == []
