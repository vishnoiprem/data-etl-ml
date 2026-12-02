"""The pipeline: the scores, the tier, the decision and the report.

This is where the defects that mattered were found. The risk score
was capped, an entire check was never called, and the decision
contradicted the report. The tests below lock in the fixed behaviour.
"""

import pytest

from kyc_risk_scorer import (
    Address,
    AddressQuality,
    Assessment,
    Customer,
    Decision,
    Document,
    DocumentType,
    Policy,
    RiskTier,
    SourceOfFunds,
    VerificationStatus,
    assess,
    document_summary,
    evidence_score,
    has_verified_identity,
    identity_documents_outstanding,
    render,
    render_summary,
    required_actions,
    risk_score,
    tier_for,
)
from kyc_risk_scorer.pipeline import (
    MAX_EVIDENCE_SCORE,
    MINIMUM_EVIDENCE_TO_OPEN,
    SCORE_CEILING,
)


def make_customer(**overrides) -> Customer:
    defaults = {
        "customer_id": "KYC-001",
        "full_name": "Jordan Avery",
        "address": Address(
            country="GB",
            quality=AddressQuality.CORROBORATED,
            months_at_address=74,
        ),
        "documents": (
            Document(
                doc_type=DocumentType.PASSPORT,
                status=VerificationStatus.VERIFIED,
                days_until_expiry=1_180,
            ),
        ),
        "source_of_funds": SourceOfFunds.SALARY,
        "source_of_funds_amount": 2_600,
        "source_of_funds_documented": True,
        "expected_monthly_volume": 2_400,
        "expected_monthly_volume_documented": True,
    }
    defaults.update(overrides)
    return Customer(**defaults)


def codes(findings) -> set[str]:
    return {f.code for f in findings}


class TestEvidenceScore:
    def test_a_complete_file_scores_the_maximum(self):
        score, _ = evidence_score(make_customer(), Policy())
        assert score == MAX_EVIDENCE_SCORE

    def test_a_verified_document_outscores_a_provided_one(self):
        """A document that has been uploaded has not been checked."""
        provided = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PROVIDED,
                ),
            )
        )
        provided_score, _ = evidence_score(provided, Policy())
        verified_score, _ = evidence_score(make_customer(), Policy())
        assert provided_score < verified_score

    def test_a_pending_document_outscores_nothing(self):
        """A pending document is worth something, but not much."""
        pending = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PENDING,
                ),
            )
        )
        pending_score, _ = evidence_score(pending, Policy())
        no_documents = make_customer(documents=())
        none_score, _ = evidence_score(no_documents, Policy())
        assert pending_score > none_score

    def test_a_pending_document_does_not_score_like_a_verified_one(self):
        """This was a defect.

        The old code gave a pending document the same points as a
        supplied one, and the evidence score then carried a customer
        through without a verified document.
        """
        pending = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PENDING,
                ),
            )
        )
        pending_score, _ = evidence_score(pending, Policy())
        verified_score, _ = evidence_score(make_customer(), Policy())
        assert pending_score < verified_score

    def test_the_score_is_capped(self):
        customer = make_customer(
            source_of_funds=SourceOfFunds.SALARY,
            source_of_funds_amount=100_000,
            source_of_funds_documented=True,
            expected_monthly_volume=100_000,
            expected_monthly_volume_documented=True,
            has_a_referral=True,
        )
        score, _ = evidence_score(customer, Policy())
        assert score <= MAX_EVIDENCE_SCORE

    def test_a_corroborated_address_beats_a_self_declared_one(self):
        strong, _ = evidence_score(make_customer(), Policy())
        weak, _ = evidence_score(
            make_customer(
                address=Address(country="GB", quality=AddressQuality.SELF_DECLARED)
            ),
            Policy(),
        )
        assert strong > weak


