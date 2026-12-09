import json, subprocess, sys, time

BASE = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"


def get(url, retries=6):
    for a in range(retries):
        r = subprocess.run(["curl", "-s", "--max-time", "60", url],
                           capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
        except Exception:
            time.sleep(4 + a * 2)
            continue
        if j.get("statusCode") == 429:
            time.sleep(5 + a * 3)
            continue
        return j
    return {"data": [], "count": 0, "error": "fail"}


def probe(cmd, year="2023"):
    url = (f"{BASE}?reporterCode=699&period={year}&partnerCode=156&cmdCode={cmd}"
           "&flowCode=M&partner2Code=0&customsCode=C00&motCode=0&maxRecords=500")
    j = get(url)
    d = j.get("data") or []
    print(f"--- cmdCode={cmd} count={j.get('count')}")
    for x in d[:15]:
        print("   ", x.get("cmdCode"), "val=", x.get("primaryValue"),
              "netWgt=", x.get("netWgt"), "qty=", x.get("qty"),
              x.get("qtyUnitAbbr"))
    time.sleep(4)


if __name__ == "__main__":
    for c in sys.argv[1:]:
        probe(c)
