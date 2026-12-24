import json, subprocess, sys, time

BASE = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
YEARS = ["2021", "2022", "2023", "2024"]


def fetch(cmd, year, retries=6):
    url = (f"{BASE}?reporterCode=699&period={year}&partnerCode=156&cmdCode={cmd}"
           "&flowCode=M&partner2Code=0&customsCode=C00&motCode=0&maxRecords=500")
    for a in range(retries):
        r = subprocess.run(["curl", "-s", "--max-time", "60", url],
                           capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
        except Exception:
            time.sleep(3 + a * 2)
            continue
        if j.get("statusCode") == 429:
            time.sleep(4 + a * 2)
            continue
        return j
    return {"data": [], "error": "failed"}


def rows_for(cmd):
    out = {}
    for y in YEARS:
        j = fetch(cmd, y)
        d = j.get("data") or []
        if d:
            r = d[0]
            out[y] = {
                "value": r.get("primaryValue"),
                "netWgt_kg": r.get("netWgt"),
                "qty": r.get("qty"),
                "qtyUnitAbbr": r.get("qtyUnitAbbr"),
            }
        else:
            out[y] = None
        time.sleep(1.2)
    return out


if __name__ == "__main__":
    codes = sys.argv[1:]
    res = {}
    for c in codes:
        res[c] = rows_for(c)
        print(c, json.dumps(res[c]), flush=True)
    json.dump(res, open("/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp/comtrade_out.json", "w"), indent=1)
