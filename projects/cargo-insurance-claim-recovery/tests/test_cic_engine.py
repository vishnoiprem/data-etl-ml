"""The engine: what the policy covers, what can be recovered, what to do."""

from __future__ import annotations

from datetime import date

import pytest

from cic.engine import (
    assess,
    assess_claim,
    claims_needing_action,
    expiring_claims,
    recoverable_claims,
    total_at_stake,
    total_recoverable,
    total_remedy_cost,
    total_shortfall,
    worst_severity,
)
from cic.model import (
    Cause,
    Claim,
    Document,
    Evidence,
    LossKind,
    Policy,
    Resolution,
    Severity,
    Status,
)

AS_AT = date(2026, 3, 31)


def make_policy(**overrides) -> Policy:
    """A policy, with the paperwork rules the demo uses."""
    base = {
        "as_at": AS_AT,
        "filing_days": 30,
        "lead_days": 14,
        "remedy_cost": 800.0,
        "critical_value": 100_000.0,
        "high_value": 25_000.0,
        "medium_value": 5_000.0,
        "required_documents": (
            (
                LossKind.THEFT,
                (
                    Document.INVOICE,
                    Document.PACKING_LIST,
                    Document.BILL_OF_LADING,
                    Document.POLICE_REPORT,
                ),
            ),
            (
                LossKind.DAMAGE,
                (
                    Document.INVOICE,
                    Document.PACKING_LIST,
                    Document.BILL_OF_LADING,
                    Document.SURVEY_REPORT,
                    Document.PHOTOGRAPHS,
                ),
            ),
        ),
        "excluded_causes": (Cause.INADVERTENT_LOSS,),
    }
    base.update(overrides)
    return Policy(**base)


ALL_THEFT_PAPERS = (
    Document.INVOICE,
    Document.PACKING_LIST,
    Document.BILL_OF_LADING,
    Document.POLICE_REPORT,
)

ALL_DAMAGE_PAPERS = (
    Document.INVOICE,
    Document.PACKING_LIST,
    Document.BILL_OF_LADING,
    Document.SURVEY_REPORT,
    Document.PHOTOGRAPHS,
)


def make_claim(**overrides) -> Claim:
    """A claim, with sensible defaults."""
    base = {
        "reference": "CLM-TEST-0001",
        "kind": LossKind.THEFT,
        "cause": Cause.THEFT,
        "loss_on": date(2026, 2, 20),
        "filed_on": date(2026, 2, 28),
        "status": Status.FILED,
        "goods_value": 50_000.0,
        "claimed_amount": 50_000.0,
        "documents": ALL_THEFT_PAPERS,
        "evidence": Evidence.STRONG,
    }
    base.update(overrides)
    return Claim(**base)


class TestTheCauseDecidesCoverage:
    """The cause decides whether the policy covers the loss at all."""

    def test_a_theft_is_covered(self):
        assessment = assess_claim(make_claim(), make_policy())
        assert assessment.covered is True

    def test_a_storm_is_covered(self):
        claim = make_claim(kind=LossKind.DAMAGE, cause=Cause.STORM, documents=ALL_DAMAGE_PAPERS)
        assert assess_claim(claim, make_policy()).covered is True

    def test_a_packing_error_is_not_covered(self):
        claim = make_claim(cause=Cause.PACKING_ERROR)
        assert assess_claim(claim, make_policy()).covered is False

    def test_an_uninsurable_cause_is_not_covered(self):
        claim = make_claim(cause=Cause.UNINSURABLE)
        assert assess_claim(claim, make_policy()).covered is False

    def test_an_excluded_cause_is_not_covered(self):
        claim = make_claim(cause=Cause.INADVERTENT_LOSS)
        assert assess_claim(claim, make_policy()).covered is False

    def test_a_cause_the_policy_excludes_by_name_is_not_covered(self):
        policy = make_policy(excluded_causes=(Cause.STORM,))
        claim = make_claim(kind=LossKind.DAMAGE, cause=Cause.STORM, documents=ALL_DAMAGE_PAPERS)
        assert assess_claim(claim, policy).covered is False

    def test_an_uncovered_claim_recovers_nothing(self):
        claim = make_claim(cause=Cause.PACKING_ERROR)
        assessment = assess_claim(claim, make_policy())
        assert assessment.recoverable_amount == 0.0

    def test_an_uncovered_claim_has_nothing_at_stake(self):
        claim = make_claim(cause=Cause.PACKING_ERROR)
        assessment = assess_claim(claim, make_policy())
        assert assessment.amount_at_stake == 0.0


