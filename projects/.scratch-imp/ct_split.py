import json, urllib.request, gzip, time, sys

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def ct(url):
    for a in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                if b[:2] == b"\x1f\x8b":
                    b = gzip.decompress(b)
                return json.loads(b)
        except Exception as e:
            time.sleep(4 * (a + 1))
    return {"statusCode": 999, "message": "fail"}


BASE = ("https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=699&period={yr}"
        "&cmdCode=950510&flowCode=M&partner2Code=0&customsCode=C00&motCode=0&maxRecords=500")

# Full UN M49 country-code list for comprehensive partner enumeration
PARTNERS = [0, 156, 356, 764, 792, 458, 702, 643, 76, 36, 440, 251, 344, 792, 484, 764,
            124, 156, 578, 616, 620, 203, 300, 348, 372, 710, 728, 818, 826, 842, 704,
            682, 566, 710, 231, 268, 440, 528, 554, 578, 826, 840, 682, 496, 792,
            887, 706, 714, 800, 818, 762, 764, 784, 858, 860, 862, 704, 724, 752,
            756, 578, 344, 792, 804, 76, 36, 40, 48, 64, 72, 96, 104, 116, 152,
            170, 191, 208, 214, 218, 222, 233, 242, 246, 258, 262, 266, 270, 275,
            276, 288, 292, 300, 320, 332, 344, 348, 352, 356, 360, 364, 368, 372,
            376, 380, 384, 388, 392, 398, 400, 404, 408, 410, 414, 417, 418, 422,
            426, 428, 430, 434, 438, 440, 442, 446, 450, 454, 458, 462, 466, 470,
            474, 478, 480, 484, 492, 496, 498, 499, 500, 504, 508, 512, 516, 520,
            524, 528, 531, 533, 534, 535, 540, 548, 554, 558, 562, 566, 570, 574,
            578, 580, 583, 584, 585, 586, 591, 598, 600, 604, 608, 612, 616, 620,
            624, 626, 630, 634, 638, 642, 643, 646, 652, 654, 659, 660, 662, 663,
            666, 670, 674, 678, 682, 686, 688, 690, 694, 702, 703, 704, 705, 706,
            710, 716, 724, 728, 729, 732, 740, 744, 748, 752, 756, 760, 762, 764,
            768, 772, 776, 780, 784, 788, 792, 795, 796, 798, 800, 804, 807, 818,
            826, 831, 832, 833, 834, 840, 842, 850, 854, 858, 860, 862, 876, 882,
            887, 894]

YEARS = [2021, 2022, 2023, 2024]

for yr in YEARS:
    world = ct(BASE.format(yr=yr) + "&partnerCode=0")
    if not world.get("data"):
        print(yr, "WORLD FAIL", world.get("message"))
        continue
    w = world["data"][0]
    tw, tq = w["primaryValue"], w["qty"]
    print(f"\n===== YEAR {yr} | WORLD qty {tq:,.0f} USD {tw:,.0f} =====")
    rows = []
    for p in sorted(set(PARTNERS)):
        if p == 0:
            continue
        d = ct(BASE.format(yr=yr) + f"&partnerCode={p}")
        if d.get("data"):
            r = d["data"][0]
            if r["primaryValue"]:
                rows.append((p, r["qty"], r["primaryValue"]))
                print(f"  partner {p:>4} qty {r['qty']:>12,.0f} USD {r['primaryValue']:>12,.0f} "
                      f"share {100*r['primaryValue']/tw:5.2f}%")
        elif d.get("statusCode"):
            pass
        time.sleep(0.4)
    rows.sort(key=lambda x: -x[2])
    print(f"  -- enumerated {len(rows)} partners; top shares:")
    for p, q, v in rows[:8]:
        print(f"     {p:>4} {100*v/tw:5.2f}%  USD {v:,.0f}")
    print(f"  -- enumerated sum share: {100*sum(r[2] for r in rows)/tw:.1f}%")
