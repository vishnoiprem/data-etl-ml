import json, subprocess, sys, time

BASE = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"


def raw(url, retries=6):
    delay = 4.0
    for a in range(retries):
        r = subprocess.run(["curl", "-s", "--max-time", "90", url],
                           capture_output=True, text=True)
        try:
            j = json.loads(r.stdout)
        except Exception:
            time.sleep(delay); delay = min(delay*1.5, 25); continue
        if j.get("statusCode") == 429:
            time.sleep(delay); delay = min(delay*1.5, 25); continue
        return j
    return {"_raw": "giveup"}


if __name__ == "__main__":
    for cmd in sys.argv[1:]:
        url = (f"{BASE}?reporterCode=699&period=2023&partnerCode=156&cmdCode={cmd}"
               "&flowCode=M&partner2Code=0&customsCode=C00&motCode=0&maxRecords=500")
        j = raw(url)
        print(f"=== cmdCode={cmd} keys={list(j.keys())}")
        print(json.dumps(j)[:700])
        time.sleep(4)
