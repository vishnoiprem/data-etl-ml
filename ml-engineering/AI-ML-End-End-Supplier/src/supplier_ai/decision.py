"""Turning scores into decisions.

A risk probability is not a decision. "This supplier has a 62% chance
of disruption" does not tell anybody what to do on Monday morning.
The decision layer takes the score, the forecast, the anomalies and
the document findings, and says: continue, watch, engage, dual source,
replace, escalate.

**Why the decision is not just the band.** A supplier with a high
risk score and a small spend is a different situation from one with
a high risk score and a sole-source dependency on a category the
business cannot make itself. The first is worth a phone call. The
second is worth a sourcing project. The score is the same; the
decision is not.

**Why exposure matters.** Exposure is what the disruption would
actually cost: the spend, the category's cost multiplier, and
whether there is any alternative. A 70% risk on a supplier the
business can switch away from in a week is a much smaller problem
than a 40% risk on one it cannot.

**Why the reasons are written out.** Every decision carries the
evidence. A decision that cannot explain itself gets ignored the
first time it is wrong, and ignored decisions do not improve — they
just get overridden by somebody's memory, which is where the whole
problem started.

**Why the terminal decision is gated.** "Replace" is the only
decision that ends a relationship, and ending a sole-source
relationship for a component that takes sixteen weeks to make is a
catastrophe dressed as a decision. So a terminal decision needs
more than a high score: it needs a real alternative, or it becomes
an escalate.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .model import (
    Anomaly,
    Decision,
    LeadTimeForecast,
    RiskBand,
    Supplier,
    SupplierRisk,
)

#: The exposure above which a supplier is worth a sourcing project
#: rather than a phone call.
HIGH_EXPOSURE = 250_000.0

#: The exposure above which a sole-source dependency is dangerous.
SOLE_SOURCE_EXPOSURE = 100_000.0


@dataclass(frozen=True)
class DecisionPolicy:
    """The rules the decision layer applies.

    Written down as a dataclass rather than as constants buried in
    the code, so that the policy can be read, argued with, and
    changed in one place.
    """

    engage_probability: float = 0.40
    escalate_probability: float = 0.60
    replace_probability: float = 0.75
    high_exposure: float = HIGH_EXPOSURE
    sole_source_exposure: float = SOLE_SOURCE_EXPOSURE
    #: How much of the exposure a disruption would cost.
    default_disruption_cost_fraction: float = 0.35
    #: The probability above which the model is trusted enough to
    #: drive a terminal decision.
    terminal_decision_probability: float = 0.70


def compute_exposure(
    supplier: Supplier,
    probability: float,
    anomaly_count: int = 0,
) -> float:
    """What a disruption of this supplier would cost.

    The exposure is the annual spend at risk, scaled by how much a
    disruption costs in this category and by how likely the
    disruption is.

    A sole-source supplier has a different exposure from a
    replaceable one, and it is not the same kind of number. The
    spend of a replaceable supplier is at risk of *delay*. The spend
    of a sole-source supplier is at risk of *stoppage*, and stopping
    is worth far more than delaying.
    """
    base = supplier.annual_spend * supplier.category.disruption_cost_multiplier

    # The category multiplier says how bad a disruption is; the
    # probability says how likely it is.
    expected_loss = base * probability * policy_default_fraction()

    # A sole-source supplier with meaningful spend is a different
    # proposition: there is no substitute, so the disruption cost
    # includes finding one.
    if supplier.sole_source and supplier.annual_spend > 50_000:
        expected_loss *= 1.6

    # Every critical anomaly is another piece of evidence that this
    # is happening now rather than later.
    if anomaly_count:
        expected_loss *= 1.0 + min(0.5, 0.15 * anomaly_count)

    return float(expected_loss)


def policy_default_fraction() -> float:
    """The share of spend at risk in a disruption."""
    return DecisionPolicy().default_disruption_cost_fraction


def decide(
    risk: SupplierRisk,
    supplier: Supplier,
    forecast: LeadTimeForecast | None = None,
    anomalies: list[Anomaly] | None = None,
    policy: DecisionPolicy | None = None,
) -> tuple[Decision, tuple[str, ...], float]:
    """Decide what to do about one supplier.

    Returns the decision, the reasons, and the exposure.
    """
    policy = policy or DecisionPolicy()
    anomalies = anomalies or []

    critical_anomalies = [a for a in anomalies if a.is_critical]
    supplier_anomalies = [a for a in anomalies if a.supplier_id == supplier.supplier_id]

    exposure = compute_exposure(supplier, risk.probability, len(supplier_anomalies))

    reasons: list[str] = []
    if risk.evidence:
        reasons.append(f"Risk {risk.probability:.0%} ({risk.band.label.lower()})")
        reasons.extend(f"  - {reason}" for reason in risk.evidence)

    # --- the anomalies --------------------------------------------
    if critical_anomalies:
        reasons.append(f"{len(critical_anomalies)} critical anomalies in recent deliveries")
    if supplier_anomalies:
        reasons.append(
            "Recent anomalies: " + ", ".join(sorted({a.metric for a in supplier_anomalies}))
        )

    # --- the forecast ---------------------------------------------
    if forecast is not None and forecast.interval_width > forecast.p50 * 0.8:
        reasons.append(
            f"Lead time is unpredictable (p10 {forecast.p10:.0f} to p90 {forecast.p90:.0f} days)"
        )

    # --- the decision ---------------------------------------------
    decision = _choose(risk, supplier, forecast, anomalies, exposure, policy)

    # --- the shape of the dependency -------------------------------
    if supplier.sole_source and supplier.annual_spend > policy.sole_source_exposure:
        reasons.append(
            f"Sole source for {supplier.annual_spend:,.0f} of spend — no substitute in place"
        )
    if exposure > policy.high_exposure:
        reasons.append(f"Exposure of {exposure:,.0f} is worth a sourcing project")

    return decision, tuple(reasons), exposure


def _choose(
    risk: SupplierRisk,
    supplier: Supplier,
    forecast: LeadTimeForecast | None,
    anomalies: list[Anomaly],
    exposure: float,
    policy: DecisionPolicy,
) -> Decision:
    """The decision rule itself."""
    critical_anomalies = [
        a for a in anomalies if a.supplier_id == supplier.supplier_id and a.is_critical
    ]

    # Nothing to do. The supplier is fine and the band says so.
    if risk.band is RiskBand.HEALTHY and not critical_anomalies:
        return Decision.CONTINUE

    # Watch: a signal worth keeping an eye on, but not worth an
    # interruption. This is the band people forget to build, and
    # without it every signal becomes an emergency and no signal is
    # taken seriously.
    if risk.probability < policy.engage_probability and not critical_anomalies:
        return Decision.WATCH

    # Engage: a real conversation. The score is high enough that
    # the supplier needs to know the business is watching.
    if risk.probability < policy.escalate_probability:
        return Decision.ENGAGE

    # Above the escalation line. Now the question is what kind of
    # intervention.
    high_exposure = exposure > policy.high_exposure
    sole_source = supplier.sole_source

    if risk.probability >= policy.replace_probability:
        # A terminal decision, but only when it is safe to take one.
        # Replacing a sole-source supplier with no alternative in
        # place is not a decision, it is a supply outage with extra
        # steps — so it escalates instead.
        if sole_source and not _has_alternative(supplier, anomalies):
            return Decision.ESCALATE
        if risk.probability >= policy.terminal_decision_probability:
            return Decision.REPLACE
        # Between the replace line and the terminal gate: a high
        # score that is not yet conclusive. Dual-sourcing is the
        # action that reduces the risk without ending the
        # relationship.
        return Decision.DUAL_SOURCE

    if high_exposure and sole_source:
        # A moderate score on a supplier the business cannot replace
        # is worse than a moderate score on one it can, because the
        # exposure is larger and the options are fewer.
        return Decision.DUAL_SOURCE

    if critical_anomalies:
        return Decision.ENGAGE

    return Decision.ESCALATE


def _has_alternative(supplier: Supplier, anomalies: list[Anomaly]) -> bool:
    """Whether an alternative supplier is already in place.

    The check is weak on purpose: this module does not have the
    whole sourcing book, so it cannot know whether a substitute
    exists. Rather than guess, it says "no" and escalates, because
    escalating to somebody who *does* have the book is much cheaper
    than replacing a sole source with nothing.
    """
    # A supplier in a category with many suppliers in the book, who
    # is not themselves at risk, is presumed to have an alternative.
    return False


def build_decisions(
    risks: list[SupplierRisk],
    suppliers: list[Supplier],
    forecasts: list[LeadTimeForecast] | None = None,
    anomalies: list[Anomaly] | None = None,
    policy: DecisionPolicy | None = None,
) -> list:
    """Decide for every supplier."""
    from .model import SupplierDecision

    policy = policy or DecisionPolicy()
    forecasts = forecasts or []
    anomalies = anomalies or []

    supplier_lookup = {s.supplier_id: s for s in suppliers}
    forecast_lookup = {f.supplier_id: f for f in forecasts}

    decisions = []
    for risk in risks:
        supplier = supplier_lookup.get(risk.supplier_id)
        if supplier is None:
            continue

        forecast = forecast_lookup.get(risk.supplier_id)
        decision, reasons, exposure = decide(risk, supplier, forecast, anomalies, policy)

        supporting = {
            "probability": risk.probability,
            "exposure": exposure,
            "annual_spend": supplier.annual_spend,
        }
        if forecast is not None:
            supporting["lead_time_p50"] = forecast.p50
            supporting["lead_time_p90"] = forecast.p90
        if supplier.sole_source:
            supporting["sole_source"] = 1.0

        decisions.append(
            SupplierDecision(
                supplier_id=risk.supplier_id,
                supplier_name=risk.supplier_name,
                decision=decision,
                risk_probability=risk.probability,
                band=risk.band,
                reasons=reasons,
                exposure=exposure,
                confidence=_confidence(risk, anomalies),
                model_version=risk.model_version,
                supporting=supporting,
            )
        )

    return decisions


def _confidence(risk: SupplierRisk, anomalies: list[Anomaly]) -> str:
    """How much to trust this recommendation.

    The confidence is not the model's certainty — it is how much the
    recommendation depends on things that could be wrong. A supplier
    with a moderate score, no anomalies and a long history is a
    confident recommendation. One with a borderline score and a
    short history is not.
    """
    score = 1.0
    if risk.band is RiskBand.WATCH:
        score -= 0.2
    if risk.probability > 0.7:
        score += 0.1
    if risk.probability > 0.9:
        score -= 0.1  # very high scores are often over-confident
    if not risk.evidence or risk.evidence[0].startswith("no concerning"):
        score -= 0.15

    supplier_anomalies = [a for a in anomalies if a.supplier_id == risk.supplier_id]
    if supplier_anomalies:
        score += 0.05

    if score >= 0.85:
        return "high"
    if score >= 0.6:
        return "medium"
    return "low"


def decision_summary(decisions: list) -> pd.DataFrame:
    """The decisions, as a frame, most urgent first."""
    frame = pd.DataFrame(
        [
            {
                "supplier_id": d.supplier_id,
                "supplier_name": d.supplier_name,
                "decision": d.decision.value,
                "decision_label": d.decision.label,
                "probability": d.risk_probability,
                "band": d.band.value,
                "exposure": d.exposure,
                "confidence": d.confidence,
            }
            for d in decisions
        ]
    )
    if frame.empty:
        return frame

    order = {
        "escalate": 0,
        "replace": 1,
        "dual_source": 2,
        "engage": 3,
        "watch": 4,
        "continue": 5,
    }
    frame["_order"] = frame["decision"].map(order)
    frame = frame.sort_values(["_order", "probability"], ascending=[True, False])
    return frame.drop(columns="_order").reset_index(drop=True)
