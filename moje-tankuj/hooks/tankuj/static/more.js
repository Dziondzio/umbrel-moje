/* Kto mi wisi, ulubione trasy, książka serwisowa, zdjęcia, powiadomienia, kopie. */
const sub={trip:'calc',costs:'all'};
const seg=(k,items)=>`<div class="seg">${items.map(([v,l])=>`<button data-seg="${k}:${v}" class="${sub[k]===v?'on':''}">${l}</button>`).join('')}</div>`;
const plDate=d=>new Date(d.slice(0,10)+'T12:00').toLocaleDateString('pl-PL',{day:'numeric',month:'short',year:'numeric'});

function debtsView(V){
  const people={};for(const r of S.rides)(people[r.person]??=[]).push(r);
  const owed=sum(S.rides.filter(r=>!r.paid),'amount');
  V.innerHTML=seg('trip',[['calc','Kalkulator'],['debts','Kto mi wisi']])+(S.rides.length?
    `<section class="hero ride"><small>Razem do oddania</small><div class="num">${nf(owed)}<span>zł</span></div></section><div class="cols">`+
    Object.entries(people).sort((a,b)=>sum(b[1].filter(r=>!r.paid),'amount')-sum(a[1].filter(r=>!r.paid),'amount')).map(([name,list])=>
      `<section><div class="sec"><span>${esc(name)}</span><span>${zl(sum(list.filter(r=>!r.paid),'amount'))}</span></div><div class="list">${list.sort((a,b)=>b.date.localeCompare(a.date)).map(r=>
      `<div class="row"><div class="txt"><b>${esc(r.title||'Przejazd')}</b><small>${plDate(r.date)}${r.km?' · '+nf(r.km,0)+' km':''}</small></div><div class="val"><b>${zl(r.amount)}</b></div>
       <button class="paid ${r.paid?'on':''}" data-paid="${r.id}">${r.paid?'Oddał':'Nie oddał'}</button><button class="x" data-rm="rides:${r.id}" aria-label="Usuń">✕</button></div>`).join('')}</div></section>`).join('')+'</div>'
    :empty(GLYPH.coin,'Nikt nic nie wisi','Policz przejazd w kalkulatorze i zapisz, kto ma oddać.'));
}
function serviceView(){
  const list=mine('costs').filter(c=>['Serwis','Naprawa'].includes(c.category)).sort((a,b)=>b.date.localeCompare(a.date));
  return(list.length?`<a class="cta link" href="/report/${car}" target="_blank" rel="noopener">Raport dla kupującego</a><ol class="line">${list.map(c=>{
    const n=S.photos.filter(p=>p.kind==='costs'&&p.ref_id===c.id).length;
    return`<li role="button" tabindex="0" data-kind="costs" data-id="${c.id}"><small>${plDate(c.date)}${c.odo?' · '+nf(c.odo,0)+' km':''}</small><b>${esc(c.title||c.category)}</b><small>${esc(c.notes)}${n?` 📎 ${n}`:''}</small></li>`}).join('')}</ol>`
    :empty(GLYPH.wrench,'Pusta książka serwisowa','Dodaj koszt w kategorii Serwis lub Naprawa: co zrobiono i przy jakim przebiegu.'))+fab('costs','Wpis');
}
const favChips=()=>S.routes.length?`<div class="chips">${S.routes.map(r=>`<span><button data-fav="${r.id}">⭐ ${esc(r.name)}</button><button data-rm="routes:${r.id}" aria-label="Usuń trasę">✕</button></span>`).join('')}</div>`:'';

