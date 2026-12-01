"""What the business sees: the payout, the position, the summary.

The report is the only part anybody outside the business reads, so it
carries the words as well as the figures. A number that is right in the
model and unreadable on the page is still a failure.
"""

from __future__ import annotations

from decimal import Decimal

from .engine import PlanPosition, SellerPosition
from .model import PlanType


def _money(amount: Decimal) -> str:
    """An amount of money, with the sign inside the dollar.

    `$-50` reads as a typo. The sign goes inside the dollar.
    """
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _percent(fraction: Decimal) -> str:
    """A fraction as a percentage."""
    return f"{fraction * 100:.1f}%"


def _hours(hours: Decimal) -> str:
    """A number of hours, without a trailing `.00`."""
    quantised = hours.quantize(Decimal("0.01"))
    if quantised == quantised.to_integral_value():
        return f"{quantised.to_integral_value():d}"
    return f"{quantised:f}"


def _cell(text: str, width: int) -> str:
    """Fit a piece of text into a cell, truncating if it will not go."""
    if len(text) > width:
        return text[: width - 1] + "…"
    return text.ljust(width)


def render_seller(position: SellerPosition) -> str:
    """The position on one seller for the period."""
    lines: list[str] = []
    lines.append(f"SELLER: {position.seller}")
    lines.append("=" * 60)
    lines.append("")

    lines.append("  booked value      " + _money(position.booked_value))
    lines.append("  rate applied to   " + _money(position.basis_value))
    if position.booked_value != position.closed_value:
        lines.append(
            "  did not hold up   " + _money(position.booked_value - position.closed_value)
        )
    lines.append("  attainment        " + f"{position.attainment:.1f}x quota")
    lines.append(
        "  quota met         " + ("yes" if position.quota_met else "no")
    )
    lines.append("")

    lines.append("COMMISSION")
    lines.append(
        "  gross             " + _money(position.gross_commission)
    )
    if position.draw_repaid > 0:
        lines.append(
            "  draw repaid      " + _money(position.draw_repaid)
        )
    if position.guarantee_top_up > 0:
        lines.append(
            "  guarantee top-up " + _money(position.guarantee_top_up)
        )
    if position.clawback_applied > 0:
        lines.append(
            "  clawback         " + _money(position.clawback_applied)
        )
    lines.append("  payout            " + _money(position.payout))
    if position.payout < 0:
        lines.append(
            "                    the seller owes this back to the business"
        )
    lines.append("  effective rate    " + _percent(position.effective_rate))
    if position.draw_outstanding > 0:
        lines.append(
            "  draw outstanding  " + _money(position.draw_outstanding)
        )
    lines.append("")

    if position.bands:
        lines.append("BANDS")
        for band in position.bands:
            lines.append(
                f"    from {band.threshold:.1f}x quota   "
                f"{_percent(band.rate)} of "
                f"{_money(band.value)} = {_money(band.earned)}"
            )
        lines.append("")

    if position.cost_of_time > 0:
        lines.append("THE SELLER'S TIME")
        lines.append(
            "  cost over period  " + _money(position.cost_of_time)
        )
        lines.append(
            "  behaviour moved   " + _percent(position.behaviour)
        )
        lines.append("")

    lines.append("WHY")
    for reason in position.reasons:
        lines.append(f"  - {reason}")

    return "\n".join(lines)


def render_plan(position: PlanPosition) -> str:
    """The whole plan for the period."""
    plan = position.plan
    lines: list[str] = []
    lines.append(f"PLAN: {plan.name}")
    lines.append("=" * 60)
    lines.append("")

    lines.append("  type              " + plan.plan_type.value)
    lines.append("  quota             " + _money(plan.quota))
    if plan.base_rate:
        lines.append("  base rate         " + _percent(plan.base_rate))
    if plan.on_target_rate:
        lines.append(
            "  on-target rate    " + _percent(plan.on_target_rate)
        )
    if plan.accelerator_bands:
        lines.append("  bands")
        for band in plan.accelerator_bands:
            lines.append(
                f"    from {band.threshold:.1f}x quota   "
                f"{_percent(band.rate)}"
            )
    if plan.guarantee.kind.value != "none":
        lines.append(
            "  guarantee         "
            + f"{plan.guarantee.kind.value}, "
            + _money(plan.guarantee.amount)
            + " drawn, "
            + _money(plan.guarantee.repaid)
            + " repaid"
        )
    if plan.clawback.kind.value != "none":
        lines.append(
            "  clawback          "
            + f"{plan.clawback.kind.value}, "
            + _money(plan.clawback.amount)
        )
    lines.append("")

    lines.append("SELLERS")
    for seller in position.positions:
        lines.append(
            f"    {_cell(seller.seller, 16)}"
            f"{_money(seller.payout):>12}"
            f"   at {seller.attainment:.1f}x quota"
        )
    lines.append("")

    lines.append("TOTALS")
    lines.append("  payout            " + _money(position.total_payout))
    if position.total_draw_outstanding > 0:
        lines.append(
            "  draw outstanding  " + _money(position.total_draw_outstanding)
        )
    if position.total_clawback > 0:
        lines.append("  clawback          " + _money(position.total_clawback))
    if position.total_guarantee_cost > 0:
        lines.append(
            "  guarantee cost    " + _money(position.total_guarantee_cost)
        )
    if position.total_cost_of_time > 0:
        lines.append(
            "  seller time cost  " + _money(position.total_cost_of_time)
        )
    lines.append("")

    lines.append("WHY")
    for reason in position.reasons:
        lines.append(f"  - {reason}")

    return "\n".join(lines)


def render_summary(positions: list[PlanPosition]) -> str:
    """The summary across every plan in the period."""
    lines: list[str] = []
    lines.append("SUMMARY")
    lines.append("=" * 60)
    lines.append("")

    payout = sum((p.total_payout for p in positions), Decimal("0"))
    draw = sum((p.total_draw_outstanding for p in positions), Decimal("0"))
    clawback = sum((p.total_clawback for p in positions), Decimal("0"))
    cost = sum((p.total_cost_of_time for p in positions), Decimal("0"))

    lines.append(f"  plans             {len(positions)}")
    lines.append("  to pay            " + _money(payout))
    if draw > 0:
        lines.append("  draw outstanding  " + _money(draw))
    if clawback > 0:
        lines.append("  clawed back       " + _money(clawback))
    if cost > 0:
        lines.append("  seller time cost  " + _money(cost))

    problems: list[str] = []
    for plan_position in positions:
        for seller in plan_position.positions:
            if seller.draw_outstanding > 0:
                problems.append(
                    f"{seller.seller} on {plan_position.plan.name}: "
                    f"{_money(seller.draw_outstanding)} of draw outstanding"
                )
            if seller.payout < seller.cost_of_time and seller.cost_of_time > 0:
                if plan_position.plan.guarantee.kind.value == "none":
                    problems.append(
                        f"{seller.seller} on {plan_position.plan.name}: pays "
                        f"{_money(seller.payout)} against "
                        f"{_money(seller.cost_of_time)} of seller time"
                    )
                else:
                    problems.append(
                        f"{seller.seller} on {plan_position.plan.name}: the "
                        f"{plan_position.plan.guarantee.kind.value} is "
                        f"carrying "
                        f"{_money(seller.cost_of_time - seller.payout)} of "
                        f"the seller's time"
                    )

    if problems:
        lines.append("")
        lines.append(f"  WARNING: {len(problems)} thing(s) need a decision:")
        for problem in problems:
            lines.append(f"    - {problem}")

    return "\n".join(lines)
