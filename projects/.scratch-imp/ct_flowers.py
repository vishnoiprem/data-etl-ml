import json, urllib.request, gzip, time

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def ct(u):
    for a in range(5):
        try:
            r = urllib.request.Request(u, headers={"User-Agent": UA})
            with urllib.request.urlopen(r, timeout=60) as x:
                b = x.read()
                if b[:2] == b"\x1f\x8b":
                    b = gzip.decompress(b)
                return json.loads(b)
        except Exception:
            time.sleep(3 * (a + 1))
    return {"statusCode": 999, "message": "fail"}


def report(cmd, label, years=(2023, 2024)):
    print("\n" + "=" * 84)
    print(f"{label}  (reporter India 699, cmd {cmd})")
    print("=" * 84)
    for y in years:
        B = ("https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=699&period={y}"
             "&cmdCode={c}&flowCode=M&partner2Code=0&customsCode=C00&motCode=0&maxRecords=500")
        w = ct(B.format(y=y, c=cmd) + "&partnerCode=0")
        if not w.get("data"):
            print(y, "WORLD FAIL", w.get("message"))
            continue
        wd = w["data"][0]
        tw = wd["primaryValue"]
        print(f"\n  {y}: WORLD USD {tw:,.0f}  qty {wd['qty']:,.0f}")
        for p, nm in ((156, "China"), (699, "India"), (458, "Malaysia"), (792, "Turkiye"),
                      (764, "Thailand"), (356, "Hong Kong"), (702, "Singapore"),
                      (616, "Poland"), (380, "Italy"), (842, "USA"), (608, "Philippines")):
            d = ct(B.format(y=y, c=cmd) + f"&partnerCode={p}")
            if d.get("data"):
                r = d["data"][0]
                if r["primaryValue"]:
                    up = r["primaryValue"] / r["qty"] if r["qty"] else 0
                    print(f"     {nm:<12} {p:>4} USD {r['primaryValue']:>13,.0f} "
                          f"({100*r['primaryValue']/tw:6.2f}%)  qty {r['qty']:>12,.0f}  "
                          f"USD/unit {up:8.3f}")
            time.sleep(0.4)


report("670290", "HS 670290 - artificial flowers, foliage, fruit (YEAR-ROUND ALTERNATIVE)")
report("950510", "HS 950510 - Christmas articles (BAUBLE SET)")