class TestRiskScore:
    def test_the_identity_check_is_actually_called(self):
        """This was the most consequential defect found.

        `check_identity_documents` was imported and exported but was
        never called from `risk_score`, so the entire identity
        dimension was missing from the score. A customer with no
        documents at all scored the same on identity as a customer
        with a clean file.
        """
        no_documents = make_customer(documents=())
        _, findings = risk_score(no_documents, Policy())
        assert "NO_DOCUMENTS" in codes(findings)

    def test_a_missing_document_reaches_the_score(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PENDING,
                ),
            )
        )
        _, findings = risk_score(customer, Policy())
        assert "DOCUMENTS_PENDING" in codes(findings)

    def test_the_score_is_not_capped(self):
        """This was a defect.

        Every genuinely risky customer came out at exactly 100, so a
        sanctioned customer and a cash-heavy business in a high risk
        jurisdiction were indistinguishable. The cap belongs on the
        tier, not on the number.
        """
        customer = make_customer(
            is_sanctioned=True,
            sanctions_hit="name and date of birth",
            is_pep=True,
            address=Address(
                country="AF",
                quality=AddressQuality.THIN,
                months_at_address=1,
            ),
            source_of_funds=SourceOfFunds.CASH,
            source_of_funds_amount=60_000,
            source_of_funds_documented=False,
        )
        score, _ = risk_score(customer, Policy())
        assert score > 100

    def test_a_clean_customer_scores_zero(self):
        score, findings = risk_score(make_customer(), Policy())
        assert score == 0
        assert findings == []

    def test_the_score_is_the_sum_of_the_points(self):
        customer = make_customer(is_pep=True)
        score, findings = risk_score(customer, Policy())
        assert score == sum(f.points for f in findings)


class TestTierFor:
    def test_a_zero_score_is_low_risk(self):
        assert tier_for(0, Policy()) is RiskTier.LOW

    def test_the_low_threshold_is_inclusive(self):
        policy = Policy()
        assert tier_for(policy.low_risk_max, policy) is RiskTier.LOW

    def test_the_high_threshold_is_inclusive(self):
        policy = Policy()
        assert tier_for(policy.high_risk_min, policy) is RiskTier.HIGH

    def test_a_score_between_the_thresholds_is_standard(self):
        policy = Policy()
        assert tier_for(policy.low_risk_max + 1, policy) is RiskTier.STANDARD

    def test_an_elevated_score_is_elevated(self):
        policy = Policy()
        assert tier_for(policy.elevated_risk_min, policy) is RiskTier.ELEVATED

    def test_a_score_past_the_ceiling_is_still_high(self):
        assert tier_for(SCORE_CEILING + 500, Policy()) is RiskTier.HIGH


class TestHasVerifiedIdentity:
    def test_a_verified_document_proves_identity(self):
        assert has_verified_identity(make_customer(), Policy())

    def test_a_provided_document_does_not(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PROVIDED,
                ),
            )
        )
        assert not has_verified_identity(customer, Policy())

    def test_a_pending_document_does_not(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PENDING,
                ),
            )
        )
        assert not has_verified_identity(customer, Policy())

    def test_a_verified_document_of_the_wrong_kind_does_not(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.UTILITY_BILL,
                    status=VerificationStatus.VERIFIED,
                ),
            )
        )
        assert not has_verified_identity(customer, Policy())


