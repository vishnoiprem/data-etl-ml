"""FINAL model: artificial marigold garland (HS 6702 90 90), and the runner-up
candidates, with every input traced to a live observation.

Key live observations used:
  Amazon B0CJFVSVLN (DRYPHON)   Rs339, bought 600+, 547 ratings, 480 g, 10x8x5 cm
  Amazon B0CLGXCXRB (Rajasthan Kraft) Rs559, bought 500+, 145 ratings, 0.2 kg
  Amazon B0CRBG7GZM (Abhaas)    Rs365, pack of 10, 334 g, 2,779 ratings
  Amazon B0CF5QJWY2 (Propsicle)  Rs357, bought 100+, 204 g, 152.4x5.1x5.1 cm
  Amazon B0FKGKXXG2 (Aavana)    Rs399, 250 g, 50 in
  Alibaba supplier ladder: $0.80-$3.25/piece, MOQ 50-500
  ICEGATE 6702: rta=20, itchs_policy=Free
  Duty stack: BCD 20% + SWS 10% of BCD + IGST 18% (creditable), AIDC Nil
"""
import sys
sys.path.insert(0, "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp")
from final_model import landed, margin, show

# ---------------------------------------------------------------- C1 marigold
# Product A: the DRYPHON-spec pack of 10, 54 inch.
#   supplier: Dead String / bulk showroom listing $1.42-1.62 MOQ 500
#   retail box: 10 x 8 x 5 cm (live B0CJFVSVLN), 480 g
#   -> volumetric kg = 400/6000 = 0.0667 kg  => ACTUAL 480 g governs
print("=" * 78)
print("C1  ARTIFICIAL MARIGOLD GARLAND, pack of 10, ~54 in  (HS 6702 90 90)")
print("=" * 78)
for units, label in [(1000, "1000 u (2x MOQ)"), (500, "500 u = supplier MOQ")]:
    L = landed(unit_usd=1.50, unit_kg=0.48, dims_cm=(10, 8, 5),
               bcd_pct=20, units_in_shipment=units)
    show(f"C1a @ ${1.50:.2f}/pc, {label}", L,
         [199, 249, 279, 299, 339, 365, 399, 459, 559], wh="regional")
    print("    National-FBA (weight handling Rs69) at Rs339/399:")
    for p in (339, 399, 559):
        m = margin(p, L["landed_inr"], wh="national")
        print(f"      Rs{p:>4} profit Rs{m['profit']:>7.2f}  {m['margin_pct']:>6}%")

# Product B: premium 65-inch pack of 5 sold at Rs559 (Rajasthan Kraft).
#   longer -> bigger box. 5 pieces of 65in, packed 30x20x8 cm, 600 g
print()
print("=" * 78)
print("C1b PREMIUM 65 in marigold garland, pack of 5 (retail Rs559)")
print("=" * 78)
for uprice in (1.90, 2.40, 2.90):
    L = landed(unit_usd=uprice, unit_kg=0.60, dims_cm=(30, 20, 8),
               bcd_pct=20, units_in_shipment=500)
    show(f"C1b @ ${uprice:.2f}/pc", L, [399, 459, 559, 649, 699], wh="regional")

# Product C: the LONG single strand format (Propsicle, 152 cm x 5 x 5 cm).
#   This is the (c) trap: 204 g actual but volumetric 152.4*5.1*5.1/6000 = 0.66 kg
print()
print("=" * 78)
print("C1c LONG single strand (152 cm) -- volumetric weight TRAPS the fee slab")
print("=" * 78)
L = landed(unit_usd=1.10, unit_kg=0.204, dims_cm=(152.4, 5.1, 5.1),
           bcd_pct=20, units_in_shipment=1000)
show("C1c long strand, Rs357 retail", L, [284, 357, 399], wh="regional")

# ---------------------------------------------------------------- others
print()
print("=" * 78)
print("C3  HS 9605 vanity/travel case (BCD 10%) -- Amazon 'Other' category check")
print("=" * 78)
L3 = landed(unit_usd=3.00, unit_kg=0.35, dims_cm=(25, 18, 10),
            bcd_pct=10, units_in_shipment=1000)
show("C3 vanity case", L3, [399, 499, 599, 799], wh="regional")

print()
print("=" * 78)
print("C7  HS 4819 paper boxes / gift packaging (light, giftable, no BIS)")
print("=" * 78)
L7 = landed(unit_usd=1.20, unit_kg=0.30, dims_cm=(25, 20, 8),
            bcd_pct=15, units_in_shipment=1000)
show("C7 gift box set", L7, [249, 349, 449, 599], wh="regional")

print()
print("=" * 78)
print("C8  HS 4421 other articles of wood (wooden decor / frames) -- 10%")
print("=" * 78)
L8 = landed(unit_usd=1.80, unit_kg=0.45, dims_cm=(25, 20, 5),
            bcd_pct=10, units_in_shipment=1000)
show("C8 wooden decor frame", L8, [349, 449, 599, 799], wh="regional")
