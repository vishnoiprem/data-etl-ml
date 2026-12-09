import json, subprocess, sys, time

BASE = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
YEARS = ["2021", "2022", "2023", "2024"]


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
    return {"data": [], "count": 0}


def one(cmd, year):
    url = (f"{BASE}?reporterCode=699&period={year}&partnerCode=156&cmdCode={cmd}"
           "&flowCode=M&partner2Code=0&customsCode=C00&motCode=0&maxRecords=500")
    j = get(url)
    d = j.get("data") or []
    if not d:
        return None
    x = d[0]
    return {"val": x.get("primaryValue"), "kg": x.get("netWgt"), "qty": x.get("qty")}


if __name__ == "__main__":
    codes = sys.argv[1:]
    out = {}
    for c in codes:
        rec = {}
        for y in YEARS:
            rec[y] = one(c, y)
            time.sleep(1.6)
        out[c] = rec
        y23 = rec.get("2023") or {}
        kg = y23.get("kg") or 0
        val = y23.get("val") or 0
        dkg = (val / kg) if kg else 0
        print(f"{c} | 2023 val={val/1e6:8.1f}M kg={kg/1e3:9.1f}t $/kg={dkg:7.2f} | "
              f"2021={(rec.get('2021') or {}).get('val')} 2024={(rec.get('2024') or {}).get('val')}",
              flush=True)
    json.dump(out, open("ct_" + codes[0] + ".json", "w"), indent=1)
