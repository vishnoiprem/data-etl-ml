"""Does India ALREADY make the product on Amazon.in at retail scale?
Check the named domestic manufacturers against live Amazon.in listings,
and check the HS6702 category for house-brand presence.
"""
import sys, json
sys.path.insert(0, "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp")
from azbrand import search

QUERIES = [
    "artificial flower bunch gypsophila baby's breath",
    "artificial rose stems bundle",
    "artificial flowers vase arrangement",
    "real touch artificial flowers",
    "artificial marigold garland",
]

for q in QUERIES:
    try:
        r = search(q, pages=1)
    except Exception as e:
        print(q, "ERR", repr(e)); continue
    print("=" * 100)
    print("QUERY:", q, "| results:", r.get("results_count"), "| parsed:", r.get("n_items"))
    if r.get("error"):
        print("   ERROR:", r["error"]); continue
    for it in r["items"][:14]:
        print(f"  {it.get('asin')} | {str(it.get('price')):>9} | bought {str(it.get('bought')):>7} "
              f"| rat {str(it.get('n_ratings')):>7} | {str(it.get('brand'))[:28]:<28} | "
              f"{str(it.get('title'))[:62]}")
    print()
