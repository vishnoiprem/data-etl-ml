import json, sys
sys.path.insert(0, '.')
import landed as L

cands = json.load(open('cands.json'))

def show(label, c):
    r = L.landed(c)
    print("%-42s landed %8.2f  margin %6.1f%%  freight %6.2f  chargeable %.3f kg  vol_dom=%s"
          % (label, r['landed_inr'], r['margin_pct'], r['freight_inr_unit_sea'],
             r['chargeable_kg'], r['vol_dominates']))

print("=== scalp massager: classification sensitivity (retail 109, FOB 0.55) ===")
for hs, label in [('96151100', '9615.1100 hair brush (IGST 5%)'), ('96039000', '9603.9000 other brush (IGST 18%)')]:
    c = dict(cands['scalp_massager']); c['hs'] = hs
    show(label, c)

print("\n=== pet clicker 2-in-1: classification sensitivity (retail 199, FOB 0.45) ===")
for hs, label in [('39269099', '3926.9099 plastic article (Zauba actual)'), ('73269099', '7326.9099 metal article')]:
    c = dict(cands['pet_clicker_2in1']); c['hs'] = hs
    show(label, c)

print("\n=== luggage lock 4-digit (retail 499, FOB 2.99) ===")
c = dict(cands['luggage_lock_4digit']); show('7326.9099 metal padlock', c)

print("\n=== silicone stretch lids 6pc (retail 199, FOB 0.85) ===")
c = dict(cands['silicone_stretch_lids_6']); show('3924.9090 plastic tableware', c)

print("\n=== packing cubes 8pc price sensitivity (retail 575, HS 4202.9200) ===")
for usd in [3.26, 4.50, 5.23, 5.76]:
    c = dict(cands['packing_cubes_8pc']); c['usd_price'] = usd
    show('FOB $%.2f' % usd, c)
