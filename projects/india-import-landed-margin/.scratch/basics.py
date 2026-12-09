import sys, json, re, time
sys.path.insert(0, '/Users/vishnoiprem/PycharmProjects/data-etl-ml/projects/india-import-landed-margin/.scratch')
from azs import raw
from az import parse

# Search for Amazon Basics listings within each candidate category and print brand + title
QUERIES = json.load(open(sys.argv[1]))
for q in QUERIES:
    h = raw(f'https://www.amazon.in/s?k={q}')
    print('=' * 72)
    print('QUERY:', q)
    # find the "Amazon Basics" store badge / brand mentions
    hits = re.findall(r'Amazon Basics[^<"]{0,80}', h)
    print('  "Amazon Basics" literal mentions:', len(hits))
    # brand names in result items
    brands = []
    for blk in re.split(r'class="[^"]*s-result-item[^"]*"', h)[1:]:
        seg = blk[:16000]
        asin = re.search(r'/dp/([A-Z0-9]{10})', seg)
        t = re.search(r'<h2[^>]*aria-label="([^"]{5,300})"', seg)
        if not (asin and t):
            continue
        # brand often first token of title
        title = t.group(1)
        br = re.findall(r'Visit the ([A-Z][A-Za-z0-9 &.\-]{2,30}) Store', seg)
        brands.append((asin.group(1), title[:80], br[:1]))
    for a, t, b in brands[:10]:
        print(f'   {a} | store={b} | {t}')
    time.sleep(0.5)
