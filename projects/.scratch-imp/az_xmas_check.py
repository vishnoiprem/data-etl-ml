"""Final verification pass: Christmas ornament set (9505) live demand +
house brands, and the domestic-manufacturer check for the top 3 finalists.
"""
import sys
sys.path.insert(0, "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp")
from azbrand import search

for q in ["christmas tree decoration ornaments bauble set",
          "christmas ornament set balls"]:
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
              f"| rat {str(it.get('n_ratings')):>7} | {str(it.get('brand'))[:26]:<26} | "
              f"{str(it.get('title'))[:58]}")
    print()