/* ---------- zdjęcia ---------- */
let queued=[];
const shrink=file=>new Promise((ok,no)=>{
  const url=URL.createObjectURL(file),i=new Image();
  i.onload=()=>{const k=Math.min(1,1600/Math.max(i.width,i.height)),c=document.createElement('canvas');c.width=i.width*k;c.height=i.height*k;
    c.getContext('2d').drawImage(i,0,0,c.width,c.height);URL.revokeObjectURL(url);ok(c.toDataURL('image/jpeg',.82))};
  i.onerror=()=>{URL.revokeObjectURL(url);no(new Error('Nie udało się otworzyć zdjęcia'))};i.src=url;
});
function photoBox(kind,row){
  queued=[];
  if(!['fills','costs'].includes(kind))return'';
  const have=row?S.photos.filter(p=>p.kind===kind&&p.ref_id===row.id):[];
  return`<div class="thumbs" id="thumbs">${have.map(p=>`<span><a href="/photo/${p.id}" target="_blank" rel="noopener"><img src="/photo/${p.id}" alt="paragon"></a><button type="button" data-unphoto="${p.id}" aria-label="Usuń zdjęcie">✕</button></span>`).join('')}</div>
    <label class="wide center">📷 Dodaj zdjęcie paragonu / faktury<input type="file" id="pic" accept="image/*" multiple hidden></label>`;
}
async function uploadQueued(kind,id){
  for(const data of queued)await api('POST','/api/photo',{kind,ref_id:id,data});
  queued=[];
}
document.addEventListener('change',async e=>{
  if(e.target.id==='pic'){
    try{for(const f of e.target.files){const data=await shrink(f);queued.push(data);$('#thumbs').insertAdjacentHTML('beforeend',`<span><img src="${data}" alt="nowe zdjęcie"></span>`)}}
    catch(x){$('#err').textContent=x.message}
    e.target.value='';
  }
  if(e.target.id==='restore'&&e.target.files[0]){
    if(confirm('Przywrócić kopię? Obecne dane zostaną zastąpione.')){
      const r=await fetch('/api/restore',{method:'POST',headers:{'X-Tankuj':'1'},body:e.target.files[0]});
      const j=await r.json().catch(()=>({error:'Błąd serwera'}));
      if(r.ok){await load();alert('Przywrócono')}else alert(j.error);
    }
    e.target.value='';
  }
});

/* ---------- opcje ---------- */
function extraOptions(){
  return`<div class="sec"><span>Powiadomienia i kopie</span></div><div class="list">
    <div class="row" role="button" tabindex="0" id="notif">${badge(ICONS.reminders,'red')}<div class="txt"><b>Powiadomienia</b><small>${[S.settings.ntfy_topic&&'ntfy',S.settings.tg_chat&&'Telegram'].filter(Boolean).join(' i ')||'wyłączone'}</small></div></div>
    <a class="row" href="/api/backup">${badge(GLYPH.up,'purple')}<div class="txt"><b>Pełna kopia</b><small>wszystko ze zdjęciami (.zip)</small></div></a>
    <label class="row">${badge(GLYPH.down,'gray')}<div class="txt"><b>Przywróć z kopii</b><small>zastąpi obecne dane</small></div><input type="file" id="restore" accept=".zip,application/zip" hidden></label></div>
    <p class="note">Baza kopiuje się też sama co dzień (14 ostatnich dni) na Raspberry Pi. Od awarii karty czy dysku chroni tylko kopia poza nim.</p>`;
}
function notifSheet(){
  const s=S.settings,d=$('#dlg');
  const suggested='tankuj-'+Array.from(crypto.getRandomValues(new Uint8Array(8)),x=>x.toString(16).padStart(2,'0')).join('');
  d.innerHTML=`<form><div class="bar"><button type="button" id="cancel">Anuluj</button><b>Powiadomienia</b><button>Zapisz</button></div>
    <div class="sec"><span>ntfy (najprościej)</span></div><div class="group"><label>Temat<input name="ntfy_topic" value="${esc(s.ntfy_topic)}" placeholder="pusty = wyłączone" autocapitalize="off"></label><label>Serwer<input name="ntfy_server" value="${esc(s.ntfy_server)}" placeholder="https://ntfy.sh" autocapitalize="off"></label></div>
    <button type="button" class="wide" id="suggest">Wylosuj temat</button><p class="hint">Zainstaluj aplikację ntfy i zasubskrybuj ten sam temat. Kto zna temat, widzi powiadomienia, więc niech będzie losowy.</p>
    <div class="sec"><span>Telegram</span></div><div class="group"><label>Token bota<input name="tg_token" placeholder="${s.tg_set?'zapisany':'z @BotFather'}" autocapitalize="off" autocomplete="off"></label>
    <label class="check">Co tydzień wyślij mi kopię<input type="checkbox" name="tg_backup" ${s.tg_backup?'checked':''}></label>${s.tg_set?'<label class="check">Wyłącz Telegram<input type="checkbox" name="tg_off"></label>':''}</div>
    ${s.tg_set?`<button type="button" class="wide" id="detect">${s.tg_chat?'Połączono. Połącz ponownie':'Napisz do bota, potem kliknij tutaj'}</button>`:''}
    <button type="button" class="wide" id="test">Wyślij testowe powiadomienie</button><p class="bad" id="err"></p></form>`;
  const f=d.querySelector('form');
  const save=()=>api('POST','/api/do/settings',{ntfy_topic:f.ntfy_topic.value,ntfy_server:f.ntfy_server.value,tg_token:f.tg_token.value,tg_backup:f.tg_backup.checked,tg_off:!!f.tg_off?.checked});
  const run=async(fn,then)=>{try{$('#err').textContent='';await fn();await load();then&&then()}catch(x){$('#err').textContent=x.message}};
  f.onsubmit=e=>{e.preventDefault();const token=f.tg_token.value.trim();run(save,()=>token?notifSheet():d.close())};
  $('#cancel').onclick=()=>d.close();
  $('#suggest').onclick=()=>{f.ntfy_topic.value=suggested};
  if($('#detect'))$('#detect').onclick=()=>run(async()=>{await save();await api('POST','/api/do/detect')},notifSheet);
  $('#test').onclick=()=>run(async()=>{await save();await api('POST','/api/do/test')},()=>{$('#test').textContent='Wysłano ✓'});
  if(!d.open)d.showModal();
}

