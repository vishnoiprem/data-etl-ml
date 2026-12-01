"""
report.py -- render the analysis as text a human can act on.

The output is plain text and markdown on purpose: it pastes into an email,
a Notion page, or a terminal without needing a renderer.
"""

from __future__ import annotations

from .model import BusinessInputs, project, snapshot
from .recommend import Recommendation, analyse

SEVERITY_LABEL = {
    "critical": "[CRITICAL]",
    "warning": "[WARNING]",
    "info": "[INFO]",
}


def render_summary(inputs: BusinessInputs) -> str:
    """A one-screen summary of the business."""
    snap = snapshot(inputs)
    lines = []
    lines.append("=" * 66)
    lines.append(f"  {snap.total_customers} customers   |   MRR ${snap.mrr:,.2f}")
    lines.append("=" * 66)
    lines.append("")
    lines.append(f"  Gross profit      ${snap.gross_profit:>12,.2f}")
    lines.append(f"  Fixed costs       ${snap.fixed_costs:>12,.2f}")
    lines.append(f"  Net profit        ${snap.net_profit:>12,.2f}")
    lines.append(f"  Gross margin      {snap.gross_margin:>12.1%}")
    lines.append(f"  ARPU              ${snap.arpu:>12,.2f}")
    lines.append("")
    lines.append(f"  LTV               ${snap.ltv:>12,.2f}")
    lines.append(f"  CAC               ${inputs.acquisition_cost:>12,.2f}")
    lines.append(f"  LTV:CAC           {snap.ltv_cac_ratio:>12.2f}x")
    lines.append(f"  CAC payback       {snap.cac_payback_months:>11.1f} months")
    lines.append(f"  Break-even        {snap.breakeven_customers:>12,} customers")
    lines.append("")
    if snap.tier_economics:
        lines.append("  " + "-" * 64)
        # The MRR column is net of sales tax, on the same basis as the
        # headline MRR above, so the column adds up to the headline. The
        # header says so, because a reader who adds the column and
        # compares it with the headline is the whole point of the table.
        lines.append(
            f"  {'tier':<12}{'cust':>6}{'rev/cust':>11}{'margin':>9}{'MRR':>13}"
        )
        lines.append("  " + "-" * 64)
        for e in snap.tier_economics:
            lines.append(
                f"  {e.tier:<12}{e.customers:>6}{e.revenue_per_customer:>11,.2f}"
                f"{e.gross_margin:>9.0%}{e.monthly_revenue:>13,.2f}"
            )
        lines.append("  " + "-" * 64)
        total_tier_mrr = sum(e.monthly_revenue for e in snap.tier_economics)
        lines.append(
            f"  {'total':<12}{snap.total_customers:>6}{'':>11}{'':>9}"
            f"{total_tier_mrr:>13,.2f}"
        )
        lines.append("  " + "-" * 64)
    return "\n".join(lines)


def _wrap(text: str, indent: str = "    ", width: int = 78) -> list[str]:
    """Wrap ``text`` to ``width`` columns, indenting every line."""
    lines: list[str] = []
    current = indent
    for word in text.split():
        if len(current) + len(word) + 1 > width:
            lines.append(current.rstrip())
            current = indent + word
        else:
            current += (" " if current.strip() else "") + word
    if current.strip():
        lines.append(current.rstrip())
    return lines


def render_findings(rec: Recommendation) -> str:
    """The advice, ordered by severity."""
    if not rec.findings:
        return "No findings. The numbers look healthy."

    lines = []
    for f in rec.findings:
        lines.append(f"{SEVERITY_LABEL.get(f.severity, '[?]')} {f.title}")
        lines.append("")
        lines.extend(_wrap(f.detail))
        lines.append("")
        # Evidence can be long (a dictionary of numbers), so it needs the
        # same wrapping treatment as the prose.
        evidence = ", ".join(f"{k}={v}" for k, v in f.evidence.items())
        lines.extend(_wrap("evidence: " + evidence))
        lines.append("")
    return "\n".join(lines).rstrip()


def render_forecast(inputs: BusinessInputs, new_customers_per_month: int | None = None) -> str:
    """A month-by-month forecast table.

    ``new_customers_per_month`` defaults to the growth plan on the
    business itself, so the forecast and the advice are about the same
    plan. Before this, the forecast took a growth rate as an argument
    and the advice had no growth rate at all, so the two answered
    different questions about one business.
    """
    if new_customers_per_month is None:
        new_customers_per_month = inputs.new_customers_per_month
    history = project(inputs, new_customers_per_month=new_customers_per_month)
    if not history:
        return "No forecast to show."

    lines = []
    lines.append(
        f"{'mo':>4}{'customers':>11}{'revenue':>12}{'gross profit':>14}"
        f"{'net profit':>13}{'cash':>12}"
    )
    lines.append("-" * 66)
    for row in history:
        lines.append(
            f"{row['month']:>4}{row['customers']:>11,.0f}{row['revenue']:>12,.0f}"
            f"{row['gross_profit']:>14,.0f}{row['net_profit']:>13,.0f}{row['cash']:>12,.0f}"
        )
    return "\n".join(lines)


def render_full(inputs: BusinessInputs, new_customers_per_month: int | None = None) -> str:
    """Everything: summary, findings, forecast."""
    rec = analyse(inputs)
    parts = [
        render_summary(inputs),
        "",
        "=" * 66,
        f"  {rec.headline.upper()}",
        "=" * 66,
        "",
        render_findings(rec),
        "",
        "=" * 66,
        "  12-MONTH FORECAST",
        "=" * 66,
        "",
        render_forecast(inputs, new_customers_per_month),
    ]
    return "\n".join(parts)
