import re,sys,subprocess,gzip,json
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
def raw(url):
    r=subprocess.run(['curl','-s','--max-time','60','-H','User-Agent: '+UA,
      '-H','Accept-Language: en-IN,en;q=0.9','-H','Accept: text/html,application/xhtml+xml',url],
      capture_output=True)
    b=r.stdout
    if b[:2]==b'\x1f\x8b':
        try: b=gzip.decompress(b)
        except: pass
    return b.decode('utf-8','ignore')
def search(q,page=1):
    url=f'https://www.amazon.in/s?k={q}' + (f'&page={page}' if page>1 else '')
    h=raw(url)
    if 's-result-item' not in h:
        return {'error':'blocked/empty','bytes':len(h)}
    txt=re.sub(r'<[^>]+>',' ',h)
    n=re.findall(r'([\d,]+)\s*results for',txt)
    out={'query':q,'results_count':n[0] if n else None,'n_items':h.count('data-component-type="s-result-item"')}
    items=[]
    for blk in re.split(r'class="[^"]*s-result-item[^"]*"',h)[1:]:
        seg=blk[:16000]
        # ASIN: prefer href=/dp/ASIN  inside the block
        asin=None
        m=re.search(r'/dp/([A-Z0-9]{10})',seg)
        if m: asin=m.group(1)
        # title: aria-label on the anchor is most reliable
        t=None
        m=re.search(r'<h2[^>]*aria-label="([^"]{5,300})"',seg) or re.search(r'<a[^>]*class="[^"]*a-link-normal[^"]*"[^>]*aria-label="([^"]{5,300})"',seg)
        if m: t=m.group(1)
        else:
            m=re.search(r'<h2[^>]*>(.*?)</h2>',seg,re.S)
            if m: t=re.sub(r'\s+',' ',re.sub(r'<[^>]+>','',m.group(1))).strip()
        _pr=[]
        for m in re.finditer(r'<span class="a-offscreen">₹([\d,\.]+)</span>',seg):
            _pr.append(m.group(1))
        if not _pr: _pr=re.findall(r'a-price-whole">₹?([\d,]+)',seg)
        pr=['₹'+x for x in _pr]
        rt=re.findall(r'([\d,]+)\s*(?:\(|\s)?\s*(?:global\s*)?ratings',seg)
        bsr=re.findall(r'#([\d,]+)\s+in\s+([A-Za-z &]+?)\s*\(',re.sub(r'<[^>]+>',' ',seg))
        items.append({'asin':asin,'title':(t or '')[:120],
                      'prices':pr[:3],'ratings':rt[:2],'bsr':bsr[:1]})
    out['items']=items[:12]
    return out
if __name__=='__main__':
    for q in sys.argv[1:]:
        print(json.dumps(search(q),ensure_ascii=False,indent=1))
