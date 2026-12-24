"""Rendering. This module prints numbers and does not compute them.

Every figure it shows comes from ``engine.py``. If a number is wrong
in the output, the bug is in the engine, and that separation is what
makes the engine testable.
"""

from __future__ import annotations

from .engine import duty_range, tier_summary, volume_weight_kg
from .model import (
    DutyStatus,
    FreightMode,
    SourcingPlan,
    UnitEconomics,
    Verdict,
)


def _usd(value: float) -> str:
    return f"{value:,.2f}"


def render_plan(
    plan: SourcingPlan,
    economics: UnitEconomics,
    verdict: Verdict,
    show_alternatives: tuple[tuple[object, UnitEconomics], ...] = (),
) -> str:
    """Render one plan as a block the reader can act on."""
    offer = plan.offer
    lines: list[str] = []

    lines.append(f"  {plan.product}")
    lines.append(f"    from              {offer.source_country}, "
                 f"{plan.lane.lane} by {plan.lane.mode.value}")
    lines.append(f"    order             {plan.quantity} units "
                 f"(the supplier's minimum is {offer.moq})")
    lines.append(f"    unit price        ${_usd(economics.unit_price_usd)}")
    lines.append("    price ladder      " + "  ".join(
        f"{name} {qty}+ @ ${_usd(price)}" for name, qty, price in tier_summary(plan)
    ))
    lines.append("")

    lines.append("  WHAT IT COSTS TO BRING IT IN")
    lines.append(f"    chargeable weight {economics.chargeable_weight_kg:,.2f} kg "
                 f"(the shipment is billed on this, not on what it weighs)")
    if plan.lane.mode is FreightMode.AIR:
        lines.append(f"    freight           ${_usd(economics.total_freight_usd)} "
                     f"for the shipment, ${_usd(economics.freight_per_unit_usd)} a unit")
    else:
        lines.append(f"    freight           ${_usd(economics.total_freight_usd)} "
                     f"for the shipment, ${_usd(economics.freight_per_unit_usd)} a unit "
                     f"(including the fixed charges a sea shipment always carries)")
    lines.append(f"    customs duty      ${_usd(economics.duty_per_unit_usd)} a unit "
                 f"on HS {plan.duty.hs_code}")
    lines.append(f"    landed cost       ${_usd(economics.landed_cost_usd)} a unit "
                 f"(the permanent cost)")
    lines.append(f"    igst              ${_usd(economics.igst_per_unit_usd)} a unit "
                 f"(creditable, so it is cash flow and not cost)")
    lines.append(f"    cash for the order ${_usd(economics.first_order_cash_net_of_igst_usd)} "
                 f"after the igst is claimed back")
    lines.append("")

    lines.append("  WHAT IT EARNS BACK")
    lines.append(f"    selling price     ${_usd(economics.selling_price_usd)} "
                 f"({plan.selling.platform})")
    lines.append(f"    platform fee      ${_usd(economics.platform_fee_usd)} a unit")
    lines.append(f"    you keep          ${_usd(economics.net_revenue_usd)} a unit")
    lines.append(f"    profit            ${_usd(economics.profit_per_unit_usd)} a unit "
                 f"({economics.margin_pct*100:.1f}%)")
    lines.append("")

    if plan.duty.status is DutyStatus.CONTESTED and plan.duty.contested_bcd_pct is not None:
        cif = economics.unit_price_usd * plan.quantity + economics.total_freight_usd
        low, high = duty_range(plan, cif)
        low_rate, high_rate = sorted(
            (plan.duty.bcd_pct, plan.duty.contested_bcd_pct)
        )
        lines.append("  THE UNCERTAINTY IN THE DUTY")
        lines.append(f"    the rate is contested: {low_rate*100:.0f}% or "
                     f"{high_rate*100:.0f}% basic customs duty")
        lines.append(f"    on this order that is ${_usd(low)} to ${_usd(high)} "
                     f"of duty, a spread of ${_usd(high - low)}")
        lines.append("")

    lines.append("  THE VERDICT")
    lines.append(f"    {verdict.label.upper()}")
    lines.append(f"    {verdict.reason}")
    for blocker in verdict.blockers[1:]:
        lines.append(f"    and: {blocker}")
    lines.append("")

    if show_alternatives:
        lines.append("  THE OTHER WAY IN")
        for lane, alt in show_alternatives:
            lines.append(f"    {lane.lane:<10} by {lane.mode.value:<8} "
                         f"landed ${_usd(alt.landed_cost_usd)} a unit, "
                         f"profit ${_usd(alt.profit_per_unit_usd)} a unit, "
                         f"margin {alt.margin_pct*100:.1f}%")
        lines.append("")

    if plan.notes:
        lines.append(f"  NOTE  {plan.notes}")
        lines.append("")

    return "\n".join(lines)


