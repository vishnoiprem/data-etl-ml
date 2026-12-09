"""Final landed-cost + margin model with order-size sensitivity.

Freight: sea LCL $55/CBM + $30 fixed per shipment (brief's assumption).
  Public 2026 China->India LCL quotes span ~$40-180/CBM, so $55 is mid-range.
Volumetric divisor 6000; chargeable = max(actual_kg, L*W*H/6000).
BCD on CIF; SWS = 10% of BCD. IGST 18% creditable (not a cost).
FX: INR/USD = 84.

Amazon.in fees (LIVE, verified 2026-12-09 from monkilla + leviathansellers):
  referral 0% <= Rs 1,000 (Home-Other / Arts&Crafts), 18% above
  closing FBA/FC: Rs 0-300 -> AC 21 / BD 14 / STD 27
                   Rs 301-500 -> AC 19 / BD 15 / STD 23
                   Rs 501-1000 -> 30
  FBA weight handling first 500g: local 42 / regional 42 / national 69
  pick-and-pack: Rs 17
  Easy Ship weight handling first 500g: Rs 55
"""
import json

FX = 84.0
SEA_PER_CBM = 55.0
SEA_FIXED = 30.0
DIVISOR = 6000.0
PICK_PACK = 17.0
FBA_WH = {"local": 42.0, "regional": 42.0, "national": 69.0}
ES_WH = 55.0


def closing(price, group="AC"):
    if price <= 300:
        return {"AC": 21.0, "BD": 14.0, "STD": 27.0}[group]
    if price <= 500:
        return {"AC": 19.0, "BD": 15.0, "STD": 23.0}[group]
    return 30.0


def landed(unit_usd, unit_kg, dims_cm, bcd_pct, units_in_shipment,
           supplier_moq_units=None, moq_note=""):
    """units_in_shipment: how many retail units the shipment carries.
    dims_cm: (L,W,H) of ONE unit's retail box.
    supplier_moq_units: if the supplier's MOQ forces a bigger first buy, the
    shipped quantity is what we actually pay fixed freight over."""
    shipped = units_in_shipment
    L, W, H = dims_cm
    vol_m3 = (L * W * H) / 1_000_000.0
    volumetric_kg = (L * W * H) / DIVISOR
    chargeable_kg = max(unit_kg, volumetric_kg)

    total_cbm = shipped * vol_m3
    freight_usd = total_cbm * SEA_PER_CBM + SEA_FIXED
    per_unit_freight = freight_usd / shipped
    cif_usd = unit_usd + per_unit_freight
    cif_inr = cif_usd * FX
    bcd = cif_inr * bcd_pct / 100.0
    sws = bcd * 0.10
    return {
        "units_in_shipment": shipped,
        "total_cbm": round(total_cbm, 3),
        "volumetric_kg": round(volumetric_kg, 4),
        "actual_kg": unit_kg,
        "chargeable_kg": round(chargeable_kg, 4),
        "freight_usd_total": round(freight_usd, 2),
        "freight_usd_per_unit": round(per_unit_freight, 4),
        "cif_usd": round(cif_usd, 4),
        "cif_inr": round(cif_inr, 2),
        "bcd_pct": bcd_pct,
        "bcd_inr": round(bcd, 2),
        "sws_inr": round(sws, 2),
        "duty_inr": round(bcd + sws, 2),
        "landed_inr": round(cif_inr + bcd + sws, 2),
        "moq_note": moq_note,
    }


def fees(price, mode="FBA", group="AC", wh="regional"):
    f = {"referral": 0.0 if price <= 1000 else round(price * 0.18, 2),
         "closing": closing(price, group)}
    if mode == "FBA":
        f["weight_handling"] = FBA_WH[wh]
        f["pick_pack"] = PICK_PACK
    else:
        f["weight_handling"] = ES_WH
        f["pick_pack"] = 0.0
    f["total"] = round(sum(f.values()), 2)
    return f


def margin(price, landed_inr, mode="FBA", group="AC", wh="regional"):
    f = fees(price, mode, group, wh)
    profit = price - landed_inr - f["total"]
    return {"price": price, "landed_inr": landed_inr, "fees": f,
            "profit": round(profit, 2),
            "margin_pct": round(profit / price * 100, 2) if price else 0}


