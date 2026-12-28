from fetch import ROOT,page
import json,concurrent.futures
def records():
    return [r for path in sorted((ROOT/'Data').glob('*.json')) for r in json.loads(path.read_text())]
def collect(urls):
    def one(u):
        try: return page(u)
        except Exception as e: return dict(error=str(e),text='',structured=[],links=[])
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        return dict(zip(urls,pool.map(one,urls)))
if __name__=='__main__':
    urls=list(dict.fromkeys(r[k] for r in records() for k in ['menu','hoursURL']))
    pages=collect(urls)
    for url,p in pages.items(): print(url,p.get('error') or len(p['text']))
