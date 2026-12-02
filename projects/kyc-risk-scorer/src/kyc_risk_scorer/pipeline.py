"""The scoring, and the decision.

Two numbers come out of an assessment.

The **evidence score** is how good the paperwork is. It goes up with a
verified document, a corroborated address, a documented source of
funds. It is a measure of the file, not of the customer.

The **risk score** is how much the customer worries the bank. It goes
up with a PEP relationship, a high risk jurisdiction, unexplained
money. It is a measure of the customer, not of the file.

They are separate because they move in opposite directions and
combine into different decisions. A cash-heavy small business with a
weak file is high risk on the evidence and low risk on the customer.
A retired pensioner with a missing document is low risk and a poor
file. Treating both as one score loses the distinction, and the
bank's response to each is different: a poor file needs more documents,
a risky customer needs more scrutiny.
"""

from __future__ import annotations

from .checks import (
    check_address,
    check_identity_documents,
    check_pep,
    check_profile,
    check_sanctions,
    check_source_of_funds,
)
from .model import (
    Assessment,
    Customer,
    Decision,
    Document,
    DocumentType,
    Finding,
    Policy,
    RiskTier,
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


#: The maximum the evidence score can reach.
#:
#: Evidence is additive and capped. A customer with a verified
#: passport, a corroborated address and a documented source of funds
#: has a complete file; there is nothing more to prove.
MAX_EVIDENCE_SCORE = 100


def evidence_score(customer: Customer, policy: Policy) -> tuple[int, list[Finding]]:
    """How complete the file is.

    This is separate from the risk score. A poor file is not a risky
    customer; it is a customer who has not finished proving who they
    are.
    """
    findings: list[Finding] = []
    score = 0

    # --- Identity ---
    verified = [
        d
        for d in customer.documents
        if d.status is VerificationStatus.VERIFIED
        and d.doc_type in policy.acceptable_identity_documents
    ]
    if verified:
        score += 40
        if len(verified) > 1:
            score += 5
    else:
        # A document that has been uploaded has not been checked, so it
        # is not evidence of identity yet. It earns a little credit for
        # having been supplied at all, but the account cannot open on
        # it. The old code gave a pending document the same 15 points
        # as a supplied one and then let the evidence score carry a
        # customer through without a verified document.
        provided = [
            d
            for d in customer.documents
            if d.status is VerificationStatus.PROVIDED
            and d.doc_type in policy.acceptable_identity_documents
        ]
        pending = [
            d
            for d in customer.documents
            if d.status is VerificationStatus.PENDING
            and d.doc_type in policy.acceptable_identity_documents
        ]
        if provided:
            score += 10
        if pending:
            score += 5

    # A current document is worth more than an expired one.
    if any(d.days_until_expiry > policy.document_expiry_warning_days for d in verified):
        score += 10

    # --- Address ---
    if customer.address is not None:
        quality_points = {
            "corroborated": 25,
            "standard": 18,
            "thin": 8,
            "self_declared": 0,
        }
        quality = customer.address.quality

        # An address the policy will not accept is not evidence. The
        # score used to credit a standard address 18 points whatever
        # the policy said, so a customer whose address fell short of
        # the bank's own standard still had a file that scored 100
        # out of 100 and was accepted outright. The report said a proof
        # of address was outstanding and the decision said accepted,
        # three lines apart.
        #
        # The credit is for the quality the address has, so a shortfall
        # against the floor has to take the credit away rather than
        # merely be noted elsewhere.
        if quality.is_at_least(policy.min_standard_address_quality):
            score += quality_points[quality.value]

        if customer.address.months_at_address >= 12:
            score += 5

    # --- Source of funds ---
    if customer.source_of_funds is not None and customer.source_of_funds.value != "unknown":
        score += 10
    if customer.source_of_funds_documented and customer.source_of_funds_amount > 0:
        score += 10

    # --- Expected activity ---
    if customer.expected_monthly_volume_documented:
        score += 10

    # A referral from an existing customer is weak evidence but it is
    # evidence, and it is the only thing on the file that speaks to
    # the customer's intent.
    if customer.has_a_referral:
        score += 5

    return min(score, MAX_EVIDENCE_SCORE), findings


def risk_score(customer: Customer, policy: Policy) -> tuple[int, list[Finding]]:
    """How much the customer worries the bank."""
    findings: list[Finding] = []

    findings.extend(check_sanctions(customer, policy))
    findings.extend(check_pep(customer, policy))
    findings.extend(check_identity_documents(customer, policy))
    findings.extend(check_address(customer, policy))
    findings.extend(check_source_of_funds(customer, policy))
    findings.extend(check_profile(customer, policy))

    # The score is not capped. A customer who is far past the line
    # should say so: two customers both at 100 cannot be told apart,
    # and the one who is only just over the threshold has been lumped
    # in with the sanctioned one. The tier is what has thresholds.
    score = sum(f.points for f in findings)
    return score, findings


#: The score at which a customer is so far past the line that the
#: exact number stops mattering. Beyond this the tier is high
#: whatever else the score says.
SCORE_CEILING = 200


def tier_for(score: int, policy: Policy) -> RiskTier:
    """Where the score lands.

    The thresholds are inclusive at the bottom: a score of exactly
    `low_risk_max` is still low risk, and a score of exactly
    `high_risk_min` is high risk.

    The score itself is not capped, because a score of 100 and a score
    of 190 are not the same risk. But past `SCORE_CEILING` the
    distinction stops being useful for anything the bank does, so
    the tier treats anything above it as high.
    """
    if score <= policy.low_risk_max:
        return RiskTier.LOW
    if score >= policy.high_risk_min:
        return RiskTier.HIGH
    if score >= policy.elevated_risk_min:
        return RiskTier.ELEVATED
    return RiskTier.STANDARD


def tier_for_customer(customer: Customer, score: int, policy: Policy) -> RiskTier:
    """Where the score lands, with the floors that a score cannot set.

    Some facts are characterisations rather than point totals. A
    politically exposed person is a PEP whatever else the file says,
    so the PEP relationship sets a floor on the tier: a PEP cannot be
    below elevated, however clean the rest of the file is.

    Without this, a PEP with a clean address scored 35 and was
    accepted outright, while a PEP with a thin address scored 60 and
    was referred. That is backwards. The file with more problems
    should not be the one that gets waved through, and the fact that
    makes both of them PEPs was being left to the arithmetic.
    """
    tier = tier_for(score, policy)

    if customer.is_pep or customer.is_related_to_pep:
        if tier.rank < RiskTier.ELEVATED.rank:
            return RiskTier.ELEVATED

    return tier


#: The evidence score below which the file is too thin to open the
#: account on.
#:
#: A customer cannot be onboarded without a verified identity
#: document, so a file this thin is not a monitoring case -- it is an
#: incomplete one.
MINIMUM_EVIDENCE_TO_OPEN = 40


def has_verified_identity(customer: Customer, policy: Policy) -> bool:
    """Whether the customer's identity has actually been established.

    A document that was uploaded has not been checked. A document that
    is still with the verification provider has not been checked. Only
    a verified document of an acceptable type proves anything.
    """
    return any(
        d.status is VerificationStatus.VERIFIED
        and d.doc_type in policy.acceptable_identity_documents
        for d in customer.documents
    )


def decide(
    customer: Customer,
    policy: Policy,
    score: int,
    tier: RiskTier,
    findings: list[Finding],
    evidence: int,
) -> Decision:
    """What happens to the application.

    A disqualifying finding stops it outright. Otherwise the risk tier
    decides: low and standard are automatic, elevated needs a human,
    and high is refused.

    The evidence score has the last word on the way in. A customer
    with no verified identity document cannot be onboarded, however
    low risk they are, and the report already says a verified
    document is outstanding. The decision has to agree with that.
    """
    if any(f.blocking for f in findings):
        return Decision.DECLINE

    if tier is RiskTier.HIGH:
        return Decision.DECLINE

    if tier is RiskTier.ELEVATED:
        return Decision.REFER

    # A verified identity document is a precondition, not a matter of
    # degree. The report already lists it under "still needed" when
    # it is missing, so a decision of accept here would contradict the
    # report three lines below it.
    if not has_verified_identity(customer, policy):
        return Decision.REFER

    # The same argument applies to the address, and it applies for the
    # same reason. The policy says which address quality it will
    # accept, and the report lists a proof of address as outstanding
    # when the address falls short of it. Accepting the customer
    # anyway would contradict that list three lines below the
    # decision.
    #
    # This is not a matter of degree either. A bank that demands a
    # corroborated address has said what it will take, and a customer
    # who has not met it is an incomplete file rather than a
    # monitoring case, exactly as a customer with no verified
    # document is.
    if customer.address is not None and not customer.address.quality.is_at_least(
        policy.min_standard_address_quality
    ):
        return Decision.REFER

    # The file has to be complete enough to open the account. A
    # customer with a thin file is not a monitoring case, they are an
    # incomplete one, and the account waits.
    if evidence < MINIMUM_EVIDENCE_TO_OPEN:
        return Decision.REFER

    # A low risk customer with a poor file is not a problem to be
    # escalated -- it is a problem to be solved by asking for more
    # documents. So a low risk customer with a thin file is accepted
    # with monitoring rather than referred.
    if tier is RiskTier.LOW and evidence < 50:
        return Decision.ACCEPT_WITH_MONITORING

    if tier is RiskTier.STANDARD and evidence < 40:
        return Decision.ACCEPT_WITH_MONITORING

    return Decision.ACCEPT


def _expiring_identity_documents(
    customer: Customer, policy: Policy
) -> list[Document]:
    """The identity documents that are close to lapsing.

    Only documents that establish identity count. A utility bill has
    a date on it, but its "expiry" is not the bank's problem.
    """
    return [
        d
        for d in customer.documents
        if d.status is VerificationStatus.VERIFIED
        and d.doc_type in policy.acceptable_identity_documents
        and d.days_until_expiry <= policy.document_expiry_warning_days
    ]


def required_actions(
    customer: Customer, policy: Policy, assessment: Assessment
) -> list[str]:
    """What has to happen next.

    A decision is not useful without the next step. These are the
    actions, in the order a compliance officer would work through
    them.
    """
    actions: list[str] = []

    for finding in assessment.disqualifying:
        actions.append(f"Stop the onboarding. {finding.detail}")

    if assessment.decision is Decision.DECLINE:
        if not assessment.disqualifying:
            actions.append(
                "The risk score is above the appetite for this product. "
                "Escalate to the financial crime team for a decision."
            )
        else:
            # The onboarding has stopped, so the remedial actions
            # below do not apply. Nobody calls a sanctioned customer
            # to ask for a proof of address. What follows from a stop
            # is the reporting and the escalation, and nothing else.
            actions.append(
                "Close the application and report the outcome to the "
                "financial crime team. Do not open the account."
            )
        return actions

    if assessment.decision is Decision.REFER:
        actions.append(
            "Refer to a compliance officer for a decision. "
            f"Re-review in {assessment.review_months} months."
        )

    codes = {f.code for f in assessment.findings}

    if "DOCUMENTS_UNVERIFIED" in codes or "DOCUMENTS_PENDING" in codes:
        actions.append("Wait for the document verification to complete.")

    if "NO_DOCUMENTS" in codes:
        actions.append("Request the identity documents before proceeding.")

    if "NO_VERIFIED_DOCUMENT" in codes:
        actions.append("Request a verifiable identity document.")

    if "DOCUMENT_EXPIRED" in codes:
        actions.append("Request a current identity document.")

    if "DOCUMENT_REJECTED" in codes:
        actions.append("Request a replacement document.")

    if "DOCUMENT_PHOTOCOPY" in codes:
        actions.append("Obtain the original document for the file.")

    if "DOCUMENT_EXPIRING" in codes:
        expiring = _expiring_identity_documents(customer, policy)
        if expiring:
            soonest = min(expiring, key=lambda d: d.days_until_expiry)
            names = ", ".join(d.doc_type.value.replace("_", " ") for d in expiring)
            actions.append(
                f"Set a diary note for the renewal of the {names} "
                f"before {max(0, soonest.days_until_expiry)} days."
            )

    if "ADDRESS_BELOW_STANDARD" in codes:
        actions.append("Obtain a proof of address.")

    if "SOURCE_OF_FUNDS_UNKNOWN" in codes:
        actions.append("Ask the customer where the money comes from.")

    if "SOURCE_UNDOCUMENTED" in codes:
        actions.append("Obtain evidence for the stated source of funds.")

    if "SOURCE_CRYPTO" in codes:
        actions.append(
            "Trace the funds through the crypto on and off ramps and "
            "confirm the wallet is not a mixer."
        )

    if "VOLUME_INCONSISTENT" in codes:
        actions.append(
            "Reconcile the expected activity with the stated source of funds."
        )

    if "SANCTIONS_HIT" in codes:
        actions.append(
            "Clear the sanctions screening hit with a human. Do not "
            "proceed on the match alone."
        )

    if "SANCTIONS" in codes:
        actions.append(
            "Report the confirmed sanctions match to the financial crime "
            "team under the bank's reporting obligations."
        )

    if "PEP" in codes:
        actions.append(
            "Complete enhanced due diligence: senior sign-off, source of "
            "wealth, and the close monitoring schedule."
        )

    if "PEP_RELATIVE" in codes:
        actions.append(
            "Establish and approve the relationship to the politically "
            "exposed person."
        )

    if "HIGH_RISK_COUNTRY" in codes:
        actions.append(
            "Apply the high risk jurisdiction measures and record the "
            "reason for the enhanced checks."
        )

    if assessment.decision is Decision.ACCEPT_WITH_MONITORING:
        actions.append(
            "Monitor the account activity for the first six months against "
            "the expected profile."
        )

    if assessment.decision is Decision.ACCEPT and assessment.tier is RiskTier.LOW:
        actions.append(
            f"Set the next periodic review for {assessment.review_months} months."
        )

    # The same action can be reached from two findings.
    unique: list[str] = []
    for action in actions:
        if action not in unique:
            unique.append(action)
    return unique


def assess(customer: Customer, policy: Policy | None = None) -> Assessment:
    """Assess a customer for onboarding."""
    if policy is None:
        policy = Policy()

    evidence, _ = evidence_score(customer, policy)
    score, findings = risk_score(customer, policy)
    tier = tier_for_customer(customer, score, policy)
    decision = decide(customer, policy, score, tier, findings, evidence)

    checks_run = [
        "sanctions_screening",
        "pep_screening",
        "identity_documents",
        "address_corroboration",
        "source_of_funds",
        "profile_risk",
    ]

    assessment = Assessment(
        decision=decision,
        tier=tier,
        score=score,
        findings=findings,
        evidence_score=evidence,
        checks_run=checks_run,
        review_months=tier.review_months,
    )
    assessment.reasons = [f.detail for f in findings if f.severity in ("high", "critical")]
    assessment.required_actions = required_actions(customer, policy, assessment)
    return assessment


def document_summary(customer: Customer) -> list[dict]:
    """The documents on file, and what state they are in.

    A compliance officer has to see, at a glance, what has been
    supplied and what is still outstanding.
    """
    rows: list[dict] = []
    for document in customer.documents:
        rows.append(
            {
                "type": document.doc_type.value,
                "status": document.status.value,
                "country": document.country,
                "days_until_expiry": document.days_until_expiry,
                "shows_address": document.shows_address,
                "is_photocopy": document.is_photocopy,
                "name_matches": document.name_matches_profile,
            }
        )
    return rows


def identity_documents_outstanding(customer: Customer, policy: Policy) -> list[str]:
    """What is still needed for the identity file to be complete.

    This is the list a customer service agent works from when they
    call the customer and ask for the missing pieces.
    """
    outstanding: list[str] = []

    acceptable = [
        d
        for d in customer.documents
        if d.doc_type in policy.acceptable_identity_documents
    ]

    if not any(d.status is VerificationStatus.VERIFIED for d in acceptable):
        outstanding.append("A verified identity document")

    if any(d.status is VerificationStatus.REJECTED for d in customer.documents):
        outstanding.append("A replacement for the rejected document")

    if any(d.status is VerificationStatus.EXPIRED for d in customer.documents):
        outstanding.append("A current identity document")

    photocopies = [
        d
        for d in acceptable
        if d.is_photocopy and d.status is VerificationStatus.VERIFIED
    ]
    if photocopies:
        names = ", ".join(
            d.doc_type.value.replace("_", " ") for d in photocopies
        )
        outstanding.append(f"The original of the {names}")

    # The outstanding list follows the same policy the check does. It
    # used to name the two weak qualities by hand, so a bank that
    # demanded a corroborated address was still only asked for a proof
    # of address when the address was self-declared or thin -- and a
    # standard address that did not meet the policy was not asked for
    # anything at all.
    if (
        customer.address is not None
        and not customer.address.quality.is_at_least(
            policy.min_standard_address_quality
        )
    ):
        outstanding.append("A proof of address")

    return outstanding
