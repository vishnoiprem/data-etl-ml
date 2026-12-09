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
        except Exception as e:
            time.sleep(3 * (a + 1))
    return {"statusCode": 999, "message": "fail"}


B = ("https://comtradeapi.un.org/public/v1/preview/C/A/HS?reporterCode=699&period={y}"
     "&cmdCode=950510&flowCode=M&partner2Code=0&customsCode=C00&motCode=0&maxRecords=500")

for y in [2021, 2022, 2023, 2024]:
    wd = ct(B.format(y=y) + "&partnerCode=0")
    cd = ct(B.format(y=y) + "&partnerCode=156")
    if not wd.get("data") or not cd.get("data"):
        print(y, "FAIL", wd.get("message"), cd.get("message"))
        continue
    w, c = wd["data"][0], cd["data"][0]
    print(f"{y} WORLD qty {w['qty']:>12,.0f} USD {w['primaryValue']:>12,.0f} | "
          f"CHINA qty {c['qty']:>12,.0f} USD {c['primaryValue']:>12,.0f} | "
          f"china share {100*c['primaryValue']/w['primaryValue']:.2f}% | "
          f"unit USD/qty {c['primaryValue']/c['qty']:.3f}")
    time.sleep(2)
