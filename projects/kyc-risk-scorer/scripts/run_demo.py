"""Run the KYC assessment over a handful of customers.

Each scenario is a different onboarding situation: the clean case, the
one missing a document, the politically exposed person, the
high risk jurisdiction, the crypto business, and the one that is
refused outright.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kyc_risk_scorer import (  # noqa: E402
    Address,
    AddressQuality,
    Customer,
    Document,
    DocumentType,
    Policy,
    SourceOfFunds,
    VerificationStatus,
    assess,
    render,
    render_summary,
)


def salaried_customer() -> Customer:
    """A straightforward customer with a complete file."""
    return Customer(
        customer_id="KYC-001",
        full_name="Jordan Avery",
        date_of_birth="1988-04-12",
        nationality="GB",
        address=Address(
            country="GB",
            postcode="BS1 4TR",
            quality=AddressQuality.CORROBORATED,
            months_at_address=74,
        ),
        documents=(
            Document(
                doc_type=DocumentType.PASSPORT,
                status=VerificationStatus.VERIFIED,
                country="GB",
                days_until_expiry=1_180,
            ),
            Document(
                doc_type=DocumentType.UTILITY_BILL,
                status=VerificationStatus.VERIFIED,
                country="GB",
                days_until_expiry=45,
                shows_address=True,
            ),
        ),
        source_of_funds=SourceOfFunds.SALARY,
        source_of_funds_amount=2_600,
        source_of_funds_documented=True,
        account_type="personal",
        expected_monthly_volume=2_400,
        expected_monthly_volume_documented=True,
    )


def missing_document() -> Customer:
    """A good customer whose document has not been verified yet."""
    return Customer(
        customer_id="KYC-002",
        full_name="Priya Raman",
        date_of_birth="1994-11-30",
        nationality="GB",
        address=Address(
            country="GB",
            postcode="M1 4WB",
            quality=AddressQuality.STANDARD,
            months_at_address=30,
        ),
        documents=(
            Document(
                doc_type=DocumentType.DRIVERS_LICENCE,
                status=VerificationStatus.PENDING,
                country="GB",
                days_until_expiry=620,
            ),
        ),
        source_of_funds=SourceOfFunds.SALARY,
        source_of_funds_amount=2_100,
        source_of_funds_documented=True,
        account_type="personal",
        expected_monthly_volume=1_900,
    )


def politically_exposed() -> Customer:
    """A regional official's cousin. Enhanced, not refused."""
    return Customer(
        customer_id="KYC-003",
        full_name="Alexei Volkov",
        date_of_birth="1979-02-19",
        nationality="RU",
        is_pep=True,
        pep_role="a deputy minister's office",
        is_related_to_pep=True,
        address=Address(
            country="GB",
            postcode="SW1A 2AA",
            quality=AddressQuality.CORROBORATED,
            months_at_address=18,
        ),
        documents=(
            Document(
                doc_type=DocumentType.PASSPORT,
                status=VerificationStatus.VERIFIED,
                country="GB",
                days_until_expiry=900,
            ),
        ),
        source_of_funds=SourceOfFunds.INVESTMENT,
        source_of_funds_amount=4_000_000,
        source_of_funds_documented=True,
        account_type="investment",
        expected_monthly_volume=120_000,
        expected_monthly_volume_documented=True,
        has_a_referral=True,
    )


def high_risk_jurisdiction() -> Customer:
    """A customer in a high risk country with a thin file."""
    return Customer(
        customer_id="KYC-004",
        full_name="Farid Karimov",
        date_of_birth="1991-07-02",
        nationality="AF",
        address=Address(
            country="AF",
            postcode="",
            quality=AddressQuality.THIN,
            months_at_address=2,
            is_high_risk_country=True,
        ),
        documents=(
            Document(
                doc_type=DocumentType.NATIONAL_ID,
                status=VerificationStatus.PROVIDED,
                country="AF",
                days_until_expiry=200,
            ),
        ),
        source_of_funds=SourceOfFunds.CASH,
        source_of_funds_amount=60_000,
        source_of_funds_documented=False,
        account_type="business",
        expected_monthly_volume=25_000,
        is_industry_exposed=True,
        has_criminal_record=True,
    )


def crypto_business() -> Customer:
    """A crypto exchange with money that does not reconcile."""
    return Customer(
        customer_id="KYC-005",
        full_name="Tomas Beier",
        date_of_birth="1990-09-14",
        nationality="CZ",
        address=Address(
            country="MT",
            postcode="VLT 1117",
            quality=AddressQuality.STANDARD,
            months_at_address=9,
        ),
        documents=(
            Document(
                doc_type=DocumentType.PASSPORT,
                status=VerificationStatus.VERIFIED,
                country="CZ",
                days_until_expiry=1_400,
            ),
            Document(
                doc_type=DocumentType.BANK_STATEMENT,
                status=VerificationStatus.VERIFIED,
                country="MT",
                days_until_expiry=30,
                is_photocopy=True,
            ),
        ),
        source_of_funds=SourceOfFunds.CRYPTO,
        source_of_funds_amount=180_000,
        source_of_funds_documented=True,
        account_type="crypto_exchange",
        expected_monthly_volume=2_400_000,
        expected_monthly_volume_documented=True,
        is_industry_exposed=True,
    )


def sanctioned_customer() -> Customer:
    """A customer who matches a sanctions list."""
    return Customer(
        customer_id="KYC-006",
        full_name="Dmitri Volkov",
        date_of_birth="1975-03-08",
        nationality="RU",
        is_sanctioned=True,
        sanctions_hit="name, date of birth and nationality",
        address=Address(
            country="GB",
            postcode="E1 6AN",
            quality=AddressQuality.THIN,
            months_at_address=5,
        ),
        documents=(
            Document(
                doc_type=DocumentType.PASSPORT,
                status=VerificationStatus.PROVIDED,
                country="RU",
                days_until_expiry=300,
            ),
        ),
        source_of_funds=SourceOfFunds.UNKNOWN,
        account_type="business",
        expected_monthly_volume=90_000,
    )


def main() -> None:
    policy = Policy()
    customers = [
        salaried_customer(),
        missing_document(),
        politically_exposed(),
        high_risk_jurisdiction(),
        crypto_business(),
        sanctioned_customer(),
    ]

    for customer in customers:
        assessment = assess(customer, policy)
        print(render(assessment, customer, policy))
        print()

    print("=" * 76)
    print("  SUMMARY")
    print("=" * 76)
    for customer in customers:
        assessment = assess(customer, policy)
        print(f"  {customer.customer_id}  {render_summary(assessment)}")
    print("=" * 76)


if __name__ == "__main__":
    main()
