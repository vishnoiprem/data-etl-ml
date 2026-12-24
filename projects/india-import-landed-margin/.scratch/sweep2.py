import sys, json, re, time
sys.path.insert(0, '/Users/vishnoiprem/PycharmProjects/data-etl-ml/projects/india-import-landed-margin/.scratch')
from azs import search

QUERIES = json.load(open(sys.argv[1]))
for q in QUERIES:
    try:
        r = search(q)
        print('=' * 70)
        print(f"QUERY: {q}   RESULTS: {r.get('results_count')}")
        for i in r.get('items', []):
            if i.get('asin'):
                print(f"  {i['asin']} | {i['prices'][:2]} | rat={i['ratings']} | {i['title'][:95]}")
    except Exception as e:
        print('ERR', q, e)
    time.sleep(0.5)
