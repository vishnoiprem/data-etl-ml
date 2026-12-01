"""The reports."""

from __future__ import annotations

from datetime import timedelta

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
    render_assessment,
    render_queue,
)


from conftest import BASE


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


def a_full_pack() -> tuple[Evidence, ...]:
    return (
        an_evidence(evidence_type=EvidenceType.DELIVERY_PROOF),
        an_evidence(evidence_type=EvidenceType.ORDER_DETAILS),
        an_evidence(evidence_type=EvidenceType.AUTHENTICATION),
    )


class TestRenderAssessment:
    def test_the_report_names_the_dispute(self):
        report = render_assessment(assess_dispute(a_dispute(), DefencePolicy()))
        assert "CHARGEBACK DISPUTE" in report
        assert "CB-001" in report
        assert "240.00" in report

    def test_the_report_shows_the_deadline(self):
        # The expected date comes from BASE, not from a literal. A
        # literal is a date the test breaks on, and this project moves.
        deadline = BASE + timedelta(days=25)
        dispute = a_dispute(respond_by=deadline)
        report = render_assessment(assess_dispute(dispute, DefencePolicy()))
        assert deadline.isoformat() in report

    def test_the_report_shows_the_days_left(self):
        dispute = a_dispute(respond_by=BASE + timedelta(days=25))
        report = render_assessment(assess_dispute(dispute, DefencePolicy()))
        assert "days left" in report

    def test_the_report_says_when_the_deadline_has_passed(self):
        dispute = a_dispute(respond_by=BASE - timedelta(days=1))
        report = render_assessment(assess_dispute(dispute, DefencePolicy()))
        assert "PASSED" in report

    def test_the_report_says_a_dispute_is_due_today(self):
        dispute = a_dispute(respond_by=BASE)
        report = render_assessment(assess_dispute(dispute, DefencePolicy()))
        assert "TODAY" in report

    def test_the_report_shows_the_pack_strength(self):
        dispute = a_dispute(evidence=a_full_pack())
        report = render_assessment(assess_dispute(dispute, DefencePolicy()))
        flattened = " ".join(report.split())
        assert "9 of 9 points" in flattened

    def test_the_report_lists_the_evidence_in_the_pack(self):
        dispute = a_dispute(evidence=a_full_pack())
        report = render_assessment(assess_dispute(dispute, DefencePolicy()))
        assert "Proof of delivery" in report
        assert "Order details" in report

    def test_the_report_names_what_is_missing(self):
        evidence = tuple(
            item
            for item in a_full_pack()
            if item.evidence_type is not EvidenceType.DELIVERY_PROOF
        )
        report = render_assessment(
            assess_dispute(a_dispute(evidence=evidence), DefencePolicy())
        )
        assert "WHAT IS MISSING" in report
        assert "No proof of delivery in the pack" in report

    def test_the_report_explains_evidence_that_does_not_count(self):
        dispute = a_dispute(
            raised_on=BASE - timedelta(days=10),
            evidence=(
                an_evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    collected_on=BASE - timedelta(days=200),
                ),
            ),
        )
        report = render_assessment(assess_dispute(dispute, DefencePolicy()))
        assert "EVIDENCE THAT DOES NOT COUNT" in report
        flattened = " ".join(report.split())
        assert "before the dispute was raised" in flattened

    def test_the_report_does_not_truncate_the_explanation(self):
        # A truncated explanation is worse than none, because it looks
        # like a complete one.
        dispute = a_dispute(
            raised_on=BASE - timedelta(days=10),
            evidence=(
                an_evidence(
                    evidence_type=EvidenceType.DELIVERY_PROOF,
                    collected_on=BASE - timedelta(days=200),
                ),
            ),
        )
        report = render_assessment(assess_dispute(dispute, DefencePolicy()))
        for line in report.splitlines():
            assert len(line) <= 80, line

    def test_the_report_shows_the_expected_gain(self):
        report = render_assessment(assess_dispute(a_dispute(), DefencePolicy()))
        assert "Expected gain" in report
        assert "148.80" in report

    def test_a_dispute_that_is_not_being_fought_hides_the_paperwork(self):
        # There is no point listing the pack for a dispute the merchant
        # is going to let go.
        report = render_assessment(
            assess_dispute(a_dispute(amount=5.0), DefencePolicy())
        )
        assert "THE EVIDENCE IN THE PACK" not in report

    def test_a_dispute_that_is_not_being_fought_hides_the_gaps(self):
        # The list of what is missing is a to-do, and there is no
        # to-do for a dispute that is being written off.
        report = render_assessment(
            assess_dispute(a_dispute(amount=5.0), DefencePolicy())
        )
        assert "WHAT IS MISSING" not in report

    def test_a_dispute_being_fought_shows_the_gaps(self):
        report = render_assessment(
            assess_dispute(a_dispute(evidence=()), DefencePolicy())
        )
        assert "WHAT IS MISSING" in report


