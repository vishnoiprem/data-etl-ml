"""CONSOLIDATED FINAL: all candidates scored against the user's bar
(>=40% gross margin AND >= Rs80 absolute profit per unit).

Live Amazon fee schedule used (2026-12-09, verified):
  referral 0% <= Rs1000; closing Rs19 (A/C, FBA, Rs301-500) / Rs21 (<=Rs300) / Rs30 (>500)
  FBA weight handling first 500g: regional Rs42, national Rs69; pick-and-pack Rs17
  Easy Ship weight handling first 500g: Rs55
"""
import sys
sys.path.insert(0, "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp")
from final_model import landed, margin

BAR_M, BAR_P = 40.0, 80.0

CAND = [
    # name, supplier$/u, kg, dims, bcd, units, retail(list), wh
    ("A  Real Touch baby's-breath bunch (6702)", 0.40, 0.075, (56, 3, 2), 20, 1000, 278, "regional"),
    ("A' Real Touch rose-stem mix (6702)",       0.60, 0.150, (15, 2.85, 10), 20, 1000, 289, "regional"),
    ("B  Christmas 48-pc bauble set (9505)",     1.20, 0.250, (25, 20, 8), 20, 1000, 449, "regional"),
    ("C  Marigold garland pack-10 (6702)",       1.50, 0.480, (10, 8, 5), 20, 1000, 339, "regional"),
    ("D  Vanity/travel case (9605)",             3.00, 0.350, (25, 18, 10), 10, 1000, 499, "regional"),
    ("E  Gift box set (4819)",                   1.20, 0.300, (25, 20, 8), 15, 1000, 349, "regional"),
    ("F  Wooden decor frame (4421)",             1.80, 0.450, (25, 20, 5), 10, 1000, 449, "regional"),
]

print("=" * 118)
print("FINAL SCORECARD -- landed cost and margin at the OBSERVED retail price")
print("=" * 118)
print(f"{'candidate':<42} {'landed':>8} {'retail':>7} {'profit':>9} {'margin%':>8}  {'bar':>6}")
for name, u, kg, dims, bcd, units, retail, wh in CAND:
    L = landed(unit_usd=u, unit_kg=kg, dims_cm=dims, bcd_pct=bcd,
               units_in_shipment=units)
    m = margin(retail, L["landed_inr"], wh=wh)
    ok = "PASS" if (m["margin_pct"] >= BAR_M and m["profit"] >= BAR_P) else "fail"
    print(f"{name:<42} {L['landed_inr']:>8.2f} {retail:>7} {m['profit']:>9.2f} "
          f"{m['margin_pct']:>8.2f}  {ok:>6}")

print()
print("=" * 118)
print("A: REAL TOUCH BABY'S-BREATH BUNCH -- full price ladder (retail live points)")
print("=" * 118)
L = landed(unit_usd=0.40, unit_kg=0.075, dims_cm=(56, 3, 2), bcd_pct=20,
           units_in_shipment=1000)
print(f"  landed Rs{L['landed_inr']:.2f} (CIF Rs{L['cif_inr']:.2f} + duty Rs{L['duty_inr']:.2f})"
      f" | freight ${L['freight_usd_per_unit']:.4f}/u | chargeable {L['chargeable_kg']:.3f} kg")
for p in (249, 257, 268, 278, 289, 319, 349, 399):
    m = margin(p, L["landed_inr"], wh="regional")
    ok = "OK " if (m["margin_pct"] >= BAR_M and m["profit"] >= BAR_P) else "   "
    print(f"  {ok}Rs{p:>4} | profit Rs{m['profit']:>7.2f} | {m['margin_pct']:>6}% | "
          f"fees Rs{m['fees']['total']:.0f}")

print()
print("=" * 118)
print("B: CHRISTMAS 48-PC BAUBLE SET -- full price ladder")
print("=" * 118)
Lb = landed(unit_usd=1.20, unit_kg=0.250, dims_cm=(25, 20, 8), bcd_pct=20,
            units_in_shipment=1000)
print(f"  landed Rs{Lb['landed_inr']:.2f} (CIF Rs{Lb['cif_inr']:.2f} + duty Rs{Lb['duty_inr']:.2f})"
      f" | freight ${Lb['freight_usd_per_unit']:.4f}/u | chargeable {Lb['chargeable_kg']:.3f} kg")
for p in (235, 284, 299, 359, 449, 599, 649, 862, 899):
    m = margin(p, Lb["landed_inr"], wh="regional")
    ok = "OK " if (m["margin_pct"] >= BAR_M and m["profit"] >= BAR_P) else "   "
    print(f"  {ok}Rs{p:>4} | profit Rs{m['profit']:>7.2f} | {m['margin_pct']:>6}% | "
          f"fees Rs{m['fees']['total']:.0f}")

print()
print("=" * 118)
print("A: What if the INCUMBENT undercuts me? (price-war stress test)")
print("=" * 118)
for p in (249, 219, 199):
    m = margin(p, L["landed_inr"], wh="regional")
    ok = "OK " if (m["margin_pct"] >= BAR_M and m["profit"] >= BAR_P) else "   "
    print(f"  {ok}Rs{p:>4} | profit Rs{m['profit']:>7.2f} | {m['margin_pct']:>6}%")
print()
for p in (299, 259, 235):
    m = margin(p, Lb["landed_inr"], wh="regional")
    ok = "OK " if (m["margin_pct"] >= BAR_M and m["profit"] >= BAR_P) else "   "
    print(f"  B Rs{p:>4} | profit Rs{m['profit']:>7.2f} | {m['margin_pct']:>6}%")

print()
print("=" * 118)
print("A: 1000-UNIT SHIPMENT CASH MODEL (the actual first order)")
print("=" * 118)
for u in (0.29, 0.40, 0.60):
    L = landed(unit_usd=u, unit_kg=0.075, dims_cm=(56, 3, 2), bcd_pct=20,
               units_in_shipment=1000)
    m = margin(278, L["landed_inr"], wh="regional")
    exw_usd = u * 1000
    print(f"  ${u:.2f}/u -> EXW ${exw_usd:,.0f} + freight ${L['freight_usd_total']:.0f} "
          f"= CIF ${L['cif_usd']*1000:,.0f} ({L['total_cbm']:.3f} CBM) | duty Rs{L['duty_inr']*1000:,.0f}")
    print(f"      cash out Rs{(L['cif_inr']+L['duty_inr'])*1000:,.0f} | sell 1000 @Rs278 = "
          f"Rs278,000 | profit Rs{m['profit']*1000:,.0f} ({m['margin_pct']}%)")
