"""Conservative, whole-dish and whole-week parsers. None means review."""
import re

DAYS='sunday monday tuesday wednesday thursday friday saturday'.split()
DISH=r"(?:World Famous |Brennan['’]s |Hawaiian Apple )?Banana(?:['’]?s)?['’]?\s+Foster"
QUAL=r'(?: for (?:two|2)| \(for 2 or more\))?'
MONEY=r'(\d{1,3}(?:\.\d\d)?)(?![\d.])'
def price(text):
    amounts=set()
    text=text.replace("World Famous Bananas Foster Photo World Famous", "World Famous")
    text=re.sub(r"(?i)(bananas? foster)(?:\*| \(gluten free\. vegetarian\))",r"\1",text)
    text=text.replace("\n(minimum 2 orders)\n","\n")
    for match in re.finditer('^'+DISH+QUAL+r'(?=[ \n$–~-]|$)',text,re.I|re.M):
        tail=text[match.end():].lstrip(' –~-$')
        m=re.match(MONEY+r'(?: *$| +(?:per person|each|GF|for two)\b)',tail,re.I|re.M)
        if not m and tail.startswith('\n'):
            m=re.match(r'\n[ ~$]*'+MONEY+r'(?: *$| +per person)',tail,re.I|re.M)
            if not m:
                m=re.match(r'\n[^\d$\n]{8,180}(?:\n\$? *| (?=\d))'+MONEY+r'(?: *$| per person)',tail,re.I|re.M)
        if m: amounts.add(float(m[1]))
    if len(amounts)==1 and 3 <= min(amounts) <= 200:
        return amounts.pop()

def nodes(x):
    if isinstance(x,list):
        for y in x: yield from nodes(y)
    elif isinstance(x,dict):
        yield x
        for y in x.values(): yield from nodes(y)

def check_week(week):
    if len(week)!=7: return None
    for slots in week:
        prev=-1
        for slot in slots:
            if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d',slot): return None
            a,b=map(lambda t:int(t[:2])*60+int(t[3:]),slot.split('-'))
            if a<prev or a==b: return None
            prev=b if b>a else b+1440
            if prev-a>1200: return None
    return week

def schema(obj):
    week=[[] for _ in DAYS]
    seen=set()
    for s in obj['openingHoursSpecification']:
        if not isinstance(s,dict) or 'validFrom' in s or 'validThrough' in s: return None
        days=s.get('dayOfWeek',[])
        if not days: return None
        for day in days if isinstance(days,list) else [days]:
            i=DAYS.index(day.split('/')[-1].lower())
            seen.add(i)
            a,b=s['opens'][:5],s['closes'][:5]
            if a==b=='00:00': continue
            week[i].append(a+'-'+b)
    if len(seen)==7: return check_week([sorted(set(x)) for x in week])

def perrys(text):
    def clock(s):
        h,_,m=s[:-2].strip().partition(':')
        return '%02d:%02d'%(int(h)%12+12*(s.endswith('pm')),int(m or '0'))
    t=text.lower().replace('.','').replace('–','-')
    hour=r'(\d{1,2}(?::\d\d)? *[ap]m)'
    week=[[] for _ in DAYS]
    for a,b,start,end in re.findall(r'^(\w+)(?: *- *(\w+))? *\(dine-in & to-go\)\s*'+hour+' *- *'+hour,t,re.M):
        for i in range(DAYS.index(a),DAYS.index(b or a)+1):
            week[i].append(clock(start)+'-'+clock(end))
    if all(week): return check_week(week)

def hours(doc,r):
    try:
        if r['hoursURL'].startswith('https://www.eddiemerlots.com/'):
            return dinner_hours(doc['text'])
        if 'perryssteakhouse.com/locations/' in r['hoursURL']:
            return perrys(doc['text'])
        matches=[]
        for obj in nodes(doc['structured']):
            if 'openingHoursSpecification' not in obj: continue
            addr=obj.get('address',{})
            if not isinstance(addr,dict): continue
            street=addr.get('streetAddress','')
            if not street or street.split()[0]!=r['address'].split()[0]: continue
            if addr.get('addressLocality','').lower()!=r['city'].lower(): continue
            matches.append(schema(obj))
        if len(matches)==1: return matches[0]
    except (ValueError,KeyError,TypeError,AttributeError,IndexError): return None

def dinner_hours(text):
    """Parse the dinner block only, never happy hour or special events."""
    block=re.search(r'(?im)^dinner\s*\n((?:[^\n]*[ap]m *\n?){2,7})',text)
    if not block: return None
    week=[[] for _ in DAYS]
    def clock(t):
        hh,mm=t[:-2].strip().split(':')
        return '%02d:%02d'%(int(hh)%12+12*t.endswith('pm'),int(mm))
    for line in block[1].lower().replace('–','-').splitlines():
        m=re.fullmatch(r'(\w+)(?: *- *(\w+))?:? *(\d{1,2}:\d\d *[ap]m) *- *(\d{1,2}:\d\d *[ap]m) *',line)
        if not m or m[1] not in DAYS or (m[2] and m[2] not in DAYS):return None
        start,end=DAYS.index(m[1]),DAYS.index(m[2] or m[1])
        for offset in range((end-start)%7+1):
            week[(start+offset)%7].append(clock(m[3])+'-'+clock(m[4]))
    if all(week):return check_week(week)


def named_price(text,dish):
    """Require the exact variant and an explicit dollar price, never a nearby dish."""
    title=r"\s+".join(re.escape(word) for word in dish.split())
    matches=re.findall(r"^"+title+r"[ \t]*(?:[-–:] *|\n)?\$ *"+MONEY+r" *$",text,re.I|re.M)
    values=set(map(float,matches))
    if len(values)==1 and 3<=min(values)<=200:
        return values.pop()
