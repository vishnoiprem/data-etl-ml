"""
intervene.py -- decide who to contact, and with what.

The score says who is at risk. This says who is worth contacting,
because those are not the same list. A $40/month account at score 85 is
not worth a customer-success manager's afternoon. A $40,000/month account
at score 40 is.

The ranking key is the revenue at risk per intervention, discounted by
how likely the intervention is to work. An account that has already
said it is leaving needs a save plan, not a check-in email.

The portfolio view answers the question the score does not: what
fraction of my revenue is about to walk out, and which quarter of it is
concentrated in a handful of accounts?
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .model import EXPLICIT_INTENT_SIGNALS, Account, ChurnScore, Segment, Signal
from .score import score_all


#: Which interventions exist, in increasing order of effort and cost.
class Intervention(str):
    pass


INTERVENTIONS = (
    "monitor",
    "email_checkin",
    "success_manager_call",
    "save_offer",
    "executive_escalation",
)

#: Rough cost of each intervention, in staff hours.
INTERVENTION_EFFORT_HOURS: dict[str, float] = {
    "monitor": 0.0,
    "email_checkin": 0.25,
    "success_manager_call": 1.0,
    "save_offer": 2.0,
    "executive_escalation": 4.0,
}

#: How likely each intervention is to save the account, as a fraction.
#: These are guesses, but they are ordered sensibly: a save offer
#: works better than an email, and neither works if the customer has
#: already said they are leaving.
INTERVENTION_SUCCESS_RATE: dict[str, float] = {
    "monitor": 0.0,
    "email_checkin": 0.20,
    "success_manager_call": 0.40,
    "save_offer": 0.55,
    "executive_escalation": 0.60,
}

#: The lowest revenue at risk that justifies each intervention.
INTERVENTION_MIN_REVENUE: dict[str, float] = {
    "monitor": 0.0,
    "email_checkin": 500.0,
    "success_manager_call": 5_000.0,
    "save_offer": 20_000.0,
    "executive_escalation": 50_000.0,
}


@dataclass(frozen=True)
class RecommendedAction:
    """What to do about one account.

    Attributes:
        account_id: The account.
        name: Who they are.
        score: Their churn risk score.
        band: Which band the score falls into.
        intervention: What to do.
        revenue_at_risk: What is at stake.
        expected_saving: Revenue at risk multiplied by the chance the
            intervention works.
        value_per_hour: Expected saving divided by the hours the
            intervention costs. This is the ranking key.
        rationale: Why this action, in plain words.
    """

    account_id: str
    name: str
    score: float
    band: str
    intervention: str
    revenue_at_risk: float
    expected_saving: float
    value_per_hour: float
    rationale: str

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "account_id": self.account_id,
            "name": self.name,
            "score": round(self.score, 2),
            "band": self.band,
            "intervention": self.intervention,
            "revenue_at_risk": round(self.revenue_at_risk, 2),
            "expected_saving": round(self.expected_saving, 2),
            "value_per_hour": round(self.value_per_hour, 2),
            "rationale": self.rationale,
        }


@dataclass
class ChurnPortfolio:
    """The whole book, and where the risk sits in it.

    Attributes:
        accounts: Every account.
        scores: Every score, most at risk first.
        actions: Recommended actions, best value first.
        total_mrr: The whole book's monthly revenue.
        mrr_at_risk: The monthly revenue on accounts above the risk
            threshold.
        revenue_at_risk: The lifetime revenue on accounts above the
            threshold.
        concentration: What share of the at-risk revenue sits in the
            top accounts. High concentration means a few accounts
            dominate the problem.
    """

    accounts: list[Account] = field(default_factory=list)
    scores: list[ChurnScore] = field(default_factory=list)
    actions: list[RecommendedAction] = field(default_factory=list)
    total_mrr: float = 0.0
    mrr_at_risk: float = 0.0
    revenue_at_risk: float = 0.0
    concentration: float = 0.0


def _choose_intervention(score: ChurnScore, account: Account) -> str:
    """Pick the intervention worth making.

    Two things decide it, and revenue wins ties:

    - **Did the customer say they are leaving?** An explicit signal is
      the strongest evidence available, and it is handled before
      anything else. A customer who has said they are cancelling does
      not get "monitor" because their weighted score landed in the
      watch band.
    - **How much money is involved?** A $480,000 account is worth a
      call even when its score sits in the watch band -- the cost of
      one call is nothing next to the revenue involved. Conversely a
      $180 account does not get an executive escalation just because
      its score is high.
    """
    explicit = account.signals & EXPLICIT_INTENT_SIGNALS

    # Nothing to act on. A healthy account is not contacted whatever it
    # is worth -- there is no point offering a save plan to a customer
    # who is happy. Revenue decides how hard to act, never whether to
    # act.
    if not explicit and score.band == "healthy":
        return "monitor"

    # From here there is a real risk signal. Scale the intervention to
    # the money at stake: a $480,000 account gets an executive
    # escalation even at a middling score, and a $180 account gets a
    # check-in email even at a high one.
    if score.revenue_at_risk >= 50_000:
        return "executive_escalation"
    if score.revenue_at_risk >= 20_000:
        return "save_offer"
    if score.revenue_at_risk >= 5_000:
        return "success_manager_call"
    if score.revenue_at_risk >= 500:
        return "success_manager_call" if explicit else "email_checkin"
    return "email_checkin" if explicit else "monitor"


def recommend_actions(
    accounts: list[Account],
    scores: list[ChurnScore] | None = None,
    today: dt.date | None = None,
) -> list[RecommendedAction]:
    """Recommend an intervention for each account, best value first."""
    if scores is None:
        scores = score_all(accounts, today)

    by_id = {a.account_id: a for a in accounts}
    actions: list[RecommendedAction] = []

    for score in scores:
        account = by_id[score.account_id]
        intervention = _choose_intervention(score, account)

        effort = INTERVENTION_EFFORT_HOURS[intervention]
        success = INTERVENTION_SUCCESS_RATE[intervention]

        # A save offer cannot rescue an account that is happy and
        # healthy -- discount its effectiveness by how at-risk the
        # account actually is.
        if intervention in ("save_offer", "executive_escalation"):
            urgency = min(1.0, score.score / 80.0)
            success = success * (0.4 + 0.6 * urgency)

        expected_saving = score.revenue_at_risk * success
        value_per_hour = expected_saving / effort if effort > 0 else 0.0

        actions.append(
            RecommendedAction(
                account_id=score.account_id,
                name=score.name,
                score=score.score,
                band=score.band,
                intervention=intervention,
                revenue_at_risk=score.revenue_at_risk,
                expected_saving=expected_saving,
                value_per_hour=value_per_hour,
                rationale=_action_rationale(intervention, score, account, expected_saving),
            )
        )

    # "monitor" actions have no value per hour by definition, so they
    # sort last rather than first.
    actions.sort(
        key=lambda a: (
            a.intervention == "monitor",
            -a.value_per_hour,
            -a.revenue_at_risk,
        )
    )
    return actions


def _action_rationale(
    intervention: str,
    score: ChurnScore,
    account: Account,
    expected_saving: float,
) -> str:
    """Explain the recommendation in plain words."""
    if intervention == "monitor":
        if score.score < 20:
            return (
                "No churn signals and a low score. Nothing to do -- "
                "monitoring costs nothing and this account is stable."
            )
        return (
            f"Scored {score.score:.0f} ({score.band}) but only "
            f"${score.revenue_at_risk:,.0f} at stake, which is below the "
            f"cost of a real intervention. Keep an eye on it."
        )

    effort = INTERVENTION_EFFORT_HOURS[intervention]
    rate = INTERVENTION_SUCCESS_RATE[intervention]
    return (
        f"{intervention.replace('_', ' ').capitalize()}: "
        f"${score.revenue_at_risk:,.0f} at stake, about "
        f"{effort:.1f} hours of effort, roughly a {rate:.0%} chance of "
        f"saving it -- about ${expected_saving:,.0f} expected back."
    )


def build_portfolio(
    accounts: list[Account],
    today: dt.date | None = None,
    risk_threshold: float = 60.0,
) -> ChurnPortfolio:
    """Build the full portfolio view.

    Args:
        accounts: Every account.
        today: The day to measure renewals against.
        risk_threshold: The score above which an account counts as at
            risk.

    Returns:
        A ``ChurnPortfolio`` with the scores, the actions, and the
        concentration of the risk.
    """
    scores = score_all(accounts, today)
    actions = recommend_actions(accounts, scores, today)

    # An account counts as at risk if it scores over the threshold *or*
    # if it has given explicit signal that it is leaving. A customer who
    # has said they are cancelling is at risk regardless of what the
    # weighted score came out at -- the score is a heuristic, the
    # customer telling you is not.
    explicit_ids = {
        a.account_id
        for a in accounts
        if a.signals & EXPLICIT_INTENT_SIGNALS
    }
    at_risk = [
        s for s in scores
        if s.score >= risk_threshold or s.account_id in explicit_ids
    ]

    total_mrr = sum(a.mrr for a in accounts)
    mrr_at_risk = sum(s.mrr for s in at_risk)
    revenue_at_risk = sum(s.revenue_at_risk for s in at_risk)

    # Concentration: the share of at-risk revenue in the top 10% of
    # at-risk accounts (at least one). A high number means the problem
    # is a handful of big accounts, which is a very different job from
    # many small ones drifting away.
    concentration = 0.0
    if at_risk:
        top_count = max(1, len(at_risk) // 10)
        top = sorted(at_risk, key=lambda s: -s.revenue_at_risk)[:top_count]
        top_total = sum(s.revenue_at_risk for s in top)
        if revenue_at_risk > 0:
            concentration = top_total / revenue_at_risk

    return ChurnPortfolio(
        accounts=list(accounts),
        scores=scores,
        actions=actions,
        total_mrr=total_mrr,
        mrr_at_risk=mrr_at_risk,
        revenue_at_risk=revenue_at_risk,
        concentration=concentration,
    )
