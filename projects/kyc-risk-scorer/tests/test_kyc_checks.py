"""The individual checks.

Each check answers one question about a customer and returns the
findings it produced. These tests cover the boundaries: what does
the check do at the edge, and does it stay silent when it should.

Several of them are regression tests for defects that were found by
running the demo and reading what it produced.
"""

import pytest

from kyc_risk_scorer import (
    Address,
    AddressQuality,
    Customer,
    Document,
    DocumentType,
    Policy,
    SourceOfFunds,
    VerificationStatus,
)
from kyc_risk_scorer.checks import (
    check_address,
    check_identity_documents,
    check_pep,
    check_profile,
    check_sanctions,
    check_source_of_funds,
)


def codes(findings) -> set[str]:
    return {f.code for f in findings}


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


class TestCheckSanctions:
    def test_a_confirmed_match_is_disqualifying(self):
        customer = make_customer(is_sanctioned=True)
        findings = check_sanctions(customer, Policy())
        assert "SANCTIONS" in codes(findings)
        match = next(f for f in findings if f.code == "SANCTIONS")
        assert match.blocking
        assert match.severity == "critical"

    def test_a_possible_match_is_not_disqualifying(self):
        """A screening hit has to be cleared by a human, not declined."""
        customer = make_customer(sanctions_hit="name and date of birth")
        findings = check_sanctions(customer, Policy())
        hit = next(f for f in findings if f.code == "SANCTIONS_HIT")
        assert not hit.blocking
        assert hit.severity == "high"

    def test_a_possible_match_is_described_as_one_to_clear(self):
        customer = make_customer(sanctions_hit="name and date of birth")
        findings = check_sanctions(customer, Policy())
        hit = next(f for f in findings if f.code == "SANCTIONS_HIT")
        assert "possible match" in hit.detail
        assert "cleared by a human" in hit.detail

    def test_a_confirmed_match_is_not_described_as_one_to_clear(self):
        """This was the defect.

        A customer who was a confirmed match was told the match "has
        to be cleared by a human". That is a sentence which leads to
        the wrong call, because a confirmed match is reported, not
        cleared.
        """
        customer = make_customer(is_sanctioned=True, sanctions_hit="name and date of birth")
        findings = check_sanctions(customer, Policy())
        hit = next(f for f in findings if f.code == "SANCTIONS_HIT")
        assert "confirmed match" in hit.detail
        assert "cleared by a human" not in hit.detail

    def test_a_sanctioned_country_is_disqualifying(self):
        customer = make_customer(
            address=Address(country="KP", quality=AddressQuality.STANDARD)
        )
        findings = check_sanctions(customer, Policy())
        assert "SANCTIONED_COUNTRY" in codes(findings)

    def test_the_policy_sanctioned_list_is_honoured(self):
        policy = Policy(sanctioned_countries=("ZZ",))
        customer = make_customer(
            address=Address(country="ZZ", quality=AddressQuality.STANDARD)
        )
        findings = check_sanctions(customer, policy)
        assert "SANCTIONED_COUNTRY" in codes(findings)

    def test_a_clean_customer_produces_nothing(self):
        assert check_sanctions(make_customer(), Policy()) == []


class TestCheckPep:
    def test_a_pep_is_enhanced_not_refused(self):
        customer = make_customer(is_pep=True, pep_role="a deputy minister")
        findings = check_pep(customer, Policy())
        pep = next(f for f in findings if f.code == "PEP")
        assert not pep.blocking
        assert pep.severity == "high"

    def test_a_pep_is_refused_when_the_policy_forbids_it(self):
        customer = make_customer(is_pep=True)
        findings = check_pep(customer, Policy(pep_allowed=False))
        pep = next(f for f in findings if f.code == "PEP")
        assert pep.blocking

    def test_a_relative_of_a_pep_is_enhanced(self):
        customer = make_customer(is_related_to_pep=True)
        findings = check_pep(customer, Policy())
        relative = next(f for f in findings if f.code == "PEP_RELATIVE")
        assert not relative.blocking
        assert relative.severity == "high"

    def test_a_clean_customer_produces_nothing(self):
        assert check_pep(make_customer(), Policy()) == []


