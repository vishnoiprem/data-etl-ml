"""The individual checks.

Each check looks at one dimension of the customer and returns the
findings it produced. A finding carries points, so the score is the
sum of what the checks found, and a severity, so the reader knows how
much each one matters.

A check never decides anything. The pipeline does that.
"""

from __future__ import annotations

from .model import (
    AddressQuality,
    Customer,
    Document,
    DocumentType,
    Finding,
    Policy,
    SourceOfFunds,
    VerificationStatus,
)


def _finding(
    code: str,
    title: str,
    detail: str,
    points: int,
    severity: str = "medium",
    disqualifying: bool = False,
) -> Finding:
    return Finding(
        code=code,
        title=title,
        detail=detail,
        points=points,
        severity=severity,
        is_disqualifying=disqualifying,
    )


# --- Sanctions and PEP --------------------------------------------------


def check_sanctions(customer: Customer, policy: Policy) -> list[Finding]:
    """Sanctions are the one thing that stops everything."""
    findings: list[Finding] = []

    if customer.is_sanctioned:
        findings.append(
            _finding(
                "SANCTIONS",
                "Sanctions match",
                "The customer matches a sanctions list entry. "
                "Onboarding cannot proceed.",
                100,
                severity="critical",
                disqualifying=True,
            )
        )

    if customer.sanctions_hit:
        # A hit on a customer who is not otherwise sanctioned is a
        # screening result that a human has to clear. A hit on a
        # customer who *is* sanctioned is a confirmed match, and
        # describing it as one that "has to be cleared" is misleading
        # in the direction that matters.
        if customer.is_sanctioned:
            detail = (
                f"Screening matched the customer on {customer.sanctions_hit}. "
                "This is a confirmed match against a sanctions list entry, "
                "not an unresolved screening result."
            )
        else:
            detail = (
                f"Screening returned a possible match: {customer.sanctions_hit}. "
                "This has to be cleared by a human before the account is opened."
            )
        findings.append(
            _finding(
                "SANCTIONS_HIT",
                "Sanctions screening hit",
                detail,
                60,
                severity="high",
            )
        )

    if customer.address and customer.address.is_sanctioned_country:
        findings.append(
            _finding(
                "SANCTIONED_COUNTRY",
                "Sanctioned country",
                f"The customer is resident in {customer.address.country}, which is "
                "a sanctioned jurisdiction.",
                80,
                severity="critical",
                disqualifying=True,
            )
        )

    if customer.address and customer.address.country in policy.sanctioned_countries:
        findings.append(
            _finding(
                "SANCTIONED_COUNTRY",
                "Sanctioned country",
                f"The customer is resident in {customer.address.country}, which is "
                "on the bank's sanctioned jurisdiction list.",
                80,
                severity="critical",
                disqualifying=True,
            )
        )

    return findings


def check_pep(customer: Customer, policy: Policy) -> list[Finding]:
    """A politically exposed person is enhanced, not refused."""
    findings: list[Finding] = []

    if customer.is_pep:
        if not policy.pep_allowed:
            findings.append(
                _finding(
                    "PEP",
                    "Politically exposed person",
                    "The customer is a politically exposed person and this "
                    "policy does not onboard them.",
                    100,
                    severity="critical",
                    disqualifying=True,
                )
            )
        else:
            role = customer.pep_role or "a senior public role"
            findings.append(
                _finding(
                    "PEP",
                    "Politically exposed person",
                    f"The customer holds {role}. A PEP is onboarded under "
                    "enhanced due diligence, with senior sign-off and a "
                    "shorter review cycle.",
                    35,
                    severity="high",
                )
            )

    if customer.is_related_to_pep:
        findings.append(
            _finding(
                "PEP_RELATIVE",
                "Related to a politically exposed person",
                "The customer is a family member or close associate of a "
                "politically exposed person. The relationship has to be "
                "established and approved.",
                30,
                severity="high",
            )
        )

    return findings


# --- Identity evidence --------------------------------------------------


