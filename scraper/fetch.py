"""Fetch public menus and hours, at most one request per second per host."""
from html.parser import HTMLParser
from pathlib import Path
import json, re, time, threading, socket, ipaddress, hashlib, subprocess, shutil
from urllib.parse import urlsplit, urljoin, urldefrag
from urllib.request import build_opener, HTTPRedirectHandler, Request
from urllib.error import HTTPError
from urllib.robotparser import RobotFileParser
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.build' / 'pages'
CACHE.mkdir(exist_ok=True, parents=True)
locks = defaultdict(threading.RLock)
last = defaultdict(float)
rules = {}
agent = 'FosterFinder'
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def download(url, robots=False, hops=0):
    p = urlsplit(url)
    if hops > 4 or p.scheme != 'https' or not p.hostname or p.username or p.port not in (None,443):
        raise ValueError('unsupported URL')
    if not all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(p.hostname,443)):
        raise ValueError('nonpublic address')
    origin = 'https://' + p.netloc
    with locks[origin]:
        if not robots and origin not in rules:
            rp = RobotFileParser()
            try:
                raw = download(origin+'/robots.txt',True)
                rp.parse(raw.decode(errors='replace').splitlines())
            except HTTPError as e:
                if e.code not in (404,410): raise
                rp.parse([])
            rules[origin] = rp
        delay = 1
        if not robots:
            rp = rules[origin]
            if not rp.can_fetch(agent,url): raise ValueError('robots excluded')
            delay = max(1,rp.crawl_delay(agent) or 0)
            if delay > 30: raise ValueError('long crawl delay')
        time.sleep(max(0,last[origin] + delay - time.monotonic()))
        last[origin] = time.monotonic()
        try:
            with build_opener(NoRedirect).open(Request(url, headers={'User-Agent':agent+'/1.0 (restaurant directory)'}),timeout=12) as response:
                data = response.read(12_000_001)
                if len(data)>12_000_000: raise ValueError('size limit')
                return data
        except HTTPError as e:
            if e.code not in (301,302,303,307,308): raise
            target = urljoin(url,e.headers['Location'])
    return download(target,robots,hops+1)

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.links, self.structured = [], [], []
        self.script = None
        self.hidden = False
    def handle_starttag(self,tag,attrs):
        attrs = dict(attrs)
        if tag in ['style','script']:
            self.hidden=True
            if 'ld+json' in (attrs.get('type') or ''): self.script=[]
        if tag in ['div','p','br','li','tr','h1','h2','h3','h4','h5','h6','section']: self.parts.append('\n')
        if tag=='a' and attrs.get('href'): self.links.append(attrs['href'])
    def handle_endtag(self,tag):
        if tag in ['style','script']:
            if self.script is not None:
                try: self.structured.append(json.loads(''.join(self.script)))
                except ValueError: pass
                self.script=None
            self.hidden=False
        if tag in ['div','p','li','tr','h1','h2','h3','h4','h5','h6','section']: self.parts.append('\n')
    def handle_data(self,s):
        if self.script is not None: self.script.append(s)
        elif not self.hidden: self.parts.append(s+' ')

def page(url):
    url = urldefrag(url).url
    path = CACHE / (hashlib.sha256(url.encode()).hexdigest()+'.json')
    if path.exists() and time.time()-path.stat().st_mtime < 6*3600:
        return json.loads(path.read_text())
    data=download(url)
    doc=Page()
    if data.startswith(b'%PDF'):
        text=subprocess.run([shutil.which('pdftotext') or '/opt/homebrew/bin/pdftotext','-layout','-','-'],input=data,capture_output=True,check=True,timeout=15).stdout.decode(errors='replace')
    else:
        doc.feed(data.decode(errors='replace'))
        text=''.join(doc.parts)
    lines=[' '.join(line.split()) for line in text.splitlines() if line.strip()]
    result=dict(text='\n'.join(lines),structured=doc.structured,links=list(dict.fromkeys(urljoin(url,l) for l in doc.links)))
    path.write_text(json.dumps(result))
    return result
