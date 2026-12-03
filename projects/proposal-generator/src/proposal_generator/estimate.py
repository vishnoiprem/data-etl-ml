"""
estimate.py -- check that a proposal is safe to send.

A proposal is a promise about money and time. Before it goes out, four
things need checking:

1. **Is the margin real?** After overhead and contingency, is the
   project still worth doing?
2. **Is the schedule possible?** Does any task depend on work in a
   later milestone?
3. **Is the estimate safe?** One enormous task is a schedule risk; a
   hundred tiny ones are a management risk.
4. **Is the cash flow workable?** Does the payment schedule leave you
   funding the work out of your own pocket?

The output is a set of findings, ordered by severity, with the numbers
behind each one.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from .model import Proposal


@dataclass(frozen=True)
class Finding:
    """One thing to check before sending.

    Attributes:
        severity: ``critical``, ``warning`` or ``info``.
        title: The headline.
        detail: Why it matters, in plain words.
        evidence: The numbers behind it.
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
class Estimate:
    """The full picture of a proposal.

    Attributes:
        proposal: The proposal analysed.
        cost: What the work costs you.
        price: The fee being quoted.
        gross_profit: Price minus cost.
        gross_margin: Gross profit as a fraction of price.
        total_hours: Hours including contingency.
        effective_rate: What you earn per hour actually worked.
        naive_rate: The rate if you ignored contingency.
        rate_drag: How much the contingency quietly cuts the rate.
        peak_exposure: The most you are out of pocket at any point.
        findings: Everything worth knowing, ordered by severity.
    """

    proposal: Proposal
    cost: float
    price: float
    gross_profit: float
    gross_margin: float
    total_hours: float
    effective_rate: float
    naive_rate: float
    rate_drag: float
    peak_exposure: float
    findings: tuple[Finding, ...] = ()

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "cost": round(self.cost, 2),
            "price": round(self.price, 2),
            "gross_profit": round(self.gross_profit, 2),
            "gross_margin": round(self.gross_margin, 4),
            "total_hours": round(self.total_hours, 2),
            "effective_rate": round(self.effective_rate, 2),
            "naive_rate": round(self.naive_rate, 2),
            "rate_drag": round(self.rate_drag, 4),
            "peak_exposure": round(self.peak_exposure, 2),
            "findings": [f.as_dict() for f in self.findings],
        }


def _peak_exposure(proposal: Proposal, price: float) -> float:
    """The most you are out of pocket at any point on the project.

    Work is funded as it happens; payment arrives at milestones. If
    the client pays 30% up front but the first milestone needs 60% of
    the effort, you are in the hole until milestone two.

    The cost of a milestone's hours is treated as landing on that
    milestone's date, and payment is collected on the same dates. That
    is the simple, defensible model: it assumes each milestone's work
    is finished when it is invoiced.
    """
    schedule = proposal.payment_schedule(price)
    if not schedule:
        return 0.0

    hours_total = proposal.total_hours()
    cost_per_hour = proposal.cost() / hours_total if hours_total > 0 else 0.0

    # Work lands on milestone dates; money arrives on milestone dates.
    # Both are keyed by date so a milestone that is invoiced and
    # delivered on the same day nets out correctly.
    cost_by_date: dict[dt.date, float] = {}
    for due, hours in proposal.milestone_hours_by_date():
        cost_by_date[due] = cost_by_date.get(due, 0.0) + hours * cost_per_hour

    cash_by_date: dict[dt.date, float] = {}
    for row in schedule:
        cash_by_date[row["due_date"]] = cash_by_date.get(row["due_date"], 0.0) + row["amount"]

    cumulative_cost = 0.0
    cumulative_cash = 0.0
    peak = 0.0

    for day in sorted(set(cost_by_date) | set(cash_by_date)):
        cumulative_cost += cost_by_date.get(day, 0.0)
        cumulative_cash += cash_by_date.get(day, 0.0)
        peak = max(peak, cumulative_cost - cumulative_cash)

    return peak


