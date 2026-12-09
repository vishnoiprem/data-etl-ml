import sys, json, re, time
sys.path.insert(0, '/Users/vishnoiprem/PycharmProjects/data-etl-ml/projects/india-import-landed-margin/.scratch')
from azs import raw

# For a category: count competing listings, look for sold-out / only-left signals, and count distinct brands
QUERIES = json.load(open(sys.argv[1]))
for q in QUERIES:
    h = raw(f'https://www.amazon.in/s?k={q}')
    print('=' * 74)
    print('QUERY:', q)
    if 's-result-item' not in h:
        print('   BLOCKED')
        continue
    txt = re.sub(r'<[^>]+>', ' ', h)
    n = re.findall(r'([\d,]+)\s*results for', txt)
    print('   results_count:', n[0] if n else 'not shown')
    print('   "Only N left" occurrences:', len(re.findall(r'Only \d+ left', h)))
    print('   "Currently unavailable":', len(re.findall(r'Currently unavailable', h)))
    print('   "Sponsored" blocks:', len(re.findall(r'Sponsored', h)))
    print('   "Best seller" badges:', len(re.findall(r'Best seller', h)))
    print('   "Amazon\'s Choice":', len(re.findall(r"Amazon&#x27;s Choice|Amazon's Choice", h)))
    print('   FBA ("Ships from Amazon"):', len(re.findall(r'Ships from Amazon', h)))
    # count distinct brand tokens from h2 titles
    brands = set()
    for blk in re.split(r'class="[^"]*s-result-item[^"]*"', h)[1:]:
        m = re.search(r'<h2[^>]*aria-label="([^"]{3,300})"', blk[:16000])
        if m:
            brands.add(m.group(1).split()[0])
    print('   distinct first-token brands (top results):', len(brands))
    print('   sample brands:', sorted(brands)[:18])
    time.sleep(0.6)
