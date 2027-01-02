/* Koszt przejazdu dla pasażera. Mapa: OpenStreetMap, trasa: OSRM, adresy: Nominatim. */
const trip={km:'',odoA:'',odoB:'',cons:'',price:'',extra:'',people:1,round:false,from:'',to:'',tank:1,car:0,pts:[],line:null,oneWay:0};
const pnum=x=>parseFloat(String(x).replace(/\s/g,'').replace(',','.'))||0;
const store={get:k=>{try{return localStorage.getItem(k)||''}catch{return''}},set:(k,v)=>{try{localStorage.setItem(k,v)}catch{}}};
let mapBox,map,layer,routeNo=0;

function tripDefaults(){
  const T=totals(),t=trip.tank,tk=T.tanks[t];
  const cons=tk?.d?tk.l/tk.d*100:T.avg[t];
  const last=T.f.filter(x=>x.tank===t&&x.total).at(-1);
  trip.cons=cons?cons.toFixed(1):'';
  trip.price=last?(last.total/last.liters).toFixed(2):'';
}
function calc(){
  const km=pnum(trip.km)*(trip.round?2:1),liters=km*pnum(trip.cons)/100,fuel=liters*pnum(trip.price);
  const total=fuel+pnum(trip.extra),people=Math.max(1,Math.round(pnum(trip.people)));
  return{km,liters,fuel,total,people,each:total/people,ok:km>0&&fuel>0};
}
const field=(k,label,hint,mode='decimal')=>`<label>${label}<input data-t="${k}" value="${esc(trip[k])}" placeholder="${hint}" inputmode="${mode}" autocomplete="off"></label>`;

