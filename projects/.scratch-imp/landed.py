"""Landed-cost + Amazon.in margin model.

Freight: sea LCL $55/CBM + $30 fixed per shipment.
Volumetric divisor 6000; chargeable = max(actual_kg, L*W*H/6000).
BCD on CIF; SWS = 10% of BCD. IGST 18% creditable (not a cost).
FX: INR/USD = 84.

Amazon.in fees -- LIVE figures (monkilla + leviathansellers, both fetched
2026-12-09; they agree with each other):

  referral:
    Home - Other Products        0% up to Rs 1,000; 18% above Rs 1,000
    Office Products - Arts&Crafts 0% up to Rs 1,000; 5%  above Rs 1,000

  closing fee (FBA/FC groups):
    price band   Group A/C   Group B/D   Standard (#/##)
    Rs 0-300        21          14          27
    Rs 301-500      19          15          23
    Rs 501-1000     30          30          30
    above 1000      55          55          55  (75 for "special" cats)
    (Easy Ship: 2 / 23 / 48 / 79 ; Self Ship: 20 / 26 / 51 / 101)

  FBA weight handling, first 500g:
    Basic     local 42  regional 42  national 69
    Standard  local 39  regional 39  national 65
    Premium   local 37  regional 37  national 63

  pick-and-pack: Rs 17 (standard items)

NOTE ON THE BRIEF: the brief quotes "closing fee Rs 24 (Rs 301-500 band,
Arts & Crafts / Home Other)" and "FBA weight handling first 500g = Rs 43".
Neither matches the live schedule fetched on 2026-12-09. Live shows
Rs 19 (FBA group A/C) / Rs 23 (standard) for the Rs 301-500 band and
Rs 37-42 for local/regional first 500g. Both fee sets are computed below.
"""
import json

FX = 84.0
SEA_PER_CBM = 55.0
SEA_FIXED = 30.0
DIVISOR = 6000.0

PICK_PACK = 17.0
FBA_WH_500 = {"local": 42.0, "regional": 42.0, "national": 69.0,
              "basic": 42.0, "standard_reg": 39.0, "standard_nat": 65.0,
              "premium": 37.0, "brief": 43.0}
EASY_SHIP_WH_500 = 55.0

CLOSING_FBA = {  # (lo, hi) -> (group A/C, group B/D, standard)
    (0, 300): (21.0, 14.0, 27.0),
    (301, 500): (19.0, 15.0, 23.0),
    (501, 1000): (30.0, 30.0, 30.0),
}
CLOSING_STANDARD = {(0, 300): 27.0, (301, 500): 23.0, (501, 1000): 30.0}
CLOSING_BRIEF = {(0, 300): 27.0, (301, 500): 24.0, (501, 1000): 30.0}


def closing(price, group="AC"):
    for (lo, hi), vals in CLOSING_FBA.items():
        if lo <= price <= hi:
            return {"AC": vals[0], "BD": vals[1], "STD": vals[2]}[group]
    return 55.0


def landed(unit_usd, unit_kg, dims_cm, bcd_pct, ship_cbm=1.0,
           units_per_shipment=1000):
    """dims_cm = (L,W,H) of ONE unit's retail box. ship_cbm = total CBM shipped."""
    L, W, H = dims_cm
    vol_m3 = (L * W * H) / 1_000_000.0
    volumetric_kg = (L * W * H) / DIVISOR
    chargeable_kg = max(unit_kg, volumetric_kg)

    per_unit_cbm = ship_cbm / units_per_shipment
    freight_usd = per_unit_cbm * SEA_PER_CBM + SEA_FIXED / units_per_shipment
    cif_usd = unit_usd + freight_usd
    cif_inr = cif_usd * FX
    bcd = cif_inr * bcd_pct / 100.0
    sws = bcd * 0.10
    duty = bcd + sws
    return {
        "vol_m3": round(vol_m3, 6),
        "volumetric_kg": round(volumetric_kg, 4),
        "actual_kg": unit_kg,
        "chargeable_kg": round(chargeable_kg, 4),
        "per_unit_cbm": round(per_unit_cbm, 6),
        "freight_usd": round(freight_usd, 4),
        "cif_usd": round(cif_usd, 4),
        "cif_inr": round(cif_inr, 2),
        "bcd_pct": bcd_pct,
        "bcd_inr": round(bcd, 2),
        "sws_inr": round(sws, 2),
        "duty_inr": round(duty, 2),
        "landed_inr": round(cif_inr + duty, 2),
    }


def fees(price, mode="FBA", group="AC", wh="regional", brief=False):
    cl = CLOSING_BRIEF.get((0, 300) if price <= 300 else
                           (301, 500) if price <= 500 else (501, 1000)) if brief \
        else closing(price, group)
    f = {"referral": 0.0 if price <= 1000 else round(price * 0.18, 2),
         "closing": cl}
    if mode == "FBA":
        f["weight_handling"] = FBA_WH_500[wh]
        f["pick_pack"] = PICK_PACK
    else:
        f["weight_handling"] = EASY_SHIP_WH_500
        f["pick_pack"] = 0.0
    f["total"] = round(sum(f.values()), 2)
    return f


def margin(price, landed_inr, mode="FBA", group="AC", wh="regional", brief=False):
    f = fees(price, mode, group, wh, brief)
    profit = price - landed_inr - f["total"]
    return {"price": price, "landed": landed_inr, "fees": f,
            "profit": round(profit, 2),
            "margin_pct": round(profit / price * 100, 2) if price else 0}


if __name__ == "__main__":
    print("=== artificial marigold garland, pack of 10, 54 inch ===")
    L = landed(unit_usd=1.20, unit_kg=0.35, dims_cm=(35, 25, 8),
               bcd_pct=20, ship_cbm=1.2, units_per_shipment=1000)
    print(json.dumps(L, indent=1))
    for p in (199, 249, 279, 299, 339, 399, 459, 559):
        m = margin(p, L["landed_inr"], wh="regional")
        b = margin(p, L["landed_inr"], wh="regional", brief=True)
        print(f"  Rs{p:>4} | live FBA-reg profit Rs{m['profit']:>7.2f} {m['margin_pct']:>6}% "
              f"(fee Rs{m['fees']['total']:.0f}) | brief-fee profit Rs{b['profit']:>7.2f} {b['margin_pct']:>6}%")
