"""The arithmetic: what an order really costs, and what it earns.

Everything here is derived from the inputs in ``model.py``. Nothing
here reads the clock, and nothing here guesses a price.

The chain is:

    chargeable weight  ->  freight  ->  CIF  ->  duty  ->  landed cost
    landed cost + platform fee  ->  profit

and then the question of whether the profit is worth the cash.
"""

from __future__ import annotations

from .model import (
    DutyLine,
    DutyStatus,
    FreightLane,
    FreightMode,
    SourcingPlan,
    SupplierTier,
    UnitEconomics,
    Verdict,
)

#: The divisor for volumetric weight: cubic centimetres divided by
#: this gives the chargeable kilograms. It is 6000 for air freight
#: (the standard air-freight divisor) and, coincidentally, the same
#: number is used by many forwarders for road and sea.
VOLUMETRIC_DIVISOR = 6000.0

#: Cubic metres in one cubic centimetre-to-kilogram conversion.
CBM_PER_CBM = 1.0


def volume_weight_kg(
    length_cm: float, width_cm: float, height_cm: float, units: int
) -> float:
    """The volumetric weight of a shipment, in kilograms.

    The volume in cubic centimetres divided by the divisor. This is
    what the carrier measures the space against, and it is kept apart
    from the actual weight so that the report can show both without
    doing the arithmetic itself.
    """
    volume_cm3 = length_cm * width_cm * height_cm * units
    return volume_cm3 / VOLUMETRIC_DIVISOR


def chargeable_weight_kg(
    unit_weight_kg: float,
    length_cm: float,
    width_cm: float,
    height_cm: float,
    units: int,
) -> float:
    """The weight a shipment is charged on.

    Air freight is charged on the *greater* of the actual weight and
    the volumetric weight. The volumetric weight is the volume of the
    package in cubic centimetres divided by the divisor.

    This is the single most consequential number in the whole tool.
    A 50-gram thing in a 20 x 15 x 10 cm box measures half a kilogram
    of volumetric weight against 50 grams of actual weight, so the
    shipment is charged on ten times what it weighs. A model that
    charges on the actual weight is off by ten times, and it is off in
    the direction that makes a bad product look good.
    """
    if units <= 0:
        raise ValueError("a shipment of nothing is not a shipment")
    actual = unit_weight_kg * units
    volumetric = volume_weight_kg(length_cm, width_cm, height_cm, units)
    return max(actual, volumetric)


def shipment_cbm(
    length_cm: float,
    width_cm: float,
    height_cm: float,
    units: int,
) -> float:
    """The volume of a shipment in cubic metres.

    Sea LCL is priced per cubic metre, so this is what the shipment
    is billed on.
    """
    return (length_cm * width_cm * height_cm * units) / 1_000_000.0


def freight_for_air(lane: FreightLane, chargeable_kg: float) -> float:
    """The freight bill for an air shipment.

    The chargeable weight is floored at the lane's minimum, because a
    carrier will not bill a shipment below it.
    """
    billable = max(chargeable_kg, lane.min_chargeable_kg)
    return round(billable * lane.rate_usd, 2)


def freight_for_sea(lane: FreightLane, cbm: float, units: int) -> float:
    """The freight bill for a sea LCL shipment.

    Two things a sea quote has and an air quote does not: the volume
    charge, and the fixed charges that a shipment incurs whatever its
    size. A first order of 100 units does not fill a container and
    cannot pay for a clearance agent, so the fixed charges have to be
    in the number.
    """
    volume_charge = cbm * lane.rate_usd
    return round(volume_charge + lane.fixed_shipment_usd, 2)


def freight_for(lane: FreightLane, plan: SourcingPlan, units: int) -> tuple[float, float]:
    """The freight bill for a plan, and the chargeable weight.

    Returns ``(freight_usd, chargeable_weight_kg)``. The chargeable
    weight is reported for both modes so the reader can see how much
    of the bill is volume rather than weight.
    """
    offer = plan.offer
    if lane.mode is FreightMode.AIR:
        chargeable = chargeable_weight_kg(
            offer.unit_weight_kg,
            offer.length_cm,
            offer.width_cm,
            offer.height_cm,
            units,
        )
        return freight_for_air(lane, chargeable), chargeable
    cbm = shipment_cbm(
        offer.length_cm, offer.width_cm, offer.height_cm, units
    )
    chargeable = chargeable_weight_kg(
        offer.unit_weight_kg,
        offer.length_cm,
        offer.width_cm,
        offer.height_cm,
        units,
    )
    return freight_for_sea(lane, cbm, units), chargeable


