from collect import collect,records,ROOT
from urllib.parse import urlsplit,urldefrag
import re,json
def discover():
    seeds=json.loads((ROOT/'scraper/seeds.json').read_text())
    pages=collect(list(seeds))
    extra={}
    for url,p in pages.items():
        links=[urldefrag(l).url for l in p['links'] if urlsplit(l).hostname==urlsplit(url).hostname and re.search(r'dessert|dinner-menu|/menus?/?$|sweet[s.-]',l,re.I)]
        for l in list(dict.fromkeys(links))[:3]:
            if l not in seeds: extra[l]=seeds[url]
    for url,p in pages.items():
        if urlsplit(url).hostname=='perryssteakhouse.com':
            for link in p['links']:
                if re.fullmatch(r'https://perryssteakhouse\.com/locations/[a-z]{2}/[a-z-]+/[a-z-]+/',link) and link not in seeds:
                    extra[link]=link.split('/')[4].upper()
    pages.update(collect(list(extra)))
    seeds.update(extra)
    known={urldefrag(r['menu']).url for r in records()}
    hits=[]
    for url,p in pages.items():
        if url in known: continue
        for m in re.finditer(r"\bbananas?['’]?\s+foster\b",p['text'],re.I):
            hits.append(dict(url=url,searchArea=seeds[url],excerpt=p['text'][m.start():m.end()+115]))
            break
    out=dict(scanned=len(pages),errors={u:p['error'] for u,p in pages.items() if 'error' in p},leads=hits)
    (ROOT/'updates/leads.json').write_text(json.dumps(out,indent=2))
    print(len(pages),'pages attempted,',len(out['errors']),'unavailable,',len(hits),'leads')
if __name__=='__main__': discover()
