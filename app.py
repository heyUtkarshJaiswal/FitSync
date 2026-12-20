from flask import Flask, request, jsonify, render_template
import requests, socket, ipaddress, json, re
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
from catalog import connect, lookup
app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=4*1024*1024

def fetch(url):
    for _ in range(5):
        p=urlparse(url)
        if p.scheme not in ('http','https') or not p.hostname or p.username or p.password or p.port not in (None,80,443): raise ValueError('Enter a public product URL.')
        if any(not ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(p.hostname,p.port or 443)): raise ValueError('Private network URLs are not allowed.')
        with requests.get(url,headers={'User-Agent':'FitSync/1.0 (product metadata reader)','Accept':'text/html'},timeout=12,allow_redirects=False,stream=True) as r:
            if r.is_redirect:
                url=urljoin(url,r.headers['Location']); continue
            r.raise_for_status()
            data=bytearray()
            for chunk in r.iter_content(65536):
                data.extend(chunk)
                if len(data)>4000000: raise ValueError('Page is too large.')
            return BeautifulSoup(bytes(data),'html.parser'),url
    raise ValueError('Too many redirects.')

def products(x):
    if isinstance(x,list):
        for v in x: yield from products(v)
    elif isinstance(x,dict):
        t=x.get('@type',[])
        if 'Product' in ([t] if isinstance(t,str) else t): yield x
        for v in x.values():
            if isinstance(v,(dict,list)): yield from products(v)

@app.get('/api/brands')
def brands():
    with connect() as db: return jsonify([dict(r) for r in db.execute('SELECT * FROM brands ORDER BY name')])
@app.post('/api/catalog')
def catalog():
    return jsonify(lookup(request.json.get('url','')))
@app.get('/')
def home(): return render_template('index.html')
@app.post('/api/product')
def product():
    try:
        url=request.json.get('url',''); soup,url=fetch(url)
        def meta(k):
            el=soup.find('meta',attrs={'property':k}) or soup.find('meta',attrs={'name':k}); return el.get('content','') if el else ''
        p={}
        for s in soup.find_all('script',type='application/ld+json'):
            try:
                p=next(products(json.loads(s.get_text())),{})
                if p: break
            except (ValueError,TypeError): pass
        img=p.get('image') or meta('og:image'); img=img[0] if isinstance(img,list) and img else img; img=img.get('url','') if isinstance(img,dict) else img
        brand=p.get('brand',''); brand=brand.get('name','') if isinstance(brand,dict) else brand
        charts=[]
        for table in soup.find_all('table'):
            rows=[[c.get_text(' ',strip=True) for c in tr.find_all(['th','td'])] for tr in table.find_all('tr')]; rows=[r for r in rows if r]
            if rows and re.search(r'chest|waist|hip|inseam|bust|shoulder',str(rows[0]),re.I): charts.append(rows)
        name=p.get('name') or meta('og:title') or ''
        if not name: raise ValueError('No product metadata found. Use the manual fallback.')
        return jsonify(name=name,brand=brand or urlparse(url).hostname,image=urljoin(url,img) if isinstance(img,str) and img else '',description=BeautifulSoup(str(p.get('description') or meta('og:description')),'html.parser').get_text(' ')[:2000],material=p.get('material',''),fit=p.get('fit',''),charts=charts[:5],url=url,catalog=lookup(url))
    except Exception as e: return jsonify(error='Could not retrieve this product. The site may block access, or the URL may be invalid. Use the screenshot/manual fallback.'),422
if __name__=='__main__': app.run(port=5000)