class TestDecide:
    def test_a_clean_customer_is_accepted(self):
        assessment = assess(make_customer(), Policy())
        assert assessment.decision is Decision.ACCEPT
        assert assessment.tier is RiskTier.LOW

    def test_a_customer_with_no_verified_document_is_referred(self):
        """This was a defect.

        The decision reached the same place by two different routes
        and got different answers. The evidence score said 48, which
        was above the threshold, so the customer was accepted. But the
        report, three lines below, was saying a verified identity
        document was still needed. Both cannot be true.
        """
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PENDING,
                ),
            )
        )
        assessment = assess(customer, Policy())
        assert assessment.decision is Decision.REFER
        assert "A verified identity document" in (
            identity_documents_outstanding(customer, Policy())
        )

    def test_a_sanctioned_customer_is_declined(self):
        customer = make_customer(is_sanctioned=True)
        assessment = assess(customer, Policy())
        assert assessment.decision is Decision.DECLINE

    def test_an_elevated_customer_is_referred(self):
        customer = make_customer(is_pep=True)
        assessment = assess(customer, Policy())
        assert assessment.decision is Decision.REFER
        assert assessment.tier is RiskTier.ELEVATED

    def test_a_high_risk_customer_is_declined(self):
        customer = make_customer(
            address=Address(
                country="AF",
                quality=AddressQuality.THIN,
                months_at_address=1,
            ),
            source_of_funds=SourceOfFunds.CASH,
            source_of_funds_amount=60_000,
            source_of_funds_documented=False,
            account_type="business",
        )
        assessment = assess(customer, Policy())
        assert assessment.decision is Decision.DECLINE
        assert assessment.tier is RiskTier.HIGH

    def test_a_thin_file_is_referred_not_accepted(self):
        customer = make_customer(
            address=Address(country="GB", quality=AddressQuality.SELF_DECLARED),
            source_of_funds=SourceOfFunds.UNKNOWN,
            source_of_funds_amount=0.0,
            source_of_funds_documented=False,
            expected_monthly_volume=0.0,
            expected_monthly_volume_documented=False,
        )
        assessment = assess(customer, Policy())
        assert assessment.decision is Decision.REFER


class TestRequiredActions:
    def test_a_clean_customer_needs_no_remedial_action(self):
        assessment = assess(make_customer(), Policy())
        assert assessment.required_actions == [
            "Set the next periodic review for 36 months."
        ]

    def test_a_declined_customer_is_not_asked_to_chase_documents(self):
        """This was a defect.

        The action list for a sanctioned customer read "Wait for the
        document verification to complete" and "Obtain a proof of
        address". Nobody calls a sanctioned customer to ask for a
        proof of address.
        """
        customer = make_customer(
            is_sanctioned=True,
            sanctions_hit="name and date of birth",
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PROVIDED,
                ),
            ),
            source_of_funds=SourceOfFunds.UNKNOWN,
            source_of_funds_amount=0.0,
            source_of_funds_documented=False,
        )
        assessment = assess(customer, Policy())
        assert assessment.decision is Decision.DECLINE
        assert not any(
            "verification" in action for action in assessment.required_actions
        )
        assert not any(
            "proof of address" in action for action in assessment.required_actions
        )

    def test_a_declined_customer_is_told_to_report_it(self):
        customer = make_customer(is_sanctioned=True)
        assessment = assess(customer, Policy())
        assert any(
            "report" in action.lower() for action in assessment.required_actions
        )

    def test_the_renewal_action_names_the_document(self):
        """This was a defect.

        The action used a minimum across every document, so a
        customer with a passport with 60 days left and a utility bill
        with 30 days left was told to diarise a renewal "before 0
        days", which is not actionable.
        """
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.VERIFIED,
                    days_until_expiry=60,
                ),
                Document(
                    doc_type=DocumentType.UTILITY_BILL,
                    status=VerificationStatus.VERIFIED,
                    days_until_expiry=30,
                    shows_address=True,
                ),
            )
        )
        assessment = assess(customer, Policy())
        renewals = [
            action for action in assessment.required_actions if "renewal" in action
        ]
        assert len(renewals) == 1
        assert "passport" in renewals[0]
        assert "60" in renewals[0]

    def test_a_confirmed_match_is_not_offered_as_one_to_clear(self):
        """A confirmed match is reported, not cleared."""
        customer = make_customer(is_sanctioned=True, sanctions_hit="name")
        assessment = assess(customer, Policy())
        assert not any(
            "Clear the sanctions screening hit" in action
            for action in assessment.required_actions
        )

    def test_a_possible_match_is_offered_as_one_to_clear(self):
        customer = make_customer(sanctions_hit="name and date of birth")
        assessment = assess(customer, Policy())
        assert any(
            "Clear the sanctions screening hit" in action
            for action in assessment.required_actions
        )

    def test_actions_are_unique(self):
        customer = make_customer(is_pep=True, has_criminal_record=True)
        assessment = assess(customer, Policy())
        assert len(assessment.required_actions) == len(
            set(assessment.required_actions)
        )


