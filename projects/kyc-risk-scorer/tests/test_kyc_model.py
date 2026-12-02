"""The model: the dataclasses, the enums and the validation.

The model is the part of the package that everything else trusts, so
these tests are mostly about the things that would otherwise fail
deep inside a check with a confusing error.
"""

import pytest

from kyc_risk_scorer import (
    AccountType,
    Address,
    AddressQuality,
    Customer,
    Decision,
    Document,
    DocumentType,
    Policy,
    RiskTier,
    SourceOfFunds,
    VerificationStatus,
)


class TestRiskTier:
    def test_ranks_are_ordered(self):
        assert RiskTier.LOW.rank < RiskTier.STANDARD.rank
        assert RiskTier.STANDARD.rank < RiskTier.ELEVATED.rank
        assert RiskTier.ELEVATED.rank < RiskTier.HIGH.rank

    def test_review_cycle_shortens_as_risk_rises(self):
        assert RiskTier.LOW.review_months > RiskTier.STANDARD.review_months
        assert RiskTier.STANDARD.review_months > RiskTier.ELEVATED.review_months
        assert RiskTier.ELEVATED.review_months > RiskTier.HIGH.review_months

    def test_only_the_risky_tiers_need_approval(self):
        assert not RiskTier.LOW.needs_approval
        assert not RiskTier.STANDARD.needs_approval
        assert RiskTier.ELEVATED.needs_approval
        assert RiskTier.HIGH.needs_approval


class TestDecision:
    def test_ranks_are_ordered(self):
        assert Decision.ACCEPT.rank < Decision.ACCEPT_WITH_MONITORING.rank
        assert Decision.ACCEPT_WITH_MONITORING.rank < Decision.REFER.rank
        assert Decision.REFER.rank < Decision.DECLINE.rank


class TestDocument:
    def test_accepts_the_enum_member(self):
        document = Document(
            doc_type=DocumentType.PASSPORT,
            status=VerificationStatus.VERIFIED,
        )
        assert document.doc_type is DocumentType.PASSPORT
        assert document.status is VerificationStatus.VERIFIED

    def test_accepts_the_string_value(self):
        """A document read from JSON has strings in it.

        The alternative was a document that constructed cleanly and
        then failed deep inside a check.
        """
        document = Document(doc_type="passport", status="verified")
        assert document.doc_type is DocumentType.PASSPORT
        assert document.status is VerificationStatus.VERIFIED

    def test_a_verified_document_may_not_match_the_name(self):
        """This was a defect.

        The model refused to hold a verified document whose name did
        not match the profile, which made the NAME_MISMATCH finding
        unreachable. A verification provider checks that a document is
        genuine; it does not check that the name is spelled the same
        way on the document as on the application. The model holds the
        fact, the check reports it.
        """
        document = Document(
            doc_type=DocumentType.PASSPORT,
            status=VerificationStatus.VERIFIED,
            name_matches_profile=False,
        )
        assert document.name_matches_profile is False

    def test_a_verified_document_may_not_match_the_date_of_birth(self):
        document = Document(
            doc_type=DocumentType.PASSPORT,
            status=VerificationStatus.VERIFIED,
            dob_matches_profile=False,
        )
        assert document.dob_matches_profile is False

    def test_an_unverified_document_need_not_match_the_name(self):
        document = Document(
            doc_type=DocumentType.PASSPORT,
            status=VerificationStatus.PROVIDED,
            name_matches_profile=False,
        )
        assert document.name_matches_profile is False


class TestAddress:
    def test_rejects_an_empty_country(self):
        with pytest.raises(ValueError, match="country"):
            Address(country="   ")

    def test_rejects_negative_months_at_address(self):
        with pytest.raises(ValueError, match="months"):
            Address(country="GB", months_at_address=-1)

    def test_accepts_the_string_quality(self):
        address = Address(country="GB", quality="corroborated")
        assert address.quality is AddressQuality.CORROBORATED


class TestCustomer:
    def test_rejects_an_empty_id(self):
        with pytest.raises(ValueError, match="customer_id"):
            Customer(customer_id="", full_name="Someone")

    def test_rejects_an_empty_name(self):
        with pytest.raises(ValueError, match="full_name"):
            Customer(customer_id="KYC-001", full_name="  ")

    def test_rejects_a_negative_source_of_funds_amount(self):
        with pytest.raises(ValueError, match="source of funds"):
            Customer(
                customer_id="KYC-001",
                full_name="Someone",
                source_of_funds_amount=-1.0,
            )

    def test_rejects_a_negative_expected_volume(self):
        with pytest.raises(ValueError, match="expected monthly volume"):
            Customer(
                customer_id="KYC-001",
                full_name="Someone",
                expected_monthly_volume=-100.0,
            )

    def test_accepts_string_enum_fields(self):
        customer = Customer(
            customer_id="KYC-001",
            full_name="Someone",
            account_type="crypto_exchange",
            source_of_funds="crypto",
        )
        assert customer.account_type is AccountType.CRYPTO_EXCHANGE
        assert customer.source_of_funds is SourceOfFunds.CRYPTO

    def test_rejects_an_unknown_account_type(self):
        with pytest.raises(ValueError):
            Customer(
                customer_id="KYC-001",
                full_name="Someone",
                account_type="not_an_account_type",
            )


class TestPolicy:
    def test_rejects_thresholds_out_of_order(self):
        with pytest.raises(ValueError, match="low risk threshold"):
            Policy(low_risk_max=90, elevated_risk_min=60)

    def test_rejects_thresholds_that_are_not_ascending(self):
        with pytest.raises(ValueError, match="in order"):
            Policy(low_risk_max=10, elevated_risk_min=60, high_risk_min=50)

    def test_rejects_a_top_threshold_above_one_hundred(self):
        with pytest.raises(ValueError, match="in order"):
            Policy(low_risk_max=10, elevated_risk_min=60, high_risk_min=120)

    def test_rejects_a_negative_expiry_warning(self):
        with pytest.raises(ValueError, match="expiry warning"):
            Policy(document_expiry_warning_days=-1)
