"""Find candidate menus. Only verified branch adapters may publish directly."""
from collect import collect,records,ROOT
from urllib.parse import urlsplit,urldefrag,unquote
from parse import nodes,price
import re,json

DISH=re.compile(r"\bbanana(?:['’]?s)?['’]?[-\s]+foster(?:['’]s)?\b",re.I)
VARIANT=re.compile(r'^\s*(?:bread pudding|cake|cheesecake|martini|pancakes?|french toast|waffles?|butter cake|cone|sauce)\b',re.I)
CDNS=('getbento.com','squarespace.com','wixstatic.com','popmenucloud.com','spotapps.co','images.ctfassets.net')

def menu_links(url,p):
    host=urlsplit(url).hostname.removeprefix('www.')
    links=list(p['links'])
    for obj in nodes(p['structured']):
        for key in ['hasMenu','menu']:
            items=obj.get(key,[])
            for item in items if isinstance(items,list) else [items]:
                if isinstance(item,dict): item=item.get('url')
                if isinstance(item,str): links.append(item)
    ranked={}
    for link in links:
        link=urldefrag(link).url
        dest=urlsplit(link)
        if dest.scheme!='https' or not dest.hostname or len(link)>500:continue
        path=unquote(dest.path).lower()
        if re.search(r'(wedding|catering|beverage|cocktail|wine-list|kids|\.jpg|\.png|\.zip|\.mp4)',path): continue
        if dest.hostname.removeprefix('www.')!=host and not (path.endswith('.pdf') and any(dest.hostname==cdn or dest.hostname.endswith('.'+cdn) for cdn in CDNS)):continue
        if re.search('dessert|sweet|dolci|after-dinner|bananas?-foster',path):ranked[link]=0
        elif re.search('brunch|breakfast|dinner|food-menu|dining-menu',path):ranked[link]=1
        elif re.search(r'menus?|dining|/food/|\.pdf$',path):ranked[link]=2
    return sorted(ranked,key=ranked.get)

def evidence(p):
    text=p['text']
    for item in nodes(p['structured']):
        if item.get('@type')=='MenuItem' and isinstance(item.get('name'),str):
            text+='\n'+item['name']
            offer=item.get('offers')
            if isinstance(offer,dict) and offer.get('price'):text+='\n$'+str(offer['price'])
    matches=list(DISH.finditer(text))
    if not matches: return None
    def rank(m):
        return (bool(VARIANT.match(text[m.end():])),m.start()>0 and text[m.start()-1]!='\n')
    match=min(matches,key=rank)
    return dict(excerpt=text[match.start():match.end()+115],possibleVariation=rank(match)[0],priceCandidate=price(text))

def discover():
    seeds=json.loads((ROOT/'scraper/seeds.json').read_text())
    known=set()
    for r in records():
        known.add(urldefrag(r['menu']).url)
        area={'IL':'Chicagoland','WA':'Puget Sound','CA':'Bay Area'}.get(r['state'])
        if area and (r['state']!='CA' or 37<r['lat']<38.6):
            for key in ['menu','hoursURL']:seeds[urldefrag(r[key]).url]=area
    pages=collect(list(seeds))
    frontier=list(seeds)
    for depth in range(2):
        extra={}
        for url in frontier:
            p=pages[url]
            if depth and seeds[url] not in ('Chicagoland','Puget Sound','Bay Area'):continue
            links=[l for l in menu_links(url,p) if l not in pages and l not in extra]
            for link in links[:2 if depth else 4]: extra[link]=seeds[url]
            if urlsplit(url).hostname=='perryssteakhouse.com':
                for link in p['links']:
                    if re.fullmatch(r'https://perryssteakhouse\.com/locations/[a-z]{2}/[a-z-]+/[a-z-]+/',link) and link not in pages:
                        extra[link]=link.split('/')[4].upper()
        frontier=list(extra)
        pages.update(collect(frontier))
        seeds.update(extra)
    hits=[]
    for url,p in pages.items():
        if url in known:continue
        proof=evidence(p)
        if proof:hits.append(dict(url=url,searchArea=seeds[url],**proof))
    out=dict(scanned=len(pages),errors={u:p['error'] for u,p in pages.items() if 'error' in p},leads=hits)
    (ROOT/'updates/leads.json').write_text(json.dumps(out,indent=2))
    print(len(pages),'pages attempted,',len(out['errors']),'unavailable,',len(hits),'leads')
if __name__=='__main__': discover()
