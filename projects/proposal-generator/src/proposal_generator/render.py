"""
render.py -- turn a proposal into a document.

Three outputs, from most to least detailed:

- ``render_proposal``  -- the client-facing document.
- ``render_scope``    -- the same thing, written as an email.
- ``render_internal`` -- the cost breakdown, for you, not the client.

The client document deliberately does not show the cost or the margin.
The internal one shows nothing else.
"""

from __future__ import annotations

import datetime as dt

from .estimate import Estimate
from .model import Proposal


def _money(amount: float, currency: str = "$") -> str:
    """Format an amount with a currency symbol."""
    return f"{currency}{amount:,.2f}"


def render_proposal(estimate: Estimate) -> str:
    """The client-facing proposal document."""
    p: Proposal = estimate.proposal
    c = p.currency
    lines = []
    lines.append("=" * 70)
    lines.append(f"  PROPOSAL: {p.title}")
    lines.append(f"  Prepared for {p.client}")
    lines.append("=" * 70)
    lines.append("")
    lines.append(f"  Start date:    {p.start_date.strftime('%d %B %Y')}")
    lines.append(f"  Valid until:   "
                 f"{(p.start_date + dt.timedelta(days=p.valid_until_days)).strftime('%d %B %Y')}")
    lines.append(f"  Total fee:     {_money(estimate.price, c)}")
    lines.append("")
    lines.append("  " + "-" * 66)
    lines.append("  SCOPE")
    lines.append("  " + "-" * 66)
    for para in p.summary.split("\n"):
        if para.strip():
            lines.append(f"  {para.strip()}")
    lines.append("")

    for m in sorted(p.milestones, key=lambda m: m.due_days):
        due = p.start_date + dt.timedelta(days=m.due_days)
        lines.append("  " + "-" * 66)
        lines.append(f"  {m.name}  --  due {due.strftime('%d %B %Y')}")
        lines.append("  " + "-" * 66)
        if m.description:
            lines.append(f"  {m.description}")
            lines.append("")
        for t in m.tasks:
            lines.append(f"    - {t.name}: {t.description}")
        lines.append("")
        lines.append(
            f"  Fee at this milestone: "
            f"{_money(estimate.price * m.share_of_payment, c)} "
            f"({m.share_of_payment:.0%})"
        )
        lines.append("")

    lines.append("  " + "-" * 66)
    lines.append("  PAYMENT SCHEDULE")
    lines.append("  " + "-" * 66)
    for row in p.payment_schedule(estimate.price):
        lines.append(
            f"    {row['due_date'].strftime('%d %b %Y'):<12}"
            f"{row['milestone']:<32}{_money(row['amount'], c):>16}"
        )
    lines.append("")
    lines.append(f"  Total: {_money(estimate.price, c)}")
    lines.append("")
    lines.append("=" * 70)
    return "\n".join(lines)


def render_scope(estimate: Estimate) -> str:
    """A short email version of the proposal."""
    p: Proposal = estimate.proposal
    c = p.currency
    lines = []
    lines.append(f"Subject: {p.title} -- proposal for {p.client}")
    lines.append("")
    lines.append(f"Hi {p.client},")
    lines.append("")
    lines.append(f"Here is the proposal for {p.title.lower()}.")
    lines.append("")
    for para in p.summary.split("\n"):
        if para.strip():
            lines.append(para.strip())
            lines.append("")
    lines.append("What is included:")
    for m in sorted(p.milestones, key=lambda m: m.due_days):
        lines.append(f"  - {m.name} ({m.share_of_payment:.0%} of the fee)")
    lines.append("")
    lines.append(
        f"The total fee is {_money(estimate.price, c)}, invoiced across "
        f"{len(p.milestones)} milestone"
        f"{'s' if len(p.milestones) != 1 else ''}."
    )
    lines.append("")
    lines.append(
        f"The proposal is open until "
        f"{(p.start_date + dt.timedelta(days=p.valid_until_days)).strftime('%d %B %Y')}."
    )
    lines.append("")
    lines.append("Happy to talk through any of it.")
    lines.append("")
    lines.append("Best,")
    return "\n".join(lines)


def render_internal(estimate: Estimate) -> str:
    """The internal cost breakdown. Never send this to a client."""
    p: Proposal = estimate.proposal
    c = p.currency
    lines = []
    lines.append("=" * 70)
    lines.append("  INTERNAL -- COST BREAKDOWN (do not send)")
    lines.append("=" * 70)
    lines.append("")
    lines.append(f"  {'role':<18}{'hours':>9}{'cost/hr':>10}{'cost':>15}")
    lines.append("  " + "-" * 66)
    for role, hours in sorted(p.hours_by_role().items()):
        rate = p.rate_card.cost_for(role)
        lines.append(f"  {role:<18}{hours:>9.1f}{rate:>10.0f}{hours * rate:>15,.2f}")
    lines.append("  " + "-" * 66)
    lines.append(f"  {'subtotal':<18}{p.base_hours():>9.1f}{'':>10}{'':>15}")
    lines.append(
        f"  {'contingency':<18}{p.contingency_hours():>9.1f}{'':>10}"
        f"{p.contingency_hours() * p.cost() / p.total_hours() if p.total_hours() else 0:>15,.2f}"
    )
    lines.append(
        f"  {'overhead x' + format(p.rate_card.overhead_multiplier, '.2f'):<18}"
        f"{'':>9}{'':>10}{'':>15}"
    )
    lines.append("  " + "-" * 66)
    lines.append(f"  {'TOTAL COST':<18}{p.total_hours():>9.1f}{'':>10}{estimate.cost:>15,.2f}")
    lines.append(f"  {'PRICE':<18}{'':>9}{'':>10}{estimate.price:>15,.2f}")
    lines.append(f"  {'GROSS PROFIT':<18}{'':>9}{'':>10}{estimate.gross_profit:>15,.2f}")
    lines.append(f"  {'MARGIN':<18}{'':>9}{'':>10}{estimate.gross_margin:>15.1%}")
    lines.append("")
    lines.append(f"  Naive rate:      {c}{estimate.naive_rate:,.0f}/hour")
    lines.append(f"  Effective rate:  {c}{estimate.effective_rate:,.0f}/hour")
    lines.append(f"  Rate drag:       {estimate.rate_drag:.1%}")
    lines.append(f"  Peak exposure:   {c}{estimate.peak_exposure:,.0f} out of pocket")
    lines.append("")
    return "\n".join(lines)