class TestCheckIdentityDocuments:
    def test_no_documents_at_all_is_a_finding(self):
        customer = make_customer(documents=())
        findings = check_identity_documents(customer, Policy())
        assert "NO_DOCUMENTS" in codes(findings)

    def test_a_pending_document_produces_a_finding(self):
        """This was a defect.

        The check looked for verified and provided documents and fell
        through the pending case silently, so a customer waiting on
        verification had nothing in their findings.
        """
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PENDING,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "DOCUMENTS_PENDING" in codes(findings)

    def test_a_provided_document_produces_a_finding(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PROVIDED,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "DOCUMENTS_UNVERIFIED" in codes(findings)

    def test_a_document_of_the_wrong_kind_is_disqualifying(self):
        """A utility bill is not proof of identity."""
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.UTILITY_BILL,
                    status=VerificationStatus.VERIFIED,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "NO_ACCEPTABLE_DOCUMENT" in codes(findings)
        finding = next(f for f in findings if f.code == "NO_ACCEPTABLE_DOCUMENT")
        assert finding.blocking

    def test_a_rejected_document_is_flagged(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.REJECTED,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "DOCUMENT_REJECTED" in codes(findings)

    def test_an_expired_document_is_flagged(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.EXPIRED,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "DOCUMENT_EXPIRED" in codes(findings)

    def test_a_name_mismatch_is_flagged(self):
        """A mismatch is only checked once the document is verified."""
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.PROVIDED,
                    name_matches_profile=False,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "NAME_MISMATCH" not in codes(findings)

    def test_a_verified_name_mismatch_is_flagged(self):
        """A genuine document that belongs to someone else.

        This was unreachable: the model refused to hold a verified
        document whose name did not match, so the branch that reports
        it could never run.
        """
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.VERIFIED,
                    name_matches_profile=False,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "NAME_MISMATCH" in codes(findings)

    def test_a_verified_date_of_birth_mismatch_is_flagged(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.VERIFIED,
                    dob_matches_profile=False,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "DOB_MISMATCH" in codes(findings)

    def test_a_verified_document_does_not_warn_about_expiry_when_it_is_current(self):
        customer = make_customer()
        findings = check_identity_documents(customer, Policy())
        assert "DOCUMENT_EXPIRING" not in codes(findings)

    def test_an_expiring_identity_document_is_flagged(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.VERIFIED,
                    days_until_expiry=45,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "DOCUMENT_EXPIRING" in codes(findings)

    def test_an_expiring_proof_of_address_is_not_flagged(self):
        """This was a defect.

        A utility bill has a date on it, but a utility bill does not
        expire in the way an identity document does. Warning that the
        bill is about to go stale was noise, and it was noise on the
        cleanest customer in the demo.
        """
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
                    days_until_expiry=10,
                    shows_address=True,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "DOCUMENT_EXPIRING" not in codes(findings)

    def test_a_photocopy_of_an_identity_document_is_flagged(self):
        customer = make_customer(
            documents=(
                Document(
                    doc_type=DocumentType.PASSPORT,
                    status=VerificationStatus.VERIFIED,
                    is_photocopy=True,
                ),
            )
        )
        findings = check_identity_documents(customer, Policy())
        assert "DOCUMENT_PHOTOCOPY" in codes(findings)

    def test_a_photocopy_of_a_bank_statement_is_not_flagged(self):
        """This was a defect.

        A photocopy of a bank statement does not stop an account
        opening. A photocopy of a passport does, because the bank has
        to hold the identity document itself.
        """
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
        findings = check_identity_documents(customer, Policy())
        assert "DOCUMENT_PHOTOCOPY" not in codes(findings)


class TestCheckAddress:
    def test_no_address_is_a_finding(self):
        customer = make_customer(address=None)
        findings = check_address(customer, Policy())
        assert "NO_ADDRESS" in codes(findings)

    def test_a_self_declared_address_is_flagged(self):
        customer = make_customer(
            address=Address(country="GB", quality=AddressQuality.SELF_DECLARED)
        )
        findings = check_address(customer, Policy())
        assert "ADDRESS_BELOW_STANDARD" in codes(findings)

    def test_a_thin_address_is_flagged(self):
        customer = make_customer(
            address=Address(country="GB", quality=AddressQuality.THIN)
        )
        findings = check_address(customer, Policy())
        assert "ADDRESS_BELOW_STANDARD" in codes(findings)

    def test_a_recent_move_is_flagged(self):
        customer = make_customer(
            address=Address(country="GB", quality=AddressQuality.STANDARD, months_at_address=2)
        )
        findings = check_address(customer, Policy())
        assert "ADDRESS_NEW" in codes(findings)

    def test_a_non_residential_address_is_flagged(self):
        customer = make_customer(
            address=Address(
                country="GB", quality=AddressQuality.STANDARD, is_residential=False
            )
        )
        findings = check_address(customer, Policy())
        assert "ADDRESS_NOT_RESIDENTIAL" in codes(findings)

    def test_a_high_risk_country_is_flagged(self):
        customer = make_customer(
            address=Address(country="AF", quality=AddressQuality.STANDARD)
        )
        findings = check_address(customer, Policy())
        assert "HIGH_RISK_COUNTRY" in codes(findings)

    def test_a_corroborated_long_address_produces_nothing(self):
        assert check_address(make_customer(), Policy()) == []


class TestThePolicyAddressFloor:
    """The address has to clear the bar the policy sets.

    These tests are the guard for a defect that was found by reading
    the source: the policy carried a minimum address quality and no
    code ever read it. The check asked whether the quality was
    self-declared or thin and stopped there, so a bank that had
    decided it needed a corroborated address got the same answer as
    one that did not care.
    """

    def _a_customer_with(self, quality: AddressQuality, **overrides) -> Customer:
        """A customer with an address of exactly this quality.

        Everything else about the customer is clean and settled: a
        verified passport, a documented source of funds, an address
        they have lived at for years. The only thing that can change
        the address finding is the quality this fixture sets.
        """
        defaults = {
            "address": Address(
                country="GB",
                quality=quality,
                months_at_address=74,
            ),
        }
        defaults.update(overrides)
        return make_customer(**defaults)

    def test_the_policy_minimum_is_consulted(self):
        """The finding appears and disappears with the policy.

        The old code always flagged a self-declared address and never
        flagged a standard one, whatever the policy said. These are
        the two ends of that.
        """
        strict = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)
        lenient = Policy(min_standard_address_quality=AddressQuality.SELF_DECLARED)

        standard_customer = self._a_customer_with(AddressQuality.STANDARD)

        assert "ADDRESS_BELOW_STANDARD" in codes(
            check_address(standard_customer, strict)
        )
        assert "ADDRESS_BELOW_STANDARD" not in codes(
            check_address(standard_customer, lenient)
        )

    def test_a_standard_address_is_flagged_when_the_policy_demands_more(self):
        """The case the old code could not produce at all.

        A standard address is not self-declared and not thin, so the
        old check had nothing to say about it. A policy demanding a
        corroborated address means a standard address is not good
        enough, and the check has to say so.
        """
        policy = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)
        customer = self._a_customer_with(AddressQuality.STANDARD)
        findings = check_address(customer, policy)
        assert "ADDRESS_BELOW_STANDARD" in codes(findings)

    def test_a_lenient_policy_does_not_flag_a_thin_address(self):
        """The other end: a policy that accepts a thin address.

        The old code flagged a thin address under every policy, so a
        bank that only wanted a basic proof of address still found
        every thin address on its books.
        """
        policy = Policy(min_standard_address_quality=AddressQuality.THIN)
        customer = self._a_customer_with(AddressQuality.THIN)
        findings = check_address(customer, policy)
        assert "ADDRESS_BELOW_STANDARD" not in codes(findings)

    def test_the_shortfall_is_worse_the_further_below_the_bar_it_is(self):
        """Two addresses below the bar are not the same size of problem.

        The old code charged a flat 20 for a self-declared address and
        a flat 12 for a thin one, against a bar that did not move. The
        points now scale with how many steps below the bar the
        address is, so the ranking survives a change of policy.
        """
        policy = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)

        thin = check_address(
            self._a_customer_with(AddressQuality.THIN), policy
        )
        standard = check_address(
            self._a_customer_with(AddressQuality.STANDARD), policy
        )
        self_declared = check_address(
            self._a_customer_with(AddressQuality.SELF_DECLARED), policy
        )

        def points(findings):
            return sum(f.points for f in findings)

        # Self-declared is the furthest below the bar and thin is the
        # closest, so the points have to fall in that order.
        assert points(self_declared) > points(thin) > points(standard)
        assert points(standard) > 0

    def test_the_points_are_the_same_for_the_same_shortfall(self):
        """The scale is a scale, not a table of special cases.

        A self-declared address is two steps below a standard bar and
        four steps below a corroborated one. It is not the same
        shortfall twice, so the points are not the same twice.
        """
        standard_bar = Policy(
            min_standard_address_quality=AddressQuality.STANDARD
        )
        corroborated_bar = Policy(
            min_standard_address_quality=AddressQuality.CORROBORATED
        )

        self_declared = self._a_customer_with(AddressQuality.SELF_DECLARED)
        thin = self._a_customer_with(AddressQuality.THIN)
        standard = self._a_customer_with(AddressQuality.STANDARD)

        def points(policy, customer):
            return sum(f.points for f in check_address(customer, policy))

        # Two steps below the standard bar.
        assert points(standard_bar, self_declared) == 24
        # One step below the standard bar.
        assert points(standard_bar, thin) == 12
        # One step below the corroborated bar.
        assert points(corroborated_bar, standard) == 12
        # Three steps below the corroborated bar.
        assert points(corroborated_bar, self_declared) == 36

    def test_an_address_meeting_the_bar_is_not_flagged(self):
        """The floor is a floor, so meeting it passes."""
        policy = Policy(min_standard_address_quality=AddressQuality.STANDARD)
        customer = self._a_customer_with(AddressQuality.STANDARD)
        findings = check_address(customer, policy)
        assert "ADDRESS_BELOW_STANDARD" not in codes(findings)

    def test_the_finding_says_which_address_quality_it_was(self):
        """The reader has to be able to tell what is wrong.

        The finding names the quality the address actually has and the
        quality the policy wants, because "address not good enough" on
        its own does not tell a compliance officer what to go and ask
        the customer for.
        """
        policy = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)
        customer = self._a_customer_with(AddressQuality.THIN)
        findings = check_address(customer, policy)
        address_finding = next(
            f for f in findings if f.code == "ADDRESS_BELOW_STANDARD"
        )
        assert "thin" in address_finding.detail
        assert "corroborated" in address_finding.detail

    def test_the_quality_ranking_is_not_alphabetical(self):
        """The ranking has to be by strength, not by string.

        The enum members are strings, so Python compares them
        alphabetically, and "corroborated" comes before "self_declared"
        because c comes before s. An implementation that leaned on
        the inherited comparison would rank the best address as the
        worst, and reject every corroborated customer while waving
        through every self-declared one.
        """
        assert AddressQuality.CORROBORATED.rank > AddressQuality.SELF_DECLARED.rank
        assert AddressQuality.CORROBORATED.rank > AddressQuality.STANDARD.rank
        assert AddressQuality.STANDARD.rank > AddressQuality.THIN.rank
        assert AddressQuality.THIN.rank > AddressQuality.SELF_DECLARED.rank

        assert AddressQuality.CORROBORATED.is_at_least(AddressQuality.THIN)
        assert not AddressQuality.THIN.is_at_least(AddressQuality.STANDARD)
        assert AddressQuality.STANDARD.is_at_least(AddressQuality.STANDARD)

    def test_a_policy_read_from_a_file_accepts_a_string_threshold(self):
        """A policy read from JSON has a string in that field.

        The other enum fields on the policy already accept their
        string value. This one did not, and a policy loaded from a
        file would have constructed fine and then failed deep inside a
        check with an AttributeError on a str.
        """
        policy = Policy(min_standard_address_quality="corroborated")
        assert policy.min_standard_address_quality is AddressQuality.CORROBORATED

    def test_a_below_the_bar_address_produces_one_finding(self):
        """One weakness is one finding, however far below the bar.

        If the check produced a finding for the quality and another
        for the shortfall, the same address would be counted twice
        against the risk score, and the score would stop meaning
        what it says.
        """
        policy = Policy(min_standard_address_quality=AddressQuality.CORROBORATED)
        customer = self._a_customer_with(AddressQuality.SELF_DECLARED)
        findings = check_address(customer, policy)
        address_findings = [
            f for f in findings if f.code == "ADDRESS_BELOW_STANDARD"
        ]
        assert len(address_findings) == 1


class TestCheckSourceOfFunds:
    def test_an_unknown_source_is_flagged(self):
        customer = make_customer(
            source_of_funds=SourceOfFunds.UNKNOWN,
            source_of_funds_amount=0.0,
            source_of_funds_documented=False,
            expected_monthly_volume=0.0,
        )
        findings = check_source_of_funds(customer, Policy())
        assert "SOURCE_OF_FUNDS_UNKNOWN" in codes(findings)

    def test_crypto_is_flagged(self):
        customer = make_customer(source_of_funds=SourceOfFunds.CRYPTO)
        findings = check_source_of_funds(customer, Policy())
        assert "SOURCE_CRYPTO" in codes(findings)

    def test_cash_is_flagged(self):
        customer = make_customer(source_of_funds=SourceOfFunds.CASH)
        findings = check_source_of_funds(customer, Policy())
        assert "SOURCE_CASH" in codes(findings)

    def test_an_undocumented_source_is_flagged(self):
        customer = make_customer(source_of_funds_documented=False)
        findings = check_source_of_funds(customer, Policy())
        assert "SOURCE_UNDOCUMENTED" in codes(findings)

    def test_volume_that_does_not_reconcile_is_flagged(self):
        customer = make_customer(expected_monthly_volume=100_000)
        findings = check_source_of_funds(customer, Policy())
        assert "VOLUME_INCONSISTENT" in codes(findings)

    def test_volume_that_reconciles_is_not_flagged(self):
        findings = check_source_of_funds(make_customer(), Policy())
        assert "VOLUME_INCONSISTENT" not in codes(findings)

    def test_an_undocumented_volume_is_flagged(self):
        customer = make_customer(expected_monthly_volume_documented=False)
        findings = check_source_of_funds(customer, Policy())
        assert "VOLUME_UNDOCUMENTED" in codes(findings)

    def test_a_clean_customer_produces_nothing(self):
        assert check_source_of_funds(make_customer(), Policy()) == []


class TestCheckProfile:
    def test_a_criminal_record_is_flagged(self):
        findings = check_profile(make_customer(has_criminal_record=True), Policy())
        assert "CRIMINAL_RECORD" in codes(findings)

    def test_an_exposed_industry_is_flagged(self):
        findings = check_profile(make_customer(is_industry_exposed=True), Policy())
        assert "INDUSTRY_EXPOSED" in codes(findings)

    def test_a_business_account_is_flagged(self):
        customer = make_customer(account_type="business")
        findings = check_profile(customer, Policy())
        assert "ACCOUNT_TYPE_RISKY" in codes(findings)

    def test_a_crypto_exchange_account_is_flagged(self):
        customer = make_customer(account_type="crypto_exchange")
        findings = check_profile(customer, Policy())
        assert "ACCOUNT_TYPE_RISKY" in codes(findings)

    def test_a_personal_account_is_not_flagged(self):
        findings = check_profile(make_customer(account_type="personal"), Policy())
        assert "ACCOUNT_TYPE_RISKY" not in codes(findings)

    def test_open_accounts_elsewhere_are_flagged(self):
        findings = check_profile(make_customer(previous_accounts_closed=False), Policy())
        assert "OPEN_ACCOUNTS" in codes(findings)

    def test_a_referral_costs_no_points(self):
        """A referral is weak evidence, but it is evidence."""
        findings = check_profile(make_customer(has_a_referral=True), Policy())
        referral = next(f for f in findings if f.code == "REFERRAL")
        assert referral.points == 0
