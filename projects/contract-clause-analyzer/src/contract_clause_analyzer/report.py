"""
report.py -- render the review.

The report is ordered by consequence, not by the order the clauses
appear in the contract. A reviewer working through a document in
reading order will reach the termination clause before the liability
cap and may not notice the cap at all.

Findings are grouped by severity, so the top of the report is the
short list of things that actually need a decision.
"""

from __future__ import annotations

from .model import ContractReview, Finding, Playbook, Risk, Severity


def _rule(char: str = "=", width: int = 78) -> str:
    return char * width


def _severity_label(severity: Severity) -> str:
    return severity.value.upper().ljust(11)


def _risk_label(risk: Risk) -> str:
    return {
        Risk.OUTRIGHT_DANGEROUS: "DANGEROUS",
        Risk.UNFAVOURABLE: "AGAINST YOU",
        Risk.NEUTRAL: "NEUTRAL",
        Risk.FAVOURABLE: "IN YOUR FAVOUR",
    }[risk]


def render_report(
    review: ContractReview,
    playbook: Playbook | None = None,
) -> str:
    """Render the whole review."""
    lines: list[str] = []

    lines.append(_rule())
    lines.append("CONTRACT REVIEW")
    lines.append(_rule())
    if playbook is not None:
        lines.append(f"Playbook      : {playbook.name}")
        lines.append(f"You are       : the {playbook.party.value}")
    lines.append(f"Clauses seen  : {len(review.clauses_seen)}")
    lines.append(f"Findings      : {len(review.findings)}")
    lines.append(f"Red lines     : {len(review.red_lines)}")
    lines.append("")

    if review.red_lines:
        lines.append(_rule("-"))
        lines.append("RED LINES -- THESE WOULD NEED TO CHANGE BEFORE SIGNING")
        lines.append(_rule("-"))
        for finding in review.red_lines:
            lines.append(f"  [{_severity_label(finding.severity)}] {finding.name}")
            lines.append(f"      {_risk_label(finding.risk)}  ({finding.clause_type.value})")
            if finding.section:
                lines.append(f"      in {finding.section}")
            if finding.quote:
                lines.append(f"      \"{finding.quote}\"")
            if finding.explanation:
                lines.append(f"      why: {finding.explanation}")
            if finding.counter:
                lines.append(f"      ask for: {finding.counter}")
            lines.append("")

    # Everything else, grouped by severity.
    others = [f for f in review.findings if not f.red_line]
    by_severity: dict[Severity, list[Finding]] = {}
    for finding in others:
        by_severity.setdefault(finding.severity, []).append(finding)

    for severity in sorted(by_severity, key=lambda s: -s.rank):
        if severity == Severity.INFORMATIONAL:
            continue
        group = by_severity[severity]
        lines.append(_rule("-"))
        lines.append(f"{severity.value.upper()}  ({len(group)})")
        lines.append(_rule("-"))
        for finding in group:
            lines.append(f"  [{_severity_label(finding.severity)}] {finding.name}")
            lines.append(f"      {_risk_label(finding.risk)}  ({finding.clause_type.value})")
            if finding.section:
                lines.append(f"      in {finding.section}")
            if finding.quote:
                lines.append(f"      \"{finding.quote}\"")
            if finding.explanation:
                lines.append(f"      why: {finding.explanation}")
            if finding.is_deviation and finding.standard:
                lines.append(f"      your standard: {finding.standard}")
                lines.append("      this deviates from it.")
            if finding.counter:
                lines.append(f"      ask for: {finding.counter}")
            lines.append("")

    informational = by_severity.get(Severity.INFORMATIONAL, [])
    if informational:
        lines.append(_rule("-"))
        lines.append(f"INFORMATIONAL  ({len(informational)})")
        lines.append(_rule("-"))
        for finding in informational:
            lines.append(
                f"  {finding.name}  ({finding.clause_type.value})"
                f" -- {_risk_label(finding.risk).lower()}"
            )
            if finding.explanation:
                lines.append(f"      {finding.explanation}")
        lines.append("")

    if review.clauses_missing:
        lines.append(_rule("-"))
        lines.append("CLAUSE TYPES NOT FOUND")
        lines.append(_rule("-"))
        for clause_type in sorted(review.clauses_missing, key=lambda c: c.value):
            lines.append(f"  {clause_type.value}")
        lines.append("")

    lines.append(_rule("-"))
    lines.append("ISSUES")
    lines.append(_rule("-"))
    if review.issues:
        for issue in review.issues:
            lines.append(f"  - {issue}")
    else:
        lines.append("  none")
    lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_summary(review: ContractReview) -> str:
    """One line, for a log."""
    return (
        f"{len(review.findings)} finding(s), "
        f"{len(review.red_lines)} red line(s), "
        f"worst {review.worst_severity.value}"
    )
