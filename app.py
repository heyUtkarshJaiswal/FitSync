from flask import Flask, request, jsonify, render_template
import requests, socket, ipaddress, json, re, http.client, ssl, time
from urllib.parse import urlparse, urljoin
from bs4 import BeautifulSoup
from catalog import connect, lookup
app=Flask(__name__)
app.config['MAX_CONTENT_LENGTH']=4*1024*1024

def fetch(url):
    deadline = time.monotonic() + 25
    for _ in range(5):
        p = urlparse(url)
        if p.scheme not in ('http','https') or not p.hostname or p.username or p.password or p.port not in (None,80,443):
            raise ValueError('Enter a public product URL.')
        port = p.port or (443 if p.scheme == 'https' else 80)
        addresses = socket.getaddrinfo(p.hostname, port, type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
            raise ValueError('Private network URLs are not allowed.')
        # Connect only to the validated numeric address; preserve TLS hostname.
        address = addresses[0][4][0]
        remaining = deadline - time.monotonic()
        if remaining <= 0: raise TimeoutError()
        cls = http.client.HTTPSConnection if p.scheme == 'https' else http.client.HTTPConnection
        conn = cls(p.hostname, port, timeout=min(8, remaining))
        conn._create_connection = lambda addr, timeout=None, source_address=None: socket.create_connection((address, port), timeout, source_address)
        try:
            target = p.path or '/'
            if p.query: target += '?' + p.query
            conn.request('GET', target, headers={'User-Agent':'FitSync/1.0 (product metadata reader)','Accept':'text/html','Accept-Encoding':'identity'})
            response = conn.getresponse()
            if response.status in (301,302,303,307,308):
                location = response.getheader('Location')
                if not location: raise ValueError('Invalid redirect.')
                url = urljoin(url, location)
                continue
            if response.status != 200: raise ValueError('Product unavailable.')
            if 'text/html' not in response.getheader('Content-Type','').lower(): raise ValueError('Not an HTML page.')
            data = bytearray()
            while True:
                if time.monotonic() >= deadline: raise TimeoutError()
                chunk = response.read1(65536)
                if not chunk: break
                data.extend(chunk)
                if len(data)>4000000: raise ValueError('Page is too large.')
            return BeautifulSoup(bytes(data),'html.parser'),url
        finally:
            conn.close()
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
