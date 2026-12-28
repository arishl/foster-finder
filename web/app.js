'use strict'
const $=id=>document.getElementById(id)
const icons={
 search:'M21 21l-5-5 M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0',
 heart:'M12 21 3 12C-3 4 7 0 12 7 17 0 27 4 21 12Z',
 location:'M21 3 3 11l8 2 2 8Z',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 6v6l4 2',
 price:'M12 2v20M17 7C17 2 7 3 7 8s10 3 10 8-10 5-10 0',
 arrow:'M5 19 19 5M6 5h13v13',close:'M5 5l14 14M5 19 19 5'
}
const icon=k=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[k]+'"/></svg>'
document.querySelectorAll('[data-icon]').forEach(e=>e.innerHTML=icon(e.dataset.icon))
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const chicago=[41.882,-87.629],days=['Sun','Mon','Tue','Wed','Thu','Fri','Sat']
let rows=[],origin=null,request=0,notice='',liked=new Set()
try{liked=new Set(JSON.parse(localStorage.getItem('favorites')||'[]'))}catch{}
const enabled=id=>$(id).getAttribute('aria-pressed')==='true'
const set=(id,on)=>$(id).setAttribute('aria-pressed',String(on))
function distance([lat,lon],r){
 const rad=Math.PI/180
 return 7918*Math.asin(Math.sqrt(Math.sin((r.lat-lat)*rad/2)**2+Math.cos(lat*rad)*Math.cos(r.lat*rad)*Math.sin((r.lon-lon)*rad/2)**2))
}
function clock(m){return (Math.floor(m/60)%12||12)+(m%60?':'+String(m%60).padStart(2,'0'):'')+(m%1440>=720?' PM':' AM')}
function split(slot){
 const [a,b,c,d]=slot.split(/[-:]/).map(Number),start=a*60+b,end=c*60+d
 return [start,end+(end<=start?1440:0)]
}
const formatters=new Map()
function statusAt(r,date=new Date()){
 if(!formatters.has(r.zone))formatters.set(r.zone,new Intl.DateTimeFormat('en-US',{timeZone:r.zone,weekday:'short',hour:'numeric',minute:'numeric',hourCycle:'h23'}))
 const t=Object.fromEntries(formatters.get(r.zone).formatToParts(date).map(x=>[x.type,x.value]))
 const minutes=Number(t.hour)*60+Number(t.minute),today=days.indexOf(t.weekday)
 for(let i=-1;i<=7;i++){
  const day=(today+i+7)%7
  for(const slot of (r.service||r.hours)[day]){
   const [a,b]=split(slot),m=minutes-i*1440
   if(m<a)return [false,'Opens '+(i?days[day]+' ':'')+clock(a)]
   if(m<b)return [true,'Until '+clock(b)]
  }
 }
 return [false,'Check hours']
}
function cost(r){
 if(r.price==null)return 'Price unlisted'
 const unit=r.priceUnit||(r.dish.endsWith('for Two')?'forTwo':/per person/i.test(r.note)?'eachMinTwo':'dish')
 return '$'+(Number.isInteger(r.price)?r.price:r.price.toFixed(2))+({each:' each',eachMinTwo:' each · min 2',forTwo:' for two'}[unit]||'')
}
const norm=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f’']/g,'').replace(/[, .-]+/g,' ').trim()
const states={IL:'Illinois',LA:'Louisiana',NY:'New York',WA:'Washington',OR:'Oregon',TX:'Texas',FL:'Florida',TN:'Tennessee',IN:'Indiana',CA:'California',NV:'Nevada',HI:'Hawaii'}
function search(){
 const q=norm($('q').value)
 const chi=/^(chicago|chciago|chicgao|chigaco|chicag|chicago area|chicagoland|chi|606\d\d)( il| illinois)?$/.test(q)
 const center=origin||(chi?chicago:null)
 const code=rows.some(r=>r.state.toLowerCase()===q)
 const results=rows.filter(r=>chi||!q||(code?r.state.toLowerCase()===q:norm([r.city,r.state,r.stateName||states[r.state]||'',r.name,r.address].join(' ')).includes(q)))
 .map(r=>({r,dist:center?distance(center,r):null,status:statusAt(r)}))
 .filter(x=>(!chi||x.dist<=40)&&(!enabled('saved')||liked.has(x.r.id))&&(!enabled('open')||x.status[0]))
 .sort((a,b)=>(enabled('cheap')?((a.r.price??999)-(b.r.price??999)):0)||(a.dist-b.dist))
 return {results,center,chi}
}
function links(r){
 const address=encodeURIComponent(r.address+', '+r.city+', '+r.state+', USA')
 const maps=/iPhone|iPad|Macintosh/.test(navigator.userAgent)?'https://maps.apple.com/?daddr=':'https://www.google.com/maps/dir/?api=1&destination='
 return '<div class="actions"><button data-detail="'+r.id+'">Hours</button><a href="'+esc(r.menu)+'" target="_blank" rel="noopener">Menu '+icon('arrow')+'</a><a class="route" href="'+maps+address+'">'+icon('location')+' Directions</a></div>'
}
function statusLine([on,msg]){return '<div class="status"><b class="'+(on?'on':'')+'">'+(on?'Open':'Closed')+'</b> · '+msg+'</div>'}
function show(){
 const {results,center,chi}=search()
 $('title').textContent=enabled('saved')?'Saved spots':origin?'Nearest first':chi?'Chicago area':$('q').value?'Search results':'United States'
 $('summary').textContent=notice||results.length+' '+(results.length===1?'restaurant':'restaurants')+(center?' · Miles from '+(origin?'your location':'downtown Chicago'):' · Local hours')
 $('list').innerHTML=results.map(({r,dist,status},i)=>'<article><div class="info"><span class="art a'+i%3+'"></span><div><h3><button data-detail="'+r.id+'">'+esc(r.name)+'</button></h3><p class="address">'+esc(r.city+', '+r.state)+(dist!=null?' · '+dist.toFixed(1)+' mi':'')+'</p><div class="cost">'+cost(r)+'</div>'+statusLine(status)+'</div></div><button class="save" data-like="'+r.id+'" aria-label="Save '+esc(r.name)+'" aria-pressed="'+liked.has(r.id)+'">'+icon('heart')+'</button>'+links(r)+'</article>').join('')||'<article><h3>No matches</h3><p>Try a different city or clear your filters.</p><button class="source" data-reset="yes">Explore all restaurants</button></article>'
}
function week(r,times,label){
 const day=new Intl.DateTimeFormat('en-US',{weekday:'short',timeZone:r.zone}).format(new Date())
 return '<h4>'+label+' · local time</h4>'+times.map((slots,i)=>'<div class="hours" '+(days[i]===day?'style="font-weight:700;color:var(--green)"':'')+'>'+days[i]+'<span>'+(slots.map(s=>split(s).map(clock).join(' – ')).join('<br>')||'Closed')+'</span></div>').join('')
}
function details(r){
 $('sheet').innerHTML='<button class="close" aria-label="Close" data-close="yes">'+icon('close')+'</button><div class="art a1"></div><h2>'+esc(r.name)+'</h2>'+statusLine(statusAt(r))+'<p>'+esc(r.address+', '+r.city+', '+r.state)+'</p><b>'+esc(r.dish)+' · '+cost(r)+'</b><p>'+esc(r.note)+'</p>'+links(r)+(r.service?week(r,r.service,'Estimated dessert hours'):'')+week(r,r.hours,'Restaurant hours')+'<p><small>Regular schedule only. Confirm dessert availability before going.'+(r.priceChecked?' Price checked '+r.priceChecked+'.':'')+(r.hoursChecked?' Hours checked '+r.hoursChecked+'.':'')+'</small></p><a class="source" target="_blank" rel="noopener" href="'+esc(r.hoursURL)+'">Published hours ↗</a>'+(r.phone?'<a class="source" href="tel:+1'+r.phone+'">Call restaurant</a>':'')
 $('sheet').querySelector('[data-detail]').remove()
 $('detail').showModal()
 $('detail').scrollTop=0
}
function reset(){origin=null;notice='';request++;$('q').value='';['open','saved','cheap'].forEach(id=>set(id,false));show()}
$('all').onclick=reset
$('search').onsubmit=e=>{e.preventDefault();$('q').blur();show()}
$('q').oninput=()=>{origin=null;notice='';request++;show()}
$('q').onfocus=()=>{if($('q').value==='Chicago')$('q').select()}
for(const id of ['open','cheap','saved'])$(id).onclick=()=>{set(id,!enabled(id));show()}
$('locate').onclick=()=>{
 const n=++request
 const fail=()=>{if(request===n){notice='Location unavailable. Enter a city or state.';show()}}
 if(!navigator.geolocation)return fail()
 notice='Finding your location…';show()
 navigator.geolocation.getCurrentPosition(({coords})=>{
 if(n!==request)return
 origin=[coords.latitude,coords.longitude];notice='';$('q').value='';set('cheap',false);show()
 },fail,{timeout:10000,maximumAge:60000})
}
document.onclick=e=>{
 const d=e.target.closest('button')?.dataset||{}
 if(d.reset)reset()
 if(d.close||e.target===$('detail'))$('detail').close()
 if(d.detail)details(rows.find(r=>r.id===d.detail))
 if(d.like){
  if(liked.has(d.like))liked.delete(d.like);else liked.add(d.like)
  try{localStorage.setItem('favorites',JSON.stringify([...liked]))}catch{}
  show()
 }
}
$('q').value=new URLSearchParams(location.search).get('q')??'Chicago'
async function load(){
 try{
  const response=await fetch('directory.json',{cache:'no-cache'})
  if(!response.ok)throw Error()
  rows=await response.json()
  show()
 }catch{if(!rows.length)$('summary').textContent='Could not load restaurants. Refresh to retry.'}
}
load()
setInterval(()=>{if(rows.length&&!document.hidden)show()},60000)
document.addEventListener('visibilitychange',()=>{if(!document.hidden)load()})
