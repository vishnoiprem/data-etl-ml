"""
report.py -- render the churn analysis as text.
"""

from __future__ import annotations

from .intervene import ChurnPortfolio
from .model import Signal


def render_summary(portfolio: ChurnPortfolio) -> str:
    """The overall risk picture."""
    lines = []
    lines.append("=" * 70)
    lines.append("  CHURN RISK SUMMARY")
    lines.append("=" * 70)
    lines.append("")
    lines.append(f"  Accounts                 {len(portfolio.accounts):>10}")
    lines.append(f"  Total MRR                ${portfolio.total_mrr:>9,.0f}")
    lines.append(f"  MRR at risk              ${portfolio.mrr_at_risk:>9,.0f}")
    lines.append(f"  Revenue at risk          ${portfolio.revenue_at_risk:>9,.0f}")
    if portfolio.total_mrr > 0:
        share = portfolio.mrr_at_risk / portfolio.total_mrr
        lines.append(f"  Share of MRR at risk     {share:>9.1%}")
    lines.append(f"  Concentration           {portfolio.concentration:>9.1%}")
    lines.append("")

    bands: dict[str, int] = {}
    for s in portfolio.scores:
        bands[s.band] = bands.get(s.band, 0) + 1
    lines.append("  " + "-" * 66)
    lines.append(f"  {'band':<16}{'accounts':>10}")
    lines.append("  " + "-" * 66)
    for band in ("healthy", "watch", "at_risk", "critical", "severe"):
        if band in bands:
            lines.append(f"  {band:<16}{bands[band]:>10}")
    lines.append("  " + "-" * 66)
    return "\n".join(lines)


def render_scores(portfolio: ChurnPortfolio, limit: int = 15) -> str:
    """The risk table, most at risk first."""
    lines = []
    lines.append("=" * 70)
    lines.append("  ACCOUNTS BY RISK")
    lines.append("=" * 70)
    lines.append("")
    lines.append(
        f"  {'account':<22}{'score':>6}  {'band':<10}{'MRR':>12}{'at risk':>15}"
    )
    lines.append("  " + "-" * 68)
    for s in portfolio.scores[:limit]:
        lines.append(
            f"  {s.name[:21]:<22}{s.score:>6.0f}  {s.band:<10}"
            f"{'$' + format(s.mrr, ',.0f'):>12}"
            f"{'$' + format(s.revenue_at_risk, ',.0f'):>15}"
        )
    lines.append("  " + "-" * 68)
    return "\n".join(lines)


def render_actions(portfolio: ChurnPortfolio, limit: int = 15) -> str:
    """Who to contact, and why."""
    lines = []
    lines.append("=" * 70)
    lines.append("  WHO TO CONTACT")
    lines.append("=" * 70)
    lines.append("")

    actionable = [a for a in portfolio.actions if a.intervention != "monitor"]
    if not actionable:
        return "  Nothing needs intervention right now."

    lines.append(
        f"  {'account':<22}{'score':>6}  {'intervention':<22}"
        f"{'at risk':>14}{'saves':>14}"
    )
    lines.append("  " + "-" * 68)
    for a in actionable[:limit]:
        lines.append(
            f"  {a.name[:21]:<22}{a.score:>6.0f}  {a.intervention:<22}"
            f"{'$' + format(a.revenue_at_risk, ',.0f'):>14}"
            f"{'$' + format(a.expected_saving, ',.0f'):>14}"
        )
    lines.append("  " + "-" * 68)
    lines.append("")
    for a in actionable[:limit]:
        lines.append(f"  {a.name}:")
        lines.append(f"    {a.rationale}")

    # The ranking is by value per hour of effort, not by score. Say so,
    # because the list frequently disagrees with the risk table and
    # that looks like a bug unless it is explained.
    #
    # Compare against the whole score list, not just the actionable
    # part -- the account with the highest score may have been
    # filtered out of this list, which is exactly when the
    # discrepancy needs explaining.
    highest = max(portfolio.scores, key=lambda s: s.score)
    top = actionable[0]
    if highest.account_id != top.account_id and highest.score > top.score:
        lines.append("")
        lines.append(
            f"  Note: {highest.name} has the highest risk score "
            f"({highest.score:.0f}) but is not at the top of this list, "
            f"because only ${highest.revenue_at_risk:,.0f} is at stake. "
            f"{top.name} is worth ${top.revenue_at_risk:,.0f}. This list is "
            f"ranked by what each intervention returns per hour spent, not "
            f"by risk score."
        )
    return "\n".join(lines)


def render_reasons(portfolio: ChurnPortfolio, limit: int = 10) -> str:
    """The evidence behind the top scores."""
    lines = []
    lines.append("=" * 70)
    lines.append("  WHY THESE ACCOUNTS")
    lines.append("=" * 70)
    for s in portfolio.scores[:limit]:
        lines.append("")
        lines.append(f"  {s.name}  --  score {s.score:.0f} ({s.band})")
        lines.append(f"    {s.rationale}")
        if s.contribution:
            parts = ", ".join(
                f"{str(getattr(k, 'value', k)).replace('_', ' ')} {v:+.0f}"
                for k, v in sorted(
                    s.contribution.items(), key=lambda kv: -abs(kv[1])
                )
            )
            lines.append(f"    contributions: {parts}")
    lines.append("")
    return "\n".join(lines)


def render_full(portfolio: ChurnPortfolio) -> str:
    """Everything: summary, scores, actions, reasons."""
    return "\n\n".join(
        [
            render_summary(portfolio),
            render_scores(portfolio),
            render_actions(portfolio),
            render_reasons(portfolio),
        ]
    )