def check_identity_documents(customer: Customer, policy: Policy) -> list[Finding]:
    """The evidence has to actually prove the identity."""
    findings: list[Finding] = []

    if not customer.documents:
        findings.append(
            _finding(
                "NO_DOCUMENTS",
                "No identity evidence",
                "No documents were supplied. Without identity evidence the "
                "customer cannot be onboarded.",
                60,
                severity="high",
            )
        )
        return findings

    acceptable = [
        d
        for d in customer.documents
        if d.doc_type in policy.acceptable_identity_documents
    ]

    verified = [d for d in acceptable if d.status is VerificationStatus.VERIFIED]
    provided = [d for d in acceptable if d.status is VerificationStatus.PROVIDED]
    pending = [d for d in acceptable if d.status is VerificationStatus.PENDING]

    if not verified:
        if provided:
            findings.append(
                _finding(
                    "DOCUMENTS_UNVERIFIED",
                    "Identity documents not yet verified",
                    "Identity documents have been supplied but none have been "
                    "checked against the customer record. Onboarding waits on "
                    "the verification.",
                    25,
                    severity="medium",
                )
            )
        elif pending:
            findings.append(
                _finding(
                    "DOCUMENTS_PENDING",
                    "Identity documents pending",
                    "Identity documents are still with the verification "
                    "provider. Onboarding waits on the result.",
                    25,
                    severity="medium",
                )
            )
        elif not acceptable:
            findings.append(
                _finding(
                    "NO_ACCEPTABLE_DOCUMENT",
                    "No acceptable identity document",
                    "The documents supplied are not the kind that prove "
                    "identity. A passport, national identity card, driving "
                    "licence or residence permit is needed.",
                    60,
                    severity="high",
                    disqualifying=True,
                )
            )
        else:
            findings.append(
                _finding(
                    "NO_VERIFIED_DOCUMENT",
                    "No verified identity document",
                    "No acceptable identity document has been verified. "
                    "Onboarding cannot proceed without one.",
                    60,
                    severity="high",
                    disqualifying=True,
                )
            )

    for document in customer.documents:
        findings.extend(_check_document(document, policy))

    return findings


def _check_document(document: Document, policy: Policy) -> list[Finding]:
    """What is wrong with this one document."""
    findings: list[Finding] = []

    # Only a document that establishes identity has an expiry that
    # matters. A utility bill is proof of address and it is fine
    # until the bank asks for a newer one; warning that it is about to
    # go stale is noise. A passport that lapses is a different thing
    # entirely, so the warning is confined to the documents the
    # policy accepts as proof of identity.
    is_identity_document = document.doc_type in policy.acceptable_identity_documents

    if document.status is VerificationStatus.REJECTED:
        findings.append(
            _finding(
                "DOCUMENT_REJECTED",
                "Document rejected",
                f"The {document.doc_type.value.replace('_', ' ')} was rejected "
                "by verification. A replacement is needed.",
                20,
                severity="medium",
            )
        )

    if document.status is VerificationStatus.EXPIRED:
        findings.append(
            _finding(
                "DOCUMENT_EXPIRED",
                "Document expired",
                f"The {document.doc_type.value.replace('_', ' ')} has expired. "
                "A current document is needed.",
                20,
                severity="medium",
            )
        )
    elif (
        document.status is VerificationStatus.VERIFIED
        and is_identity_document
        and document.days_until_expiry <= policy.document_expiry_warning_days
    ):
        findings.append(
            _finding(
                "DOCUMENT_EXPIRING",
                "Document expiring soon",
                f"The {document.doc_type.value.replace('_', ' ')} expires in "
                f"{document.days_until_expiry} days. A renewal is needed before "
                "it lapses.",
                8,
                severity="low",
            )
        )

    if (
        document.is_photocopy
        and document.status is VerificationStatus.VERIFIED
        and is_identity_document
    ):
        findings.append(
            _finding(
                "DOCUMENT_PHOTOCOPY",
                "Photocopy of a document",
                f"The {document.doc_type.value.replace('_', ' ')} on file is a "
                "photocopy. An original is needed for the file.",
                10,
                severity="low",
            )
        )

    if document.status is VerificationStatus.VERIFIED and not document.name_matches_profile:
        findings.append(
            _finding(
                "NAME_MISMATCH",
                "Name does not match",
                f"The name on the {document.doc_type.value.replace('_', ' ')} "
                "does not match the name on the application.",
                40,
                severity="high",
            )
        )

    if document.status is VerificationStatus.VERIFIED and not document.dob_matches_profile:
        findings.append(
            _finding(
                "DOB_MISMATCH",
                "Date of birth does not match",
                f"The date of birth on the "
                f"{document.doc_type.value.replace('_', ' ')} does not match the "
                "application.",
                40,
                severity="high",
            )
        )

    return findings