def cif_usd(plan: SourcingPlan, freight_usd: float) -> float:
    """The CIF value: goods plus freight, before duty.

    Duty is charged on this, not on the landed cost. Charging duty on
    the landed cost is charging duty on duty.
    """
    tier = plan.offer.tier_for(plan.quantity)
    goods = tier.unit_usd * plan.quantity
    return round(goods + freight_usd, 2)


def assess(plan: SourcingPlan) -> UnitEconomics:
    """Work out what a plan costs and what it earns.

    The order of operations matters and is the whole point of this
    module:

    1. freight is charged on chargeable weight;
    2. duty is charged on the CIF value, and the SWS is a share of
       the BCD rather than of the CIF;
    3. IGST is computed but kept *out* of the landed cost, because a
       registered importer claims it back;
    4. the platform fee is taken off the selling price, because it is
       a cost of selling and not a cost of buying.
    """
    units = plan.quantity
    tier = plan.offer.tier_for(units)
    unit_price = tier.unit_cost_for(units)

    freight, chargeable = freight_for(plan.lane, plan, units)
    freight_per_unit = freight / units

    cif = cif_usd(plan, freight)
    duty_total = plan.duty.duty_on(cif)
    duty_per_unit = duty_total / units
    igst_total = plan.duty.igst_on(cif)
    igst_per_unit = igst_total / units

    # The landed cost is the permanent cost: price, freight and duty.
    # IGST is a creditable tax -- it is cash flow, not cost -- so it
    # is not in here. It is reported separately, and it is added back
    # for an importer who cannot claim it.
    landed = unit_price + freight_per_unit + duty_per_unit
    landed_with_igst = landed + (igst_per_unit if not plan.gst_registered else 0.0)

    fee = plan.selling.fee_usd
    net_revenue = plan.selling.net_to_seller_usd
    profit = net_revenue - landed
    margin = profit / plan.selling.price_usd if plan.selling.price_usd else 0.0

    goods_cash = tier.unit_usd * units
    # What leaves the bank account: the goods, the freight, the duty,
    # the IGST, and the platform fee's first half-collection at
    # settlement. The IGST is creditable, so the cash *after* the
    # refund is the number that decides whether the seller can fund
    # the order.
    cash = goods_cash + freight + duty_total + igst_total
    cash_net = cash - igst_total

    return UnitEconomics(
        unit_price_usd=round(unit_price, 4),
        freight_per_unit_usd=round(freight_per_unit, 4),
        total_freight_usd=round(freight, 2),
        duty_per_unit_usd=round(duty_per_unit, 4),
        igst_per_unit_usd=round(igst_per_unit, 4),
        platform_fee_usd=round(fee, 4),
        landed_cost_usd=round(landed, 4),
        landed_cost_with_igst_usd=round(landed_with_igst, 4),
        chargeable_weight_kg=round(chargeable, 4),
        selling_price_usd=round(plan.selling.price_usd, 4),
        net_revenue_usd=round(net_revenue, 4),
        profit_per_unit_usd=round(profit, 4),
        margin_pct=round(margin, 4),
        first_order_cash_usd=round(cash, 2),
        first_order_cash_net_of_igst_usd=round(cash_net, 2),
    )


def cheapest_way_in(
    plan: SourcingPlan, lanes: tuple[FreightLane, ...]
) -> tuple[FreightLane, UnitEconomics]:
    """The cheapest way of bringing this order in, and its numbers.

    The comparison is on the *per-unit* cost, because that is what
    scales with the order. A sea shipment's fixed charges are spread
    across the units in the shipment, so a small order pays more per
    unit for sea even where sea's headline rate is lower.
    """
    best_lane = None
    best = None
    for lane in lanes:
        economics = assess(plan if plan.lane is lane else _with_lane(plan, lane))
        if best is None or economics.landed_cost_usd < best.landed_cost_usd:
            best_lane = lane
            best = economics
    assert best_lane is not None and best is not None
    return best_lane, best


def _with_lane(plan: SourcingPlan, lane: FreightLane) -> SourcingPlan:
    """The same plan on a different freight lane."""
    from dataclasses import replace

    return replace(plan, lane=lane)


