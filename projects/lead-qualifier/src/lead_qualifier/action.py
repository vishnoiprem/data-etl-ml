"""
action.py -- decide what to do about each lead.

A score says how qualified a lead is. An action says what to do, and
that is a different question, for two reasons:

- **Revenue changes the urgency, not the decision.** A $200k account
  and a $2k account might both deserve a reply, but the $200k one
  deserves one today.
- **A disqualified lead gets no action at all.** Not a low-priority
  action, not a "maybe" action. No action. Selling to a lead that
  asked to be left alone is not a slow burn, it is a complaint.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import (
    Action,
    Disqualifier,
    FitProfile,
    IntentSignal,
    Lead,
    ScoreBreakdown,
    ScoringWeights,
)
from .score import SignalReader, band, default_weights, score_lead

#: Actions, in the order they would be taken.
ACTION_DROP = "drop"
ACTION_CONTACT_NOW = "contact_now"
ACTION_CONTACT_SOON = "contact_soon"
ACTION_NURTURE = "nurture"
ACTION_LEAVE_ALONE = "leave_alone"


@dataclass
class LeadAdvisor:
    """Decides what to do about a lead.

    Attributes:
        profile: What a good customer looks like.
        weights: The signal weights.
        fit_threshold: The fit score below which a lead is not worth
            talking to, however much intent it shows.
        intent_threshold: The intent score below which a lead is not
            worth talking to, however good the fit is.
    """

    profile: FitProfile
    weights: ScoringWeights = field(default_factory=default_weights)
    fit_threshold: float = 10.0
    intent_threshold: float = 10.0

    def advise(self, lead: Lead, score: ScoreBreakdown) -> Action:
        """Decide what to do about one lead."""
        if lead.is_disqualified:
            reasons = ", ".join(d.value for d in sorted(lead.disqualifiers, key=lambda d: d.value))
            return Action(
                lead_id=lead.lead_id,
                action=ACTION_DROP,
                reason=f"disqualified: {reasons}",
                priority=0.0,
                revenue=0.0,
            )

        reader = SignalReader(profile=self.profile, weights=self.weights)
        conflicts = reader.detect_conflicts(lead)
        conflict_note = f" (but: {'; '.join(conflicts)})" if conflicts else ""

        fit_ok = score.fit_score >= self.fit_threshold
        intent_ok = score.intent_score >= self.intent_threshold

        # Both gates must open. A strong fit with no intent is a
        # nurture; strong intent with a weak fit is not worth a
        # salesperson's time. Neither gate alone is enough.
        if not fit_ok and not intent_ok:
            return Action(
                lead_id=lead.lead_id,
                action=ACTION_LEAVE_ALONE,
                reason="no fit and no buying intent" + conflict_note,
                priority=score.total / 100.0,
                revenue=0.0,
            )
        if not fit_ok:
            return Action(
                lead_id=lead.lead_id,
                action=ACTION_LEAVE_ALONE,
                reason="strong intent but a poor fit for what we sell" + conflict_note,
                priority=score.total / 100.0,
                revenue=0.0,
            )
        if not intent_ok:
            return Action(
                lead_id=lead.lead_id,
                action=ACTION_NURTURE,
                reason="a good fit, but no sign they are shopping yet" + conflict_note,
                priority=score.total / 100.0,
                revenue=0.0,
            )

        # The band decides between contacting and nurturing, but the
        # intent gate has already been applied above, so a lead that
        # reaches here always clears both gates. The band is what
        # separates "call today" from "call this week".
        band_name = band(score.total)
        if band_name == "contact_now":
            action = ACTION_CONTACT_NOW
            reason = "good fit and clear buying intent"
        elif band_name == "contact_soon":
            action = ACTION_CONTACT_SOON
            reason = "good fit and some buying intent"
        else:
            action = ACTION_NURTURE
            reason = "a good fit, worth keeping warm"

        if conflicts:
            reason = f"{reason}{conflict_note}"

        # Revenue decides how urgent, not whether. A big account
        # moves up the queue; it does not get contacted on its own.
        priority = score.total
        if lead.deal_size > 0:
            priority += min(lead.deal_size / 1000.0, 30.0)

        return Action(
            lead_id=lead.lead_id,
            action=action,
            reason=reason,
            priority=priority,
            revenue=lead.deal_size,
        )


def build_actions(
    leads: list[Lead],
    profile: FitProfile,
    weights: ScoringWeights | None = None,
) -> list[Action]:
    """Decide what to do about every lead, in priority order."""
    if weights is None:
        weights = default_weights()
    advisor = LeadAdvisor(profile=profile, weights=weights)

    actions: list[Action] = []
    for lead in leads:
        score = score_lead(lead, profile, weights)
        actions.append(advisor.advise(lead, score))

    actions.sort(key=lambda a: (-a.priority, a.lead_id))
    return actions


def summarise(
    leads: list[Lead],
    actions: list[Action],
    scores: list[ScoreBreakdown],
) -> tuple[float, float, dict[Disqualifier, int]]:
    """The numbers for the run.

    Two pipeline numbers, and the difference matters:

    - ``total_pipeline`` -- the revenue of every lead worth talking
      to. This is what you might close if everything worked.
    - ``weighted_pipeline`` -- that revenue weighted by how likely
      each lead is to close. This is what you should expect.

    Reporting only the first is how sales forecasts end up wrong.
    """
    actionable = {
        a.lead_id
        for a in actions
        if a.action in {ACTION_CONTACT_NOW, ACTION_CONTACT_SOON}
    }
    score_by_lead = {s.lead_id: s for s in scores}

    total = 0.0
    weighted = 0.0
    for lead in leads:
        if lead.lead_id not in actionable:
            continue
        total += lead.deal_size
        score = score_by_lead.get(lead.lead_id)
        if score is not None:
            weighted += lead.deal_size * (score.total / 100.0)

    disqualified: dict[Disqualifier, int] = {}
    for lead in leads:
        for d in lead.disqualifiers:
            disqualified[d] = disqualified.get(d, 0) + 1

    return total, weighted, disqualified