# --- Address ------------------------------------------------------------


#: The points for an address one step below the policy's floor.
#: Each further step below adds this much again, because an address
#: with no evidence at all is a bigger problem than one that is
#: merely thin. The scale is the gap in the quality ranking, so a
#: policy that demands CORROBORATED and a policy that demands
#: STANDARD do not measure a shortfall the same way.
ADDRESS_GAP_POINTS = 12


def _address_gap_points(gap: int) -> int:
    """How much risk an address below the policy's floor carries.

    The gap is the number of steps between the address's quality and
    the quality the policy demands. A gap of one is the mildest
    shortfall and a gap of two is a serious one, so the points scale
    with the gap rather than being a single flat charge.

    The floor is a range, not a number: a self-declared address is
    four points of evidence short of a corroborated one, and a
    self-declared address checked against a policy that only wants a
    thin proof is one point short. Both are flagged. They are not
    the same size of problem, and a flat charge would say they were.
    """
    if gap <= 0:
        return 0
    return ADDRESS_GAP_POINTS * gap


def check_address(customer: Customer, policy: Policy) -> list[Finding]:
    """The address has to be real and has to be corroborated."""
    findings: list[Finding] = []

    if customer.address is None:
        findings.append(
            _finding(
                "NO_ADDRESS",
                "No address on file",
                "The customer has not supplied an address.",
                25,
                severity="medium",
            )
        )
        return findings

    address = customer.address

    # The address has to clear the bar the policy sets. The bar is a
    # floor, not a fixed pair of special cases.
    #
    # This used to ask whether the quality was SELF_DECLARED or THIN
    # and nothing else, so a STANDARD address was always accepted and
    # a THIN address was always flagged, whatever the policy said.
    # The policy's own minimum was never consulted, which made it a
    # field nobody read: a bank that decided it needed a corroborated
    # address got exactly the same answer as one that did not care.
    #
    # One finding is produced, not two. An address below the bar is
    # one problem however far below the bar it is, and two findings
    # would count the same weakness twice against the risk score.
    threshold = policy.min_standard_address_quality
    if not address.quality.is_at_least(threshold):
        gap = threshold.rank - address.quality.rank
        findings.append(
            _finding(
                "ADDRESS_BELOW_STANDARD",
                f"Address is {address.quality.value.replace('_', ' ')}",
                f"The address in {address.country} is {address.quality.value.replace('_', ' ')} "
                f"and the policy needs {threshold.value.replace('_', ' ')} or better. "
                "A proof of address is needed.",
                _address_gap_points(gap),
                severity="medium",
            )
        )

    if address.months_at_address < 3:
        findings.append(
            _finding(
                "ADDRESS_NEW",
                "Recently moved",
                f"The customer has been at this address for "
                f"{address.months_at_address} month(s). A recent move is "
                "correlated with fraud.",
                10,
                severity="low",
            )
        )

    if not address.is_residential:
        findings.append(
            _finding(
                "ADDRESS_NOT_RESIDENTIAL",
                "Address is not residential",
                "The address on file is not a residential address. The "
                "purpose of the account needs explaining.",
                15,
                severity="medium",
            )
        )

    if address.is_high_risk_country or address.country in policy.high_risk_countries:
        findings.append(
            _finding(
                "HIGH_RISK_COUNTRY",
                "High risk jurisdiction",
                f"The customer is resident in {address.country}, which is on "
                "the bank's high risk jurisdiction list.",
                40,
                severity="high",
            )
        )

    return findings


# --- Source of funds and expected activity ------------------------------


