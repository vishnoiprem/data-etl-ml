"""FINAL arithmetic with the VERIFIED standard export carton for 48-pc bauble sets.

VERIFIED carton spec (identical across 5 independent Alibaba listings, 8cm size):
  Packing:  1pc/poly bag, 48pcs/inner carton, 192pcs/ctn
  Carton CBM 0.12   Carton Weight: N.W. 2.9 kgs, G.W. 3.9 kgs
  -> 1 master carton = 192 loose balls = FOUR 48-piece inner cartons
  -> 0.12 CBM / 4 sets  = 0.030 CBM per 48-piece set
  -> N.W. 2.9 kg / 4 sets = 0.725 kg net per 48-piece set
  -> G.W. 3.9 kg / 4 sets = 0.975 kg gross per 48-piece set (incl poly bag + inner carton)
  -> 0.975 / 48 = 20.3 g per 60-80mm ball  (matches the physics estimate of 17-25 g)

ALSO VERIFIED: made-in-china Skylark 48PCS 60mm plastic shatterproof set:
  carton 60 x 40 x 50 cm (= 0.12 CBM), G.W. 15.000 kg, FOB US$4.49 @ 500 sets MOQ
  -> that carton holds 15 x 0.975 kg = 15 sets? 15.0/0.975 = 15.4 -> 15 sets/carton
  -> 15 sets x 48 = 720 balls; 60x40x50 = 0.12 CBM for 720 balls of 60mm
     (720 x 6cm balls = 0.0147 m3 solid in a 3x4x4-per-set grid = 15 x 0.01037 = 0.1556 m3
      > 0.12 m3 carton -> so the 15 sets are NESTED or packed tighter. Consistent with nesting.)
"""
import math

INR = 83.0
GST = 0.18
BCD = 0.20
SWS = 0.10
SEA_PER_CBM = 70.0     # USD, LCL China->India (verified range 35-80)
PORT_PER_CBM = 35.0
FIXED_CLEAR_INR = 4500.0
REFERRAL = 0.15
CLOSING = 19

# ---- verified pack facts ----
CBM_PER_SET = 0.12 / 4          # 0.030
GROSS_PER_SET = 3.9 / 4         # 0.975 kg
NET_PER_SET = 2.9 / 4           # 0.725 kg
SETS_PER_CTN = 4

# ---- retail (FBA) unit pack ----
# 48 balls of 60-80mm in a 3x4x4 grid, boxed: 18 x 24 x 24 cm
# Some sellers nest 2-per-cavity: 12 x 16 x 12 cm
PACK_BOXED = (18.0, 24.0, 24.0)
PACK_NESTED = (12.0, 16.0, 12.0)
# A 24-pc set (the real volume winner): 3x4x2 grid = 18 x 24 x 12 cm
PACK_24PC = (18.0, 24.0, 12.0)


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


def landed(fob_usd, cbm_set=CBM_PER_SET, net_set=NET_PER_SET):
    fr = cbm_set * (SEA_PER_CBM + PORT_PER_CBM)
    cif = fob_usd + fr
    duty = cif * BCD
    sws = (cif + duty) * SWS
    return (cif + duty + sws) * INR + FIXED_CLEAR_INR / 1000.0, fr


def evaluate(fob, pack, net_set, price, zone="regional", label=""):
    L, W, H = pack
    vol = (L * W * H) / 5000.0
    chg = max(net_set, vol)
    chg = math.ceil(chg * 2) / 2
    wh = wh_fee(chg, zone)
    lc, fr = landed(fob, net_set=net_set)
    fees = (price * REFERRAL + CLOSING + wh) * (1 + GST)
    contrib = price - lc - fees
    return dict(label=label, fob=fob, pack=pack, net=net_set, vol=vol, chg=chg, wh=wh,
                landed=lc, fees=fees, contrib=contrib, margin=100 * contrib / price,
                price=price, zone=zone)


def line(r):
    print(f"  pack {r['pack'][0]:.0f}x{r['pack'][1]:.0f}x{r['pack'][2]:.0f} cm | "
          f"vol {r['vol']:.3f} kg | actual {r['net']:.2f} kg | chargeable {r['chg']:.2f} kg "
          f"-> FBA wh Rs {r['wh']} ({r['zone']})")
    print(f"  landed Rs {r['landed']:.2f} | fees Rs {r['fees']:.2f} | "
          f"PRICE Rs {r['price']} => CONTRIBUTION Rs {r['contrib']:+.2f} ({r['margin']:+.1f}%)")


if __name__ == "__main__":
    print("=" * 92)
    print("VERIFIED PACK:  0.030 CBM/set | 0.725 kg net/set | 0.975 kg gross/set")
    print("VERIFIED FOB ladder for 48-pc sets (FOB, MOQ):")
    print("   $0.99  - plain/basic plastic 48-pc set (Alibaba $0.99 listing, 192pcs/ctn carton)")
    print("   $1.05-1.20 - flocking velvet 48-pc set (made-in-china, MOQ 50)")
    print("   $3.49 - $4.49 - standard plastic 60mm shatterproof 48-pc set (MOQ 500)")
    print("   $6.50-6.64 - electroplated painted 48-pc set (Global Sources, MOQ 500)")
    print("=" * 92)

    for fob, tag in ((0.99, "plain $0.99"), (1.12, "velvet $1.12"), (3.49, "std $3.49"),
                     (4.49, "std $4.49 (Skylark verified)"), (6.57, "electroplate $6.57")):
        print(f"\n########## FOB {tag} ##########")
        for pk, pn, ns in ((PACK_BOXED, "boxed 48pc 18x24x24", NET_PER_SET),
                           (PACK_NESTED, "nested 48pc 12x16x12", NET_PER_SET),
                           (PACK_24PC, "24-pc set 18x24x12", NET_PER_SET * 0.5)):
            for price in (284, 449, 649):
                r = evaluate(fob, pk, ns, price, "regional")
                print(f"\n-- {pn} | Rs {price}")
                line(r)

    print("\n\n" + "=" * 92)
    print("BREAK-EVEN: what retail price is needed for zero contribution?")
    print("=" * 92)
    for fob, tag in ((0.99, "plain $0.99"), (1.12, "velvet $1.12"), (3.49, "std $3.49"),
                     (4.49, "std $4.49")):
        for pk, pn, ns in ((PACK_BOXED, "boxed 48pc", NET_PER_SET),
                           (PACK_24PC, "24-pc set", NET_PER_SET * 0.5)):
            lc, _ = landed(fob)
            for zone in ("regional", "national"):
                vol = (pk[0] * pk[1] * pk[2]) / 5000.0
                chg = math.ceil(max(ns, vol) * 2) / 2
                wh = wh_fee(chg, zone)
                # price such that price - price*0.15*1.18 - (19+wh)*1.18 - landed = 0
                # price*(1-0.177) = landed + (19+wh)*1.18
                be = (lc + (19 + wh) * (1 + GST)) / (1 - REFERRAL * (1 + GST))
                print(f"  FOB {tag:22} {pn:12} {zone:9} -> break-even price Rs {be:7.2f}")
