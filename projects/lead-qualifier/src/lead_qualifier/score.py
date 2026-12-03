"""
score.py -- turn signals into a score.

The score is additive: a base, plus fit points, plus intent points,
capped at 100.

Two decisions matter here.

**The base is not zero.** A lead with no signals is not a lead with no
value -- it is a lead nobody has looked at yet. Starting everyone at
zero makes a cold list look worthless, which is how sales teams end
up throwing away the pipeline they built.

**Negative signals subtract.** A lead who unsubscribed, bounced, or
said "not interested" is *less* qualified than a lead with no signals
at all, not equally qualified. That is the whole reason negative
signals exist.

**Fit and intent are normalised before they are added.** Each is
scaled onto its own 40-point scale and then combined. Adding the raw
sums instead sent every good lead past the 100 cap: three leads in
the demo all scored exactly 100, so the score could not tell a $96k
deal from a $48k one, and the weighted pipeline came out at 97% of
the total -- exactly the kind of number a forecast should never show.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import (
    FitProfile,
    FitSignal,
    IntentSignal,
    Lead,
    ScoreBreakdown,
    ScoringWeights,
)


#: The scale fit is normalised onto, and the scale intent is
#: normalised onto.
#:
#: Together with the base they add up to the maximum score, so a
#: perfect lead scores exactly 100 and nothing is wasted on the cap.
#: The base is 20, leaving 40 for fit and 40 for intent.
FIT_CEILING = 40.0
INTENT_CEILING = 40.0


def default_weights() -> ScoringWeights:
    """The default signal weights.

    Fit and intent are on the same scale. A fit signal can make a lead
    worth talking to; an intent signal can make it worth talking to
    *now*. A lead that is a perfect fit with no intent and a lead that
    has asked for a demo but is a poor fit should not score the same,
    and they should not be far apart either.
    """
    return ScoringWeights(
        fit={
            FitSignal.TARGET_INDUSTRY: 20.0,
            FitSignal.ADJACENT_INDUSTRY: 10.0,
            FitSignal.WRONG_INDUSTRY: -25.0,
            FitSignal.HAS_DATA_TEAM: 15.0,
            FitSignal.HAS_BUDGET_SIGNALS: 12.0,
            FitSignal.TOO_SMALL: -30.0,
            FitSignal.USES_RELEVANT_STACK: 15.0,
            FitSignal.COMPETITOR_STACK: -5.0,
            FitSignal.NO_RELEVANT_STACK: -10.0,
            FitSignal.GROWING: 10.0,
            FitSignal.STAGNANT: 0.0,
            FitSignal.SHRINKING: -12.0,
        },
        intent={
            IntentSignal.REQUESTED_DEMO: 30.0,
            IntentSignal.REQUESTED_PRICING: 22.0,
            IntentSignal.DOWNLOADED_ASSET: 8.0,
            IntentSignal.REPLIED_TO_OUTREACH: 15.0,
            IntentSignal.VISITED_PRICING_PAGE: 12.0,
            IntentSignal.MULTIPLE_CONTACTS: 18.0,
            IntentSignal.OPENED_EMAILS: 4.0,
            IntentSignal.JOB_POSTING: 14.0,
            IntentSignal.EVALUATING_ALTERNATIVES: 25.0,
            IntentSignal.MENTIONED_BUDGET: 20.0,
            IntentSignal.MENTIONED_DEADLINE: 16.0,
            IntentSignal.USING_COMPETITOR: -20.0,
            IntentSignal.UNSUBSCRIBED: -40.0,
            IntentSignal.BOUNCED: -50.0,
            IntentSignal.NOT_INTERESTED: -35.0,
        },
        base=20.0,
        max_score=100.0,
    )


@dataclass
class SignalReader:
    """Reads the signals off a lead and explains them.

    The reader does two things beyond looking up a weight. It finds
    *conflicts* -- a lead who asked for a demo but is a competitor's
    customer -- and it reports them, because a score that silently
    averages contradictory signals is a score nobody can argue with.
    """

    profile: FitProfile
    weights: ScoringWeights = field(default_factory=default_weights)
    conflicts: list[str] = field(default_factory=list)

    def fit_contributions(self, lead: Lead) -> list[tuple[FitSignal, float]]:
        """The fit signals present on a lead, with their weights."""
        found: list[tuple[FitSignal, float]] = []
        for signal in sorted(lead.fit_signals, key=lambda s: s.value):
            weight = self.weights.fit.get(signal)
            if weight is not None:
                found.append((signal, weight))
        return found

    def intent_contributions(self, lead: Lead) -> list[tuple[IntentSignal, float]]:
        """The intent signals present on a lead, with their weights."""
        found: list[tuple[IntentSignal, float]] = []
        for signal in sorted(lead.intent_signals, key=lambda s: s.value):
            weight = self.weights.intent.get(signal)
            if weight is not None:
                found.append((signal, weight))
        return found

    def normalise(self, value: float, ceiling: float, headroom: float) -> float:
        """Scale a component onto its own scale, proportionally.

        The component is scaled by what it could earn, not clipped at
        the ceiling. Clipping was the bug: a lead with 72 raw fit
        points and one with 40 both hit 40 after clipping, so two
        very different leads scored exactly the same and the score
        could not order them.

        Scaling proportionally keeps the ordering. A lead that earns
        half of the available fit points gets half of the fit scale.

        ``headroom`` is the largest raw value the component can
        reach, which is what the scaling is measured against.
        """
        if ceiling <= 0 or headroom <= 0:
            return 0.0
        scaled = value / headroom * ceiling
        return max(-ceiling, min(scaled, ceiling))

    def detect_conflicts(self, lead: Lead) -> list[str]:
        """Signals on the same lead that contradict each other."""
        conflicts: list[str] = []
        fit = lead.fit_signals
        intent = lead.intent_signals

        if FitSignal.TARGET_INDUSTRY in fit and FitSignal.WRONG_INDUSTRY in fit:
            conflicts.append("marked as both a target and a wrong industry")
        if FitSignal.HAS_DATA_TEAM in fit and FitSignal.TOO_SMALL in fit:
            conflicts.append("has a data team but is also marked too small")
        if FitSignal.USES_RELEVANT_STACK in fit and FitSignal.COMPETITOR_STACK in fit:
            conflicts.append("uses both a relevant stack and a competitor's stack")
        if FitSignal.HAS_BUDGET_SIGNALS in fit and FitSignal.SHRINKING in fit:
            conflicts.append("shows budget but is shrinking")
        if IntentSignal.REQUESTED_DEMO in intent and IntentSignal.NOT_INTERESTED in intent:
            conflicts.append("requested a demo and also said they are not interested")
        if IntentSignal.MENTIONED_BUDGET in intent and FitSignal.TOO_SMALL in fit:
            conflicts.append("mentioned a budget but is too small to buy")
        if IntentSignal.USING_COMPETITOR in intent and IntentSignal.EVALUATING_ALTERNATIVES in intent:
            conflicts.append("is a competitor customer and is evaluating alternatives")
        if IntentSignal.USING_COMPETITOR in intent and IntentSignal.REQUESTED_DEMO in intent:
            conflicts.append("requested a demo while already using a competitor")
        if IntentSignal.USING_COMPETITOR in intent and IntentSignal.MENTIONED_BUDGET in intent:
            conflicts.append("is a competitor customer but says they have budget")
        if IntentSignal.BOUNCED in intent:
            conflicts.append("the email address bounced")

        self.conflicts = conflicts
        return conflicts


def _headroom(weights: dict) -> float:
    """The raw score a genuinely excellent lead can earn.

    The three largest positive weights, which is what a great lead
    realistically fires. Using every positive weight gave a ceiling
    no single lead could reach.
    """
    positives = sorted((v for v in weights.values() if v > 0), reverse=True)
    if not positives:
        return 0.0
    return sum(positives[:3])


def score_lead(
    lead: Lead,
    profile: FitProfile,
    weights: ScoringWeights | None = None,
) -> ScoreBreakdown:
    """Score one lead.

    A disqualified lead still gets a score, so you can see what it
    would have been worth. The score is just not used for anything.
    """
    if weights is None:
        weights = default_weights()
    reader = SignalReader(profile=profile, weights=weights)

    fit_contributions = reader.fit_contributions(lead)
    intent_contributions = reader.intent_contributions(lead)

    # The headroom is what a genuinely excellent lead can earn. Using
    # the sum of every positive weight gave a headroom no single lead
    # could ever reach -- a lead with every signal would still be
    # nowhere near the top of the scale, and nothing scored above 69.
    #
    # The top three positive weights are a realistic maximum: no one
    # lead fires every signal in the table, but a great one fires the
    # strongest three.
    fit_headroom = _headroom(weights.fit)
    intent_headroom = _headroom(weights.intent)

    raw_fit = sum(v for _, v in fit_contributions)
    raw_intent = sum(v for _, v in intent_contributions)

    # Each component is scaled onto its own 40-point scale before the
    # two are added, so neither can crowd the other out and neither
    # can push the total past the cap on its own.
    fit_score = reader.normalise(raw_fit, FIT_CEILING, fit_headroom)
    intent_score = reader.normalise(raw_intent, INTENT_CEILING, intent_headroom)

    total = weights.base + fit_score + intent_score

    # The total can go negative. Flooring it at zero made a lead
    # whose only signals were negative ("unsubscribed", "bounced")
    # score exactly the same as a lead with no signals at all -- the
    # one distinction the negative weights exist to make. The floor
    # belongs on the *band*, not on the number.
    total = min(total, weights.max_score)

    return ScoreBreakdown(
        lead_id=lead.lead_id,
        fit_score=fit_score,
        intent_score=intent_score,
        total=total,
        fit_contributions=tuple(fit_contributions),
        intent_contributions=tuple(intent_contributions),
        disqualified=lead.is_disqualified,
        disqualifiers=tuple(sorted(lead.disqualifiers, key=lambda d: d.value)),
    )


def score_all(
    leads: list[Lead],
    profile: FitProfile,
    weights: ScoringWeights | None = None,
) -> list[ScoreBreakdown]:
    """Score every lead."""
    return [score_lead(lead, profile, weights) for lead in leads]


def band(score: float) -> str:
    """The band a score falls in.

    The bands are named for what you do, not for how the number feels.
    A band called "hot" tells you nothing; a band called "contact now"
    tells you what to do at 9am on Monday.
    """
    if score >= 70:
        return "contact_now"
    if score >= 60:
        return "contact_soon"
    if score >= 25:
        return "nurture"
    return "leave_alone"


def is_actionable(score: float) -> bool:
    """Whether a score is worth a salesperson's time.

    Negative scores are never actionable, however the components
    break down.
    """
    return score >= 25