def show(name, L, prices, mode="FBA", wh="regional"):
    print(f"\n--- {name}")
    print(f"    landed Rs{L['landed_inr']:.2f}  (CIF Rs{L['cif_inr']:.2f} + duty Rs{L['duty_inr']:.2f})  "
          f"freight ${L['freight_usd_per_unit']:.3f}/u  chargeable {L['chargeable_kg']:.2f}kg  "
          f"ship {L['units_in_shipment']}u / {L['total_cbm']:.2f} CBM")
    for p in prices:
        m = margin(p, L["landed_inr"], mode, wh=wh)
        ok = "OK " if (m["margin_pct"] >= 40 and m["profit"] >= 80) else "   "
        print(f"    {ok}Rs{p:>4} | profit Rs{m['profit']:>7.2f} | {m['margin_pct']:>6}% | "
              f"fees Rs{m['fees']['total']:.0f} (ref {m['fees']['referral']:.0f} close {m['fees']['closing']:.0f} "
              f"wh {m['fees']['weight_handling']:.0f} pp {m['fees']['pick_pack']:.0f})")


if __name__ == "__main__":
    # ---- Candidate 1: Artificial marigold garland, pack of 10, 54 in
    # supplier $1.42-1.62 MOQ 500 (Dead String / bulk showroom listing)
    # retail box from live Amazon listing B0CJFVSVLN: 10D x 8W x 5H cm, 480 g
    for n_units, moq in [(1000, "MOQ 500 met"), (500, "MOQ 500 exact")]:
        L1 = landed(unit_usd=1.50, unit_kg=0.48, dims_cm=(10, 8, 5),
                    bcd_pct=20, units_in_shipment=n_units, moq_note=moq)
        show(f"C1 artificial marigold garland pack-of-10 @ ${L1['freight_usd_per_unit']:.2f} freight ({moq})",
             L1, [199, 249, 279, 339, 399, 559], wh="regional")

    # ---- Candidate 1b: premium 65-inch pack of 5 (Rajasthan Kraft, Rs559 live)
    L1b = landed(unit_usd=3.20, unit_kg=0.60, dims_cm=(30, 20, 8),
                 bcd_pct=20, units_in_shipment=500)
    show("C1b premium 65in marigold garland pack-of-5 (retail Rs559)",
         L1b, [399, 459, 559, 699], wh="regional")

    # ---- Candidate 2: cushion cover set of 5
    L2 = landed(unit_usd=2.60, unit_kg=0.45, dims_cm=(30, 22, 6),
                bcd_pct=20, units_in_shipment=1000)
    show("C2 cushion cover set of 5 (Home-Other 18% ref above 1000)",
         L2, [249, 269, 349, 456], wh="regional")

    # ---- Candidate 3: vanity/travel organiser HS 9605
    L3 = landed(unit_usd=3.50, unit_kg=0.35, dims_cm=(25, 18, 10),
                bcd_pct=10, units_in_shipment=1000)
    show("C3 vanity case / travel organiser HS 9605 (BCD 10%)",
         L3, [399, 499, 599, 799], wh="regional")

    # ---- Candidate 4: artificial plant HS 6702 but potted (amazon basics owns)
    L4 = landed(unit_usd=1.80, unit_kg=0.55, dims_cm=(20, 20, 30),
                bcd_pct=20, units_in_shipment=1000)
    show("C4 artificial potted plant (amazon basics owns this)",
         L4, [149, 179, 229, 299, 329], wh="regional")

    # ---- Candidate 5: reed diffuser set (no liquid)
    L5 = landed(unit_usd=1.10, unit_kg=0.30, dims_cm=(10, 10, 22),
                bcd_pct=20, units_in_shipment=1000)
    show("C5 reed diffuser + reeds set (no liquid)",
         L5, [189, 208, 284, 336], wh="regional")

    # ---- Candidate 6: stationery / journals HS 4820
    L6 = landed(unit_usd=1.60, unit_kg=0.40, dims_cm=(22, 16, 3),
                bcd_pct=10, units_in_shipment=1000)
    show("C6 journal / sketchbook set HS 4820 (BCD 10%)",
         L6, [249, 349, 449, 599], wh="regional")