class TestOutstandingDocuments:
    def test_a_complete_file_has_nothing_outstanding(self):
        assert identity_documents_outstanding(make_customer(), Policy()) == []

    def test_a_missing_verified_document_is_outstanding(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PENDING,
                ),
            )
        )
        outstanding = identity_documents_outstanding(customer, Policy())
        assert "A verified identity document" in outstanding

    def test_a_thin_address_needs_a_proof_of_address(self):
        customer = make_customer(
            address=Address(country="GB", quality=AddressQuality.THIN)
        )
        outstanding = identity_documents_outstanding(customer, Policy())
        assert "A proof of address" in outstanding

    def test_a_photocopy_names_the_document(self):
        """This was a defect.

        It said "The original of the document on file", which is
        singular and there were two documents on file. It is a call
        script; it has to say which one.
        """
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.VERIFIED,
                    is_photocopy=True,
                ),
            )
        )
        outstanding = identity_documents_outstanding(customer, Policy())
        assert any("passport" in item for item in outstanding)

    def test_a_photocopy_of_a_bank_statement_is_not_outstanding(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.VERIFIED,
                ),
                Document(
                    doc_type=DocumentType.BANK_STATEMENT,
                    status=VerificationStatus.VERIFIED,
                    is_photocopy=True,
                ),
            )
        )
        outstanding = identity_documents_outstanding(customer, Policy())
        assert not any("bank statement" in item for item in outstanding)


class TestThePolicyAddressFloorReachesTheActions:
    """The policy has to reach the two lists a human works from.

    The check was fixed to read the policy's address floor, but the
    lists that follow it were still built on hardcoded quality names.
    The report said the address was below the bar and the call script
    did not ask for one, which is the sort of contradiction that gets
    a customer onboarded without a proof of address.
    """

    def _a_customer_with(self, quality: AddressQuality) -> Customer:
        """A customer whose only problem is the quality of the address."""
        return make_customer(
            address=Address(
                country="GB",
                quality=quality,
                months_at_address=74,
            )
        )

    def test_the_action_list_asks_for_a_proof_of_address_when_the_policy_says_so(self):
        """A standard address under a strict policy needs a proof.

        The old action list keyed off two finding codes, and a
        standard address produced neither, so there was nothing for
        it to key off.
        """
        policy = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)
        customer = self._a_customer_with(AddressQuality.STANDARD)
        assessment = assess(customer, policy)
        assert "Obtain a proof of address." in assessment.required_actions

    def test_the_outstanding_list_asks_for_a_proof_of_address(self):
        """The call script has to agree with the assessment."""
        policy = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)
        customer = self._a_customer_with(AddressQuality.STANDARD)
        outstanding = identity_documents_outstanding(customer, policy)
        assert "A proof of address" in outstanding

    def test_neither_list_asks_for_one_when_the_address_meets_the_bar(self):
        """Meeting the bar means nothing is outstanding."""
        policy = Policy(min_standard_address_quality=AddressQuality.STANDARD)
        customer = self._a_customer_with(AddressQuality.STANDARD)
        assert "A proof of address" not in identity_documents_outstanding(
            customer, policy
        )
        assessment = assess(customer, policy)
        assert "Obtain a proof of address." not in assessment.required_actions

    def test_a_lenient_policy_does_not_ask_for_a_proof_of_address(self):
        """A policy that accepts a thin address asks for nothing."""
        policy = Policy(min_standard_address_quality=AddressQuality.THIN)
        customer = self._a_customer_with(AddressQuality.THIN)
        assert "A proof of address" not in identity_documents_outstanding(
            customer, policy
        )
        assessment = assess(customer, policy)
        assert "Obtain a proof of address." not in assessment.required_actions

    def test_the_risk_score_rises_when_the_policy_is_stricter(self):
        """A stricter policy has to make the customer look worse.

        The same customer under a stricter policy should carry more
        risk points, because the shortfall against a higher bar is a
        bigger shortfall.
        """
        customer = self._a_customer_with(AddressQuality.STANDARD)

        lenient = Policy(min_standard_address_quality=AddressQuality.STANDARD)
        strict = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)

        lenient_score, _ = risk_score(customer, lenient)
        strict_score, _ = risk_score(customer, strict)

        assert strict_score > lenient_score


