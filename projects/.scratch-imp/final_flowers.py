"""FINAL: artificial flower bunches / stems (HS 6702 90 90), all live inputs.

Live Amazon observations (2026-12-09, search "artificial flowers vase arrangement"):
  CURATED CART  Rs278  bought 400+   339 ratings   75 g   560x30x20 mm
  CURATED CART  Rs257  bought 300+   226 ratings   50 g
  CURATED CART  Rs278  bought 400+   276 ratings  100 g   30x15x30 cm
  SATYAM KRAFT  Rs289  bought 800+ 1,063 ratings  150 g   150x10x285 mm
  SATYAM KRAFT  Rs319  bought 700+ 2,654 ratings   50 g   13x13x34 cm
  SATYAM KRAFT  Rs268  bought 1K+  1,576 ratings
  result count 20,000 ("artificial flowers vase arrangement")
  House brands: none in top 10 (one 1-rating amazon-basics peony)

Supplier (Alibaba):
  Real Touch baby's breath / gypsophila: $0.29-$0.60, MOQ 100-200
    (YIWU CAWELL 108-head 63cm $0.29; homegarden $0.40-0.60 MOQ 200;
     B-182 wholesale gypsophila $0.30-0.35 MOQ 100)
  package 10 x 10 x 4 cm, gross weight 0.040 kg per bunch
  Silk/plastic rose stems: $0.38-$1.80 (Austin Rose Real Touch $1.80, 64x5x5cm)

Duty: ICEGATE 67029090 rta=20, itchs_policy=Free, uqc=KGS; AIDC Nil (SWS 10% of BCD)
"""
import sys
sys.path.insert(0, "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp")
from final_model import landed, margin, show

print("=" * 78)
print("C1  ARTIFICIAL FLOWER BUNCH / STEM  (Real Touch, baby's breath + rose mix)")
print("    HS 6702 90 90 | BCD 20% + SWS 10% | AIDC Nil | no BIS/QCO")
print("=" * 78)
# Supplier landed carton: 10x10x4 cm per bunch, 0.040 kg gross.
# Retail packing observed on Amazon: 560x30x20 mm (0.336 kg vol) and 13x13x34 cm.
# Use the OBSERVED retail box so freight is honest, not the supplier's export carton.
for uprice in (0.29, 0.40, 0.60):
    L = landed(unit_usd=uprice, unit_kg=0.075, dims_cm=(56, 3, 2),
               bcd_pct=20, units_in_shipment=1000)
    show(f"C1 baby-breath bunch @ ${uprice:.2f}/bunch (75 g, 56x3x2 cm)", L,
         [249, 257, 268, 278, 289, 319, 349], wh="regional")

print()
print("=" * 78)
print("C1-alternative: rose-stem mix @ $0.60-$1.80 (higher ticket, same HS)")
print("=" * 78)
for uprice in (0.60, 1.20, 1.80):
    L = landed(unit_usd=uprice, unit_kg=0.150, dims_cm=(15, 2.85, 10),
               bcd_pct=20, units_in_shipment=1000)
    show(f"C1 rose stem mix @ ${uprice:.2f}/bunch (150 g)", L,
         [249, 289, 319, 349, 399, 449], wh="regional")

print()
print("=" * 78)
print("C1 CHECK: is the fee slab right? weight handling at 75 g vs 150 g")
print("    (first 500 g is the same slab -> weight only matters above 500 g)")
print("=" * 78)
L = landed(unit_usd=0.40, unit_kg=0.075, dims_cm=(56, 3, 2),
           bcd_pct=20, units_in_shipment=1000)
for p in (257, 278, 289, 319):
    m_r = margin(p, L["landed_inr"], wh="regional")
    m_n = margin(p, L["landed_inr"], wh="national")
    print(f"    Rs{p:>4} | regional profit Rs{m_r['profit']:7.2f} {m_r['margin_pct']:>6}%  "
          f"| national profit Rs{m_n['profit']:7.2f} {m_n['margin_pct']:>6}%")

print()
print("=" * 78)
print("SENSITIVITY: C1 at $0.40, retail Rs278, freight rate x order size")
print("=" * 78)
import final_model as fm
for rate in (40, 55, 70, 90):
    for units in (500, 1000, 2000, 5000):
        vol = 56 * 3 * 2 / 1e6
        frt = units * vol * rate + 30
        per = frt / units
        cif = (0.40 + per) * 84
        duty = cif * 0.20 * 1.10
        lnd = cif + duty
        m = margin(278, lnd, wh="regional")
        flag = "OK" if (m["margin_pct"] >= 40 and m["profit"] >= 80) else "  "
        print(f"   {flag} ${rate}/CBM, {units:>5}u -> freight ${per:.4f}/u  landed Rs{lnd:7.2f}  "
              f"profit Rs{m['profit']:7.2f}  {m['margin_pct']:>6}%")

print()
print("=" * 78)
print("SENSITIVITY: C1 at $0.60 (worst supplier case), retail Rs278")
print("=" * 78)
for rate in (40, 55, 70, 90):
    for units in (1000, 2000):
        vol = 56 * 3 * 2 / 1e6
        frt = units * vol * rate + 30
        per = frt / units
        cif = (0.60 + per) * 84
        duty = cif * 0.20 * 1.10
        lnd = cif + duty
        m = margin(278, lnd, wh="regional")
        flag = "OK" if (m["margin_pct"] >= 40 and m["profit"] >= 80) else "  "
        print(f"   {flag} ${rate}/CBM, {units:>5}u -> freight ${per:.4f}/u  landed Rs{lnd:7.2f}  "
              f"profit Rs{m['profit']:7.2f}  {m['margin_pct']:>6}%")

print()
print("=" * 78)
print("C1 MONTHLY-CASH CHECK: 1000 units at $0.40 = $400 ex-works")
print("=" * 78)
L = landed(unit_usd=0.40, unit_kg=0.075, dims_cm=(56, 3, 2),
           bcd_pct=20, units_in_shipment=1000)
print(f"    shipment 1000 u / {L['total_cbm']:.3f} CBM | freight ${L['freight_usd_total']:.0f} total")
print(f"    CIF ${L['cif_usd']:.3f}/u = Rs{L['cif_inr']:.2f} | duty Rs{L['duty_inr']:.2f} | "
      f"landed Rs{L['landed_inr']:.2f}")
m = margin(278, L["landed_inr"], wh="regional")
print(f"    sell 1000 @ Rs278 -> revenue Rs278,000 | profit Rs{m['profit']*1000:,.0f} "
      f"({m['margin_pct']}%)")
m2 = margin(319, L["landed_inr"], wh="regional")
print(f"    sell 1000 @ Rs319 -> revenue Rs319,000 | profit Rs{m2['profit']*1000:,.0f} "
      f"({m2['margin_pct']}%)")