def _with_duty_rate(plan: SourcingPlan, bcd_pct: float) -> SourcingPlan:
    """The same plan with the duty line's basic rate changed.

    Used to price a plan at each end of a contested rate, so the tool
    can say whether the uncertainty actually matters.
    """
    from dataclasses import replace

    duty = plan.duty
    other = DutyLine(
        hs_code=duty.hs_code,
        description=duty.description,
        bcd_pct=bcd_pct,
        sws_pct_of_bcd=duty.sws_pct_of_bcd,
        aidc_pct=duty.aidc_pct,
        igst_pct=duty.igst_pct,
        status=duty.status,
        contested_bcd_pct=duty.contested_bcd_pct,
        source=duty.source,
    )
    return replace(plan, duty=other)


def verdict_for(
    economics: UnitEconomics,
    plan: SourcingPlan,
    min_margin_pct: float = 0.25,
    max_cash_usd: float = 5000.0,
) -> Verdict:
    """Whether to place the order.

    Three tests, and the verdict says which ones failed:

    - the margin has to clear the bar;
    - the cash has to clear the ceiling;
    - the duty rate has to be settled. A contested duty rate is not a
      small problem: if the BCD is 20% or nil, that is five points of
      landed cost on every unit, and a product that only works at the
      bottom of that range is not a product.
    """
    blockers: list[str] = []

    if economics.margin_pct < min_margin_pct:
        blockers.append(
            f"margin {economics.margin_pct*100:.1f}% is under the "
            f"{min_margin_pct*100:.0f}% bar"
        )
    if economics.first_order_cash_net_of_igst_usd > max_cash_usd:
        blockers.append(
            f"the order needs ${economics.first_order_cash_net_of_igst_usd:,.0f} "
            f"of cash, over the ${max_cash_usd:,.0f} ceiling"
        )
    if plan.duty.status is DutyStatus.CONTESTED:
        low_rate, high_rate = sorted((plan.duty.bcd_pct, plan.duty.contested_bcd_pct or 0.0))
        # The contested rate is only a blocker if the margin actually
        # depends on which end of it turns out to be right. If the
        # order clears the bar at *both* rates, then the uncertainty
        # is not costing the order anything, and saying "do not order
        # it -- the duty rate is contested" would be the tool refusing
        # a decision it can actually make.
        #
        # The landed cost has to be recomputed at each rate, not
        # adjusted for the difference: the economics already carry the
        # duty at one rate, and adding the spread on top of that
        # charges the difference twice.
        worst_margin = None
        for rate in (low_rate, high_rate):
            at_rate = assess(_with_duty_rate(plan, rate))
            worst_margin = (
                at_rate.margin_pct if worst_margin is None
                else min(worst_margin, at_rate.margin_pct)
            )
        # When the margin has already failed outright, the contested
        # rate is not the reason -- saying "and the margin only
        # reaches -118.8% at the worse of the two" just says the same
        # thing twice. It is only worth reporting when the margin is
        # the thing that turns on the rate.
        if (
            worst_margin is not None
            and worst_margin < min_margin_pct
            and economics.margin_pct >= min_margin_pct
        ):
            blockers.append(
                f"the duty rate is contested ({low_rate*100:.0f}% or "
                f"{high_rate*100:.0f}% BCD) and the margin only reaches "
                f"{worst_margin*100:.1f}% at the worse of the two"
            )
    if plan.duty.status is DutyStatus.UNKNOWN:
        blockers.append("the duty rate is not established, so the margin is not known")

    if not blockers:
        return Verdict(
            go=True,
            label="order it",
            reason=(
                f"${economics.profit_per_unit_usd:.2f} a unit at "
                f"{economics.margin_pct*100:.1f}% for "
                f"${economics.first_order_cash_net_of_igst_usd:,.0f} of cash"
            ),
        )
    return Verdict(
        go=False,
        label="do not order it",
        reason=blockers[0],
        blockers=tuple(blockers),
    )


