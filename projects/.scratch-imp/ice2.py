"""ICEGATE duty lookup: report every key present in the row, and detect AIDC."""
import json, subprocess, sys, time

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def desc(cth):
    url = f"https://www.icegate.gov.in/Webappl/Desc_details?cth={cth}&item_desc="
    r = subprocess.run(["curl", "-s", "--max-time", "60", "-H", "User-Agent: " + UA,
                        "-H", "Referer: https://www.icegate.gov.in/Webappl/Tariff-head-details",
                        url], capture_output=True, text=True)
    try:
        return json.loads(r.stdout).get("rsAllCth", [])
    except Exception as e:
        return [{"ERR": str(e)}]


def show(cth, filt=None):
    rows = desc(cth)
    print(f"### HS {cth}")
    if rows and "ERR" in rows[0]:
        print("   ERROR", rows[0]["ERR"])
        return
    # collect the full key set across rows so we can prove AIDC absence
    allkeys = set()
    for r in rows:
        allkeys |= set(r.keys())
    print("   keys present:", sorted(allkeys))
    for r in rows:
        code = r.get("itc_code", "")
        if filt and not code.startswith(filt):
            continue
        if len(code) not in (6, 8):
            continue
        rta = r.get("rta")
        if rta is None:
            continue
        extra = ""
        for k in ("aidc", "rta_aidc", "adc", "sws", "igst", "cess", "tcs"):
            if k in r:
                extra += f" {k}={r[k]}"
        print(f"   {code:>10} | rta(BCD)={rta:>5}% | {r.get('itchs_policy',''):<12} | "
              f"{r.get('itc_desc','')[:58]}{extra}")
    time.sleep(0.5)


if __name__ == "__main__":
    for c in sys.argv[1:]:
        show(c)
