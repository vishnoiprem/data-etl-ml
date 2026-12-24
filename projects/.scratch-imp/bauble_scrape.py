import json, os, subprocess, sys, time, gzip, re

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bauble_live.json")


def raw(url, attempt=0):
    r = subprocess.run(["curl", "-sL", "--max-time", "60", "-H", "User-Agent: " + UA,
                        "-H", "Accept-Language: en-IN,en;q=0.9",
                        "-H", "Accept: text/html,application/xhtml+xml", url],
                       capture_output=True)
    b = r.stdout
    if b[:2] == b"\x1f\x8b":
        try:
            b = gzip.decompress(b)
        except Exception:
            pass
    return b.decode("utf-8", "ignore")


def strip(x):
    x = x.replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()


def parse_block(seg):
    o = {}
    m = re.search(r"/dp/([A-Z0-9]{10})", seg)
    o["asin"] = m.group(1) if m else None
    t = None
    m = re.search(r'<h2[^>]*aria-label="([^"]{5,300})"', seg) or \
        re.search(r'<a[^>]*class="[^"]*a-link-normal[^"]*"[^>]*aria-label="([^"]{5,300})"', seg)
    if m:
        t = m.group(1)
    else:
        m = re.search(r"<h2[^>]*>(.*?)</h2>", seg, re.S)
        if m:
            t = strip(re.sub(r"<[^>]+>", "", m.group(1)))
    o["title"] = (t or "")[:160]
    pr = re.findall(r'<span class="a-offscreen">₹([\d,\.]+)</span>', seg)
    o["price"] = ("₹" + pr[0]) if pr else None
    o["all_prices"] = ["₹" + x for x in pr[:3]]
    m = re.search(r"([\d.]+) out of 5 stars", seg)
    o["stars"] = m.group(1) if m else None
    m = re.search(r'aria-label="([\d,\.]+) out of 5 stars"[^>]*>\s*<span[^>]*>\s*([\d,]+)\s*</span>', seg)
    if not m:
        m = re.search(r'<span aria-hidden="true" class="a-size-mini puis-normal-weight-text s-underline-text">\(([\d,]+)\)</span>', seg)
    o["n_ratings"] = m.group(1) if m else None
    m = re.search(r"([\d.]+[Kk]?\+?)\s*bought in past month", strip(seg))
    o["bought"] = m.group(1) if m else None
    # real brand: "Visit the X Store" anywhere, or the byline brand link text
    brand = None
    m = re.search(r"Visit the\s+(?:[A-Za-z0-9&'\.\-\+ ]{2,50}?)\s+Store", strip(seg))
    if m:
        brand = m.group(1).strip()
    if not brand:
        m = re.search(r'<a[^>]*class="[^"]*a-link-normal[^"]*"[^>]*>([^<]{2,60}?)</a>', seg)
        if m:
            brand = m.group(1).strip()
    o["brand"] = brand
    o["badge"] = ("Best seller" if "Best seller" in seg else
                  ("Amazon's Choice" if "Amazon's Choice" in seg else None))
    o["ships"] = ("Amazon" if "Amazon" in seg and "fulfilled by Amazon" in seg.lower() else None)
    o["fulfilled"] = ("FBA" if "fulfilled by Amazon" in seg.lower() else None)
    return o


def search(q, pages=1, tries=8):
    url0 = "https://www.amazon.in/s?k=" + q.replace(" ", "+")
    items, rescount = [], None
    for p in range(1, pages + 1):
        url = url0 if p == 1 else url0 + "&page=%d" % p
        h = None
        for a in range(tries):
            h = raw(url)
            if "s-result-item" in h:
                break
            wait = 20 + 25 * a
            print(f"  [{q} p{p}] blocked (bytes={len(h)}), sleeping {wait}s, retry {a+1}/{tries}", flush=True)
            time.sleep(wait)
        if "s-result-item" not in h:
            print(f"  [{q} p{p}] STILL BLOCKED after {tries} tries", flush=True)
            continue
        txt = strip(h)
        n = re.findall(r"([\d,]+)\s*results for", txt)
        if n and rescount is None:
            rescount = n[0]
        for blk in re.split(r'class="[^"]*s-result-item[^"]*"', h)[1:]:
            items.append(parse_block(blk[:25000]))
        print(f"  [{q} p{p}] OK items={len(items)} count={rescount}", flush=True)
        time.sleep(8)
    return {"query": q, "results_count": rescount, "n_items": len(items), "items": items}


if __name__ == "__main__":
    queries = sys.argv[1:] or ["christmas ornament set balls", "christmas tree decoration ornaments"]
    out = []
    if os.path.exists(OUT):
        out = json.load(open(OUT))
    done = {o["query"] for o in out}
    for q in queries:
        if q in done:
            print("skip", q, flush=True)
            continue
        out.append(search(q, pages=1))
        json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)
        time.sleep(15)
    print("SAVED", OUT)