class TestThePolicyDecidesTheFile:
    """The policy has to decide what counts as evidence, not just note it.

    Two defects were found by reading the report after the address
    check was fixed to consult the policy. Both were the same mistake
    in two places: the policy's rule was applied to the risk score
    and then ignored by everything the decision was built on.

    The report said "a proof of address" was outstanding while the
    decision said "accepted", and the evidence score said the file
    was 100 out of 100 while the policy said the address was not
    good enough. Three lines apart, saying opposite things.
    """

    def _a_customer_with(self, quality: AddressQuality) -> Customer:
        """A customer whose file is complete apart from the address.

        The identity document is verified and current, the source of
        funds is documented and the expected activity is evidenced.
        Nothing is outstanding except the address, so a change in the
        assessment can only have come from the address rule.
        """
        return make_customer(
            address=Address(
                country="GB",
                quality=quality,
                months_at_address=74,
            ),
        )

    def test_the_evidence_score_does_not_credit_an_address_below_the_bar(self):
        """An address the bank will not accept is not evidence.

        The evidence score used to give a standard address 18 points
        whatever the policy said, so a customer whose address fell
        short of the bank's own standard still had a file scoring 100
        out of 100.
        """
        customer = self._a_customer_with(AddressQuality.STANDARD)

        lenient = Policy(min_standard_address_quality=AddressQuality.STANDARD)
        strict = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)

        lenient_evidence, _ = evidence_score(customer, lenient)
        strict_evidence, _ = evidence_score(customer, strict)

        assert lenient_evidence > strict_evidence

    def test_the_decision_refuses_to_accept_an_address_below_the_bar(self):
        """The decision cannot contradict the outstanding list.

        This is the same argument the pipeline already makes for a
        missing identity document: the report lists what is missing,
        so a decision of accept would contradict it. An address below
        the policy's floor is on that list.
        """
        customer = self._a_customer_with(AddressQuality.STANDARD)
        strict = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)

        assessment = assess(customer, strict)

        assert assessment.decision is Decision.REFER
        assert "Obtain a proof of address." in assessment.required_actions

    def test_an_address_meeting_the_bar_is_accepted_as_before(self):
        """The fix must not change the normal case.

        A customer whose address meets the policy's floor is accepted
        on a complete file, exactly as before.
        """
        customer = self._a_customer_with(AddressQuality.STANDARD)
        policy = Policy(min_standard_address_quality=AddressQuality.STANDARD)

        assessment = assess(customer, policy)

        assert assessment.decision is Decision.ACCEPT
        assert "Obtain a proof of address." not in assessment.required_actions

    def test_a_corroborated_address_is_accepted_under_the_strictest_policy(self):
        """The strict policy still accepts a good file."""
        customer = self._a_customer_with(AddressQuality.CORROBORATED)
        strict = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)

        assessment = assess(customer, strict)

        assert assessment.decision is Decision.ACCEPT
        assert "Obtain a proof of address." not in assessment.required_actions

    def test_the_decision_and_the_outstanding_list_agree(self):
        """The two things a reader compares must not contradict.

        Whatever the policy, a decision of accept means nothing is
        outstanding, and a proof of address on the outstanding list
        means the customer was not accepted outright.
        """
        for floor in AddressQuality:
            policy = Policy(min_standard_address_quality=floor)
            for quality in AddressQuality:
                customer = self._a_customer_with(quality)
                assessment = assess(customer, policy)
                outstanding = identity_documents_outstanding(customer, policy)

                if "A proof of address" in outstanding:
                    assert assessment.decision is not Decision.ACCEPT, (
                        f"a proof of address was outstanding under a {floor.value} "
                        f"floor for a {quality.value} address, but the decision "
                        f"was {assessment.decision.value}"
                    )


