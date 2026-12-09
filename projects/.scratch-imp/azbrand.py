import re, sys, subprocess, gzip, json, time

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")


def raw(url):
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


def brand_from_href(seg):
    """Amazon embeds the brand in the rating-link href path before /dp/."""
    m = re.search(r'href="/([^"/]+)[^"]*?/dp/[A-Z0-9]{10}', seg)
    if m:
        return m.group(1).replace("+", " ").replace("%20", " ")
    return None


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
    o["title"] = (t or "")[:115]

    pr = re.findall(r'<span class="a-offscreen">₹([\d,\.]+)</span>', seg)
    o["price"] = ("₹" + pr[0]) if pr else None
    o["all_prices"] = ["₹" + x for x in pr[:3]]

    m = re.search(r"([\d.]+) out of 5 stars", seg)
    o["stars"] = m.group(1) if m else None
    m = re.search(r'aria-label="([\d,]+) ratings"', seg) or \
        re.search(r'class="a-size-mini puis-normal-weight-text s-underline-text">\(([\d,]+)\)</span>', seg)
    o["n_ratings"] = m.group(1) if m else None

    m = re.search(r"([\d.]+[Kk]?\+?)\s*bought in past month", strip(seg))
    o["bought"] = m.group(1) if m else None
    o["bought_flag"] = "bought in past month" in seg

    o["brand"] = brand_from_href(seg)
    o["badge"] = ("Best seller" if "Best seller" in seg else
                  ("Amazon's Choice" if "Amazon's Choice" in seg else
                   ("Amazon Choice" if "Amazon Choice" in seg else None)))
    return o


def search(q, pages=1):
    all_items, rescount = [], None
    for p in range(1, pages + 1):
        url = "https://www.amazon.in/s?k=" + q.replace(" ", "+")
        if p > 1:
            url += "&page=%d" % p
        h = ""
        for attempt in range(5):
            h = raw(url)
            if "s-result-item" in h:
                break
            time.sleep(20 + attempt * 15)   # amazon bot-blocks bursts; back off
        if "s-result-item" not in h:
            if not all_items:
                return {"error": "BLOCKED_OR_EMPTY", "bytes": len(h)}
            break
        n = re.findall(r"([\d,]+)\s*results for", strip(h))
        if n and rescount is None:
            rescount = n[0]
        for blk in re.split(r'class="[^"]*s-result-item[^"]*"', h)[1:]:
            all_items.append(parse_block(blk[:20000]))
        time.sleep(6.0)
    return {"query": q, "results_count": rescount, "n_items": len(all_items),
            "items": all_items[:40]}


if __name__ == "__main__":
    for q in sys.argv[1:]:
        try:
            print(json.dumps(search(q), ensure_ascii=False, indent=1))
        except Exception as e:
            print(json.dumps({"query": q, "error": repr(e)}))
        time.sleep(1.0)