def estimate(proposal: Proposal, price: float | None = None) -> Estimate:
    """Cost out a proposal and say what is worth knowing about it."""
    p = proposal.price_at_margin() if price is None else price
    cost = proposal.cost()
    profit = p - cost
    margin = profit / p if p > 0 else 0.0
    hours = proposal.total_hours()
    effective = proposal.effective_hourly_rate(p)
    naive = proposal.naive_hourly_rate(p)
    drag = (naive - effective) / naive if naive > 0 else 0.0

    findings: list[Finding] = []

    # --- Margin ----------------------------------------------------------
    if margin < 0:
        findings.append(
            Finding(
                severity="critical",
                title="This project loses money",
                detail=(
                    f"You quoted {proposal.currency}{p:,.0f} but the work costs "
                    f"{proposal.currency}{cost:,.0f}. Every hour you spend on it "
                    "takes money out of the business. Do not send this."
                ),
                evidence={
                    "price": round(p, 2),
                    "cost": round(cost, 2),
                    "margin": round(margin, 4),
                },
            )
        )
    elif margin < 0.20:
        findings.append(
            Finding(
                severity="critical",
                title="The margin is too thin to survive a bad month",
                detail=(
                    f"A {margin:.0%} margin leaves almost nothing for the "
                    "mistakes that always happen. One extra week of work and "
                    "the project is in the red. Aim for 35-50% on "
                    "fixed-price work."
                ),
                evidence={
                    "price": round(p, 2),
                    "cost": round(cost, 2),
                    "margin": round(margin, 4),
                    "target": proposal.target_margin,
                },
            )
        )
    elif margin < proposal.target_margin - 0.02:
        findings.append(
            Finding(
                severity="warning",
                title="The margin is below your target",
                detail=(
                    f"You targeted {proposal.target_margin:.0%} but this prices "
                    f"at {margin:.0%}. If that is deliberate -- a strategic "
                    "account, a reference for a bigger deal -- it is fine. If "
                    "not, adjust the price."
                ),
                evidence={
                    "margin": round(margin, 4),
                    "target": proposal.target_margin,
                },
            )
        )

    # --- Schedule --------------------------------------------------------
    violations = proposal.dependency_violations()
    if violations:
        findings.append(
            Finding(
                severity="critical",
                title="The schedule contains an impossible dependency",
                detail=(
                    "A task is scheduled to finish before work it depends on. "
                    "The client will spot this, and it makes the whole "
                    "timeline look unreliable: "
                    + "; ".join(violations[:3])
                ),
                evidence={"violations": violations},
            )
        )

    # --- Estimate shape --------------------------------------------------
    task_hours = [t.estimated_hours for t in proposal.all_tasks()]
    if task_hours:
        biggest = max(task_hours)
        biggest_task = proposal.all_tasks()[task_hours.index(biggest)].name
        share = biggest / sum(task_hours) if sum(task_hours) > 0 else 0.0
        if share > 0.5:
            findings.append(
                Finding(
                    severity="warning",
                    title="One task is most of the project",
                    detail=(
                        f"'{biggest_task}' is {share:.0%} of the estimated "
                        "hours. If it slips, the whole project slips, and the "
                        "client will not accept a late date. Break it into "
                        "smaller milestones."
                    ),
                    evidence={
                        "task": biggest_task,
                        "hours": biggest,
                        "share_of_hours": round(share, 4),
                    },
                )
            )
        if len(task_hours) > 40:
            findings.append(
                Finding(
                    severity="info",
                    title=f"{len(task_hours)} tasks is a lot to manage",
                    detail=(
                        "Long task lists cost more in coordination than they "
                        "save in detail. Consider grouping them into fewer, "
                        "larger deliverables in the client-facing version."
                    ),
                    evidence={"task_count": len(task_hours)},
                )
            )

    # --- Contingency drag ------------------------------------------------
    if drag > 0.10:
        findings.append(
            Finding(
                severity="info",
                title=f"Contingency is quietly cutting your rate by {drag:.0%}",
                detail=(
                    f"You are billing for {proposal.total_hours():.0f} hours "
                    f"but only working about {proposal.base_hours():.0f}. "
                    f"The headline rate looks like "
                    f"{proposal.currency}{naive:,.0f}/hour; the real rate is "
                    f"{proposal.currency}{effective:,.0f}/hour. Quote the real "
                    "one to yourself."
                ),
                evidence={
                    "naive_rate": round(naive, 2),
                    "effective_rate": round(effective, 2),
                    "rate_drag": round(drag, 4),
                    "contingency_pct": proposal.contingency_pct,
                },
            )
        )

    # --- Payment schedule ------------------------------------------------
    schedule = proposal.payment_schedule(p)
    share_total = sum(row["share"] for row in schedule)
    if abs(share_total - 1.0) > 0.01:
        findings.append(
            Finding(
                severity="critical",
                title="The payment shares do not add up to 100%",
                detail=(
                    f"The milestones account for {share_total:.1%} of the fee. "
                    "Either a percentage is missing or they are over-counted. "
                    "Clients check this."
                ),
                evidence={"share_total": round(share_total, 4)},
            )
        )

    peak = _peak_exposure(proposal, p)
    if peak > cost * 0.15 and peak > 0:
        findings.append(
            Finding(
                severity="warning",
                title="You fund this project out of your own pocket",
                detail=(
                    f"Your worst point is {proposal.currency}{peak:,.0f} out of "
                    "pocket before the client pays. Shift more of the fee "
                    "earlier -- a larger deposit and a shorter gap between "
                    "milestones."
                ),
                evidence={
                    "peak_exposure": round(peak, 2),
                    "as_share_of_cost": round(peak / cost, 4) if cost > 0 else 0.0,
                },
            )
        )

    # --- Concentration ---------------------------------------------------
    total_hours = proposal.total_hours()
    if total_hours > 0:
        weeks = total_hours / 40.0
        if weeks > 26:
            findings.append(
                Finding(
                    severity="info",
                    title="This is a long project",
                    detail=(
                        f"At {total_hours:.0f} hours it runs about "
                        f"{weeks:.0f} weeks. Long projects drift. Book in "
                        "regular reviews rather than waiting for the end."
                    ),
                    evidence={"total_hours": round(total_hours, 1), "weeks": round(weeks, 1)},
                )
            )

    order = {"critical": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: order.get(f.severity, 3))

    return Estimate(
        proposal=proposal,
        cost=cost,
        price=p,
        gross_profit=profit,
        gross_margin=margin,
        total_hours=hours,
        effective_rate=effective,
        naive_rate=naive,
        rate_drag=drag,
        peak_exposure=peak,
        findings=tuple(findings),
    )
