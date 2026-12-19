"""Sequential Comtrade sweep with proper rate-limit backoff.

The public preview endpoint allows ~1 request per few seconds; parallel
processes just burn retries. Run this as a single process.
"""
import json, subprocess, sys, time

BASE = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
YEARS = ["2021", "2022", "2023", "2024"]
OUT = "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp/comtrade_all.json"


def get(url, retries=8):
    delay = 3.0
    for a in range(retries):
        r = subprocess.run(["curl", "-s", "--max-time", "90", url],
                           capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
        except Exception:
            time.sleep(delay)
            delay = min(delay * 1.6, 30)
            continue
        if j.get("statusCode") == 429:
            time.sleep(delay)
            delay = min(delay * 1.6, 30)
            continue
        if j.get("count") == 0 and j.get("error"):
            time.sleep(delay)
            delay = min(delay * 1.6, 30)
            continue
        return j
    return {"data": [], "count": 0, "error": "giveup"}


def one(cmd, year):
    url = (f"{BASE}?reporterCode=699&period={year}&partnerCode=156&cmdCode={cmd}"
           "&flowCode=M&partner2Code=0&customsCode=C00&motCode=0&maxRecords=500")
    j = get(url)
    d = j.get("data") or []
    if not d:
        return None
    x = d[0]
    return {"val": x.get("primaryValue"), "kg": x.get("netWgt"), "qty": x.get("qty")}


def main(codes):
    try:
        allres = json.load(open(OUT))
    except Exception:
        allres = {}
    for c in codes:
        if c in allres and allres[c].get("2023"):
            print(f"{c} | cached", flush=True)
            continue
        rec = {}
        for y in YEARS:
            rec[y] = one(c, y)
            time.sleep(2.5)
        allres[c] = rec
        json.dump(allres, open(OUT, "w"), indent=1)
        y23 = rec.get("2023") or {}
        kg = y23.get("kg") or 0
        val = y23.get("val") or 0
        dkg = (val / kg) if kg else 0
        t21 = (rec.get("2021") or {}).get("val")
        t24 = (rec.get("2024") or {}).get("val")
        trend = ""
        if t21 and t24 and t21 > 0:
            trend = f"trend21->24 {((t24/t21)-1)*100:+.0f}%"
        print(f"{c} | 2023 val={val/1e6:8.1f}M kg={kg/1e3:8.1f}t $/kg={dkg:7.2f} | "
              f"2021={t21} 2024={t24} {trend}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