class TestTheGoodsValueIsTheCeiling:
    """A claim cannot recover more than the goods were worth."""

    def test_a_claim_cannot_recover_more_than_the_goods_were_worth(self):
        claim = make_claim(goods_value=50_000.0, claimed_amount=80_000.0)
        assessment = assess_claim(claim, make_policy())
        assert assessment.recoverable_amount == 50_000.0

    def test_the_ceiling_is_the_claimed_amount_when_it_is_the_smaller(self):
        claim = make_claim(goods_value=80_000.0, claimed_amount=50_000.0)
        assessment = assess_claim(claim, make_policy())
        assert assessment.recoverable_amount == 50_000.0

    def test_the_band_is_cut_on_the_ceiling_and_not_on_the_goods_value(self):
        # The goods were worth 150,000 but only 30,000 is claimed. The
        # band has to be cut on 30,000, which is high, and not on
        # 150,000, which would be critical.
        claim = make_claim(goods_value=150_000.0, claimed_amount=30_000.0)
        assessment = assess_claim(claim, make_policy())
        assert assessment.amount_at_stake == 30_000.0
        assert assessment.severity is Severity.HIGH

    def test_the_ceiling_is_never_negative(self):
        claim = make_claim(goods_value=-10.0, claimed_amount=-10.0)
        assessment = assess_claim(claim, make_policy())
        assert assessment.recoverable_amount == 0.0


class TestTheFilingDeadline:
    """The deadline is the hard edge."""

    def test_a_claim_filed_on_the_deadline_is_in_time(self):
        claim = make_claim(loss_on=date(2026, 2, 20), filed_on=date(2026, 3, 22))
        assert assess_claim(claim, make_policy()).filed_in_time is True

    def test_a_claim_filed_one_day_late_is_not_in_time(self):
        claim = make_claim(loss_on=date(2026, 2, 20), filed_on=date(2026, 3, 23))
        assessment = assess_claim(claim, make_policy())
        assert assessment.filed_in_time is False
        assert assessment.days_late == 1

    def test_the_days_to_the_deadline_are_counted_from_the_loss(self):
        claim = make_claim(loss_on=date(2026, 3, 5))
        assessment = assess_claim(claim, make_policy())
        assert assessment.days_to_deadline == 4

    def test_an_unfiled_claim_with_the_window_closed_is_not_recoverable(self):
        claim = make_claim(loss_on=date(2026, 1, 1), filed_on=None)
        assessment = assess_claim(claim, make_policy())
        assert assessment.recoverable_amount == 0.0

    def test_an_unfiled_claim_with_the_window_closed_has_nothing_at_stake(self):
        claim = make_claim(loss_on=date(2026, 1, 1), filed_on=None)
        assert assess_claim(claim, make_policy()).amount_at_stake == 0.0

    def test_an_unfiled_claim_with_the_window_open_is_not_recoverable_yet(self):
        claim = make_claim(loss_on=date(2026, 3, 5), filed_on=None)
        assessment = assess_claim(claim, make_policy())
        assert assessment.recoverable_amount == 0.0

    def test_an_unfiled_claim_with_the_window_open_has_money_at_stake(self):
        claim = make_claim(loss_on=date(2026, 3, 5), filed_on=None)
        assert assess_claim(claim, make_policy()).amount_at_stake == 50_000.0

    def test_the_filing_days_come_from_the_policy(self):
        # A loss on 5 March with a 7 day window closes on 12 March, and
        # the book is read as at 31 March, so it closed 19 days ago.
        policy = make_policy(filing_days=7)
        claim = make_claim(loss_on=date(2026, 3, 5), filed_on=None)
        assert assess_claim(claim, policy).days_to_deadline == -19

    def test_a_longer_window_leaves_more_time(self):
        claim = make_claim(loss_on=date(2026, 3, 25), filed_on=None)
        assert assess_claim(claim, make_policy(filing_days=30)).days_to_deadline == 24
        assert assess_claim(claim, make_policy(filing_days=60)).days_to_deadline == 54


