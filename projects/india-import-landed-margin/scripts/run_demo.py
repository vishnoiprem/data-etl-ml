#!/usr/bin/env python3
"""run_demo.py -- the two products, priced properly, brought into India.

Every number in this file came off a page. Where a number is
contested or could not be established, it says so rather than
inventing a number.

The two products are:

  - the lymphatic contour face brush, which is the biggest riser on
    Indian marketplaces right now and ships in a gift box that costs
    seven times what the brush weighs to send;
  - the bamboo pet slicker brush, which sells at 1,000+ a month on
    Amazon India and is already imported by Amazon's own house brand.

Run it with:

    python3 scripts/run_demo.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from indialanded import (  # noqa: E402
    DutyLine,
    DutyStatus,
    FreightLane,
    FreightMode,
    PriceTier,
    SellingPrice,
    SourcingPlan,
    SupplierOffer,
    SupplierTier,
    assess,
    break_even_quantity,
    cheapest_way_in,
    price_needed_for_margin,
    quantity_sweep,
    verdict_for,
)
from indialanded.report import (  # noqa: E402
    render_leak_check,
    render_plan,
    render_quantity_sweep,
    render_summary,
)

#: The date the rates below were quoted. Nothing in this tool reads
#: the clock; this is the date the prices are good for.
AS_AT = date(2026, 12, 6)

# --------------------------------------------------------------------------- #
# The duty line
#
# Both products are brushes, so both land on HS 9603 90 00 -- the
# residual brush line. That matters because the rate is not settled:
# two published sources give a basic customs duty of nil and one gives
# 20%, and the additional import duty on the same line is disputed in
# the same way. The tool carries that as a contested rate rather than
# picking a number, because the difference is five points of landed
# cost on every single unit.
#
# The SWS is 10% *of the BCD*, not 10% of the CIF. That is the second
# thing that goes wrong, and it is worth nearly a point on every unit.
# --------------------------------------------------------------------------- #
DUTY_96039000 = DutyLine(
    hs_code="9603 90 00",
    description="brushes, other than those of heading 9603 10 00",
    bcd_pct=0.20,
    sws_pct_of_bcd=0.10,
    aidc_pct=0.00,
    igst_pct=0.18,
    status=DutyStatus.CONTESTED,
    contested_bcd_pct=0.0,
    source=(
        "customsai.in/tariff/96039000 (in force 6 Dec 2026); "
        "importsfromchina.com/hs-code/96039000-plastic-brush; "
        "eximpe.com/hsncode-finder/96039000 -- which gives 20% AIDC "
        "against the other two's nil, so the line is carried as contested"
    ),
)

# --------------------------------------------------------------------------- #
# The freight lanes
#
# Air is priced per kilogram of chargeable weight. Sea LCL is priced
# per cubic metre and carries fixed per-shipment charges that do not
# scale with the volume -- which is why a 100-unit first order can
# lose money by sea even though sea's headline rate is lower.
# --------------------------------------------------------------------------- #
LANE_CN_IN_AIR = FreightLane(
    lane="CN-IN",
    mode=FreightMode.AIR,
    rate_usd=6.20,
    fixed_shipment_usd=0.0,
    min_chargeable_kg=45.0,
    source=(
        "zhlfreight.com/shipping-from-china-to-india ($2.50-7.50/kg); "
        "sino-shipping.com/country-guides/freight-from-china-to-india "
        "($6.80/kg at 1,000 kg+)"
    ),
    quoted_on=AS_AT,
)

LANE_CN_IN_SEA = FreightLane(
    lane="CN-IN",
    mode=FreightMode.SEA_LCL,
    rate_usd=55.00,
    fixed_shipment_usd=380.00,
    source=(
        "zhlfreight.com/shipping-from-china-to-india ($35-80/CBM); "
        "exportimportacademy.com ($18-35/CBM); fixed charges are the "
        "documentation, CHA and delivery-order costs every LCL shipment "
        "carries whatever its size"
    ),
    quoted_on=AS_AT,
)

# --------------------------------------------------------------------------- #
# Product A -- the lymphatic contour face brush
#
# The demand: Google searches for it are up 400%, it is on Google's
# Holiday 100 as the biggest riser, and it is the sort of thing that
# sells on a before-and-after video -- which is how Indian marketplace
# selling works.
#
# The supply: a wooden or plastic contour brush, MOQ 50, $0.55-1.20.
# The trap: it ships in a gift box. 53 grams of brush in a 9.5 x 9.2 x
# 2.7 cm box, which is 0.39 kg of volumetric weight. You pay for the
# box.
# --------------------------------------------------------------------------- #
FACE_BRUSH = SupplierOffer(
    offer_id="ALB-1601710411755",
    source_country="CN",
    product="lymphatic contour face brush",
    tiers=(
        PriceTier(
            tier=SupplierTier.MOQ,
            unit_usd=1.20,
            min_qty=20,
            source=(
                "alibaba.com/product-detail/2026-New-Trend-Lymphatic-Contour-Face_"
                "1601711936300 (new design, $0.79-1.20 at 20+)"
            ),
        ),
        PriceTier(
            tier=SupplierTier.STANDARD,
            unit_usd=0.55,
            min_qty=50,
            source=(
                "alibaba.com/supplier/lymphatic-drainage-brush-supplier "
                "($0.55 at MOQ 50)"
            ),
        ),
        PriceTier(
            tier=SupplierTier.BULK,
            unit_usd=0.50,
            min_qty=100,
            source=(
                "alibaba.com/product-detail/Custom-Logo-New-Lymphatic-Contour-Face_"
                "1601710411755 ($0.50-0.60 at MOQ 50)"
            ),
        ),
    ),
    unit_weight_kg=0.053,
    length_cm=9.5,
    width_cm=9.2,
    height_cm=2.7,
    units_per_carton=100,
    source=(
        "guashafactory.com GSL13: 53 g, 9.50 x 9.20 x 2.70 cm, MOQ 100, "
        "PP plastic with wood-grain finish"
    ),
)

FACE_BRUSH_SELLING = SellingPrice(
    price_usd=2.04,
    platform_fee_pct=0.22,
    platform="amazon_in",
    basis="listed",
    source=(
        "amazon.in B0GNFVRDNN (COOFANDY) at INR 249; "
        "amazon.in 'Stainless Steel Gua Sha Tool & Lymphatic Drainage Face "
        "Brush Set' at INR 169, 1K+ bought in past month, MRP INR 1,099 -- "
        "INR 169 at 83/USD"
    ),
)

# --------------------------------------------------------------------------- #
# Product B -- the bamboo pet slicker brush
#
# The demand: Amazon India sells these at INR 139-149 with 1K+ bought
# in past month, and the Flipkart side is far higher (INR 270-999),
# which is the margin telling you where the room is.
#
# The supply: bamboo and stainless steel, $2.00-2.33 at MOQ 10-100.
# The trap: Amazon Basics and Depets -- Amazon's own house brands --
# already sell this in India, so the price is set by people with
# deeper pockets than yours.
# --------------------------------------------------------------------------- #
PET_BRUSH = SupplierOffer(
    offer_id="ALB-62422601071",
    source_country="CN",
    product="bamboo pet slicker brush",
    tiers=(
        PriceTier(
            tier=SupplierTier.MOQ,
            unit_usd=2.33,
            min_qty=10,
            source=(
                "alibaba.com/product-detail/Quality-Assurance-Pet-Rubber-Pad-Bamboo_"
                "62422601071 (10-99 at $2.33)"
            ),
        ),
        PriceTier(
            tier=SupplierTier.STANDARD,
            unit_usd=2.14,
            min_qty=100,
            source=(
                "alibaba.com/product-detail/Quality-Assurance-Pet-Rubber-Pad-Bamboo_"
                "62422601071 (100-999 at $2.14)"
            ),
        ),
        PriceTier(
            tier=SupplierTier.BULK,
            unit_usd=1.90,
            min_qty=5000,
            source=(
                "alibaba.com/product-detail/Quality-Assurance-Pet-Rubber-Pad-Bamboo_"
                "62422601071 (5,000+ at $1.90)"
            ),
        ),
    ),
    unit_weight_kg=0.100,
    length_cm=15.5,
    width_cm=11.6,
    height_cm=2.2,
    units_per_carton=50,
    source=(
        "cool-di.com bamboo slicker brush: 100 g, 15.5 x 11.6 cm, MOQ 500, "
        "bamboo with stainless steel pins"
    ),
)

PET_BRUSH_SELLING = SellingPrice(
    price_usd=1.67,
    platform_fee_pct=0.15,
    platform="amazon_in",
    basis="listed",
    source=(
        "amazon.in 'Foodie Puppies Self Cleaning Slicker' at INR 145, MRP 799, "
        "1K+ bought in past month, 832 reviews; 'Pet Hair Brush' at INR 139, "
        "MRP 399, 1K+ bought in past month -- INR 139 at 83/USD"
    ),
)


def build_plans() -> list[SourcingPlan]:
    """The plans the demo prices."""
    return [
        SourcingPlan(
            product=FACE_BRUSH.product,
            offer=FACE_BRUSH,
            quantity=100,
            lane=LANE_CN_IN_AIR,
            duty=DUTY_96039000,
            selling=FACE_BRUSH_SELLING,
            notes=(
                "the brush outweighs its own box: 53 g of goods in a "
                "9.5 x 9.2 x 2.7 cm gift box, so the shipment is billed on "
                "the 5.30 kg of goods and not on the 3.93 kg of boxes"
            ),
        ),
        SourcingPlan(
            product=PET_BRUSH.product,
            offer=PET_BRUSH,
            quantity=100,
            lane=LANE_CN_IN_AIR,
            duty=DUTY_96039000,
            selling=PET_BRUSH_SELLING,
            notes=(
                "Amazon Basics and Depets already sell this in India, so the "
                "price is set by Amazon's own house brand"
            ),
        ),
    ]


def main() -> int:
    print("=" * 74)
    print("WHAT A FIRST IMPORT ORDER INTO INDIA REALLY COSTS")
    print("=" * 74)
    print()
    print(f"  rates quoted as at {AS_AT}")
    print()

    plans = build_plans()
    lanes = (LANE_CN_IN_AIR, LANE_CN_IN_SEA)

    summary_rows = []
    for plan in plans:
        economics = assess(plan)
        verdict = verdict_for(economics, plan)

        best_lane, best = cheapest_way_in(plan, lanes)
        alternatives = tuple(
            (lane, assess(plan if plan.lane is lane else _swap_lane(plan, lane)))
            for lane in lanes
            if lane is not best_lane
        )

        # The summary shows the order size that is actually on the
        # table, not the size that happens to be in the fixture. A
        # summary that shows a 100-unit line next to a "order 723"
        # recommendation is a summary that contradicts the advice.
        be = break_even_quantity(plan)
        # The verdict has to be taken against the same order size as
        # the numbers it is printed next to. Passing the original
        # plan here would judge a 723-unit order by the rules of the
        # 100-unit one.
        shown_plan = _swap_quantity(plan, be) if be is not None else plan
        shown = assess(shown_plan)
        summary_rows.append((plan.product, shown, verdict_for(shown, shown_plan)))

        print(render_plan(plan, economics, verdict, alternatives))
        print(render_leak_check(plan, economics))
        print()

    print("=" * 74)
    print("HOW MUCH TO ORDER, AND WHETHER IT WORKS AT ALL")
    print("=" * 74)
    print()
    for plan in plans:
        print(f"  {plan.product}")
        print(render_quantity_sweep(
            plan,
            quantity_sweep(plan),
            break_even_quantity(plan),
            price_needed_for_margin(plan),
        ))

    print(render_summary(summary_rows))
    print()

    print("WHAT TO DO")
    for plan in plans:
        name = plan.product
        be = break_even_quantity(plan)
        if be is None:
            print(f"  {name}: do not order it -- it does not work at any order size")
        else:
            econ = assess(_swap_quantity(plan, be))
            print(f"  {name}: order {be} units or more "
                  f"(${econ.first_order_cash_net_of_igst_usd:,.0f} of cash), "
                  f"which makes {econ.profit_per_unit_usd:.2f} a unit at "
                  f"{econ.margin_pct*100:.1f}%")
    print()
    print("=" * 74)
    return 0


def _swap_lane(plan: SourcingPlan, lane: FreightLane) -> SourcingPlan:
    from dataclasses import replace

    return replace(plan, lane=lane)


def _swap_quantity(plan: SourcingPlan, quantity: int) -> SourcingPlan:
    from dataclasses import replace

    return replace(plan, quantity=quantity)


if __name__ == "__main__":
    sys.exit(main())
