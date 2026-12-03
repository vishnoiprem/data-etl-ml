"""KYC onboarding risk scoring.

Decide whether a customer can be onboarded, and say what has to happen
next.
"""

from .checks import (
    check_address,
    check_identity_documents,
    check_pep,
    check_profile,
    check_sanctions,
    check_source_of_funds,
)
from .model import (
    AccountType,
    Address,
    AddressQuality,
    Assessment,
    Customer,
    Decision,
    Document,
    DocumentType,
    Finding,
    Policy,
    RiskTier,
    SourceOfFunds,
    VerificationStatus,
)
from .pipeline import (
    MAX_EVIDENCE_SCORE,
    assess,
    decide,
    document_summary,
    evidence_score,
    has_verified_identity,
    identity_documents_outstanding,
    required_actions,
    risk_score,
    tier_for,
    tier_for_customer,
)
from .report import render, render_summary

__all__ = [
    "AccountType",
    "Address",
    "AddressQuality",
    "Assessment",
    "Customer",
    "Decision",
    "Document",
    "DocumentType",
    "Finding",
    "MAX_EVIDENCE_SCORE",
    "Policy",
    "RiskTier",
    "SourceOfFunds",
    "VerificationStatus",
    "assess",
    "check_address",
    "check_identity_documents",
    "check_pep",
    "check_profile",
    "check_sanctions",
    "check_source_of_funds",
    "decide",
    "document_summary",
    "evidence_score",
    "has_verified_identity",
    "identity_documents_outstanding",
    "render",
    "render_summary",
    "required_actions",
    "risk_score",
    "tier_for",
    "tier_for_customer",
]

__version__ = "0.1.0"