class TestTheEvidence:
    """The evidence decides whether a filed claim survives."""

    def test_a_claim_with_no_papers_does_not_hold_up(self):
        claim = make_claim(documents=(Document.INVOICE,))
        assessment = assess_claim(claim, make_policy())
        assert assessment.resolution is Resolution.COMPLETE_THE_EVIDENCE

    def test_a_claim_with_no_evidence_does_not_hold_up(self):
        claim = make_claim(evidence=Evidence.NONE)
        assessment = assess_claim(claim, make_policy())
        assert assessment.resolution is Resolution.COMPLETE_THE_EVIDENCE

    def test_a_claim_with_weak_evidence_does_not_hold_up(self):
        claim = make_claim(evidence=Evidence.WEAK)
        assessment = assess_claim(claim, make_policy())
        assert assessment.resolution is Resolution.COMPLETE_THE_EVIDENCE

    def test_a_claim_that_is_waiting_on_papers_recovers_nothing_yet(self):
        # The insurer pays on proof. A claim that is waiting on a police
        # report is a claim that is waiting, not a claim that is going
        # to be paid at that figure next week.
        claim = make_claim(documents=(Document.INVOICE,))
        assessment = assess_claim(claim, make_policy())
        assert assessment.recoverable_amount == 0.0

    def test_a_claim_that_is_waiting_on_papers_still_has_money_at_stake(self):
        claim = make_claim(documents=(Document.INVOICE,))
        assessment = assess_claim(claim, make_policy())
        assert assessment.amount_at_stake == 50_000.0

    def test_a_claim_with_partial_evidence_holds_up(self):
        claim = make_claim(evidence=Evidence.PARTIAL)
        assessment = assess_claim(claim, make_policy())
        assert assessment.resolution is Resolution.PRESS_THE_CLAIM

    def test_a_claim_with_strong_evidence_holds_up(self):
        claim = make_claim(evidence=Evidence.STRONG)
        assessment = assess_claim(claim, make_policy())
        assert assessment.resolution is Resolution.PRESS_THE_CLAIM

    def test_the_papers_needed_come_from_the_policy(self):
        claim = make_claim(kind=LossKind.THEFT, documents=ALL_DAMAGE_PAPERS)
        assessment = assess_claim(claim, make_policy())
        # The theft needs a police report, which the damage papers do
        # not include.
        assert assessment.resolution is Resolution.COMPLETE_THE_EVIDENCE

    def test_a_kind_the_policy_says_nothing_about_needs_the_common_papers(self):
        policy = make_policy(required_documents=())
        claim = make_claim(
            kind=LossKind.CONTAMINATION,
            documents=(
                Document.INVOICE,
                Document.PACKING_LIST,
                Document.BILL_OF_LADING,
            ),
        )
        assessment = assess_claim(claim, policy)
        assert assessment.resolution is Resolution.PRESS_THE_CLAIM


