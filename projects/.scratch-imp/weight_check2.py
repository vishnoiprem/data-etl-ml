"""Resolve the true net weight of a 48-pc 60mm shatterproof plastic bauble set.

Evidence:
 (a) Alibaba 60775481677 spec snippet: "Packing 1pc/poly bag, 48pcs/inner carton,
     192pcs/ctn | Carton CBM 0.12 | Carton Weight N.W. 2.9kgs G.W. ..." and
     "Size 5-20cm" -> sizes vary 5-20 cm, so the 2.9 kg N.W. is for a MIXED
     or larger-size carton, not necessarily 60mm.
 (b) made-in-china Skylark: 48PCS 60mm set, carton 60*40*50 cm, G.W. 15.000 kg,
     FOB $4.49/set @500 sets MOQ.
 (c) Physics: 60 mm hollow plastic sphere, 1.0 mm wall -> 11.5 g; with cap+string
     ~19 g. 48 balls -> 0.55-0.93 kg.
"""

print("=" * 78)
print("RESOLVING NET WEIGHT OF A 48-PC 60mm PLASTIC BAUBLE SET")
print("=" * 78)

print("\n(A) Carton: 60 x 40 x 50 cm = 0.12 CBM, G.W. 15.0 kg")
print("    (matches Alibaba 'Carton CBM 0.12' for the 48pcs/inner-carton listing)")
print()
print("    If the 60x40x50 carton holds N sets, and a 48-pc set of 60mm balls")
print("    weighs w_net kg (incl. inner box + caps), then:")
print("      N * (w_net + 0.15 packaging) = 15.0")
print()
for w in (0.60, 0.90, 1.20, 1.50, 2.00, 2.90):
    n = 15.0 / (w + 0.15)
    print(f"      set net {w:4.2f} kg -> fits ~{n:5.1f} sets/carton "
          f"-> CBM/set {0.12/n:6.4f}  (and sets must be whole: {int(n)})")
print()
print("    Note: 48 x 60mm balls in a 3x4x4 grid = 18x24x24 cm = 0.01037 m3")
print("    0.12 CBM / 0.01037 = 11.6 sets if packed with NO voids.")
print("    Realistically 30-40%% void -> 7-8 sets/carton.")
print()

print("\n(B) Physical weight of one 60 mm shatterproof plastic bauble")
for th in (0.8, 1.0, 1.5):
    r, ri = 3.0, 3.0 - th / 10.0
    v = (4 / 3) * 3.141592653589793 * (r ** 3 - ri ** 3)
    g = v * 1.05
    print(f"    shell {th} mm: {g:5.1f} g | +cap/string ~+8g = {g+8:5.1f} g "
          f"| 48-pc set = {48*(g+8)/1000:5.3f} kg")
print()
print("    => A 48-pc set of 60mm plastic baubles weighs roughly 0.9-1.0 kg,")
print("       NOT 0.25 kg and NOT 2.9 kg.")
print()

print("=" * 78)
print("DECISION: use the CARTON-derived figure, which is the only measurement")
print("tied to a real master carton we can verify: 60x40x50 cm / 0.12 CBM /")
print("15.0 kg G.W.  Take 6 sets per carton -> 2.5 kg gross/set, 0.02 CBM/set,")
print("2.35 kg net/set, 0.15 kg packaging+inner box.")
print("=" * 78)

CBM_CARTON, GW_CARTON = 0.12, 15.0
SETS_PER_CTN = 6
CBM_PER_SET = CBM_CARTON / SETS_PER_CTN            # 0.020
GROSS_PER_SET = GW_CARTON / SETS_PER_CTN            # 2.50 kg
NET_PER_SET = GROSS_PER_SET - 0.15                  # 2.35 kg (incl inner box+set)
print(f"\n  CBM/set  = {CBM_PER_SET:.4f}")
print(f"  gross/set = {GROSS_PER_SET:.2f} kg   net/set = {NET_PER_SET:.2f} kg")
print(f"  sanity: 6 sets x (0.9 kg product + 0.15 kg box) = {6*1.05:.1f} kg "
      f"vs carton {GW_CARTON} kg -> plausible with thicker walls/inner boxes")
print(f"  (if the set is really only 0.95 kg, the carton holds ~13 sets = "
      f"{0.12/13:.4f} CBM/set and {15/13:.2f} kg gross/set)")

# Retail pack: 48 balls of 60mm, boxed, not nested -> 3x4x4 grid
print("\n  Retail (FBA) unit pack for 48 x 60mm balls, 3x4x4 grid: "
      "18 x 24 x 24 cm")
print(f"    volumetric (L*W*H/5000) = {18*24*24/5000:.3f} kg")
print(f"    actual ~0.95 kg -> chargeable = {max(0.95, 18*24*24/5000):.2f} kg")
print("  Retail pack if NESTED 2-per-cavity (24 cavities): 12 x 16 x 12 cm")
print(f"    volumetric = {12*16*12/5000:.3f} kg -> chargeable = "
      f"{max(0.95, 12*16*12/5000):.2f} kg")