function tripView(V){
  if(sub.trip==='debts')return debtsView(V);
  if(trip.car!==car){Object.assign(trip,{car,tank:1});tripDefaults()}
  V.innerHTML=seg('trip',[['calc','Kalkulator'],['debts','Kto mi wisi']])+`<div class="cols"><div>${favChips()}<section class="hero ride" id="sum"></section>
  <div class="sec"><span>Trasa</span></div><div class="group">
    ${field('from','Skąd','opcjonalnie','text')}${field('to','Dokąd','opcjonalnie','text')}${field('km','Kilometry w jedną stronę','km')}
    <label class="check">W obie strony<input type="checkbox" data-t="round" ${trip.round?'checked':''}></label></div>
  <button class="wide" id="mapBtn">${mapBox?'Ukryj mapę':'Wyznacz na mapie'}</button><div id="mapSlot"></div>
  </div><div><div class="sec"><span>Albo z licznika (cała przejechana trasa)</span></div><div class="group">${field('odoA','Licznik przed','km')}${field('odoB','Licznik po','km')}</div>
  <div class="sec"><span>Paliwo i podział</span></div><div class="group">
    ${vehicle().fuel2?`<label>Paliwo<select data-t="tank"><option value="1">${esc(fuelName(1))}</option><option value="2" ${trip.tank===2?'selected':''}>${esc(fuelName(2))}</option></select></label>`:''}
    ${field('cons','Spalanie l/100 km','wpisz')}${field('price','Cena za litr','zł')}${field('extra','Parking, opłaty','zł')}${field('people','Na ile osób dzielimy','1','numeric')}
    <label>Mój numer do BLIK<input id="blik" value="${esc(store.get('blik'))}" placeholder="opcjonalnie" inputmode="tel"></label></div>
  <button class="cta" id="send">Wyślij kumplowi</button>
  <button class="wide" id="saveRide" style="margin-top:12px">Zapisz: kto mi wisi</button><button class="wide" id="saveRoute">⭐ Zapisz jako ulubioną trasę</button></div></div>`;
  if(mapBox){$('#mapSlot').append(mapBox);setTimeout(()=>map.invalidateSize(),50)}
  tripSum();
}
function tripSum(){
  const c=calc();
  $('#sum').innerHTML=`<small>${c.people>1?'Na osobę':'Do zapłaty'}</small><div class="num">${c.ok?nf(c.each):'–'}<span>zł</span></div>
    <div class="trio"><div><b>${nf(c.km,c.km%1?1:0)} km</b><small>trasa</small></div><div><b>${nf(c.liters)} l</b><small>paliwa</small></div><div><b>${zl(c.total)}</b><small>razem</small></div></div>`;
}
function summary(){
  const c=calc(),blik=store.get('blik').trim();
  const where=[trip.from,trip.to].map(x=>x.trim()).filter(Boolean).join(' → ');
  const rows=[['Dystans',`${nf(c.km,c.km%1?1:0)} km${trip.round?' (w obie strony)':''}`],
    ['Spalanie',`${nf(pnum(trip.cons),1)} l/100 km`],['Paliwo',`${nf(c.liters)} l × ${zl(pnum(trip.price))} = ${zl(c.fuel)}`]];
  if(pnum(trip.extra))rows.push(['Parking, opłaty',zl(pnum(trip.extra))]);
  if(c.people>1)rows.push(['Razem',zl(c.total)],['Podział',`na ${c.people} os.`]);
  const head=c.people>1?'Na osobę':'Do zapłaty';
  const text=['🚗 Koszt przejazdu'+(where?': '+where:''),...rows.map(r=>r.join(': ')),`${head}: ${zl(c.each)}`,blik&&`BLIK na telefon: ${blik}`].filter(Boolean).join('\n');
  return{rows,where,head,each:zl(c.each),blik,text};
}
function picture(s){
  const W=1080,H=560+s.rows.length*76+(s.blik?110:0),cv=document.createElement('canvas');cv.width=W;cv.height=H;
  const g=cv.getContext('2d'),grad=g.createLinearGradient(0,0,W,H);grad.addColorStop(0,'#0a66ff');grad.addColorStop(1,'#4b32c3');
  g.fillStyle=grad;g.fillRect(0,0,W,H);
  const put=(t,x,y,size,weight=400,alpha=1,align='left',max=W-140)=>{g.globalAlpha=alpha;g.fillStyle='#fff';g.textAlign=align;g.font=`${weight} ${size}px -apple-system,system-ui,sans-serif`;g.fillText(t,x,y,max)};
  put('Koszt przejazdu',70,110,40,600,.85);
  if(s.where)put(s.where,70,170,46,700);
  put(s.head,70,270,36,500,.8);put(s.each,70,390,124,800);
  let y=490;
  for(const [a,b] of s.rows){g.globalAlpha=.22;g.fillStyle='#fff';g.fillRect(70,y-48,W-140,2);put(a,70,y+6,34,400,.75);put(b,W-70,y+6,36,600,1,'right',640);y+=76}
  if(s.blik)put('BLIK na telefon: '+s.blik,70,y+45,42,700);
  return cv.toDataURL('image/png');
}
function copyText(t){
  // navigator.clipboard działa tylko po HTTPS, więc zwykłe kopiowanie z pola tekstowego
  const a=document.createElement('textarea');a.value=t;a.readOnly=true;a.style.cssText='position:fixed;opacity:0';
  $('#dlg').append(a);a.select();a.setSelectionRange(0,t.length);const ok=document.execCommand('copy');a.remove();return ok;
}
function sendSheet(){
  if(!calc().ok)return alert('Podaj kilometry, spalanie i cenę paliwa.');
  const s=summary(),d=$('#dlg'),url=picture(s),enc=encodeURIComponent(s.text);
  d.innerHTML=`<div class="bar"><span></span><b>Dla kumpla</b><button id="close">Gotowe</button></div>
    <img class="preview" src="${url}" alt="${esc(s.text)}"><p class="hint">Przytrzymaj obrazek, żeby go zapisać lub udostępnić.</p>
    <button class="cta" id="copy">Kopiuj jako tekst</button>
    <div class="btns" style="margin-top:12px"><a class="btn" href="https://wa.me/?text=${enc}" target="_blank" rel="noopener">WhatsApp</a><a class="btn" href="sms:?&body=${enc}">SMS</a>${navigator.share?'<button id="share">Inne…</button>':''}</div>`;
  $('#close').onclick=()=>d.close();
  $('#copy').onclick=e=>{e.target.textContent=copyText(s.text)?'Skopiowano. Wklej w Messengerze':'Nie udało się skopiować'};
  if(navigator.share)$('#share').onclick=()=>navigator.share({text:s.text}).catch(()=>{});
  d.showModal();
}

