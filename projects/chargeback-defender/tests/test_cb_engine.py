"""The engine: which disputes to fight, and what the pack needs."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from chargeback_defender import (
    DefencePolicy,
    Dispute,
    Evidence,
    EvidenceQuality,
    EvidenceType,
    Outcome,
    ReasonCode,
    assess_dispute,
    assess_portfolio,
    file_evidence,
    required_evidence,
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


def a_full_pack(**kwargs) -> tuple[Evidence, ...]:
    """Evidence that answers a delivery dispute in full."""
    return (
        an_evidence(evidence_type=EvidenceType.DELIVERY_PROOF),
        an_evidence(evidence_type=EvidenceType.ORDER_DETAILS),
        an_evidence(evidence_type=EvidenceType.AUTHENTICATION),
    )


class TestRequiredEvidence:
    def test_a_delivery_dispute_needs_delivery_proof(self):
        assert EvidenceType.DELIVERY_PROOF in required_evidence(
            ReasonCode.PRODUCT_NOT_RECEIVED
        )

    def test_a_duplicate_dispute_needs_the_duplicate_record(self):
        assert EvidenceType.DUPLICATE_PROOF in required_evidence(
            ReasonCode.DUPLICATE
        )

    def test_a_cancellation_dispute_needs_the_cancellation_record(self):
        assert EvidenceType.CANCELLATION_PROOF in required_evidence(
            ReasonCode.SUBSCRIPTION_CANCELLED
        )

    def test_an_unknown_reason_code_still_demands_something(self):
        assert required_evidence(ReasonCode.CREDIBILITY)


class TestAssessDispute:
    def test_a_dispute_with_a_full_pack_is_ready_to_file(self):
        result = assess_dispute(a_dispute(evidence=a_full_pack()), DefencePolicy())
        assert result.outcome is Outcome.FILE
        assert result.evidence_complete
        assert file_evidence(result)

    def test_a_dispute_missing_its_evidence_is_not_ready_to_file(self):
        # The pack is missing the delivery proof for a delivery dispute.
        # Filing it anyway loses the case and spends the deadline.
        evidence = tuple(
            item
            for item in a_full_pack()
            if item.evidence_type is not EvidenceType.DELIVERY_PROOF
        )
        result = assess_dispute(a_dispute(evidence=evidence), DefencePolicy())
        assert result.outcome is Outcome.GATHER_EVIDENCE
        assert not result.evidence_complete
        assert not file_evidence(result)

    def test_the_missing_evidence_is_named(self):
        evidence = tuple(
            item
            for item in a_full_pack()
            if item.evidence_type is not EvidenceType.DELIVERY_PROOF
        )
        result = assess_dispute(a_dispute(evidence=evidence), DefencePolicy())
        assert any("proof of delivery" in gap for gap in result.gaps)

    def test_a_dispute_past_its_deadline_is_expired(self):
        result = assess_dispute(
            a_dispute(respond_by=BASE - timedelta(days=1)),
            DefencePolicy(),
        )
        assert result.outcome is Outcome.EXPIRED

    def test_a_dispute_too_small_to_defend_is_a_loss(self):
        result = assess_dispute(a_dispute(amount=18.50), DefencePolicy())
        assert result.outcome is Outcome.ACCEPT_LOSS

    def test_the_reason_a_dispute_is_too_small_is_given(self):
        result = assess_dispute(a_dispute(amount=18.50), DefencePolicy())
        assert any("below" in reason for reason in result.reasons)

    def test_a_dispute_the_merchant_always_loses_is_not_worth_fighting(self):
        result = assess_dispute(a_dispute(win_rate=0.22), DefencePolicy())
        assert result.outcome is Outcome.ACCEPT_LOSS
        assert any("wins 22%" in reason for reason in result.reasons)

    def test_a_defence_that_costs_more_than_it_earns_is_not_worth_fighting(self):
        # 200 at stake, 30% win rate, 300 of defence cost. The expected
        # gain does not pay for the work.
        result = assess_dispute(
            a_dispute(amount=200.0, win_rate=0.30, defence_cost=300.0),
            DefencePolicy(),
        )
        assert result.outcome is Outcome.ACCEPT_LOSS

    def test_an_expensive_defence_is_worth_it_when_the_gain_pays_for_it(self):
        # The cost is over the cap, but the expected gain is more than
        # twice the cost. Rejecting it on cost alone throws away money.
        result = assess_dispute(
            a_dispute(amount=890.0, win_rate=0.81, defence_cost=310.0),
            DefencePolicy(),
        )
        assert result.outcome is Outcome.GATHER_EVIDENCE
        assert any("worth the overrun" in reason for reason in result.reasons)

    def test_the_expected_gain_is_the_amount_weighted_by_the_win_rate(self):
        result = assess_dispute(a_dispute(amount=100.0, win_rate=0.5), DefencePolicy())
        assert result.expected_gain == pytest.approx(50.0)

    def test_the_net_value_is_the_gain_less_the_cost(self):
        result = assess_dispute(a_dispute(amount=100.0, win_rate=0.5), DefencePolicy())
        assert result.net_value == pytest.approx(50.0 - 30.0)


class TestEvidenceRules:
    def test_evidence_collected_before_the_dispute_does_not_count(self):
        # A courier tracking number from eight months ago is not proof of
        # delivery for an order disputed last week.
        dispute = a_dispute(
            raised_on=BASE - timedelta(days=10),
            evidence=(
                an_evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    collected_on=BASE - timedelta(days=200),
                ),
            ),
        )
        result = assess_dispute(dispute, DefencePolicy())
        assert not result.evidence_complete
        assert any("before the dispute was raised" in note for note in result.unusable)

    def test_evidence_collected_before_the_dispute_is_not_in_the_pack(self):
        dispute = a_dispute(
            raised_on=BASE - timedelta(days=10),
            evidence=(
                an_evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    collected_on=BASE - timedelta(days=200),
                ),
            ),
        )
        result = assess_dispute(dispute, DefencePolicy())
        assert all(
            item.evidence_type is not EvidenceType.DELIVERY_PROOF
            for item in result.accepted
        )

    def test_evidence_collected_long_after_the_dispute_does_not_count(self):
        # A pack assembled months later is not a response to the dispute.
        dispute = a_dispute(
            raised_on=BASE - timedelta(days=200),
            evidence=(
                an_evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    collected_on=BASE,
                ),
            ),
        )
        result = assess_dispute(dispute, DefencePolicy())
        assert result.unusable
        assert any("outside the" in note for note in result.unusable)

    def test_weak_evidence_does_not_count(self):
        evidence = (
            an_evidence(
                evidence_type=EvidenceType.DELIVERY_PROOF,
                quality=EvidenceQuality.WEAK,
            ),
        )
        result = assess_dispute(a_dispute(evidence=evidence), DefencePolicy())
        assert result.unusable
        assert any("quality" in note for note in result.unusable)

    def test_adequate_evidence_counts(self):
        evidence = (
            an_evidence(
                evidence_type=EvidenceType.DELIVERY_PROOF,
                quality=EvidenceQuality.ADEQUATE,
            ),
        )
        result = assess_dispute(a_dispute(evidence=evidence), DefencePolicy())
        assert not result.unusable

    def test_evidence_the_reason_code_does_not_ask_for_is_ignored(self):
        # A cancellation record does not answer a delivery dispute.
        evidence = (
            an_evidence(evidence_type=EvidenceType.CANCELLATION_PROOF),
        )
        result = assess_dispute(a_dispute(evidence=evidence), DefencePolicy())
        assert not result.accepted

    def test_the_pack_strength_is_the_sum_of_the_accepted_points(self):
        evidence = (
            an_evidence(
                evidence_type=EvidenceType.DELIVERY_PROOF,
                quality=EvidenceQuality.STRONG,
            ),
            an_evidence(
                evidence_type=EvidenceType.ORDER_DETAILS,
                quality=EvidenceQuality.ADEQUATE,
            ),
        )
        result = assess_dispute(a_dispute(evidence=evidence), DefencePolicy())
        assert result.strength == 5

    def test_the_maximum_strength_is_the_evidence_the_reason_code_wants(self):
        result = assess_dispute(a_dispute(), DefencePolicy())
        required = required_evidence(ReasonCode.PRODUCT_NOT_RECEIVED)
        assert result.max_strength == len(required) * 3


class TestUrgency:
    def test_a_dispute_inside_the_window_is_urgent(self):
        dispute = a_dispute(respond_by=BASE + timedelta(days=3))
        result = assess_dispute(dispute, DefencePolicy(urgent_within_days=5))
        assert result.is_urgent(DefencePolicy(urgent_within_days=5))

    def test_a_dispute_outside_the_window_is_not_urgent(self):
        dispute = a_dispute(respond_by=BASE + timedelta(days=20))
        result = assess_dispute(dispute, DefencePolicy(urgent_within_days=5))
        assert not result.is_urgent(DefencePolicy(urgent_within_days=5))

    def test_the_urgent_window_follows_the_policy(self):
        # The same dispute is urgent under one policy and not under
        # another. A hardcoded window would get this wrong.
        dispute = a_dispute(respond_by=BASE + timedelta(days=7))
        result = assess_dispute(dispute, DefencePolicy())
        assert result.is_urgent(DefencePolicy(urgent_within_days=10))
        assert not result.is_urgent(DefencePolicy(urgent_within_days=3))


class TestAssessPortfolio:
    def test_every_dispute_is_assessed(self):
        disputes = (
            a_dispute(dispute_id="CB-001"),
            a_dispute(dispute_id="CB-002"),
        )
        results = assess_portfolio(disputes, DefencePolicy())
        assert len(results) == 2
        assert [r.dispute.dispute_id for r in results] == ["CB-001", "CB-002"]

    def test_a_worthwhile_dispute_is_still_worthwhile(self):
        disputes = (
            a_dispute(dispute_id="CB-001", evidence=a_full_pack()),
            a_dispute(dispute_id="CB-002", amount=5.0),
        )
        results = assess_portfolio(disputes, DefencePolicy())
        assert results[0].is_worth_fighting
        assert not results[1].is_worth_fighting
