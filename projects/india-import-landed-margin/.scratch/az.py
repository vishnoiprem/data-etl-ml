import re,sys,subprocess,json
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
def fetch(url):
    # NOTE: must NOT send Accept-Encoding / --compressed; amazon serves a bot-page otherwise
    r=subprocess.run(['curl','-sL','--max-time','60','-H','User-Agent: '+UA,
      '-H','Accept-Language: en-IN,en;q=0.9','-H','Accept: text/html,application/xhtml+xml',url],
      capture_output=True,text=True)
    return r.stdout
def parse(h):
    o={'bytes':len(h)}
    m=re.search(r'id="productTitle"[^>]*>(.*?)</span>',h,re.S)
    o['title']=re.sub(r'\s+',' ',m.group(1)).strip() if m else None
    m=re.search(r'"priceAmount":([\d.]+)',h); o['price']=m.group(1) if m else None
    m=re.search(r'"listPrice":\{"amount":([\d.]+)',h); o['mrp']=m.group(1) if m else None
    i=h.find('Best Sellers Rank')
    if i>0:
        t=re.sub(r'<[^>]+>',' ',h[i:i+900]).replace('&nbsp;',' ').replace('&#0;','')
        o['bsr']=re.sub(r'\s+',' ',t)[:450]
    o['reviews']=re.findall(r'([\d,]+)\s*global ratings',h)[:3]
    m=re.search(r'([\d.]+) out of 5 stars',h); o['rating']=m.group(1) if m else None
    for pat in [r'Sold by\s*</a>\s*<a[^>]*>([^<]{2,60})', r'"displayName":"([^"]{2,60})"']:
        mm=re.search(pat,h)
        if mm: o['seller']=mm.group(1).strip(); break
    o['inStock']=('Add to cart' in h)
    o['oos']=('Currently unavailable' in h)
    o['fewleft']=re.findall(r'Only \d+ left',h)[:2]
    o['bestseller_badge']=('Best seller' in h or "Amazon's Choice" in h)
    return o
if __name__=='__main__':
    for u in sys.argv[1:]:
        try: print(json.dumps(parse(fetch(u)),ensure_ascii=False))
        except Exception as e: print(u,'ERR',repr(e))
