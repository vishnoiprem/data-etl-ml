"""
score.py -- turn signals into a risk score and a reason.

The score starts at a base rate and moves with the signals. Two rules
keep it honest:

1. **The base rate is the real base rate.** Accounts with no signals at
   all do not get score 0 -- they get the population base rate, which
   is what actually happens to them. A score of 0 means "this account
   is safe", which is a much stronger claim than "we have not seen
   anything".
2. **The score is capped.** No account can exceed 100, however many
   signals it has. Without a cap, an account with twelve mild signals
   outranks one with an explicit churn intent, which is exactly the
   wrong order.

The contribution of every signal is returned so the score can be
checked rather than trusted.
"""

from __future__ import annotations

import datetime as dt

from .model import (
    EXPLICIT_INTENT_SIGNALS,
    SIGNAL_WEIGHTS,
    Account,
    ChurnScore,
    Segment,
    Signal,
)


class _Adjustment(str):
    """A scoring adjustment that is not a behavioural signal.

    These are recorded separately in the contribution breakdown so the
    arithmetic can be checked without implying the account did
    something it did not do.
    """

    def __repr__(self) -> str:
        return str(self)


#: Added to accounts large enough to be worth an early intervention.
SIZE_PRIOR_SIGNAL = _Adjustment("account_size_prior")

#: Added to accounts with a renewal date coming up.
RENEWAL_PROXIMITY_SIGNAL = _Adjustment("renewal_proximity")

#: The chance that an account with no signals at all churns, as a score
#: on the 0-100 scale. This is the population base rate.
BASE_RISK_SCORE = 22.0

#: Score bands, from safest to most dangerous.
BANDS: tuple[tuple[float, str], ...] = (
    (20.0, "healthy"),
    (40.0, "watch"),
    (60.0, "at_risk"),
    (80.0, "critical"),
    (101.0, "severe"),
)


def band_for(score: float) -> str:
    """Which band a score falls into."""
    for threshold, name in BANDS:
        if score < threshold:
            return name
    return BANDS[-1][1]


def score_account(
    account: Account,
    today: dt.date | None = None,
) -> ChurnScore:
    """Score one account's churn risk.

    Args:
        account: The account to score.
        today: The day to measure renewal against.

    Returns:
        A ``ChurnScore`` with the number, the band, the revenue at
        risk, the per-signal contribution and a plain-English reason.
    """
    score = BASE_RISK_SCORE
    contribution: dict[Signal, float] = {}

    for signal in account.signals:
        weight = SIGNAL_WEIGHTS.get(signal, 0.0)
        contribution[signal] = weight
        score += weight

    # --- Seat utilisation -------------------------------------------------
    # Unused licences are a leading indicator: people have stopped
    # logging in, so the renewal conversation goes badly. Only applied
    # to accounts with enough seats for it to mean anything.
    if account.seats >= 5:
        utilisation = account.seat_utilisation
        if utilisation < 0.4:
            score += 10.0
            contribution[Signal.USAGE_DECLINING] = (
                contribution.get(Signal.USAGE_DECLINING, 0.0) + 10.0
            )
        elif utilisation < 0.6:
            score += 5.0
            contribution[Signal.USAGE_DECLINING] = (
                contribution.get(Signal.USAGE_DECLINING, 0.0) + 5.0
            )

    # --- Contract renewal ------------------------------------------------
    if today is not None and account.renewal_date is not None:
        days = account.days_to_renewal(today)
        if days is not None and days <= 30:
            # A renewal is a decision point. An account that renews on
            # its own is less risky than one that has to actively
            # choose to renew, so the risk rises as the date nears.
            score += 6.0
            contribution[RENEWAL_PROXIMITY_SIGNAL] = 6.0

    # --- Segment prior ----------------------------------------------------
    # Enterprise accounts have a much higher absolute cost when they
    # leave, so they are worth intervening on earlier.
    #
    # This is recorded under its own key rather than folded into an
    # existing signal. Filing a size adjustment under "high
    # engagement" would claim the account is engaged when all we know
    # is that it is big.
    if account.segment is Segment.ENTERPRISE and account.mrr >= 5000:
        score += 4.0
        contribution[SIZE_PRIOR_SIGNAL] = 4.0

    # --- Existing health score -------------------------------------------
    # A weak prior from another system. Deliberately small: it must
    # never outvote an explicit churn signal.
    if account.health_score is not None:
        score += (account.health_score - 50.0) * 0.12

    score = max(0.0, min(100.0, score))

    # --- Revenue at risk --------------------------------------------------
    # A customer who leaves after six months costs six months of
    # revenue, not twelve. Using the full annual value overstates the
    # loss for long-tenured accounts and understates it for new ones.
    expected_lifetime = _expected_lifetime_months(account)
    revenue_at_risk = account.mrr * expected_lifetime

    rationale = _rationale(account, contribution, expected_lifetime)

    return ChurnScore(
        account_id=account.account_id,
        name=account.name,
        score=score,
        band=band_for(score),
        mrr=account.mrr,
        revenue_at_risk=revenue_at_risk,
        contribution=contribution,
        rationale=rationale,
        signals=account.signals,
    )


def _expected_lifetime_months(account: Account) -> float:
    """How long the account is expected to last if it does not churn.

    Without a churn curve this uses tenure as the best available
    proxy, capped so a new account is not treated as worthless.
    """
    return float(max(3, min(24, account.tenure_months or 6)))


def _rationale(
    account: Account,
    contribution: dict[Signal, float],
    expected_lifetime: float,
) -> str:
    """Explain the score in plain words."""
    if not contribution:
        return (
            f"No churn signals detected. This account looks stable; the "
            f"score is the population base rate."
        )

    raising = sorted(
        ((k, v) for k, v in contribution.items() if v > 0),
        key=lambda kv: -kv[1],
    )
    lowering = sorted(
        ((k, v) for k, v in contribution.items() if v < 0),
        key=lambda kv: kv[1],
    )

    def _label(key) -> str:
        value = getattr(key, "value", key)
        return str(value).replace("_", " ")

    parts = []
    if raising:
        names = ", ".join(_label(s) for s, _ in raising[:3])
        parts.append(f"Raised by {names}")
    if lowering:
        names = ", ".join(_label(s) for s, _ in lowering[:2])
        parts.append(f"Offset by {names}")

    explicit = account.signals & EXPLICIT_INTENT_SIGNALS
    if explicit:
        names = ", ".join(s.value.replace("_", " ") for s in sorted(explicit))
        parts.append(
            f"The customer has given explicit signal ({names}) -- treat "
            f"this as a retention conversation, not a survey result"
        )

    if account.seats >= 5 and account.seat_utilisation < 0.6:
        parts.append(
            f"Only {account.seat_utilisation:.0%} of the {account.seats} "
            f"licences are in use, which usually precedes a downgrade"
        )

    parts.append(
        f"About ${account.mrr * expected_lifetime:,.0f} of revenue at risk "
        f"over the next {expected_lifetime:.0f} months"
    )
    return ". ".join(parts) + "."


def score_all(
    accounts: list[Account],
    today: dt.date | None = None,
) -> list[ChurnScore]:
    """Score every account, most at risk first."""
    scores = [score_account(a, today) for a in accounts]
    scores.sort(key=lambda s: (-s.score, -s.revenue_at_risk))
    return scores
