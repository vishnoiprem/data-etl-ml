"""FINAL corrected landed-cost model: 48-pc shatterproof plastic bauble set.

All inputs independently verified this session (see notes).
"""
import math

INR = 83.0
GST = 0.18
BCD = 0.20
SWS = 0.10
SEA = 70.0        # USD/CBM China -> India
PORT = 35.0       # USD/CBM THC/CHA/clearance
FIXED_CLEAR_INR = 4500.0
REFERRAL = 0.15
CLOSING_301_500 = 19
ORDER_QTY = 1000

# verified master carton (made-in-china Skylark 48PCS 60mm): 60x40x50 cm, 0.12 CBM, G.W. 15 kg
FOB_VERIFIED = 4.49          # USD/set @ 500 sets MOQ
FOB_LOW = 1.20               # the previous agent's claimed figure
FOB_COMTRADE = 1.48         # India's 2024 HS950510 import unit value per piece

# scenarios for sets per carton (drives CBM/set and gross/set)
# 4 -> 0.03 CBM/set, 3.75 kg gross/set ; 6 -> 0.02 CBM, 2.5 kg ; 8 -> 0.015 CBM, 1.875 kg
SETS_PER_CTN = 6
CBM_PER_SET = 0.12 / SETS_PER_CTN
GROSS_PER_SET = 15.0 / SETS_PER_CTN
NET_PER_SET = GROSS_PER_SET - 0.15

# retail (FBA) pack options
PACKS = {
    "boxed_18x24x24": (18.0, 24.0, 24.0),
    "nested_12x16x12": (12.0, 16.0, 12.0),
}


def wh_fee(kg, zone):
    g = kg * 1000
    if g <= 500:
        return 39 if zone == "regional" else 65
    if g <= 1000:
        return 54 if zone == "regional" else 85
    if g <= 2000:
        return 78 if zone == "regional" else 122
    extra = math.ceil((g - 2000) / 1000)
    return (78 if zone == "regional" else 122) + extra * (24 if zone == "regional" else 34)


def run(fob, pack, zone, price, sets_per_ctn=SETS_PER_CTN, net_set=None, label=""):
    L, W, H = pack
    cbm_set = 0.12 / sets_per_ctn
    gross_set = 15.0 / sets_per_ctn
    if net_set is None:
        net_set = gross_set - 0.15
    exw = fob
    fr = cbm_set * (SEA + PORT)
    cif = exw + fr
    duty = cif * BCD
    sws = (cif + duty) * SWS
    landed = (cif + duty + sws) * INR + FIXED_CLEAR_INR / ORDER_QTY

    vol_kg = (L * W * H) / 5000.0
    chargeable = max(net_set, vol_kg)
    chargeable = math.ceil(chargeable * 2) / 2.0
    wh = wh_fee(chargeable, zone)

    fees = (price * REFERRAL + CLOSING_301_500 + wh) * (1 + GST)
    contrib = price - landed - fees
    return dict(fob=fob, pack=pack, zone=zone, price=price, sets=sets_per_ctn,
                cbm_set=cbm_set, gross_set=gross_set, net_set=net_set,
                vol_kg=vol_kg, chargeable=chargeable, wh=wh, landed=landed,
                fees=fees, contrib=contrib, margin=100 * contrib / price,
                fr_usd=fr, cif=cif)


def show(r, extra=""):
    print(f"  FOB US${r['fob']:.2f} | {r['sets']} sets/ctn -> {r['cbm_set']:.4f} CBM/set, "
          f"{r['gross_set']:.2f} kg gross/set")
    print(f"  freight US${r['fr_usd']:.2f} | CIF US${r['cif']:.2f} | "
          f"landed Rs {r['landed']:.2f}")
    print(f"  pack {r['pack'][0]:.0f}x{r['pack'][1]:.0f}x{r['pack'][2]:.0f} -> "
          f"vol {r['vol_kg']:.3f} kg vs actual {r['net_set']:.2f} kg -> "
          f"chargeable {r['chargeable']:.2f} kg -> FBA wh Rs {r['wh']} ({r['zone']})")
    print(f"  fees (ref 15% + close 19 + wh {r['wh']}) +18% GST = Rs {r['fees']:.2f}")
    print(f"  PRICE Rs {r['price']} -> CONTRIBUTION Rs {r['contrib']:.2f} "
          f"({r['margin']:+.1f}%){extra}")


if __name__ == "__main__":
    print("=" * 78)
    print("LANDED COST: 48-PC SHATTERPROOF PLASTIC BAUBLE SET (CORRECTED)")
    print("=" * 78)
    print(f"Verified carton 60x40x50cm / 0.12 CBM / 15.0 kg G.W. ; "
          f"verified FOB US${FOB_VERIFIED} @500 sets MOQ")
    print(f"India->? no: China->India HS950510 unit value US${FOB_COMTRADE}/piece (2024)")
    print(f"Duty: BCD {BCD:.0%} + SWS {SWS:.0%}, IGST {GST:.0%} (creditable)")
    print()

    print("\n### A. FOB = $4.49 (VERIFIED listing), 6 sets/ctn, net 2.35 kg")
    for pk in PACKS:
        for zone in ("regional", "national"):
            for price in (284, 449, 649, 899):
                print(f"\n-- {pk} | {zone} | Rs {price}")
                show(run(FOB_VERIFIED, PACKS[pk], zone, price))

    print("\n\n### B. Sensitivity on sets/carton (FOB $4.49, boxed pack, regional)")
    for spc in (4, 6, 8, 12):
        r = run(FOB_VERIFIED, PACKS["boxed_18x24x24"], "regional", 449, sets_per_ctn=spc)
        print(f"  {spc:>2} sets/ctn: CBM/set {r['cbm_set']:.4f} | landed Rs {r['landed']:7.2f} "
              f"| chargeable {r['chargeable']:.2f} kg | wh Rs {r['wh']:>3} "
              f"| contrib Rs {r['contrib']:+8.2f} ({r['margin']:+.1f}%)")

    print("\n\n### C. BEST CASE for the previous agent's numbers")
    print("    FOB $1.20, 0.25 kg actual, 25x20x8 retail box (0.667 kg vol), national")
    exw = 1.20
    fr = 0.06 * (SEA + PORT)          # assume 6 sets/ctn -> 0.02 CBM; try the agent's 4 CBM/1000 = 0.004
    for cbm in (0.004, 0.02):
        fr = cbm * (SEA + PORT)
        cif = exw + fr
        duty = cif * BCD
        sws = (cif + duty) * SWS
        landed = (cif + duty + sws) * INR + FIXED_CLEAR_INR / ORDER_QTY
        vol = 25 * 20 * 8 / 5000
        chargeable = max(0.25, vol)
        chargeable = math.ceil(chargeable * 2) / 2
        wh = wh_fee(chargeable, "national")
        for price in (449, 899):
            fees = (price * REFERRAL + 19 + wh) * (1 + GST)
            print(f"    {cbm:.3f} CBM/set, price Rs {price}: landed Rs {landed:.2f} | "
                  f"chargeable {chargeable:.2f} kg | wh Rs {wh} | fees Rs {fees:.2f} | "
                  f"contrib Rs {price - landed - fees:+.2f}")