class TestTheResolution:
    """What has to be done about each claim."""

    def test_a_paid_claim_has_nothing_to_do(self):
        claim = make_claim(status=Status.PAID, paid_on=date(2026, 3, 1))
        assert assess_claim(claim, make_policy()).resolution is Resolution.NOTHING_TO_DO

    def test_a_claim_that_does_not_apply_has_nothing_to_do(self):
        claim = make_claim(status=Status.NOT_APPLICABLE)
        assert assess_claim(claim, make_policy()).resolution is Resolution.NOTHING_TO_DO

    def test_a_declined_claim_has_nothing_to_do(self):
        claim = make_claim(status=Status.DECLINED)
        assert assess_claim(claim, make_policy()).resolution is Resolution.NOTHING_TO_DO

    def test_a_declined_claim_has_nothing_at_stake(self):
        claim = make_claim(status=Status.DECLINED)
        assert assess_claim(claim, make_policy()).amount_at_stake == 0.0

    def test_a_declined_claim_recovers_nothing(self):
        claim = make_claim(status=Status.DECLINED)
        assert assess_claim(claim, make_policy()).recoverable_amount == 0.0

    def test_an_uncovered_claim_is_not_to_be_claimed(self):
        claim = make_claim(cause=Cause.PACKING_ERROR)
        assert assess_claim(claim, make_policy()).resolution is Resolution.DO_NOT_CLAIM

    def test_an_unfiled_claim_with_time_left_is_to_be_filed(self):
        claim = make_claim(loss_on=date(2026, 3, 20), filed_on=None)
        assessment = assess_claim(claim, make_policy())
        assert assessment.resolution is Resolution.FILE_WITHIN_THE_DEADLINE

    def test_an_unfiled_claim_past_the_deadline_is_not_to_be_claimed(self):
        claim = make_claim(loss_on=date(2026, 1, 1), filed_on=None)
        assessment = assess_claim(claim, make_policy())
        assert assessment.resolution is Resolution.DO_NOT_CLAIM

    def test_a_late_claim_is_to_be_resubmitted(self):
        claim = make_claim(loss_on=date(2026, 1, 1), filed_on=date(2026, 2, 15))
        assessment = assess_claim(claim, make_policy())
        assert assessment.resolution is Resolution.RESUBMIT_THE_CLAIM

    def test_a_filed_claim_that_holds_up_is_to_be_pressed(self):
        claim = make_claim()
        assessment = assess_claim(claim, make_policy())
        assert assessment.resolution is Resolution.PRESS_THE_CLAIM


class TestTheSeverity:
    """The band, cut on the money at stake."""

    def test_a_claim_over_the_critical_value_is_critical(self):
        claim = make_claim(goods_value=150_000.0, claimed_amount=150_000.0)
        assert assess_claim(claim, make_policy()).severity is Severity.CRITICAL

    def test_a_claim_over_the_high_value_is_high(self):
        claim = make_claim(goods_value=30_000.0, claimed_amount=30_000.0)
        assert assess_claim(claim, make_policy()).severity is Severity.HIGH

    def test_a_claim_over_the_medium_value_is_medium(self):
        claim = make_claim(goods_value=10_000.0, claimed_amount=10_000.0)
        assert assess_claim(claim, make_policy()).severity is Severity.MEDIUM

    def test_a_small_claim_is_low(self):
        claim = make_claim(goods_value=1_000.0, claimed_amount=1_000.0)
        assert assess_claim(claim, make_policy()).severity is Severity.LOW

    def test_an_unfiled_claim_of_real_value_is_not_none(self):
        # The claim recovers nothing yet, but it is worth its full value
        # and the clock is running on it.
        claim = make_claim(
            loss_on=date(2026, 3, 5),
            filed_on=None,
            goods_value=150_000.0,
            claimed_amount=150_000.0,
        )
        assert assess_claim(claim, make_policy()).severity is Severity.CRITICAL

    def test_an_uncovered_claim_is_none(self):
        claim = make_claim(cause=Cause.PACKING_ERROR, goods_value=150_000.0)
        assert assess_claim(claim, make_policy()).severity is Severity.NONE

    def test_a_paid_claim_is_none(self):
        claim = make_claim(status=Status.PAID, goods_value=150_000.0)
        assert assess_claim(claim, make_policy()).severity is Severity.NONE

    def test_a_paid_claim_has_nothing_at_stake(self):
        claim = make_claim(status=Status.PAID, goods_value=150_000.0)
        assert assess_claim(claim, make_policy()).amount_at_stake == 0.0

    def test_the_bands_come_from_the_policy(self):
        policy = make_policy(critical_value=10_000.0, high_value=5_000.0, medium_value=1_000.0)
        claim = make_claim(goods_value=150_000.0, claimed_amount=150_000.0)
        assert assess_claim(claim, policy).severity is Severity.CRITICAL