class TestDocumentSummary:
    def test_one_row_per_document(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.VERIFIED,
                    days_until_expiry=1_180,
                ),
                Document(
                    doc_type=DocumentType.UTILITY_BILL,
                    status=VerificationStatus.VERIFIED,
                    days_until_expiry=45,
                    shows_address=True,
                ),
            )
        )
        rows = document_summary(customer)
        assert len(rows) == 2
        assert rows[0]["type"] == "passport"
        assert rows[1]["shows_address"] is True


class TestAssess:
    def test_the_checks_run_are_reported(self):
        assessment = assess(make_customer(), Policy())
        assert "identity_documents" in assessment.checks_run
        assert "sanctions_screening" in assessment.checks_run
        assert len(assessment.checks_run) == 6

    def test_the_review_cycle_follows_the_tier(self):
        assessment = assess(make_customer(), Policy())
        assert assessment.review_months == RiskTier.LOW.review_months

    def test_the_reasons_are_the_high_severity_findings(self):
        customer = make_customer(is_pep=True)
        assessment = assess(customer, Policy())
        assert assessment.reasons
        assert all(isinstance(r, str) for r in assessment.reasons)

    def test_an_assessment_carries_both_scores(self):
        assessment = assess(make_customer(), Policy())
        assert assessment.score == 0
        assert assessment.evidence_score == MAX_EVIDENCE_SCORE

    def test_the_policy_defaults_when_none_is_given(self):
        assessment = assess(make_customer())
        assert assessment.decision is Decision.ACCEPT


class TestReport:
    def test_the_report_names_the_customer(self):
        assessment = assess(make_customer(), Policy())
        report = render(assessment, make_customer(), Policy())
        assert "KYC-001" in report
        assert "Jordan Avery" in report

    def test_the_report_shows_both_scores(self):
        assessment = assess(make_customer(), Policy())
        report = render(assessment, make_customer(), Policy())
        assert "Risk score" in report
        assert "Evidence score" in report

    def test_the_report_lists_the_outstanding_documents(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PENDING,
                ),
            )
        )
        assessment = assess(customer, Policy())
        report = render(assessment, customer, Policy())
        assert "STILL NEEDED" in report
        assert "A verified identity document" in report

    def test_the_report_does_not_contradict_itself(self):
        """The defect this guards against.

        The old code could say "ACCEPTED" and then list a verified
        identity document under "STILL NEEDED".
        """
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PENDING,
                ),
            )
        )
        assessment = assess(customer, Policy())
        report = render(assessment, customer, Policy())
        assert "ACCEPTED" not in report
        assert "REFERRED TO COMPLIANCE" in report

    def test_the_report_shows_the_findings(self):
        customer = make_customer(is_pep=True)
        assessment = assess(customer, Policy())
        report = render(assessment, customer, Policy())
        assert "Politically exposed person" in report

    def test_the_report_lists_the_required_actions(self):
        customer = make_customer(is_pep=True)
        assessment = assess(customer, Policy())
        report = render(assessment, customer, Policy())
        assert "REQUIRED ACTIONS" in report
        assert "enhanced due diligence" in report

    def test_a_clean_report_says_the_file_is_clean(self):
        assessment = assess(make_customer(), Policy())
        report = render(assessment, make_customer(), Policy())
        assert "Nothing found. The file is clean." in report

    def test_the_summary_is_one_line(self):
        assessment = assess(make_customer(), Policy())
        summary = render_summary(assessment)
        assert "\n" not in summary
        assert "[OK]" in summary

    def test_the_summary_marker_matches_the_decision(self):
        cases = [
            (Decision.ACCEPT, "[OK]"),
            (Decision.ACCEPT_WITH_MONITORING, "[MONITOR]"),
            (Decision.REFER, "[REFER]"),
            (Decision.DECLINE, "[DECLINE]"),
        ]
        for decision, marker in cases:
            assessment = Assessment(decision=decision, tier=RiskTier.LOW)
            assert marker in render_summary(assessment)
