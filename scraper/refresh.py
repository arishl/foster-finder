"""Reconcile published data. Never clear a value when a source fails."""
import json, re, argparse, datetime, fcntl, os
from zoneinfo import ZoneInfo
from collect import ROOT,collect,records
from parse import hours, price, check_week, named_price
from discover import discover,DISH
from branches import discover_branches

OUT=ROOT/'updates'
OUT.mkdir(exist_ok=True)
def write(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    os.replace(tmp,path)

def validate(rows):
    ids=set()
    for r in rows:
        for k in 'id name city state address zone dish note menu hoursURL'.split():
            if not isinstance(r[k],str) or not r[k].strip(): raise ValueError(k)
        if r['id'] in ids: raise ValueError('duplicate '+r['id'])
        ids.add(r['id'])
        ZoneInfo(r['zone'])
        if not (18<r['lat']<72 and -180<r['lon']<-65): raise ValueError(r['id'])
        if not check_week(r['hours']) or (r.get('service') and not check_week(r['service'])): raise ValueError(r['id'])
        if not all(r[k].startswith('https://') for k in ['menu','hoursURL']): raise ValueError(r['id'])
        if r['price'] is not None and not 0<r['price']<1000: raise ValueError(r['id'])
    if not ids: raise ValueError('empty directory')

def reconcile(r,pages,today):
    m,h=pages[r['menu']],pages[r['hoursURL']]
    p=named_price(m['text'],r['dish']) if r.get('variant') else price(m['text'])
    if r.get('special'): p=None
    if r['id']=='bluegrass-highland-park':
        full=re.search(r'(?im)^bananas foster\n[^\n]+\nFull (\d+(?:\.\d\d)?) \(5 scoops\)',m['text'])
        p=float(full[1]) if full else None
    week=hours(h,r)
    changes={}
    review={}
    if p is None:
        review['price']=m.get('error') or 'price unavailable or ambiguous'
    elif r['price'] and abs(p/r['price']-1)>0.35:
        review['price']={'unusual price':p}
    else:
        if p!=r['price']:
            changes['price']=[r['price'],p]
            r['price']=p
        r['priceChecked']=today
    if not week:
        review['hours']=h.get('error') or 'no complete location-specific schedule'
    elif week!=r['hours'] and (r.get('service') or sum(a!=b for a,b in zip(week,r['hours']))>3):
        review['hours']={'verify changed schedule and dessert service':week}
    else:
        if week!=r['hours']:
            changes['hours']=[r['hours'],week]
            r['hours']=week
        r['hoursChecked']=today
    if not DISH.search(m['text']):
        review['dish']=m.get('error') or 'check menu or possible removal'
    return changes,review

def run(publish_only=False,expand=False):
    files=sorted((ROOT/'Data').glob('*.json'))
    sources={f:f.read_bytes() for f in files}
    groups={f:json.loads(b) for f,b in sources.items()}
    rows=[r for g in groups.values() for r in g]
    validate(rows)
    if expand:
        additions=list(discover_branches({r['hoursURL'] for r in rows}))
        if additions:
            target=ROOT/'Data/branches.json'
            groups.setdefault(target,[]).extend(additions)
            files=sorted(groups)
            rows.extend(additions)
            validate(rows)
            print('New locations:',[r['id'] for r in additions])
    if not publish_only:
        pages=collect(list(dict.fromkeys(r[k] for r in rows for k in ['menu','hoursURL'])))
        if all('error' in p for p in pages.values()): raise RuntimeError('No reachable sources. Check network access.')
        now=datetime.datetime.now(datetime.timezone.utc).isoformat()
        review,changes={},{}
        for r in rows:
            diff,flags=reconcile(r,pages,now[:10])
            if diff: changes[r['id']]=diff
            if flags: review[r['id']]=flags
        validate(rows)
        report=dict(at=now,restaurants=len(rows),states=sorted(set(r['state'] for r in rows)),
                    pricesChecked=sum('price' not in review.get(r['id'],{}) for r in rows),
                    hoursChecked=sum('hours' not in review.get(r['id'],{}) for r in rows),
                    changes=changes,review=review)
        if any(f.read_bytes()!=b for f,b in sources.items()): raise RuntimeError('Concurrent edits, retry')
        with (OUT/'history.jsonl').open('a') as log:
            log.write(json.dumps(dict(at=now,changes=changes))+'\n')
        for f,items in groups.items():
            if f not in sources or items!=json.loads(sources[f]): write(f,items)
        write(OUT/'report.json',report)
        print({k:v for k,v in report.items() if k not in ['review','changes','states']})
    order={'south':0,'west':1,'east':2,'chains':99}
    write(OUT/'directory.json',[r for f in sorted(files,key=lambda f:order.get(f.stem,3)) for r in groups[f]])
    print(len(rows),'locations,',len(set(r['state'] for r in rows)),'jurisdictions,',sum(r['price'] is not None for r in rows),'prices')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--publish-only',action='store_true')
    parser.add_argument('--discover',action='store_true')
    args=parser.parse_args()
    with (OUT/'.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run(args.publish_only,args.discover and not args.publish_only)
        if args.discover: discover()