/* ---------- mapa ---------- */
function toggleMap(){
  if(mapBox){map.remove();mapBox.remove();mapBox=map=null;trip.pts=[];trip.line=null;render();return}
  mapBox=document.createElement('div');mapBox.className='mapbox';
  mapBox.innerHTML=`<div class="search"><input id="addr" placeholder="Szukaj adresu, potem Enter" enterkeyhint="search"><button id="find">Dodaj</button></div>
    <div id="map"></div><p class="hint" id="mapMsg">Dotknij mapy: najpierw start, potem cel.</p><div class="btns"><button id="undo">Cofnij punkt</button><button id="clear">Wyczyść</button></div>`;
  $('#mapSlot').append(mapBox);
  map=L.map(mapBox.querySelector('#map')).setView([52.1,19.4],6);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap'}).addTo(map);
  layer=L.layerGroup().addTo(map);
  map.on('click',e=>addPoint(e.latlng.lat,e.latlng.lng));
  mapBox.querySelector('#find').onclick=findAddress;
  mapBox.querySelector('#addr').onkeydown=e=>{if(e.key==='Enter')findAddress()};
  mapBox.querySelector('#undo').onclick=()=>{trip.pts.pop();route()};
  mapBox.querySelector('#clear').onclick=()=>{trip.pts=[];route()};
  $('#mapBtn').textContent='Ukryj mapę';
}
const mapMsg=t=>{if(mapBox)mapBox.querySelector('#mapMsg').textContent=t};
function addPoint(lat,lng){trip.pts.push([lat,lng]);route()}
function draw(){
  layer.clearLayers();
  trip.pts.forEach((p,i)=>L.circleMarker(p,{radius:8,color:'#fff',weight:3,fillColor:i?'#ff3b30':'#34c759',fillOpacity:1}).addTo(layer));
  if(trip.line)L.polyline(trip.line,{color:'#0a66ff',weight:5}).addTo(layer);
}
function setKm(v){trip.km=v;const i=$('[data-t=km]');if(i)i.value=v;tripSum()}
async function route(){
  const no=++routeNo;trip.line=null;draw();
  if(trip.pts.length<2){setKm('');mapMsg(trip.pts.length?'Teraz dotknij celu.':'Dotknij mapy: najpierw start, potem cel.');return}
  mapMsg('Liczę trasę…');
  try{
    const r=await fetch('https://router.project-osrm.org/route/v1/driving/'+trip.pts.map(p=>p[1].toFixed(6)+','+p[0].toFixed(6)).join(';')+'?overview=full&geometries=geojson');
    const j=await r.json();
    if(no!==routeNo||!map)return;
    if(j.code!=='Ok')throw new Error();
    trip.line=j.routes[0].geometry.coordinates.map(c=>[c[1],c[0]]);draw();map.fitBounds(trip.line,{padding:[24,24]});
    trip.odoA=trip.odoB='';document.querySelectorAll('[data-t^=odo]').forEach(x=>x.value='');
    setKm((j.routes[0].distance/1000).toFixed(1));mapMsg(`Trasa: ${trip.km} km. Kolejne dotknięcie doda następny punkt.`);
  }catch{if(no===routeNo){setKm('');mapMsg('Nie udało się wyznaczyć trasy. Wpisz kilometry ręcznie.')}}
}
async function findAddress(){
  const q=mapBox.querySelector('#addr').value.trim();if(!q)return;
  mapMsg('Szukam…');
  try{
    const j=await(await fetch('https://nominatim.openstreetmap.org/search?format=jsonv2&limit=1&accept-language=pl&q='+encodeURIComponent(q))).json();
    if(!map)return;
    if(!j.length)return mapMsg('Nie znaleziono takiego adresu.');
    mapBox.querySelector('#addr').value='';
    const k=trip.pts.length?'to':'from';if(!trip[k]){trip[k]=q;$(`[data-t=${k}]`).value=q}
    map.setView([+j[0].lat,+j[0].lon],13);addPoint(+j[0].lat,+j[0].lon);
  }catch{mapMsg('Wyszukiwanie nie działa. Zaznacz punkt palcem.')}
}

document.addEventListener('input',e=>{
  if(e.target.id==='blik')return store.set('blik',e.target.value);
  const k=e.target.dataset?.t;if(!k)return;
  if(k==='tank'){trip.tank=+e.target.value;tripDefaults();return render()}
  trip[k]=k==='round'?e.target.checked:e.target.value;
  if(k.startsWith('odo')){
    const d=pnum(trip.odoB)-pnum(trip.odoA);
    if(pnum(trip.odoA)&&d>0){trip.round=false;$('[data-t=round]').checked=false;setKm(String(+d.toFixed(1)))}
  }
  tripSum();
});
document.addEventListener('click',e=>{
  if(e.target.closest('#mapBtn'))toggleMap();
  else if(e.target.closest('#send'))sendSheet();
});