def duty_range(plan: SourcingPlan, cif: float) -> tuple[float, float]:
    """The low and high end of the duty on a CIF value.

    When the rate is contested, the low end is the duty at the lower
    rate and the high end is the duty at the higher one. The width of
    that range is the risk.

    The two ends are ordered by the rate, not by which one happens to
    be stored first, so a duty line whose ``bcd_pct`` is the lower of
    the two still reports a range that runs from low to high.
    """
    duty = plan.duty
    if duty.status is DutyStatus.CONTESTED and duty.contested_bcd_pct is not None:
        low_rate, high_rate = sorted((duty.bcd_pct, duty.contested_bcd_pct))

        def _duty_at(rate: float) -> float:
            line = DutyLine(
                hs_code=duty.hs_code,
                description=duty.description,
                bcd_pct=rate,
                sws_pct_of_bcd=duty.sws_pct_of_bcd,
                aidc_pct=duty.aidc_pct,
                igst_pct=duty.igst_pct,
                status=duty.status,
                source=duty.source,
            )
            return line.duty_on(cif)

        return _duty_at(low_rate), _duty_at(high_rate)
    return duty.duty_on(cif), duty.duty_on(cif)


def tier_summary(plan: SourcingPlan) -> list[tuple[str, int, float]]:
    """The supplier's price ladder, for the reader.

    One row per break: the tier's name, the minimum quantity, and the
    unit price.
    """
    order = {SupplierTier.MOQ: 0, SupplierTier.STANDARD: 1, SupplierTier.BULK: 2}
    rows = sorted(plan.offer.tiers, key=lambda t: (order[t.tier], t.min_qty))
    return [(t.tier.value, t.min_qty, t.unit_usd) for t in rows]


def quantity_sweep(
    plan: SourcingPlan,
    quantities: tuple[int, ...] = (100, 200, 500, 1000, 2000, 5000),
) -> list[tuple[int, UnitEconomics]]:
    """What the plan looks like at each order quantity.

    A first order is not one number -- it is a question of how much to
    put in. The answer is not linear, because freight per unit falls
    as the shipment gets heavier while the supplier's unit price falls
    as the order gets bigger, so there is a volume at which the
    product turns from a loss into a margin, and a reader who only
    sees the 100-unit case cannot find it.

    Quantities below the supplier's minimum are skipped rather than
    priced, because they cannot be ordered.
    """
    from dataclasses import replace

    out: list[tuple[int, UnitEconomics]] = []
    for qty in quantities:
        if qty < plan.offer.moq:
            continue
        economics = assess(replace(plan, quantity=qty))
        out.append((qty, economics))
    return out


def break_even_quantity(
    plan: SourcingPlan,
    min_margin_pct: float = 0.25,
    max_cash_usd: float = 5000.0,
    ceiling: int = 100_000,
) -> int | None:
    """The smallest order that clears the margin bar and the cash
    ceiling, or ``None`` if no order size does.

    The search doubles, because the quantity that works is usually not
    a round number and the reader wants the *smallest* order that
    works, not a tidy one.
    """
    from dataclasses import replace

    def _works(qty: int) -> bool:
        if qty < plan.offer.moq:
            return False
        economics = assess(replace(plan, quantity=qty))
        if economics.margin_pct < min_margin_pct:
            return False
        return economics.first_order_cash_net_of_igst_usd <= max_cash_usd

    if not _works(plan.offer.moq):
        # Maybe it works at a larger size. Walk up by doubling.
        qty = plan.offer.moq
        while qty <= ceiling:
            if _works(qty):
                break
            qty *= 2
        else:
            return None
    else:
        qty = plan.offer.moq

    # Narrow down to the smallest working quantity.
    step = max(1, qty // 2)
    while step >= 1:
        candidate = qty - step
        if candidate >= plan.offer.moq and _works(candidate):
            qty = candidate
        else:
            step //= 2
    return qty


def price_needed_for_margin(
    plan: SourcingPlan, min_margin_pct: float = 0.25
) -> float:
    """The selling price a unit needs, in USD, to clear a margin bar.

    This is the number that answers "can this work at all". If the
    price needed is above what the product actually sells for in
    India, then no order size and no negotiation with the supplier
    makes it work -- and the tool should say so rather than leaving
    the reader to work it out.
    """
    from dataclasses import replace

    qty = break_even_quantity(
        plan, min_margin_pct=min_margin_pct, max_cash_usd=float("inf")
    )
    if qty is None:
        return float("inf")
    economics = assess(replace(plan, quantity=qty))
    if economics.margin_pct >= min_margin_pct:
        return economics.selling_price_usd
    # The break-even quantity did not reach the bar, so compute the
    # price directly: net revenue must cover the landed cost and the
    # platform fee, and the platform fee is a share of the price.
    fee_rate = plan.selling.platform_fee_pct
    needed_net = economics.landed_cost_usd
    return needed_net / (1.0 - fee_rate) / (1.0 - min_margin_pct)