def check_source_of_funds(customer: Customer, policy: Policy) -> list[Finding]:
    """Where the money comes from has to be stated and, if large, shown."""
    findings: list[Finding] = []

    if customer.source_of_funds is SourceOfFunds.UNKNOWN:
        findings.append(
            _finding(
                "SOURCE_OF_FUNDS_UNKNOWN",
                "Source of funds not stated",
                "The customer has not said where the money comes from. This "
                "has to be established before the account is opened.",
                30,
                severity="medium",
            )
        )

    if customer.source_of_funds is SourceOfFunds.CRYPTO:
        findings.append(
            _finding(
                "SOURCE_CRYPTO",
                "Funds from crypto",
                "The stated source of funds is cryptocurrency. The origin of "
                "the funds has to be traced through the on and off ramps.",
                45,
                severity="high",
            )
        )

    if customer.source_of_funds is SourceOfFunds.CASH:
        findings.append(
            _finding(
                "SOURCE_CASH",
                "Funds from cash",
                "The stated source of funds is cash. Large cash deposits "
                "attract attention and need documenting.",
                30,
                severity="medium",
            )
        )

    if (
        customer.source_of_funds_amount > 0
        and not customer.source_of_funds_documented
    ):
        findings.append(
            _finding(
                "SOURCE_UNDOCUMENTED",
                "Source of funds not evidenced",
                f"{customer.source_of_funds_amount:,.0f} is claimed to come "
                f"from {customer.source_of_funds.value.replace('_', ' ')} but "
                "there is no evidence on file.",
                25,
                severity="medium",
            )
        )

    if (
        customer.expected_monthly_volume > 0
        and customer.source_of_funds_amount > 0
        and customer.expected_monthly_volume
        > customer.source_of_funds_amount * policy.volume_documentation_multiple
    ):
        findings.append(
            _finding(
                "VOLUME_INCONSISTENT",
                "Expected activity does not match the source of funds",
                f"The expected monthly activity of "
                f"{customer.expected_monthly_volume:,.0f} is more than "
                f"{policy.volume_documentation_multiple:.0f} times the stated "
                f"source of funds of {customer.source_of_funds_amount:,.0f}. "
                "The two do not reconcile.",
                30,
                severity="medium",
            )
        )

    if (
        customer.expected_monthly_volume > 0
        and not customer.expected_monthly_volume_documented
    ):
        findings.append(
            _finding(
                "VOLUME_UNDOCUMENTED",
                "Expected activity not evidenced",
                f"Expected monthly activity of "
                f"{customer.expected_monthly_volume:,.0f} has been stated but "
                "not evidenced.",
                10,
                severity="low",
            )
        )

    return findings


# --- Profile risk -------------------------------------------------------


def check_profile(customer: Customer, policy: Policy) -> list[Finding]:
    """Things about the customer themselves."""
    findings: list[Finding] = []

    if customer.has_criminal_record:
        findings.append(
            _finding(
                "CRIMINAL_RECORD",
                "Criminal record disclosed",
                "The customer has disclosed a criminal record. The nature of "
                "it and whether it is spent have to be assessed.",
                30,
                severity="medium",
            )
        )

    if customer.is_industry_exposed:
        findings.append(
            _finding(
                "INDUSTRY_EXPOSED",
                "High risk industry",
                "The customer's occupation is in an industry associated with "
                "money laundering. Enhanced due diligence applies.",
                20,
                severity="medium",
            )
        )

    if customer.account_type.value in ("crypto_exchange", "business"):
        findings.append(
            _finding(
                "ACCOUNT_TYPE_RISKY",
                "Higher risk account type",
                f"A {customer.account_type.value.replace('_', ' ')} account is "
                "outside the retail onboarding standard and needs senior "
                "approval.",
                15,
                severity="medium",
            )
        )

    if customer.is_dormant_reactivation:
        findings.append(
            _finding(
                "DORMANT_REACTIVATION",
                "Reactivating a dormant account",
                "The account has been dormant and is being reactivated. The "
                "activity before it went dormant is relevant.",
                12,
                severity="low",
            )
        )

    if not customer.previous_accounts_closed:
        findings.append(
            _finding(
                "OPEN_ACCOUNTS",
                "Other accounts still open",
                "The customer holds accounts elsewhere that have not been "
                "closed. The full picture has to be established.",
                8,
                severity="low",
            )
        )

    if customer.has_a_referral:
        findings.append(
            _finding(
                "REFERRAL",
                "Referred customer",
                "The customer came through a referral. The referrer has to be "
                "identified and recorded.",
                0,
                severity="low",
            )
        )

    return findings
