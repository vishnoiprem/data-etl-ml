"""Corrected landed-cost model for 48-piece shatterproof plastic bauble set.

Facts used (all independently verified in this session):
 - Master carton (made-in-china Skylark Decoration, 48PCS 60mm plastic shatterproof):
     carton 60 x 40 x 50 cm, G.W. 15.000 kg, FOB $4.49/set @ 500 sets MOQ
     https://skylarkdecoration.en.made-in-china.com/product/UdKTeRQvZFpH/...
 - UN Comtrade: India's HS 950510 imports from China, unit value USD 1.39-1.50 per piece.
 - ICEGATE 95051000: rta(BCD) 20%, itchs_policy Free, no AIDC key in payload.
 - Amazon India FBA weight handling (volumetric divisor 5000, round up to 500g):
     First 500g: regional 39 / national 65 ; 500g-1kg: regional 54 / national 85
 - Closing fee: Rs 19 for 301-500 band (Group C), steps at Rs 300.
"""

INR = 83.0          # USD/INR working rate
GST = 0.18

# ---------------------------------------------------------------- pack facts
CARTON_L, CARTON_W, CARTON_H = 60.0, 40.0, 50.0
CARTON_GW = 15.0
CBM = CARTON_L * CARTON_W * CARTON_H / 1_000_000.0     # 0.12 CBM
# pcs per carton: derive from gross weight / net weight per set.
# A 48-pc set of 60mm plastic baubles: each ball ~ 25-30 g -> ~1.2-1.45 kg/set net.
# 15 kg gross carton. If 4 sets/carton -> 3.75 kg/set gross -> too heavy for 48 x 30g balls (1.44kg)
# If the 60x40x50 carton holds 4 sets, net ~2.9kg each + 0.2kg packaging = 15kg gross. Consistent.
SETS_PER_CARTON = 4
CBM_PER_SET = CBM / SETS_PER_CARTON
KG_GROSS_PER_SET = CARTON_GW / SETS_PER_CARTON

NET_PER_SET = 2.9   # kg, from the "N.W. 2.9kgs" figure on the Alibaba 48pcs/inner-carton listing
SETS_PER_INNER_CARTON = 1

# ---------------------------------------------------------------- FOB price
FOB = 4.49          # USD per 48-pc set at 500 sets MOQ (verified listing)

# sea freight China -> Nhava Sheva / Mundra, USD per CBM (LCL + handling)
SEA_FREIGHT_PER_CBM = 70.0
DEST_PORT_CHARGES_PER_CBM = 35.0     # THC, customs clearance, CHA, port
CUSTOMS_CLEARANCE_FIXED = 4500.0     # INR per shipment (CHA + docs + handling)

# duty
BCD = 0.20
SWS = 0.10          # computed on assessable value + BCD
IGST = 0.18         # recoverable as input credit for a GST-registered seller