class TestTheShortfall:
    """What has been lost for good."""

    def test_an_unfiled_claim_has_not_lost_anything(self):
        claim = make_claim(loss_on=date(2026, 3, 5), filed_on=None)
        assert assess_claim(claim, make_policy()).shortfall_amount == 0.0

    def test_an_uncovered_claim_has_lost_the_whole_thing(self):
        claim = make_claim(cause=Cause.PACKING_ERROR, claimed_amount=50_000.0)
        assert assess_claim(claim, make_policy()).shortfall_amount == 50_000.0

    def test_a_paid_claim_recovers_nothing_more(self):
        # The insurer has already paid it. There is nothing left to
        # recover on it.
        claim = make_claim(status=Status.PAID, paid_on=date(2026, 3, 1))
        assert assess_claim(claim, make_policy()).recoverable_amount == 0.0

    def test_a_claim_that_does_not_apply_recovers_nothing(self):
        claim = make_claim(status=Status.NOT_APPLICABLE)
        assert assess_claim(claim, make_policy()).recoverable_amount == 0.0

    def test_a_claim_that_does_not_apply_has_nothing_at_stake(self):
        claim = make_claim(status=Status.NOT_APPLICABLE, goods_value=150_000.0)
        assert assess_claim(claim, make_policy()).amount_at_stake == 0.0

    def test_a_paid_claim_has_not_lost_anything(self):
        # The claim is on a loss the policy does not cover, and it was
        # paid anyway. The money came in, so nothing was lost. This is
        # the case that says a settled claim is not written off.
        claim = make_claim(
            status=Status.PAID,
            cause=Cause.PACKING_ERROR,
            claimed_amount=210_000.0,
        )
        assert assess_claim(claim, make_policy()).shortfall_amount == 0.0

    def test_a_paid_claim_on_a_covered_loss_has_not_lost_anything(self):
        claim = make_claim(status=Status.PAID, claimed_amount=210_000.0)
        assert assess_claim(claim, make_policy()).shortfall_amount == 0.0

    def test_a_declined_claim_has_lost_the_whole_thing(self):
        claim = make_claim(status=Status.DECLINED, claimed_amount=41_000.0)
        assert assess_claim(claim, make_policy()).shortfall_amount == 41_000.0

    def test_a_late_claim_has_lost_the_whole_thing(self):
        claim = make_claim(loss_on=date(2026, 1, 1), filed_on=date(2026, 2, 15))
        assert assess_claim(claim, make_policy()).shortfall_amount == 50_000.0

    def test_a_claim_whose_window_closed_has_lost_the_whole_thing(self):
        claim = make_claim(loss_on=date(2026, 1, 1), filed_on=None)
        assert assess_claim(claim, make_policy()).shortfall_amount == 50_000.0

    def test_a_claim_that_is_waiting_on_papers_has_not_lost_anything(self):
        claim = make_claim(documents=(Document.INVOICE,))
        assert assess_claim(claim, make_policy()).shortfall_amount == 0.0

    def test_a_claim_that_holds_up_has_not_lost_anything(self):
        assert assess_claim(make_claim(), make_policy()).shortfall_amount == 0.0


