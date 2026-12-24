"""Fetch an amazon.in product detail page: price, brand, weight, dims, reviews."""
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


def detail(asin):
    h = raw(f"https://www.amazon.in/dp/{asin}")
    o = {"asin": asin, "bytes": len(h)}
    if "productTitle" not in h:
        o["error"] = "BLOCKED_OR_NO_TITLE"
        return o
    m = re.search(r'id="productTitle"[^>]*>(.*?)</span>', h, re.S)
    o["title"] = strip(m.group(1))[:130] if m else None

    # brand
    m = re.search(r'id="bylineInfo"[^>]*>(.*?)</a>', h, re.S)
    if m:
        b = strip(m.group(1))
        b = re.sub(r"^(Visit the|Brand:)\s*", "", b)
        o["brand"] = b[:50]
    else:
        m = re.search(r'"brand"\s*:\s*"([^"]{2,60})"', h)
        o["brand"] = m.group(1) if m else None

    m = re.search(r'"priceAmount":\s*([\d.]+)', h)
    o["price"] = m.group(1) if m else None
    m = re.search(r'"listPrice"\s*:\s*\{[^}]*"amount"\s*:\s*([\d.]+)', h)
    o["mrp"] = m.group(1) if m else None

    # rating + count
    m = re.search(r'([\d.]+) out of 5 stars', h)
    o["stars"] = m.group(1) if m else None
    m = re.search(r'([\d,]+)\s*(?:global\s*)?ratings', strip(h))
    o["n_ratings"] = m.group(1) if m else None

    # bought in past month
    m = re.search(r"([\d.]+[Kk]?\+?)\s*bought in past month", strip(h))
    o["bought"] = m.group(1) if m else None

    # weight / dimensions from Amazon's prodDet key/value tables:
    #   <th ...>Item Weight</th> <td ...>480 Grams</td>
    #   <th ...>Item Dimensions D x W x H</th> <td ...>10D x 8W x 5H Centimeters</td>
    kv = {}
    for tr in re.finditer(r"<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>", h, re.S | re.I):
        k = strip(re.sub(r"<[^>]+>", " ", tr.group(1)))
        v = strip(re.sub(r"<[^>]+>", " ", tr.group(2)))
        # keep only real spec keys (short, no sentence punctuation)
        if k and v and len(k) < 60 and not k.endswith("."):
            kv.setdefault(k, v)
    o["specs"] = kv
    for k, v in kv.items():
        kl = k.lower().strip()
        if kl in ("item weight", "package weight", "weight") and "weight" not in o:
            o["weight"] = v
        if ("dimensions" in kl) and "dims" not in o and re.search(r"\d", v):
            o["dims"] = v
        if "country of origin" in kl:
            o["country_of_origin"] = v
        if kl == "manufacturer":
            o["manufacturer"] = v
    if "dims" not in o:
        m = re.search(r"Item Dimensions[^<]{0,40}</th>\s*<td[^>]*>([^<]{3,80})</td>", h, re.I)
        if m:
            o["dims"] = strip(m.group(1))
    if "weight" not in o:
        m = re.search(r"Item Weight[^<]{0,30}</th>\s*<td[^>]*>([^<]{2,40})</td>", h, re.I)
        if m:
            o["weight"] = strip(m.group(1))

    # BSR
    i = h.find("Best Sellers Rank")
    if i > 0:
        o["bsr"] = strip(re.sub(r"<[^>]+>", " ", h[i:i + 700]))[:220]

    # seller / ships from
    m = re.search(r"Ships from\s*</a>\s*<a[^>]*>([^<]{2,60})", h)
    if m:
        o["ships_from"] = m.group(1).strip()
    m = re.search(r"Sold by\s*</a>\s*<a[^>]*>([^<]{2,60})", h)
    if m:
        o["sold_by"] = m.group(1).strip()
    m = re.search(r'id="sellerProfileTriggerId"[^>]*>([^<]{2,60})', h)
    if m:
        o["seller"] = m.group(1).strip()

    o["fba"] = ("Amazon" in h and "fulfil" in h.lower()) or "Fulfilled by Amazon" in h
    o["oos"] = ("Currently unavailable" in h) and ("Add to cart" not in h)
    o["badge"] = ("Amazon's Choice" if "Amazon's Choice" in h else
                  ("Best seller" if "Best seller" in h else None))
    return o


if __name__ == "__main__":
    for a in sys.argv[1:]:
        try:
            print(json.dumps(detail(a), ensure_ascii=False, indent=1))
        except Exception as e:
            print(json.dumps({"asin": a, "error": repr(e)}))
        time.sleep(4)
