import json, subprocess, sys, time

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def desc(cth):
    url = f"https://www.icegate.gov.in/Webappl/Desc_details?cth={cth}&item_desc="
    r = subprocess.run(["curl", "-s", "--max-time", "60", "-H", "User-Agent: " + UA,
                        "-H", "Referer: https://www.icegate.gov.in/Webappl/Tariff-head-details",
                        url], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
        return j.get("rsAllCth", [])
    except Exception as e:
        return [{"ERR": str(e), "raw": r.stdout[:200]}]


def show(cth):
    rows = desc(cth)
    print(f"### HS {cth}")
    if rows and "ERR" in rows[0]:
        print("   ERROR", rows[0]["ERR"])
        return
    for r in rows:
        code = r.get("itc_code", "")
        # 8-digit rows carry the operative rate; also show 6-digit
        if len(code) in (6, 8):
            rta = r.get("rta")
            if rta is None:
                continue
            print(f"   {code:>10} | BCD {rta:>5}% | {r.get('itchs_policy',''):<12} | "
                  f"{r.get('itc_desc','')[:64]}")
    time.sleep(0.6)


if __name__ == "__main__":
    for c in sys.argv[1:]:
        show(c)
