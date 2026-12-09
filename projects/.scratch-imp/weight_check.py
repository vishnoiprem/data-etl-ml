"""Weight sanity check for a 48-piece set of 60mm shatterproof plastic baubles.

Sources for the numbers:
 - Alibaba listing (60775481677): "48pcs/inner carton, 192pcs/ctn, Carton CBM 0.12,
   N.W. 2.9kgs G.W. ..."  -> 192 pcs = 4 inner cartons of 48, so 2.9 kg is the
   net weight of ONE 48-piece inner carton => 60.4 g per 60mm ball.
 - made-in-china Skylark listing: carton 60x40x50 cm, G.W. 15.0 kg, 48pcs/set.
     0.12 CBM matches. If that carton holds 4 sets -> 3.75 kg gross/set.
 - Amazon listing (Tyidzon 48Pc): "Box Size: App 17x12x24cm 48Pcs/Pack" -> retail
   box for a 48-piece 30mm set.
"""

BALL_D_CM = 6.0
BALL_D_IN = BALL_D_CM / 2.54

# --- physical estimate for a hollow plastic bauble shell ---
# 60 mm sphere, thin shell ~1.0 mm, plastic density ~1.05 g/cm3
shell_thickness_mm = 1.0
r = 3.0  # cm outer radius
ri = r - shell_thickness_mm / 10.0
volume_cm3 = (4 / 3) * 3.141592653589793 * (r ** 3 - ri ** 3)
shell_g = volume_cm3 * 1.05
print(f"60 mm hollow plastic shell (1.0 mm wall): {shell_g:.1f} g/ball")
print(f"  -> 48-ball set net (shell only)      : {48*shell_g/1000:.3f} kg")
# with a metal cap + hanging string + glitter/paint, call it +8 g
print(f"  -> 48-ball set net (with cap/string) : {48*(shell_g+8)/1000:.3f} kg")

# --- from the Alibaba 48pcs/inner carton N.W. 2.9 kg figure ---
print()
print("From Alibaba 60775481677 spec: 48pcs/inner carton, N.W. 2.9 kgs")
print(f"  -> {2.9*1000/48:.1f} g per ball ; set net = 2.90 kg")

# --- carton reconciliation ---
print()
print("Carton reconciliation for 60x40x50 cm / 15 kg gross:")
for sets in (2, 3, 4, 5, 6):
    gross = 15.0 / sets
    print(f"  {sets} sets/ctn -> {gross:5.2f} kg gross/set ; "
          f"net if 2.9kg/set = {2.9*sets:5.1f} kg ; packaging = {15.0-2.9*sets:4.1f} kg ; "
          f"CBM/set = {0.12/sets:.4f}")
print()
print("Physical check: 48 balls of 60mm in a 3x4x4 grid = 18x24x24 cm = 0.0104 m3")
print("  0.12 CBM / 0.0104 = %.1f sets if perfectly packed (no voids)" % (0.12 / 0.0104))
print("  With 30% packing void -> %.1f sets" % (0.12 / 0.0104 * 0.7))
