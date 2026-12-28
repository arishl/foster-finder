"""Discover branches through the public location directory and linked dessert menus."""
import re, datetime
from collect import collect
from parse import nodes, price, dinner_hours

BASE='https://www.eddiemerlots.com/'
ZONES={'IL':('Illinois','Chicago'),'CO':('Colorado','Denver'),'PA':('Pennsylvania','New_York'),
       'VA':('Virginia','New_York'),'MA':('Massachusetts','New_York'),'MI':('Michigan','Detroit'),
       'OH':('Ohio','New_York'),'IN':('Indiana','Indiana/Indianapolis')}

def discover_branches(known):
    index=BASE+'location-search/'
    urls=collect([index])[index]['links']
    branches=sorted({l.split('/menus/')[0]+'/' for l in urls
                     if re.fullmatch(re.escape(BASE)+r'[a-z-]+/menus/dinnermenu/',l)})
    pending={}
    for link,page in collect([u for u in branches if u not in known]).items():
        week=dinner_hours(page['text'])
        if not week: continue
        for obj in nodes(page['structured']):
            if obj.get('@type')!='Restaurant' or obj.get('url','').rstrip('/')!=link.rstrip('/'): continue
            address=obj.get('address',{}).get('streetAddress','')
            match=re.fullmatch(r'(.+?),\s*([^,]+),\s*([A-Z]{2})\s+\d{5}\s*',address)
            geo=obj.get('geo',{})
            if not match or not geo.get('latitude') or not geo.get('longitude'): continue
            street,city,state=match.groups()
            if state not in ZONES: continue
            name,tz=ZONES[state]
            for menu in obj.get('hasMenu',[]):
                url=menu.get('url','')
                if menu.get('name')!='Dessert Menu' or not url.startswith(link+'menus/'): continue
                pending[url]=dict(id='eddie-merlots-'+link.rstrip('/').split('/')[-1],name='Eddie Merlot’s',
                    city=city,state=state,stateName=name,address=street,lat=float(geo['latitude']),lon=float(geo['longitude']),
                    phone=re.sub(r'\D','',obj.get('telephone','')),zone='America/'+tz,
                    dish='Bananas Foster',priceUnit='dish',menu=url,hoursURL=link,hours=week,
                    note='Listed on the dessert menu. Regular dinner hours shown.')
    today=datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    for url,doc in collect(list(pending)).items():
        amount=price(doc['text'])
        if amount and re.search(r'(?im)^Bananas Foster\n[^\n]*rum[^\n]*ice cream',doc['text']):
            yield dict(pending[url],price=amount,priceChecked=today,hoursChecked=today)
