"""FINAL: Christmas tree decoration ornaments (HS 6702 90 90 - artificial
flowers/foliage; or 9503 for ornaments). Model with all live inputs.

Live Amazon observations (2026-12-09):
  B0G3ZHTS77  Yadava      Rs249  24-pc ornament set   bought 200+  rat 12   140 g  2x23x23 cm
  B0G3WVVYMP  TIED RIBBONS Rs449 48-pc ball set       bought 400+  rat 1    250 g  (dims unit error: mm)
  B0G1BTP1W7  CURATED CART Rs599 40-pc pine+berry     bought 200+  rat 25   380 g  10x10x10 cm
  B0BLKZ7RR4  Kapoor Crafts Rs299 10-pc berry stems    bought 600+  rat 318  0.1 lb 17.8x17.8x10.2 cm

Supplier:
  Alibaba "How to Source Christmas Decorations from China 2026": wholesale
  $0.10-$2/pc, typical MOQ $8/pc for glass baubles / plastic shatterproof.
  Eaglegifts: 60-pc UV-printed shatterproof bauble set, 40-80mm, 10cm.
  Artificial red berries: MOQ 100 pcs, 600 pcs/carton, 100*70*57 cm carton, 5.5/35 kg.
"""
import sys
sys.path.insert(0, "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp")
from final_model import landed, margin, show

print("=" * 78)
print("C9  CHRISTMAS TREE DECORATION ORNAMENT SET (48-pc bauble set)")
print("=" * 78)
# 48-pc set of 40-80mm shatterproof baubles.
# unit weight: ~250 g (matches live TIED RIBBONS 48-pc listing)
# retail box: 25 x 20 x 8 cm for a 48pc set
for uprice in (0.90, 1.20, 1.50):
    L = landed(unit_usd=uprice, unit_kg=0.25, dims_cm=(25, 20, 8),
               bcd_pct=20, units_in_shipment=1000)
    show(f"C9 48-pc bauble set @ ${uprice:.2f}/set", L,
         [299, 349, 399, 449, 499, 599], wh="regional")

print()
print("=" * 78)
print("C10 24-pc HANGING ORNAMENT / PROP SET (Yadava spec, Rs249)")
print("=" * 78)
for uprice in (0.60, 0.80, 1.00):
    L = landed(unit_usd=uprice, unit_kg=0.14, dims_cm=(23, 23, 2),
               bcd_pct=20, units_in_shipment=1000)
    show(f"C10 24-pc hanging set @ ${uprice:.2f}/set", L,
         [199, 249, 299, 349, 399], wh="regional")

print()
print("=" * 78)
print("C11 40-pc PINE + RED BERRY STEMS COMBO (Curated Cart spec, Rs599)")
print("=" * 78)
for uprice in (1.80, 2.40, 3.00):
    L = landed(unit_usd=uprice, unit_kg=0.38, dims_cm=(10, 10, 10),
               bcd_pct=20, units_in_shipment=1000)
    show(f"C11 40-pc combo @ ${uprice:.2f}/set", L,
         [449, 499, 599, 699, 799], wh="regional")

print()
print("=" * 78)
print("C1  ARTIFICIAL MARIGOLD GARLAND pack of 10 (HS 6702 90 90)")
print("    (Diwali SKU -- season window CLOSED for 2026, see timing note)")
print("=" * 78)
L = landed(unit_usd=1.50, unit_kg=0.48, dims_cm=(10, 8, 5),
           bcd_pct=20, units_in_shipment=1000)
show("C1 garland pack-10 @ $1.50", L, [339, 365, 399, 459, 559], wh="regional")

print()
print("=" * 78)
print("SENSITIVITY: freight rate and order size for C9 at $1.20, retail Rs449")
print("=" * 78)
import final_model as fm
for rate in (40, 55, 70, 90):
    for units in (500, 1000, 2000):
        L = landed(unit_usd=1.20, unit_kg=0.25, dims_cm=(25, 20, 8),
                   bcd_pct=20, units_in_shipment=units)
        # recompute with a different rate
        vol = 25 * 20 * 8 / 1e6
        frt = units * vol * rate + 30
        per = frt / units
        cif = (1.20 + per) * 84
        duty = cif * 0.20 * 1.10
        lnd = cif + duty
        m = margin(449, lnd, wh="regional")
        flag = "OK" if (m["margin_pct"] >= 40 and m["profit"] >= 80) else "  "
        print(f"   {flag} ${rate}/CBM, {units:>5}u -> freight ${per:.3f}/u  landed Rs{lnd:7.2f}  "
              f"profit Rs{m['profit']:7.2f}  {m['margin_pct']:>6}%")
