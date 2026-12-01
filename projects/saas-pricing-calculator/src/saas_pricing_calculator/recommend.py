"""
recommend.py -- turn raw numbers into advice.

The model computes. This module decides what to say about the result: which
tier is carrying the business, which one is underwater, what price change
the business needs, and what the customer-facing pricing story looks like.

Everything here is deterministic and offline.
"""

from __future__ import annotations

from dataclasses import dataclass

from .model import (
    BusinessInputs,
    BusinessSnapshot,
    find_price_for_target,
    months_to_breakeven,
    snapshot,
)


@dataclass(frozen=True)
class Finding:
    """One piece of advice, with the evidence behind it.

    Attributes:
        severity: ``critical``, ``warning`` or ``info``.
        title: The headline.
        detail: Why it matters, in plain words.
        evidence: The numbers that triggered it.
    """

    severity: str
    title: str
    detail: str
    evidence: dict

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "severity": self.severity,
            "title": self.title,
            "detail": self.detail,
            "evidence": self.evidence,
        }


@dataclass(frozen=True)
class Recommendation:
    """The full advice for a business."""

    findings: tuple[Finding, ...]
    required_price_change: float
    suggested_price_change: float
    headline: str

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "headline": self.headline,
            "required_price_change": round(self.required_price_change, 4),
            "suggested_price_change": round(self.suggested_price_change, 4),
            "findings": [f.as_dict() for f in self.findings],
        }


def _liveness(snap: BusinessSnapshot) -> float:
    """A 0..1 score for how healthy the business is.

    Profitability is weighted heavily and acts as a ceiling: a business
    that is losing money every month is not healthy no matter how good
    its LTV:CAC ratio looks, because the ratio only describes what
    happens if you keep growing.
    """
    score = 0.0
    if snap.ltv_cac_ratio >= 3.0:
        score += 0.30
    elif snap.ltv_cac_ratio >= 1.0:
        score += 0.12
    if snap.cac_payback_months <= 12.0:
        score += 0.20
    elif snap.cac_payback_months <= 24.0:
        score += 0.08
    if snap.gross_margin >= 0.70:
        score += 0.20
    elif snap.gross_margin >= 0.50:
        score += 0.10

    # Profitability: up to 30 points, and it caps the total score.
    if snap.net_profit > 0:
        score += 0.30
    elif snap.net_profit > -snap.mrr * 0.25:
        score += 0.10
    else:
        score += 0.0

    return min(1.0, score)


