import sys, json, re, time
sys.path.insert(0, '/Users/vishnoiprem/PycharmProjects/data-etl-ml/projects/india-import-landed-margin/.scratch')
from azs import search

# For each candidate, list distinct brands across the top results to judge saturation
QUERIES = json.load(open(sys.argv[1]))
for q in QUERIES:
    try:
        r = search(q)
        print('=' * 72)
        print(f"QUERY: {q}   RESULTS: {r.get('results_count')}")
        for i in r.get('items', []):
            if i.get('asin'):
                t = i['title']
                print(f"  {i['asin']} | {i['prices'][:1]} | rat={i['ratings']} | {t[:92]}")
    except Exception as e:
        print('ERR', q, e)
    time.sleep(0.5)
