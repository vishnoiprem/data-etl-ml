"""Turning a KYC assessment into something a human can act on.

Two audiences. A compliance officer needs the findings, the score and
what to do. A customer service agent needs the list of documents to
ask for. The report gives both.
"""

from __future__ import annotations

from .model import Assessment, Customer, Decision, Policy, RiskTier
from .pipeline import document_summary, identity_documents_outstanding


def _money(value: float) -> str:
    return f"{value:,.0f}"


def _decision_label(decision: Decision) -> str:
    return {
        Decision.ACCEPT: "ACCEPTED",
        Decision.ACCEPT_WITH_MONITORING: "ACCEPTED WITH MONITORING",
        Decision.REFER: "REFERRED TO COMPLIANCE",
        Decision.DECLINE: "DECLINED",
    }[decision]


def _severity_marker(finding) -> str:
    if finding.blocking:
        return "STOP"
    return {
        "critical": "STOP",
        "high": "HIGH",
        "medium": "MED",
        "low": "LOW",
    }.get(finding.severity, "INFO")


def render(assessment: Assessment, customer: Customer, policy: Policy | None = None) -> str:
    """The full report."""
    if policy is None:
        policy = Policy()

    out: list[str] = []
    out.append("=" * 76)
    out.append(f"  KYC ONBOARDING ASSESSMENT -- {customer.customer_id}")
    out.append("=" * 76)
    out.append("")
    out.append(f"  Name              : {customer.full_name}")
    out.append(f"  Nationality       : {customer.nationality or 'not stated'}")
    out.append(f"  Date of birth     : {customer.date_of_birth or 'not stated'}")
    out.append(f"  Account type      : {customer.account_type.value}")
    out.append(f"  Policy            : {policy.name}")
    out.append("")

    out.append("-" * 76)
    out.append("  THE SCORES")
    out.append("-" * 76)
    out.append(f"  Risk score        {assessment.score:>10}  (tier: {assessment.tier.value})")
    out.append(f"  Evidence score    {assessment.evidence_score:>10}  (out of 100)")
    out.append(f"  Decision          {_decision_label(assessment.decision):>10}")
    out.append(f"  Review cycle      {assessment.review_months:>9} months")
    out.append("")

    out.append("-" * 76)
    out.append("  CHECKS RUN")
    out.append("-" * 76)
    for check in assessment.checks_run:
        out.append(f"  [x] {check}")
    out.append("")

    documents = document_summary(customer)
    if documents:
        out.append("-" * 76)
        out.append("  DOCUMENTS ON FILE")
        out.append("-" * 76)
        for row in documents:
            expiry = row["days_until_expiry"]
            expiry_text = f"{expiry} days left" if expiry >= 0 else "expired"
            notes = []
            if row["is_photocopy"]:
                notes.append("photocopy")
            if not row["name_matches"]:
                notes.append("name mismatch")
            if row["shows_address"]:
                notes.append("shows address")
            suffix = f"  ({', '.join(notes)})" if notes else ""
            out.append(
                f"  {row['type']:<26} {row['status']:<14} {expiry_text}{suffix}"
            )
        out.append("")

    outstanding = identity_documents_outstanding(customer, policy)
    if outstanding:
        out.append("-" * 76)
        out.append("  STILL NEEDED")
        out.append("-" * 76)
        for item in outstanding:
            out.append(f"  - {item}")
        out.append("")

    out.append("-" * 76)
    out.append("  THE FINDINGS")
    out.append("-" * 76)
    if not assessment.findings:
        out.append("  Nothing found. The file is clean.")
    else:
        for finding in assessment.findings:
            marker = _severity_marker(finding)
            out.append(f"  [{marker}] {finding.title}  (+{finding.points})")
            out.append(f"          {finding.detail}")
    out.append("")

    out.append("-" * 76)
    out.append("  REQUIRED ACTIONS")
    out.append("-" * 76)
    if not assessment.required_actions:
        out.append("  Nothing outstanding. Open the account.")
    else:
        for index, action in enumerate(assessment.required_actions, start=1):
            out.append(f"  {index}. {action}")
    out.append("")

    out.append("=" * 76)
    return "\n".join(out)


def render_summary(assessment: Assessment) -> str:
    """One line, for a batch of customers."""
    marker = {
        Decision.ACCEPT: "OK",
        Decision.ACCEPT_WITH_MONITORING: "MONITOR",
        Decision.REFER: "REFER",
        Decision.DECLINE: "DECLINE",
    }[assessment.decision]
    return (
        f"[{marker}] score {assessment.score:>3} "
        f"evidence {assessment.evidence_score:>3} "
        f"tier {assessment.tier.value}"
    )