/* ---------- kliknięcia ---------- */
document.addEventListener('click',async e=>{
  const t=e.target.closest('[data-seg],[data-paid],[data-rm],[data-fav],[data-unphoto],#notif,#saveRide,#saveRoute');if(!t)return;
  try{
    if(t.dataset.seg){const[k,v]=t.dataset.seg.split(':');sub[k]=v;render()}
    else if(t.dataset.paid){const r=S.rides.find(x=>x.id===+t.dataset.paid);await api('PUT','/api/rides/'+r.id,{...r,paid:r.paid?0:1});await load()}
    else if(t.dataset.rm){if(!confirm('Usunąć?'))return;const[k,id]=t.dataset.rm.split(':');await api('DELETE',`/api/${k}/${id}`);await load()}
    else if(t.dataset.unphoto){if(!confirm('Usunąć zdjęcie?'))return;await api('DELETE','/api/photo/'+t.dataset.unphoto);S.photos=S.photos.filter(p=>p.id!==+t.dataset.unphoto);t.parentElement.remove()}
    else if(t.dataset.fav){const r=S.routes.find(x=>x.id===+t.dataset.fav);Object.assign(trip,{from:r.start,to:r.dest,km:String(r.km),round:!!r.round,extra:r.extra?String(r.extra):'',people:r.people||1,odoA:'',odoB:''});render()}
    else if(t.id==='notif')notifSheet();
    else if(t.id==='saveRoute'){
      if(!pnum(trip.km))return alert('Najpierw podaj kilometry.');
      const name=prompt('Nazwa trasy',trip.to?'do: '+trip.to:'do pracy');if(!name)return;
      await api('POST','/api/routes',{vehicle_id:car,name,start:trip.from,dest:trip.to,km:pnum(trip.km),round:trip.round?1:0,extra:pnum(trip.extra),people:Math.max(1,Math.round(pnum(trip.people)))});await load();
    }else if(t.id==='saveRide'){
      const c=calc();if(!c.ok)return alert('Podaj kilometry, spalanie i cenę paliwa.');
      const names=prompt('Kto ma oddać? Kilka osób rozdziel przecinkami. Każda: '+zl(c.each));if(!names)return;
      for(const person of names.split(',').map(x=>x.trim()).filter(Boolean))
        await api('POST','/api/rides',{vehicle_id:car,date:now().slice(0,10),person,title:[trip.from,trip.to].filter(Boolean).join(' → '),km:c.km,amount:+c.each.toFixed(2),paid:0});
      sub.trip='debts';await load();
    }
  }catch(x){alert(x.message)}
});