class TestRenderQueue:
    def test_the_queue_lists_every_dispute(self):
        results = assess_portfolio(
            (
                a_dispute(dispute_id="CB-001"),
                a_dispute(dispute_id="CB-002"),
            ),
            DefencePolicy(),
        )
        report = render_queue(results)
        assert "CB-001" in report
        assert "CB-002" in report

    def test_the_queue_totals_the_disputes(self):
        results = assess_portfolio(
            (
                a_dispute(dispute_id="CB-001", amount=100.0),
                a_dispute(dispute_id="CB-002", amount=250.0),
            ),
            DefencePolicy(),
        )
        report = render_queue(results)
        assert "350.00" in report

    def test_the_queue_puts_the_disputes_being_fought_first(self):
        # A dispute being written off is below one that is being
        # fought, whatever the deadline says.
        results = assess_portfolio(
            (
                a_dispute(dispute_id="CB-READY", evidence=a_full_pack()),
                a_dispute(dispute_id="CB-WRITTEN-OFF", amount=5.0),
            ),
            DefencePolicy(),
        )
        report = render_queue(results)
        assert report.index("CB-READY") < report.index("CB-WRITTEN-OFF")

    def test_the_queue_puts_an_expired_dispute_last(self):
        results = assess_portfolio(
            (
                a_dispute(dispute_id="CB-GONE", respond_by=BASE - timedelta(days=1)),
                a_dispute(dispute_id="CB-LIVE", evidence=a_full_pack()),
            ),
            DefencePolicy(),
        )
        report = render_queue(results)
        assert report.index("CB-LIVE") < report.index("CB-GONE")

    def test_the_queue_puts_the_urgent_dispute_first(self):
        # A dispute due in two days with a ready pack has to be above
        # one due in thirty days that is missing evidence.
        results = assess_portfolio(
            (
                a_dispute(dispute_id="CB-LATER", evidence=()),
                a_dispute(
                    dispute_id="CB-SOON",
                    respond_by=BASE + timedelta(days=2),
                    evidence=a_full_pack(),
                ),
            ),
            DefencePolicy(),
        )
        report = render_queue(results)
        assert report.index("CB-SOON") < report.index("CB-LATER")

    def test_the_queue_marks_an_urgent_dispute(self):
        results = assess_portfolio(
            (
                a_dispute(
                    dispute_id="CB-SOON",
                    respond_by=BASE + timedelta(days=2),
                    evidence=a_full_pack(),
                ),
            ),
            DefencePolicy(urgent_within_days=5),
        )
        report = render_queue(results, DefencePolicy(urgent_within_days=5))
        row = next(line for line in report.splitlines() if "CB-SOON" in line)
        assert "!" in row

    def test_the_queue_does_not_mark_a_dispute_that_is_not_urgent(self):
        results = assess_portfolio(
            (
                a_dispute(
                    dispute_id="CB-LATER",
                    respond_by=BASE + timedelta(days=20),
                    evidence=a_full_pack(),
                ),
            ),
            DefencePolicy(urgent_within_days=5),
        )
        report = render_queue(results, DefencePolicy(urgent_within_days=5))
        row = next(line for line in report.splitlines() if "CB-LATER" in line)
        assert "!" not in row

    def test_the_queue_reports_the_money_at_still_at_risk(self):
        results = assess_portfolio(
            (a_dispute(amount=100.0, evidence=()),),
            DefencePolicy(),
        )
        report = render_queue(results)
        assert "Still missing evidence" in report

    def test_the_money_at_still_at_risk_is_the_figure(self):
        """The total has to be the total, not a label.

        A report that says "Still missing evidence" without saying how
        much is missing is a heading, not a number. The two disputes
        here are chosen so the figure differs from the total disputed
        and from the amount worth defending.
        """
        results = assess_portfolio(
            (
                a_dispute(dispute_id="CB-GAP", amount=100.0, evidence=()),
                a_dispute(
                    dispute_id="CB-READY",
                    amount=500.0,
                    evidence=(
                        Evidence(
                            evidence_type=EvidenceType.DELIVERY_PROOF,
                            quality=EvidenceQuality.STRONG,
                            collected_on=BASE - timedelta(days=5),
                            description="Courier tracking showing delivery.",
                        ),
                        Evidence(
                            evidence_type=EvidenceType.ORDER_DETAILS,
                            quality=EvidenceQuality.STRONG,
                            collected_on=BASE - timedelta(days=5),
                            description="Order confirmation.",
                        ),
                        Evidence(
                            evidence_type=EvidenceType.AUTHENTICATION,
                            quality=EvidenceQuality.STRONG,
                            collected_on=BASE - timedelta(days=5),
                            description="3-D Secure result.",
                        ),
                    ),
                ),
                a_dispute(dispute_id="CB-SMALL", amount=20.0, evidence=()),
            ),
            DefencePolicy(),
        )
        report = render_queue(results)
        # 100 is missing evidence, 500 is ready to file, 20 is too small
        # to defend and so is not at risk -- it is written off.
        assert "Still missing evidence    100.00" in report
        assert "Total disputed            620.00" in report
