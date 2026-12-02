"""
report.py -- render the qualification run.

A qualification report is read by two people at the same time: a
salesperson who wants to know who to call, and a manager who wants to
know what the pipeline is worth. The report serves both, so it shows
the action first and the score second.
"""

from __future__ import annotations

from .model import Action, FitProfile, Lead, QualificationResult, ScoreBreakdown
from .score import SignalReader, band


def _rule(char: str = "=", width: int = 78) -> str:
    return char * width


def render_report(
    leads: list[Lead],
    result: QualificationResult,
    profile: FitProfile | None = None,
) -> str:
    """Render the whole run."""
    lines: list[str] = []
    lead_by_id = {lead.lead_id: lead for lead in leads}
    score_by_id = result.scores and {s.lead_id: s for s in result.scores} or {}

    lines.append(_rule())
    lines.append("LEAD QUALIFICATION REPORT")
    lines.append(_rule())
    lines.append(f"Leads        : {len(leads)}")
    lines.append(f"Contact now  : {sum(1 for a in result.actions if a.action == 'contact_now')}")
    lines.append(f"Contact soon : {sum(1 for a in result.actions if a.action == 'contact_soon')}")
    lines.append(f"Nurture     : {sum(1 for a in result.actions if a.action == 'nurture')}")
    lines.append(f"Left alone   : {sum(1 for a in result.actions if a.action == 'leave_alone')}")
    lines.append(f"Dropped     : {sum(result.disqualified.values())}")
    lines.append(f"Pipeline    : ${result.total_pipeline:,.0f}")
    lines.append(f"Expected    : ${result.weighted_pipeline:,.0f} (weighted by score)")
    lines.append("")

    actionable = [a for a in result.actions if a.action in {"contact_now", "contact_soon"}]
    if actionable:
        lines.append(_rule("-"))
        lines.append("PRIORITY QUEUE")
        lines.append(_rule("-"))
        for action in actionable:
            lead = lead_by_id.get(action.lead_id)
            score = score_by_id.get(action.lead_id)
            company = lead.company if lead else action.lead_id
            contact = lead.contact_name if lead else ""
            lines.append(f"  {company} -- {contact}".rstrip())
            lines.append(
                f"      score {score.total:5.1f} ({band(score.total)})"
                if score
                else f"      score   n/a"
            )
            lines.append(f"      {action.reason}")
            if action.revenue:
                lines.append(f"      deal: ${action.revenue:,.0f}")
            lines.append("")

    conflicts: list[tuple[str, list[str]]] = []
    if profile is not None:
        reader = SignalReader(profile=profile)
        for lead in leads:
            found = reader.detect_conflicts(lead)
            if found:
                conflicts.append((lead.company, found))
    if conflicts:
        lines.append(_rule("-"))
        lines.append("CONFLICTING SIGNALS")
        lines.append(_rule("-"))
        for company, found in conflicts:
            lines.append(f"  {company}")
            for item in found:
                lines.append(f"      - {item}")
        lines.append("")

    if result.disqualified:
        lines.append(_rule("-"))
        lines.append("DROPPED")
        lines.append(_rule("-"))
        for reason, count in sorted(result.disqualified.items(), key=lambda kv: -kv[1]):
            lines.append(f"  {reason.value}: {count}")
        lines.append("")

    lines.append(_rule("-"))
    lines.append("ALL LEADS")
    lines.append(_rule("-"))
    for action in result.actions:
        lead = lead_by_id.get(action.lead_id)
        score = score_by_id.get(action.lead_id)
        company = lead.company if lead else action.lead_id
        total = f"{score.total:5.1f}" if score else "  n/a"
        fit = f"{score.fit_score:6.1f}" if score else "   n/a"
        intent = f"{score.intent_score:6.1f}" if score else "   n/a"
        lines.append(f"  {company[:30]:<30} {action.action:<14} score {total}  fit {fit}  intent {intent}")
    lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def render_detail(lead: Lead, score: ScoreBreakdown, profile: FitProfile) -> str:
    """A single lead's score, explained line by line."""
    lines: list[str] = []
    lines.append(_rule("-"))
    lines.append(f"{lead.company} -- {lead.contact_name}")
    lines.append(_rule("-"))
    lines.append(f"  Title      : {lead.title}")
    lines.append(f"  Industry   : {lead.industry}")
    lines.append(f"  Size       : {lead.size.value}")
    lines.append(f"  Score      : {score.total:.1f} ({band(score.total)})")
    lines.append(f"    fit      : {score.fit_score:+.1f}")
    for signal, value in score.fit_contributions:
        lines.append(f"      {signal.value:<28} {value:+.1f}")
    lines.append(f"    intent   : {score.intent_score:+.1f}")
    for signal, value in score.intent_contributions:
        lines.append(f"      {signal.value:<28} {value:+.1f}")
    if score.disqualified:
        reasons = ", ".join(d.value for d in score.disqualifiers)
        lines.append(f"  DISQUALIFIED: {reasons}")
    return "\n".join(lines)
