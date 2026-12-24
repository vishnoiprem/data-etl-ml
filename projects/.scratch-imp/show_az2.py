import json, re

d = json.load(open("/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp/bauble_live.json"))
for o in d:
    print("=" * 100)
    print("QUERY:", o["query"], "| results_count:", o.get("results_count"))
    print("=" * 100)
    # organic only = has ASIN
    organic = [it for it in o["items"] if it.get("asin") and it.get("title")
               and it["title"] not in ("Results", "More results")]
    print(f"organic items with ASIN: {len(organic)}")
    for i, it in enumerate(organic[:14], 1):
        print(f"\n[{i}] {it['title'][:110]}")
        print(f"    ASIN={it['asin']}  PRICE={it.get('price')}  mrp={it.get('all_prices')}")
        print(f"    stars={it.get('stars')} ratings={it.get('n_ratings')} BOUGHT={it.get('bought')} "
              f"flag={it.get('bought_flag')} brand={it.get('brand')}")
    print("\n--- ALL prices seen, sorted ---")
    prices = sorted({it.get("price") for it in o["items"] if it.get("price")},
                    key=lambda p: float(re.sub(r"[^0-9.]", "", p)))
    print(prices)
