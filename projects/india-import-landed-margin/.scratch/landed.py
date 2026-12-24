"""Landed-cost + margin model for the candidate products.

Chargeable weight per piece (air/express) = max(actual kg, L*W*H/6000)
Sea LCL: per-CBM + fixed per-shipment charges -> modelled per carton.
Duty stack from ICEGATE (verified 2026-12-09):
  BCD% on assessable value (CIF), SWS = 10% of BCD, IGST 18% on (CIF + BCD + SWS)
IGST is recoverable as input tax credit for a registered GST seller -> excluded from cost.
"""
import json

INR_USD = 84.0   # approx; re-verify before committing to an order
SEA_USD_PER_CBM = 55.0     # indicative LCL rate
SEA_FIXED_PER_CBM = 30.0   # THC/doc/local charges
DUTY = {  # BCD, SWS(%), IGST(%)
    '39269099': (15, 10, 18),
    '42029200': (15, 10, 18),
    '42021290': (15, 10, 18),
    '39249090': (15, 10, 18),
    '96151100': (20, 10, 18),
    '73269099': (15, 10, 18),
    '95030099': (70, 10, 18),
    '95069190': (10, 10, 18),
    '96039000': (20, 10, 18),
    '42029900': (15, 10, 18),
}

def landed(c):
    """c: dict with usd_price, actual_kg, dims_cm (L,W,H), retail_inr, hs,
    carton_units, carton_dims_cm, carton_kg(optional), referral_pct, other_pct"""
    usd = c['usd_price']
    L, W, H = c['dims_cm']
    vol_kg = (L * W * H) / 6000.0
    chargeable_kg = max(c['actual_kg'], vol_kg)
    # freight: sea LCL per carton, using carton volumetric CBM
    cu = c['carton_units']
    cd = c['carton_dims_cm']
    carton_cbm = (cd[0] * cd[1] * cd[2]) / 1_000_000.0
    carton_vol_kg = (cd[0] * cd[1] * cd[2]) / 6000.0
    carton_kg = c.get('carton_kg') or cu * chargeable_kg
    freight_usd_per_carton = carton_cbm * (SEA_USD_PER_CBM + SEA_FIXED_PER_CBM)
    freight_usd_per_unit = freight_usd_per_carton / cu
    # also express alternative (chargeable kg * rate)
    express_usd_per_unit = chargeable_kg * 4.5   # indicative air/express per kg

    goods_inr = usd * INR_USD
    freight_inr = freight_usd_per_unit * INR_USD
    cif = goods_inr + freight_inr
    bcd_pct, sws_pct, igst_pct = DUTY[c['hs']]
    bcd = cif * bcd_pct / 100.0
    sws = bcd * sws_pct / 100.0
    landed_inr = cif + bcd + sws
    # IGST paid at import is creditable for a registered seller -> not a cost
    igst_paid = (cif + bcd + sws) * igst_pct / 100.0

    r = c['retail_inr']
    referral = r * c['referral_pct'] / 100.0
    other = r * c.get('other_pct', 0) / 100.0
    net = r - referral - other
    margin = net - landed_inr
    return {
        'unit_goods_inr': round(goods_inr, 2),
        'chargeable_kg': round(chargeable_kg, 3),
        'vol_kg': round(vol_kg, 3),
        'vol_dominates': vol_kg > c['actual_kg'],
        'carton_cbm': round(carton_cbm, 4),
        'carton_vol_kg': round(carton_vol_kg, 2),
        'carton_chargeable_kg': round(max(carton_kg, carton_vol_kg), 2),
        'freight_inr_unit_sea': round(freight_inr, 2),
        'freight_inr_unit_express': round(express_usd_per_unit * INR_USD, 2),
        'cif_inr': round(cif, 2),
        'bcd_inr': round(bcd, 2),
        'sws_inr': round(sws, 2),
        'landed_inr': round(landed_inr, 2),
        'igst_paid_creditable': round(igst_paid, 2),
        'retail_inr': r,
        'referral_inr': round(referral, 2),
        'net_payout_inr': round(net, 2),
        'margin_inr': round(margin, 2),
        'margin_pct': round(100.0 * margin / r, 1),
        'landed_pct_of_retail': round(100.0 * landed_inr / r, 1),
    }

if __name__ == '__main__':
    cands = json.load(open('cands.json'))
    out = {}
    for name, c in cands.items():
        r = landed(c)
        out[name] = r
        print(f"== {name}")
        for k, v in r.items():
            print(f"   {k}: {v}")
    json.dump(out, open('landed.json', 'w'), indent=1)