def render_quantity_sweep(
    plan: SourcingPlan,
    sweep: list[tuple[int, UnitEconomics]],
    break_even: int | None,
    price_needed: float,
    min_margin_pct: float = 0.25,
) -> str:
    """Render what the plan looks like at each order size.

    This is where the answer to "how much do I put in" comes from. The
    first order is rarely the best order: the freight per unit falls
    as the shipment gets heavier, and so does the supplier's unit
    price, so there is a size at which the product starts to work.
    """
    lines: list[str] = []
    lines.append("  HOW MUCH TO ORDER")
    lines.append(f"  {'units':>7} {'landed':>9} {'profit/u':>9} {'margin':>8} "
                 f"{'cash':>10}  works")
    for qty, econ in sweep:
        works = econ.margin_pct >= min_margin_pct
        lines.append(
            f"  {qty:>7} ${_usd(econ.landed_cost_usd):>8} "
            f"${_usd(econ.profit_per_unit_usd):>8} "
            f"{econ.margin_pct*100:>7.1f}% "
            f"${_usd(econ.first_order_cash_net_of_igst_usd):>9}  "
            f"{'yes' if works else 'no'}"
        )
    lines.append("")
    if break_even is not None:
        lines.append(f"    the smallest order that works is {break_even} units")
    else:
        lines.append(
            f"    no order size works: even at 5,000 units the margin does not "
            f"reach {min_margin_pct*100:.0f}%"
        )
    if price_needed == float("inf"):
        lines.append(
            "    and no selling price makes it work -- the goods cost more "
            "landed than this product sells for in India"
        )
    else:
        lines.append(
            f"    and it needs to sell for ${_usd(price_needed)} to clear "
            f"{min_margin_pct*100:.0f}%, which is INR {price_needed*83:,.0f}"
        )
    lines.append("")
    return "\n".join(lines)


def render_summary(rows: list[tuple[str, UnitEconomics, Verdict]]) -> str:
    lines: list[str] = []
    lines.append("WHAT THE OPTIONS LOOK LIKE")
    lines.append(f"  {'product':<34} {'landed':>8} {'profit':>8} "
                 f"{'margin':>8} {'cash':>9}  verdict")
    for name, economics, verdict in rows:
        lines.append(
            f"  {name:<34} ${_usd(economics.landed_cost_usd):>7} "
            f"${_usd(economics.profit_per_unit_usd):>7} "
            f"{economics.margin_pct*100:>7.1f}% "
            f"${_usd(economics.first_order_cash_net_of_igst_usd):>8}  "
            f"{verdict.label}"
        )
    return "\n".join(lines)


def render_leak_check(plan: SourcingPlan, economics: UnitEconomics) -> str:
    """Render the check that the two big ways to get this wrong are not
    being got wrong.

    This is a self-check on the model, printed so the reader can see
    the arithmetic rather than trust it.
    """
    offer = plan.offer
    actual_kg = offer.unit_weight_kg * plan.quantity
    volumetric_kg = volume_weight_kg(
        offer.length_cm, offer.width_cm, offer.height_cm, plan.quantity
    )
    lines: list[str] = []
    lines.append("  THE TWO THINGS THAT ARE EASY TO GET WRONG")
    lines.append(f"    actual weight      {actual_kg:,.3f} kg")
    lines.append(f"    volumetric weight  {volumetric_kg:,.3f} kg")
    lines.append(f"    charged on         {economics.chargeable_weight_kg:,.3f} kg "
                 f"(the greater of the two)")
    if volumetric_kg > actual_kg:
        lines.append(f"    this shipment is {volumetric_kg/actual_kg:.1f}x its own weight "
                     f"-- the box is the cost, not the goods")
    else:
        lines.append("    the goods outweigh the boxes, so the shipment is billed "
                     "on what is inside them")
    if plan.gst_registered:
        lines.append("    igst                 counted as a cost? no -- it is creditable "
                     "against output gst, so it is kept out of the landed cost")
    else:
        lines.append("    igst                 counted as a cost? yes -- this importer "
                     "cannot claim it back, so it stays in the landed cost")
    return "\n".join(lines)