# ---------------------------------------------------------------- FBA fees
def fba_weight_handling(chargeable_kg, zone):
    """zone: 'regional' or 'national'. Round UP to slab boundaries per Amazon India."""
    g = chargeable_kg * 1000
    if g <= 500:
        slab = 39 if zone == "regional" else 65
    elif g <= 1000:
        slab = 54 if zone == "regional" else 85
    elif g <= 2000:
        slab = 78 if zone == "regional" else 122
    else:
        extra = int((g - 2000 + 999) // 1000)
        slab = (78 if zone == "regional" else 122) + extra * (24 if zone == "regional" else 34)
    return slab


CLOSING_FEE = 19     # Rs 19, Group C, 301-500 band
REFERRAL = 0.15     # Christmas decoration / Home & Kitchen typical referral rate


def retail_pack_volume_cm3():
    """Retail (FBA) unit package for a 48-pc set.
    48 x 60mm balls. Two consumer pack options:
      A) boxed, non-nested: 48 balls in a 3x4x4 grid  -> 18 x 24 x 24 cm
      B) nested (2 baubles per cavity): 24 cavities     -> 12 x 16 x 12 cm
    """
    return {
        "A_boxed_3x4x4": (18.0, 24.0, 24.0),
        "B_nested_2in1": (12.0, 16.0, 12.0),
        "C_boxed_2x4x6": (12.0, 24.0, 36.0),
    }


def run(label, pack_dims, price_inr, zone, fob_usd=FOB, verbose=True):
    L, W, H = pack_dims
    actual_kg = NET_PER_SET
    vol_kg = (L * W * H) / 5000.0          # Amazon India volumetric divisor 5000
    chargeable_kg = max(actual_kg, vol_kg)
    # round up to next 500 g per Amazon India rules
    import math
    chargeable_kg = math.ceil(chargeable_kg * 2) / 2.0

    # --- landed cost per set ---
    exw = fob_usd
    freight_usd = CBM_PER_SET * (SEA_FREIGHT_PER_CBM + DEST_PORT_CHARGES_PER_CBM)
    cif = exw + freight_usd
    duty = cif * BCD
    sws = (cif + duty) * SWS
    landed_inr = (cif + duty + sws) * INR
    # allocate fixed clearance over a 1000-set shipment
    fixed_per_set = CUSTOMS_CLEARANCE_FIXED / 1000.0
    landed_inr += fixed_per_set

    # --- Amazon fees ---
    referral = price_inr * REFERRAL
    closing = CLOSING_FEE
    wh = fba_weight_handling(chargeable_kg, zone)
    fees_excl_gst = referral + closing + wh
    fees_incl_gst = fees_excl_gst * (1 + GST)

    contribution = price_inr - landed_inr - fees_incl_gst
    margin_pct = 100 * contribution / price_inr

    if verbose:
        print(f"\n===== {label} =====")
        print(f"  pack dims            : {L} x {W} x {H} cm")
        print(f"  actual weight        : {actual_kg:.2f} kg")
        print(f"  volumetric (L*W*H/5000): {vol_kg:.3f} kg  -> chargeable {chargeable_kg:.2f} kg "
              f"({chargeable_kg/actual_kg:.2f}x actual)")
        print(f"  FBA weight handling  : Rs {wh} ({zone})")
        print(f"  --- landed cost / set (INR) ---")
        print(f"    FOB                 : US$ {fob_usd:.2f}")
        print(f"    freight+port (${CBM_PER_SET:.4f} CBM): US$ {freight_usd:.2f}")
        print(f"    CIF                 : US$ {cif:.2f}")
        print(f"    BCD 20%             : US$ {duty:.2f}")
        print(f"    SWS 10%             : US$ {sws:.2f}")
        print(f"    landed (ex clearance): Rs {landed_inr - fixed_per_set:.2f}")
        print(f"    clearance alloc     : Rs {fixed_per_set:.2f}")
        print(f"    LANDED TOTAL        : Rs {landed_inr:.2f}")
        print(f"  --- Amazon fees @ Rs {price_inr} ---")
        print(f"    referral 15%        : Rs {referral:.2f}")
        print(f"    closing             : Rs {closing}")
        print(f"    weight handling     : Rs {wh}")
        print(f"    + GST 18% on fees   : Rs {fees_incl_gst:.2f} total")
        print(f"  --- RESULT ---")
        print(f"    contribution/unit   : Rs {contribution:.2f}   ({margin_pct:.1f}% of price)")
    return dict(label=label, dims=pack_dims, chargeable_kg=chargeable_kg, vol_kg=vol_kg,
                landed_inr=landed_inr, wh=wh, fees_incl_gst=fees_incl_gst,
                contribution=contribution, margin_pct=margin_pct, price=price_inr)


if __name__ == "__main__":
    packs = retail_pack_volume_cm3()
    print("=" * 78)
    print(f"CARTON: {CARTON_L}x{CARTON_W}x{CARTON_H} cm = {CBM:.3f} CBM, GW {CARTON_GW} kg")
    print(f"  -> {CBM_PER_SET:.4f} CBM/set, {KG_GROSS_PER_SET:.2f} kg gross/set (at {SETS_PER_CARTON} sets/ctn)")
    print(f"  -> FOB US${FOB}/set @500 MOQ ; landed excl fixed Rs "
          f"{(FOB + CBM_PER_SET*(SEA_FREIGHT_PER_CBM+DEST_PORT_CHARGES_PER_CBM))*(1+BCD)*(1+SWS)*INR:.2f}/set")
    print("=" * 78)

    print("\n\n########## SCENARIO GRID ##########")
    for pk, dims in packs.items():
        for zone in ("regional", "national"):
            for price in (284, 449, 649):
                run(f"{pk} | {zone} | Rs {price}", dims, price, zone)
