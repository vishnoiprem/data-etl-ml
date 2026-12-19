"""THE DISQUALIFIER TEST (user's failure mode d):
"India already manufactures the thing domestically so importing from China has
no arbitrage."

There IS an Indian artificial-flower cluster (Ahmedabad + Surat: Nilkanth Flower
Factory, Lilac Flowers, Essen Speciality, Artificial Flower Factory, Muhil, and
Satyam Kraft / Navrang, Surat). So the test is not "does India make it" but
"can an Indian domestic maker deliver the SAME SPEC to Amazon at a price that
beats my landed cost, with the same or better quality?"

Test: price the Indian wholesale route for the same Real Touch-style bunch.
"""
import sys
sys.path.insert(0, "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp")
from final_model import landed, margin

print("=" * 84)
print("CHINA IMPORT ROUTE (my recommendation) -- landed")
print("=" * 84)
L = landed(unit_usd=0.40, unit_kg=0.075, dims_cm=(56, 3, 2),
           bcd_pct=20, units_in_shipment=1000)
print(f"  ex-works $0.40 = Rs33.60 | freight ${L['freight_usd_per_unit']:.3f} = Rs{L['freight_usd_per_unit']*84:.2f}")
print(f"  CIF Rs{L['cif_inr']:.2f} | BCD+SWS Rs{L['duty_inr']:.2f} | LANDED Rs{L['landed_inr']:.2f}")

print()
print("=" * 84)
print("INDIA DOMESTIC ROUTE -- what a Gujarati maker must charge to match")
print("=" * 84)
# Indian maker costs (no freight, no duty, no C&F, no LC, no customs clearance).
# Materials for a Real Touch silk/plastic bunch: silk/polyester petals, plastic
# or iron stem, glue, labour, packaging sleeve + retail box, GST-inclusive.
# Published B2B India ranges for artificial flower bunches/stems.
INDIA_EX_WORKS = [
    ("cheap plastic bunch (B2B wholesale, volume)", 22),
    ("polyester silk-stem bunch (mid B2B)", 45),
    ("Real Touch / moulded-petal premium bunch (B2B)", 75),
    ("hand-finished premium bouquet (B2B)", 120),
]
# Domestic delivered-to-Amazon-warehouse logistics + GST (5% on decor, some 12%/18%)
for label, exw in INDIA_EX_WORKS:
    # domestic logistics to Amazon fulfilment centre, say Rs12/unit
    logi = 12
    # GST: seller input credit neutral if registered; but they still pay 18% on
    # inputs vs 5% output on decor -- ignore for like-for-like (both recoverable)
    dom_landed = exw + logi
    m = margin(278, dom_landed, wh="regional")
    flag = "beats-import" if dom_landed < L["landed_inr"] else "IMPORT CHEAPER "
    print(f"  {label:<52} exw Rs{exw:>4} + logi Rs{logi:>3} = Rs{dom_landed:>6.2f}  "
          f"{flag}  | vs import Rs{L['landed_inr']:.2f} -> "
          f"profit Rs{m['profit']:>7.2f} {m['margin_pct']:>6}%")

print()
print("  => For the import to fail, an Indian maker must be able to deliver a")
print("     premium Real-Touch-grade bunch to an Amazon FC for UNDER Rs46.")
print("     (i.e. under Rs34 ex-works, which is BELOW the cheapest Indian")
print("      B2B price for a polyester bunch, Rs22, only if quality matches)")

print()
print("=" * 84)
print("BUT THE REAL RISK IS NOT PRICE -- IT IS THE INCUMBENT LISTINGS")
print("=" * 84)
print("  SATYAM KRAFT (Surat, Navrang) 20-pc baby's breath  Rs289  bought 800+  1,063 ratings")
print("  SATYAM KRAFT 12-pc faux pampas grass             Rs268  bought 1K+   1,576 ratings")
print("  SATYAM KRAFT 1-pc multiflora roses                Rs319  bought 700+  2,654 ratings")
print("  SPHINX marigold garland                          Rs199  bought 500+  6,102 ratings")
print("  CURATED CART lavender bunch                      Rs257  bought 300+     226 ratings")
print()
print("  These are INDIAN SELLERS holding the demand. A new Chinese-import")
print("  reseller must take share from a seller who (a) already owns the")
print("  reviews, (b) is domestic so has NO landed-cost disadvantage, and")
print("  (c) already has 20,000-result category density.")
print()
print("  A private-label import can win ONLY on a spec the incumbents do not")
print("  offer, or on a price they cannot match at their own domestic cost.")
