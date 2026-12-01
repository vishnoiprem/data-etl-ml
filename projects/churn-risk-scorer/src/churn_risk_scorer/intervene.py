"""
intervene.py -- decide who to contact, and with what.

The score says who is at risk. This says who is worth contacting,
because those are not the same list. A $40/month account at score 85 is
not worth a customer-success manager's afternoon. A $40,000/month account
at score 40 is.

The ranking key is the expected saving per hour of effort. An
intervention that saves more money per hour of a customer's time is
worth doing first. An account that has already said it is leaving
needs a save plan, not a check-in email.

The portfolio view answers the question the score does not: what
fraction of my revenue is about to walk out, and which quarter of it is
concentrated in a handful of accounts?
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .model import EXPLICIT_INTENT_SIGNALS, Account, ChurnScore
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
#:
#: This is the table the choice is actually made from. It used to be
#: dead -- defined, exported and never read, while the thresholds were
#: written out inline in the function that picks the intervention. That
#: is worse than having no table at all: a reader who changed a number
#: here would see no effect and no error, and conclude the table was
#: informational.
#:
#: The number for each intervention is the floor *for that
#: intervention*: the revenue at risk below which that intervention is
#: not worth its own effort. An explicit signal that the customer is
#: leaving promotes an account one step up the list, but never past the
#: floor of the step it is promoted to.
INTERVENTION_MIN_REVENUE: dict[str, float] = {
    "monitor": 0.0,
    "email_checkin": 500.0,
    "success_manager_call": 5_000.0,
    "save_offer": 20_000.0,
    "executive_escalation": 50_000.0,
}


#: The cheapest touch that is worth making at all.
#:
#: Even the cheapest email has a positive expected return on a small
#: account, so an account that has given explicit signal is never left
#: on "monitor". This is the floor the explicit rule promotes *from*.
CHEAPEST_TOUCH = "email_checkin"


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
            intervention works, after any urgency discount.
        value_per_hour: Expected saving divided by the hours the
            intervention costs. This is the ranking key.
        rationale: Why this action, in plain words. The chance it
            quotes is the same chance the expected saving used.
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


def _base_intervention(score: ChurnScore) -> str:
    """The highest intervention the revenue at stake justifies.

    The thresholds come from ``INTERVENTION_MIN_REVENUE``. They used
    to be written out inline in this function, which meant the
    published table was a decoration: a reader who changed a number in
    it would see no effect and no error.
    """
    for intervention in reversed(INTERVENTIONS):
        if score.revenue_at_risk >= INTERVENTION_MIN_REVENUE[intervention]:
            return intervention
    return "monitor"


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

    The explicit signal promotes an account by exactly one step, and
    only if the money justifies the step it is promoted *to*.

    That last part is the fix. The old code promoted an explicit
    account past the table entirely: an account with $500 at stake was
    given a one-hour success-manager call, though the table says that
    call needs $5,000 to be worth a person's time. The promotion was
    not merely undocumented, it was value-destroying -- a call costs
    four times the effort of an email and, at the published success
    rates, returns *less* per hour ($200/hour against $400/hour). The
    rule has to promote, but it cannot promote past what the revenue
    supports.

    An explicit account is never left on "monitor", though. Even the
    cheapest email has a positive expected return on a small account,
    and a customer who has told you they are cancelling is not one to
    leave unattended.
    """
    explicit = bool(account.signals & EXPLICIT_INTENT_SIGNALS)

    # Nothing to act on. A healthy account is not contacted whatever it
    # is worth -- there is no point offering a save plan to a customer
    # who is happy. Revenue decides how hard to act, never whether to
    # act.
    if not explicit and score.band == "healthy":
        return "monitor"

    base = _base_intervention(score)
    if not explicit:
        return base

    # Promote one step, if the promoted step earns its place.
    index = INTERVENTIONS.index(base)
    if index + 1 < len(INTERVENTIONS):
        promoted = INTERVENTIONS[index + 1]
        if score.revenue_at_risk >= INTERVENTION_MIN_REVENUE[promoted]:
            return promoted

    # The promotion did not earn its place, so the account stays where
    # the money put it -- but it never goes back to "monitor", because
    # the customer said they were leaving.
    if base == "monitor":
        return CHEAPEST_TOUCH
    return base


def _effective_success_rate(intervention: str, score: ChurnScore) -> float:
    """The chance the intervention actually saves the account.

    A save offer cannot rescue an account that is happy and healthy,
    so the headline success rate is discounted by how at-risk the
    account actually is.

    The old code applied that discount to the number it multiplied by
    the revenue at risk, and then quoted the *undiscounted* rate in the
    rationale. The reader was told the intervention had a 55% chance
    and shown a figure derived from 40%. Three of the seven accounts
    in the demo were misstated, the worst by 15 percentage points.
    The rate is now computed once, here, and used for both the
    arithmetic and the sentence that explains it.
    """
    rate = INTERVENTION_SUCCESS_RATE[intervention]
    if intervention in ("save_offer", "executive_escalation"):
        urgency = min(1.0, score.score / 80.0)
        rate = rate * (0.4 + 0.6 * urgency)
    return rate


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
        success = _effective_success_rate(intervention, score)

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
                rationale=_action_rationale(
                    intervention, score, account, expected_saving, success
                ),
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
    success_rate: float,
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
    rate = success_rate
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