def analyse(inputs: BusinessInputs) -> Recommendation:
    """Look at a business and say what needs to happen.

    Args:
        inputs: The business as it stands.

    Returns:
        A ``Recommendation`` with findings ordered by severity.
    """
    snap = snapshot(inputs)
    findings: list[Finding] = []

    # --- LTV:CAC ---------------------------------------------------------
    if snap.ltv_cac_ratio < 1.0:
        findings.append(
            Finding(
                severity="critical",
                title="You lose money on every customer you acquire",
                detail=(
                    "A customer brings in less gross profit over their whole life "
                    "than it costs to win them. Growth makes this worse, not "
                    "better -- every sale deepens the hole. Fix the price or "
                    "cut acquisition cost before spending another dollar on ads."
                ),
                evidence={
                    "ltv": round(snap.ltv, 2),
                    "cac": inputs.acquisition_cost,
                    "ltv_cac_ratio": round(snap.ltv_cac_ratio, 2),
                },
            )
        )
    elif snap.ltv_cac_ratio < 3.0:
        findings.append(
            Finding(
                severity="warning",
                title="LTV:CAC is below the 3x rule of thumb",
                detail=(
                    "The industry rule of thumb is 3x: every dollar of "
                    "acquisition should return three in gross profit. Below "
                    "that, growth is fragile -- one bad month of churn and you "
                    "are behind."
                ),
                evidence={
                    "ltv": round(snap.ltv, 2),
                    "cac": inputs.acquisition_cost,
                    "ltv_cac_ratio": round(snap.ltv_cac_ratio, 2),
                    "target": 3.0,
                },
            )
        )

    # --- CAC payback -----------------------------------------------------
    if snap.cac_payback_months > 24.0:
        findings.append(
            Finding(
                severity="critical",
                title="CAC takes more than two years to pay back",
                detail=(
                    "That is longer than the average customer stays. You are "
                    "spending money on acquisition years before the customer "
                    "has paid for themselves -- and most never do."
                ),
                evidence={
                    "cac_payback_months": round(snap.cac_payback_months, 2),
                    "expected_lifetime_months": round(
                        1.0 / inputs.monthly_churn_rate if inputs.monthly_churn_rate else 120.0, 1
                    ),
                },
            )
        )
    elif snap.cac_payback_months > 12.0:
        findings.append(
            Finding(
                severity="warning",
                title="CAC payback is over a year",
                detail=(
                    "Most healthy SaaS businesses recover acquisition cost "
                    "within 12 months. Longer payback means less cash available "
                    "for growth and a bigger hole if anything goes wrong."
                ),
                evidence={"cac_payback_months": round(snap.cac_payback_months, 2)},
            )
        )

    # --- Gross margin ----------------------------------------------------
    if snap.gross_margin < 0.0:
        findings.append(
            Finding(
                severity="critical",
                title="You are losing money on every customer you have",
                detail=(
                    "Serving a customer costs more than they pay. No amount of "
                    "sales volume fixes this -- raise prices or reduce the "
                    "cost to serve."
                ),
                evidence={
                    "gross_margin": round(snap.gross_margin, 4),
                    "mrr": round(snap.mrr, 2),
                    "service_cost": round(snap.total_service_cost, 2),
                },
            )
        )
    elif snap.gross_margin < 0.50:
        findings.append(
            Finding(
                severity="warning",
                title="Gross margin is thin",
                detail=(
                    "Under 50% means half of every dollar goes straight to "
                    "serving customers before any profit. Efficient SaaS "
                    "businesses run at 70-80%."
                ),
                evidence={"gross_margin": round(snap.gross_margin, 4)},
            )
        )

    # --- Profitability ---------------------------------------------------
    if snap.net_profit < 0:
        monthly_loss = -snap.net_profit
        # How much of the loss is fixed-cost under-absorption versus a
        # genuine margin problem. If gross profit already covers part of
        # fixed costs, the business is simply too small.
        coverage = snap.gross_profit / snap.fixed_costs if snap.fixed_costs > 0 else 1.0
        if coverage >= 0.5:
            reason = (
                "Your gross profit covers "
                f"{coverage:.0%} of your fixed costs, so the business is "
                "not losing money on the customers you have -- it is simply "
                "not big enough to cover the fixed base yet. Growing into "
                "your current cost base is the fix."
            )
        else:
            reason = (
                "Gross profit only covers "
                f"{coverage:.0%} of your fixed costs. There is a structural "
                "problem here, not just a size problem -- cut fixed costs "
                "or raise prices before adding customers."
            )

        # How long until the loss ends. This is a projection that applies
        # churn and new customers month by month, so it depends on the
        # growth plan. With no growth plan a business that churns faster
        # than it acquires never reaches break-even at all, and the
        # honest answer is "not on current plans" rather than a number.
        growth = inputs.new_customers_per_month
        breakeven_months = months_to_breakeven(
            inputs, new_customers_per_month=growth
        )
        if breakeven_months is None:
            if growth:
                breakeven_note = (
                    "At the current plan -- "
                    f"{growth} new customers a month against "
                    f"{inputs.monthly_churn_rate:.1%} churn -- the business "
                    "does not reach break-even within five years. The loss "
                    "compounds, so the plan has to change."
                )
            else:
                breakeven_note = (
                    "With no new customers coming in and "
                    f"{inputs.monthly_churn_rate:.1%} monthly churn, the "
                    "customer base only shrinks: the business never reaches "
                    "break-even. Growth is the only way out."
                )
        else:
            # Reaching break-even at all means the plan is adding
            # customers, because a plan that is not cannot grow past
            # the base it starts with.
            breakeven_note = (
                f"At the current plan -- {growth} new customers a month "
                f"against {inputs.monthly_churn_rate:.1%} churn -- the "
                f"business stops losing money in month {int(breakeven_months)}."
            )

        findings.append(
            Finding(
                severity="critical",
                title=f"Losing ${monthly_loss:,.0f} per month",
                detail=reason + " " + breakeven_note,
                evidence={
                    "net_profit": round(snap.net_profit, 2),
                    "gross_profit": round(snap.gross_profit, 2),
                    "fixed_costs": snap.fixed_costs,
                    "fixed_cost_coverage": round(coverage, 4),
                    "months_to_breakeven": (
                        int(breakeven_months) if breakeven_months is not None else None
                    ),
                    "new_customers_per_month": growth,
                    "monthly_churn_rate": inputs.monthly_churn_rate,
                },
            )
        )

    # --- Tier health -----------------------------------------------------
    for econ in snap.tier_economics:
        if econ.customers == 0:
            continue
        if econ.gross_margin < 0.3:
            findings.append(
                Finding(
                    severity="warning",
                    title=f"Tier '{econ.tier}' is barely profitable",
                    detail=(
                        "This tier brings in "
                        f"{econ.customers} customers but keeps only "
                        f"{econ.gross_margin:.0%} of what they pay. Either "
                        "raise its price, or it is quietly subsidising your "
                        "other tiers."
                    ),
                    evidence=econ.as_dict(),
                )
            )

    # --- Churn -----------------------------------------------------------
    lifetime = 1.0 / inputs.monthly_churn_rate if inputs.monthly_churn_rate > 0 else 120.0
    if lifetime < 12:
        findings.append(
            Finding(
                severity="critical",
                title="Customers leave too quickly",
                detail=(
                    f"The average customer stays {lifetime:.1f} months. "
                    "Retention is almost always cheaper to fix than "
                    "acquisition -- the same customer is worth more if they "
                    "stay."
                ),
                evidence={
                    "monthly_churn_rate": inputs.monthly_churn_rate,
                    "expected_lifetime_months": round(lifetime, 1),
                },
            )
        )
    elif lifetime < 24:
        findings.append(
            Finding(
                severity="warning",
                title="Churn is on the high side",
                detail=(
                    f"The average customer stays {lifetime:.1f} months. "
                    "Under 24 months is tight -- a retention improvement is "
                    "usually the cheapest growth available."
                ),
                evidence={
                    "monthly_churn_rate": inputs.monthly_churn_rate,
                    "expected_lifetime_months": round(lifetime, 1),
                },
            )
        )

    # --- Break-even ------------------------------------------------------
    if snap.net_profit < 0 and snap.breakeven_customers > 0:
        gap = snap.breakeven_customers - snap.total_customers
        # The static gap says how many customers would be needed if
        # nothing changed. Whether the current plan actually delivers
        # them is a different question, and on a plan that is losing
        # customers the two answers contradict each other. Reporting
        # only the gap made the report say "you need 773 more" on a
        # plan that was going to end up with fewer than it started
        # with.
        churned_per_month = snap.total_customers * inputs.monthly_churn_rate
        net_new_per_month = inputs.new_customers_per_month - churned_per_month
        if net_new_per_month <= 0:
            plan_note = (
                f"The current plan does not get you there: "
                f"{inputs.new_customers_per_month} new customers a month "
                f"against {churned_per_month:.0f} lost to churn is "
                f"{abs(net_new_per_month):.0f} fewer every month. The gap "
                "only gets wider."
            )
        else:
            months_to_close = gap / net_new_per_month
            plan_note = (
                f"At the current plan -- {inputs.new_customers_per_month} new "
                f"customers a month against {churned_per_month:.0f} lost to "
                f"churn -- the gap closes in about {months_to_close:.0f} months."
            )
        findings.append(
            Finding(
                severity="info",
                title=f"You need {gap} more customers to break even",
                detail=(
                    f"At your current margin, break-even is {snap.breakeven_customers} "
                    f"customers. You have {snap.total_customers}. "
                    "Each new customer also brings its own acquisition cost, "
                    "so plan for that in the cash forecast. "
                    + plan_note
                ),
                evidence={
                    "breakeven_customers": snap.breakeven_customers,
                    "current_customers": snap.total_customers,
                    "gap": gap,
                    "net_new_customers_per_month": round(net_new_per_month, 1),
                },
            )
        )

    # --- Price target ----------------------------------------------------
    target = find_price_for_target(
        inputs, target_ltv_cac=3.0, target_payback_months=12.0
    )
    if not target.achievable:
        findings.append(
            Finding(
                severity="critical",
                title="No price makes this work",
                detail=(
                    "Even at 4x your current prices, LTV:CAC and payback "
                    "targets are not met. That is not a pricing problem -- "
                    "it is a cost or churn problem. Cutting the cost to "
                    "serve, or fixing churn, will do more than any price rise."
                ),
                evidence={
                    "required_price_change": round(target.multiplier, 3),
                    "achievable": False,
                },
            )
        )
    elif target.multiplier > 1.05:
        findings.append(
            Finding(
                severity="info",
                title=f"Roughly a {target.multiplier - 1:.0%} price rise fixes the economics",
                detail=(
                    "At this price, LTV:CAC reaches 3x and CAC pays back "
                    "within a year. Prices are sticky -- existing customers "
                    "usually accept a smaller rise than new ones, so consider "
                    "raising only for new business first."
                ),
                evidence={
                    "required_price_change": round(target.multiplier, 3),
                    "achievable": True,
                },
            )
        )

    order = {"critical": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: order.get(f.severity, 3))

    liveness = _liveness(snap)
    if snap.net_profit < 0:
        headline = "Business is losing money -- fix the economics before scaling"
    elif liveness >= 0.75:
        headline = "Healthy business -- focus on scaling what works"
    elif liveness >= 0.50:
        headline = "Workable business with clear room to improve"
    else:
        headline = "Business needs attention before it scales"

    return Recommendation(
        findings=tuple(findings),
        required_price_change=target.multiplier,
        suggested_price_change=(
            1.0 if target.multiplier <= 1.0 else min(target.multiplier, 1.25)
        ),
        headline=headline,
    )
