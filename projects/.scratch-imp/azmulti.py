"""Run many amazon.in searches, print a compact table, save full JSON."""
import json, sys, time
sys.path.insert(0, "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp")
from azbrand import search

OUT = "/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/.scratch-imp/az_results.json"

if __name__ == "__main__":
    queries = sys.argv[1:]
    try:
        allr = json.load(open(OUT))
    except Exception:
        allr = {}
    for q in queries:
        try:
            r = search(q)
        except Exception as e:
            r = {"query": q, "error": repr(e)}
        allr[q] = r
        json.dump(allr, open(OUT, "w"), indent=1)
        if r.get("error"):
            print(f"### {q}  -> {r['error']} (bytes={r.get('bytes')})")
            continue
        print(f"### {q}  results={r['results_count']}")
        n = 0
        for i in r["items"]:
            if not i["asin"]:
                continue
            n += 1
            if n > 12:
                break
            print(f"  {i['asin']:11} | {str(i['price']):8} | rat={str(i['n_ratings']):8} ({i['stars']}) "
                  f"| bought={str(i['bought']):7} | {str(i['badge'])[:12]:12} | {str(i['brand'])[:22]:22} | {i['title'][:58]}")
        print()
        time.sleep(1.2)
