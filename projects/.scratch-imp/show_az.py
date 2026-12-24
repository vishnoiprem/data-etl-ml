import json

d = json.load(open("/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp/bauble_live.json"))
for o in d:
    print("=" * 100)
    print("QUERY:", o["query"], "| results_count:", o.get("results_count"), "| parsed items:", o.get("n_items"))
    print("=" * 100)
    n = 0
    for it in o["items"]:
        if not it.get("title") or it["title"] in ("Results", "More results"):
            continue
        n += 1
        print(f"\n#{n}  {it['title']}")
        print(f"    ASIN={it['asin']}  PRICE={it['price']}  all={it['all_prices']}")
        print(f"    stars={it.get('stars')}  n_ratings={it.get('n_ratings')}  BOUGHT={it.get('bought')}  flag={it.get('bought_flag')}")
        print(f"    brand={it.get('brand')}  badge={it.get('badge')}  fulfilled={it.get('fulfilled')}")
        if n >= 12:
            break