class TestTheBook:
    """The totals over the whole book."""

    def _book(self):
        policy = make_policy()
        return policy, assess(
            (
                make_claim(reference="A", goods_value=100_000.0, claimed_amount=100_000.0),
                make_claim(
                    reference="B",
                    loss_on=date(2026, 3, 5),
                    filed_on=None,
                    status=Status.OPEN,
                    goods_value=60_000.0,
                    claimed_amount=60_000.0,
                ),
                make_claim(
                    reference="C",
                    cause=Cause.PACKING_ERROR,
                    goods_value=40_000.0,
                    claimed_amount=40_000.0,
                ),
            ),
            policy,
        )

    def test_the_money_at_stake_is_the_sum_of_the_claims(self):
        policy, assessments = self._book()
        assert total_at_stake(assessments) == 160_000.0

    def test_the_money_recoverable_is_the_sum_of_the_recoverable_claims(self):
        policy, assessments = self._book()
        assert total_recoverable(assessments) == 100_000.0

    def test_the_money_lost_is_the_sum_of_the_shortfalls(self):
        policy, assessments = self._book()
        assert total_shortfall(assessments) == 40_000.0

    def test_the_book_adds_up(self):
        # What is at stake is what can be recovered now plus what can
        # still be recovered if the unfiled claim is filed in time. The
        # written-off claim is not at stake, because there is nothing
        # to be gained on it.
        policy, assessments = self._book()
        assert (
            total_at_stake(assessments)
            == total_recoverable(assessments) + 60_000.0
        )

    def test_the_remedy_cost_is_only_for_claims_worth_putting_right(self):
        policy, assessments = self._book()
        # Two claims have money at stake: A and B.
        assert total_remedy_cost(assessments, policy) == 1_600.0

    def test_the_remedy_cost_comes_from_the_policy(self):
        policy = make_policy(remedy_cost=250.0)
        assessments = assess((make_claim(),), policy)
        assert total_remedy_cost(assessments, policy) == 250.0

    def test_the_worst_severity_is_over_the_claims_worth_working(self):
        policy, assessments = self._book()
        assert worst_severity(assessments) is Severity.CRITICAL

    def test_the_worst_severity_counts_a_claim_that_is_not_filed(self):
        # A claim that has not been filed recovers nothing yet, but it
        # is worth its full value and the clock is running on it. It
        # has to count towards the worst severity, or the most urgent
        # thing in the book disappears from the work list.
        policy = make_policy()
        assessments = assess(
            (
                make_claim(
                    reference="A",
                    goods_value=10_000.0,
                    claimed_amount=10_000.0,
                ),
                make_claim(
                    reference="B",
                    loss_on=date(2026, 3, 25),
                    filed_on=None,
                    status=Status.OPEN,
                    goods_value=150_000.0,
                    claimed_amount=150_000.0,
                ),
            ),
            policy,
        )
        assert worst_severity(assessments) is Severity.CRITICAL

    def test_the_worst_severity_ignores_a_claim_that_is_not_covered(self):
        policy = make_policy(critical_value=100_000.0)
        assessments = assess(
            (make_claim(cause=Cause.PACKING_ERROR, goods_value=500_000.0),),
            policy,
        )
        assert worst_severity(assessments) is Severity.NONE

    def test_the_recoverable_claims_are_the_ones_that_pay_something(self):
        policy, assessments = self._book()
        assert [a.claim.reference for a in recoverable_claims(assessments)] == ["A"]

    def test_the_claims_needing_action_are_the_open_ones(self):
        policy, assessments = self._book()
        assert [a.claim.reference for a in claims_needing_action(assessments)] == ["B"]


class TestTheClaimsThatFallDue:
    """The claims whose deadline is close."""

    def test_a_claim_within_the_lead_days_is_expiring(self):
        policy = make_policy(lead_days=14)
        claim = make_claim(loss_on=date(2026, 3, 5), filed_on=None, status=Status.OPEN)
        assessments = assess((claim,), policy)
        assert [a.claim.reference for a in expiring_claims(assessments, policy)] == [
            "CLM-TEST-0001"
        ]

    def test_a_claim_beyond_the_lead_days_is_not_expiring(self):
        policy = make_policy(lead_days=14)
        claim = make_claim(loss_on=date(2026, 2, 20), filed_on=None, status=Status.OPEN)
        assessments = assess((claim,), policy)
        assert expiring_claims(assessments, policy) == []

    def test_the_lead_days_come_from_the_policy(self):
        # A loss on 25 March closes on 24 April, which is 24 days after
        # the book is read. With a lead of 7 days the claim is out of
        # range. With a lead of 30 days it is in range. The number that
        # decides is the policy's, not a number written in the code.
        claim = make_claim(loss_on=date(2026, 3, 25), filed_on=None, status=Status.OPEN)
        policy = make_policy(lead_days=7)
        assert expiring_claims(assess((claim,), policy), policy) == []
        policy = make_policy(lead_days=30)
        assert len(expiring_claims(assess((claim,), policy), policy)) == 1

    def test_a_claim_that_has_been_filed_is_not_expiring(self):
        policy = make_policy(lead_days=30)
        claim = make_claim(loss_on=date(2026, 3, 5), filed_on=date(2026, 3, 6))
        assessments = assess((claim,), policy)
        assert expiring_claims(assessments, policy) == []

    def test_a_claim_that_is_not_covered_is_not_expiring(self):
        policy = make_policy(lead_days=30)
        claim = make_claim(
            loss_on=date(2026, 3, 5),
            filed_on=None,
            status=Status.OPEN,
            cause=Cause.PACKING_ERROR,
        )
        assessments = assess((claim,), policy)
        assert expiring_claims(assessments, policy) == []
