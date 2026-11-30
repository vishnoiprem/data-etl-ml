"""The data model: the disputes, the evidence and the validation."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from chargeback_defender import (
    DefencePolicy,
    Dispute,
    DisputeReason,
    DisputeStatus,
    Evidence,
    EvidenceQuality,
    EvidenceType,
    Outcome,
    ReasonCode,
    business_days_between,
)


BASE = date(2026, 11, 30)


def a_dispute(**kwargs) -> Dispute:
    defaults = dict(
        dispute_id="CB-001",
        order_id="ORD-1",
        merchant_name="Northfield Sports Ltd",
        cardholder_name="A. Whitmore",
        amount=240.0,
        currency="GBP",
        reason_code=ReasonCode.PRODUCT_NOT_RECEIVED,
        raised_on=BASE - timedelta(days=20),
        respond_by=BASE + timedelta(days=25),
        defence_cost=30.0,
        win_rate=0.62,
    )
    defaults.update(kwargs)
    return Dispute(**defaults)


def an_evidence(**kwargs) -> Evidence:
    defaults = dict(
        evidence_type=EvidenceType.DELIVERY_PROOF,
        quality=EvidenceQuality.STRONG,
        collected_on=BASE - timedelta(days=10),
        description="Courier tracking showing delivery with a signature.",
    )
    defaults.update(kwargs)
    return Evidence(**defaults)


class TestDispute:
    def test_an_empty_dispute_id_is_rejected(self):
        with pytest.raises(ValueError, match="dispute id cannot be empty"):
            a_dispute(dispute_id="  ")

    def test_a_non_positive_amount_is_rejected(self):
        with pytest.raises(ValueError, match="amount must be positive"):
            a_dispute(amount=0)
        with pytest.raises(ValueError, match="amount must be positive"):
            a_dispute(amount=-1)

    def test_a_deadline_before_the_dispute_is_rejected(self):
        with pytest.raises(ValueError, match="deadline cannot be before"):
            a_dispute(
                raised_on=BASE,
                respond_by=BASE - timedelta(days=1),
            )

    def test_a_negative_defence_cost_is_rejected(self):
        with pytest.raises(ValueError, match="defence cost cannot be negative"):
            a_dispute(defence_cost=-1)

    def test_a_win_rate_outside_zero_to_one_is_rejected(self):
        with pytest.raises(ValueError, match="win rate must be between 0 and 1"):
            a_dispute(win_rate=1.5)

    def test_a_closed_dispute_without_an_outcome_is_rejected(self):
        with pytest.raises(ValueError, match="closed dispute needs an outcome"):
            a_dispute(status=DisputeStatus.WON)

    def test_a_closed_dispute_with_an_outcome_is_allowed(self):
        dispute = a_dispute(
            status=DisputeStatus.WON,
            outcome=DisputeReason.MERCHANT_WON,
        )
        assert dispute.status.is_closed

    def test_an_open_dispute_is_not_closed(self):
        assert not a_dispute().status.is_closed

    def test_evidence_that_predates_the_dispute_is_recognised(self):
        dispute = a_dispute(raised_on=BASE - timedelta(days=10))
        stale = an_evidence(collected_on=BASE - timedelta(days=30))
        assert dispute.evidence_predates_dispute(stale)

    def test_evidence_raised_with_the_dispute_is_not_stale(self):
        dispute = a_dispute(raised_on=BASE - timedelta(days=10))
        fresh = an_evidence(collected_on=BASE - timedelta(days=9))
        assert not dispute.evidence_predates_dispute(fresh)


class TestEvidence:
    def test_an_evidence_item_needs_a_description(self):
        with pytest.raises(ValueError, match="needs a description"):
            an_evidence(description="   ")

    def test_the_quality_is_worth_points(self):
        assert EvidenceQuality.STRONG.points > EvidenceQuality.ADEQUATE.points
        assert EvidenceQuality.ADEQUATE.points > EvidenceQuality.WEAK.points


class TestPolicy:
    def test_a_negative_minimum_amount_is_rejected(self):
        with pytest.raises(ValueError, match="minimum amount cannot be negative"):
            DefencePolicy(min_amount_to_defend=-1)

    def test_a_negative_defence_cost_cap_is_rejected(self):
        with pytest.raises(ValueError, match="maximum defence cost cannot be negative"):
            DefencePolicy(max_defence_cost=-1)

    def test_a_win_rate_outside_zero_to_one_is_rejected(self):
        with pytest.raises(ValueError, match="minimum win rate must be between 0 and 1"):
            DefencePolicy(min_win_rate=1.2)

    def test_a_negative_urgent_window_is_rejected(self):
        with pytest.raises(ValueError, match="urgent window cannot be negative"):
            DefencePolicy(urgent_within_days=-1)

    def test_a_zero_evidence_window_is_rejected(self):
        with pytest.raises(ValueError, match="evidence age limit has to be positive"):
            DefencePolicy(evidence_max_age_days=0)

    def test_a_negative_gain_multiple_is_rejected(self):
        with pytest.raises(ValueError, match="minimum gain multiple cannot be negative"):
            DefencePolicy(min_gain_multiple=-1)


class TestBusinessDays:
    def test_the_same_day_is_zero_days(self):
        assert business_days_between(BASE, BASE) == 0

    def test_the_next_weekday_is_one_day(self):
        assert business_days_between(BASE, BASE + timedelta(days=1)) == 1

    def test_the_weekend_does_not_count(self):
        friday = date(2026, 11, 27)
        monday = date(2026, 11, 30)
        assert business_days_between(friday, monday) == 1

    def test_a_backwards_range_is_zero(self):
        assert business_days_between(BASE, BASE - timedelta(days=1)) == 0


class TestEnums:
    def test_the_reason_codes_are_labelled(self):
        for reason in ReasonCode:
            assert reason.label

    def test_a_delivery_dispute_demands_delivery_proof(self):
        assert ReasonCode.PRODUCT_NOT_RECEIVED.requires_delivery_proof
        assert ReasonCode.PRODUCT_UNSATISFACTORY.requires_delivery_proof
        assert not ReasonCode.DUPLICATE.requires_delivery_proof

    def test_a_fraud_dispute_demands_authentication(self):
        assert ReasonCode.FRAUDULENT.requires_authentication
        assert ReasonCode.UNRECOGNISED.requires_authentication
        assert not ReasonCode.DUPLICATE.requires_authentication

    def test_the_outcomes_are_labelled(self):
        for outcome in Outcome:
            assert outcome.label

    def test_only_the_gather_outcome_needs_work(self):
        assert Outcome.GATHER_EVIDENCE.needs_work
        assert not Outcome.FILE.needs_work
        assert not Outcome.ACCEPT_LOSS.needs_work
