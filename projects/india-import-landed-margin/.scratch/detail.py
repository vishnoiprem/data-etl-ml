import sys, json, re
sys.path.insert(0, '/Users/vishnoiprem/PycharmProjects/data-etl-ml/projects/india-import-landed-margin/.scratch')
from az import fetch, parse

for u in sys.argv[1:]:
    h = fetch(u)
    d = parse(h)
    m = re.search(r'Brand\s*</span>\s*<span[^>]*>([^<]{1,40})', h) or re.search(r'"brand"\s*:\s*"([^"]{1,40})"', h)
    if m:
        d['brand'] = m.group(1).strip()
    m = re.search(r'"manufacturer"\s*:\s*"([^"]{1,60})"', h)
    if m:
        d['manufacturer'] = m.group(1)
    for lbl, key in [('Product Dimensions', 'dims'), ('Package Dimensions', 'pkg_dims'),
                      ('Item Weight', 'weight'), ('Manufacturer', 'mfr'),
                      ('Country of Origin', 'origin'), ('Item model number', 'model')]:
        m = re.search(re.escape(lbl) + r'\s*</th>\s*<td[^>]*>\s*([^<]{1,90})', h)
        if m:
            d[key] = m.group(1).strip()
    m = re.search(r'"weight"\s*:\s*\{[^}]*"value"\s*:\s*([\d.]+)\s*,\s*"unit"\s*:\s*"([^"]+)"', h)
    if m:
        d['weight_json'] = m.group(1) + ' ' + m.group(2)
    m = re.search(r'"dimensions"\s*:\s*\{[^}]*"value"\s*:\s*"([^"]{3,60})"', h)
    if m:
        d['dims_json'] = m.group(1)
    print(json.dumps(d, ensure_ascii=False))
