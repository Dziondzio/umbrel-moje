/* Kto mi wisi, ulubione trasy, książka serwisowa, profile. */
const sub={trip:'calc',costs:'all',fills:'log'};
const seg=(k,items)=>`<div class="seg">${items.map(([v,l])=>`<button data-seg="${k}:${v}" class="${sub[k]===v?'on':''}">${l}</button>`).join('')}</div>`;

function debtsView(V){
  const people={};for(const r of S.rides)(people[r.person]??=[]).push(r);
  const owed=sum(S.rides.filter(r=>!r.paid),'amount');
  V.innerHTML=seg('trip',[['calc','Kalkulator'],['debts','Kto mi wisi']])+(S.rides.length?
    `<section class="hero"><small>Razem do oddania</small><div class="num">${nf(owed)}<span>zł</span></div></section><div class="cols">`+
    Object.entries(people).sort((a,b)=>sum(b[1].filter(r=>!r.paid),'amount')-sum(a[1].filter(r=>!r.paid),'amount')).map(([name,list])=>
      `<section><div class="sec"><span>${esc(name)}</span><span>${zl(sum(list.filter(r=>!r.paid),'amount'))}</span></div><div class="list">${list.sort((a,b)=>b.date.localeCompare(a.date)).map(r=>
      `<div class="row plain"><div class="txt"><b>${esc(r.title||'Przejazd')}</b><small>${plDate(r.date)}${r.km?' · '+nf(r.km,0)+' km':''}</small></div><div class="val"><b>${zl(r.amount)}</b></div>
       <button class="paid ${r.paid?'on':''}" data-paid="${r.id}">${r.paid?'Oddał':'Nie oddał'}</button><button class="x" data-rm="rides:${r.id}" aria-label="Usuń">${svg(GLYPH.close)}</button></div>`).join('')}</div></section>`).join('')+'</div>'
    :empty(GLYPH.coin,'Nikt nic nie wisi','Policz przejazd w kalkulatorze i zapisz, kto ma oddać.'));
}
function serviceView(){
  const list=mine('costs').filter(c=>['Serwis','Naprawa'].includes(c.category)).sort((a,b)=>b.date.localeCompare(a.date));
  return(list.length?`<a class="cta" href="/report/${car}" target="_blank" rel="noopener">Raport dla kupującego</a><ol class="line">${list.map(c=>{
    const n=S.photos.filter(p=>p.kind==='costs'&&p.ref_id===c.id).length;
    return`<li role="button" tabindex="0" data-kind="costs" data-id="${c.id}"><small>${plDate(c.date)}${c.odo?' · '+nf(c.odo,0)+' km':''}</small><b>${esc(c.title||c.category)}</b><small>${esc(c.notes)}${n?` · zdjęcia: ${n}`:''}</small></li>`}).join('')}</ol>`
    :empty(GLYPH.wrench,'Pusta książka serwisowa','Dodaj koszt w kategorii Serwis lub Naprawa: co zrobiono i przy jakim przebiegu.'))+fab('costs','Wpis');
}
const favChips=()=>S.routes.length?`<div class="chips scroll">${S.routes.map(r=>`<span class="pair"><button data-fav="${r.id}">${esc(r.name)}</button><button data-rm="routes:${r.id}" aria-label="Usuń trasę">${svg(GLYPH.close)}</button></span>`).join('')}</div>`:'';

/* ---------- zapisywanie przejazdu i trasy ---------- */
function rideSheet(){
  const c=calc();if(!c.ok)return toast('Podaj kilometry, spalanie i cenę paliwa',true);
  const known=[...new Set(S.rides.map(r=>r.person))].slice(-6);
  const f=sheet({title:'Kto mi wisi',cta:'Zapisz',body:`<div class="result"><div><b>${zl(c.each)}</b><small>${c.people>1?'każda osoba':'do oddania'}</small></div><div><b>${nf(c.km,c.km%1?1:0)} km</b><small>trasa</small></div></div>`
    +big('names','Kto ma oddać',{cls:'word',placeholder:'np. Marek, Ola',hint:'<small>Kilka osób rozdziel przecinkami</small>',
      after:known.length?`<div class="chips">${known.map(n=>`<button type="button" data-who="${esc(n)}">${esc(n)}</button>`).join('')}</div>`:''}),
    submit:async f=>{
      const names=[...new Set(f.names.value.split(',').map(x=>x.trim()).filter(Boolean))];if(!names.length)need('Wpisz imię',f.names);
      for(const person of names)await api('POST','/api/rides',{vehicle_id:car,date:today(),person,title:[trip.from,trip.to].filter(Boolean).join(' → '),km:c.km,amount:+c.each.toFixed(2),paid:0});
      $('#dlg').close();sub.trip='debts';await load();
    }});
  f.querySelectorAll('[data-who]').forEach(b=>b.onclick=e=>{e.preventDefault();const have=f.names.value.split(',').map(x=>x.trim()).filter(Boolean);if(!have.includes(b.dataset.who))f.names.value=[...have,b.dataset.who].join(', ')});
}
function routeSheet(){
  if(!pnum(trip.km))return toast('Najpierw podaj kilometry',true);
  sheet({title:'Ulubiona trasa',body:big('rname','Nazwa trasy',{cls:'word',value:trip.to?'do: '+trip.to:'do pracy'}),submit:async f=>{
    await api('POST','/api/routes',{vehicle_id:car,name:f.rname.value.trim()||need('Wpisz nazwę',f.rname),start:trip.from,dest:trip.to,km:pnum(trip.km),round:trip.round?1:0,extra:pnum(trip.extra),people:Math.max(1,Math.round(pnum(trip.people)))});
    $('#dlg').close();await load();toast('Zapisano trasę');
  }});
}

/* ---------- kliknięcia ---------- */
document.addEventListener('click',async e=>{
  const t=e.target.closest('[data-seg],[data-paid],[data-rm],[data-fav],#saveRide,#saveRoute');if(!t)return;
  try{
    if(t.dataset.seg){const[k,v]=t.dataset.seg.split(':');sub[k]=v;render()}
    else if(t.dataset.paid){const r=S.rides.find(x=>x.id===+t.dataset.paid);await api('PUT','/api/rides/'+r.id,{...r,paid:r.paid?0:1});await load()}
    else if(t.dataset.rm){if(!await ask('Usunąć ten wpis?'))return;const[k,id]=t.dataset.rm.split(':');await api('DELETE',`/api/${k}/${id}`);await load()}
    else if(t.dataset.fav){const r=S.routes.find(x=>x.id===+t.dataset.fav);Object.assign(trip,{from:r.start,to:r.dest,km:dot(r.km),round:!!r.round,extra:r.extra?dot(r.extra):'',people:r.people||1,odoA:'',odoB:''});render()}
    else if(t.id==='saveRoute')routeSheet();
    else if(t.id==='saveRide')rideSheet();
  }catch(x){oops(x)}
});

/* ---------- profile ---------- */
function lockScreen(profiles=[],chosen){
  const L=$('#lock');$('#app').hidden=true;L.hidden=false;document.querySelectorAll('dialog[open]').forEach(d=>d.close());
  if(profiles.length===1)chosen=profiles[0];
  if(!chosen){
    L.innerHTML=`<div class="box"><h2>Kto jedzie?</h2><div class="who">${profiles.map(p=>`<button data-p="${p.id}"><span class="av">${initial(p.name)}</span>${esc(p.name)}</button>`).join('')}</div></div>`;
    L.querySelectorAll('[data-p]').forEach(x=>x.onclick=()=>lockScreen(profiles,profiles.find(p=>p.id===+x.dataset.p)));return;
  }
  let pin='',busy=false;
  L.innerHTML=`<div class="box two"><div><span class="av">${initial(chosen.name)}</span><h2>${esc(chosen.name)}</h2><div class="dots"></div><p class="bad" id="pinErr">&nbsp;</p></div>
    <div class="pad">${[1,2,3,4,5,6,7,8,9].map(n=>`<button data-n="${n}">${n}</button>`).join('')}<button class="t" data-back>${profiles.length>1?'Wstecz':''}</button><button data-n="0">0</button><button class="t" data-del>Usuń</button>
    <span></span><button class="t" data-ok>OK</button></div></div>`;
  const dots=()=>{L.querySelector('.dots').textContent='•'.repeat(pin.length)};
  L.querySelector('.pad').onclick=async e=>{
    const t=e.target.closest('button');if(!t||busy)return;
    if(t.dataset.n!=null&&pin.length<8)pin+=t.dataset.n;
    else if(t.hasAttribute('data-del'))pin=pin.slice(0,-1);
    else if(t.hasAttribute('data-back')){if(profiles.length>1)lockScreen(profiles);return}
    else if(t.hasAttribute('data-ok')){
      busy=true;
      try{await api('POST','/api/login',{id:chosen.id,pin});location.reload()}
      catch(x){pin='';$('#pinErr').textContent=x.message;busy=false}
    }
    dots();
  };
}
function profileOptions(){
  const row=(attr,name,text)=>`<div class="row" role="button" tabindex="0" ${attr}><span class="badge indigo">${initial(name)}</span><div class="txt"><b>${esc(name)}</b><small>${text}</small></div></div>`;
  let h='<div class="sec"><span>Profile</span></div><div class="list">';
  if(!S.me)return h+row('data-profile="0"','+','Każdy ze swoim PIN-em i autami').replace('<b>+</b>','<b>Włącz profile z PIN-em</b>')+'</div>';
  const cars=id=>S.admin.cars.filter(v=>S.admin.links.some(l=>l.profile_id===id&&l.vehicle_id===v.id)).map(v=>v.name).join(', ')||'brak aut';
  if(S.me.admin)h+=S.profiles.map(p=>row(`data-profile="${p.id}"`,p.name,esc(cars(p.id))+(p.admin?' · główny':''))).join('')+row('data-profile="0"','+','').replace('<b>+</b>','<b>Dodaj profil</b>');
  else h+=row(`data-profile="${S.me.id}"`,S.me.name,'zmień imię lub PIN');
  return h+`</div><button class="wide" id="logout">Zablokuj / zmień profil</button>`;
}
function profileSheet(id){
  const p=S.profiles.find(x=>x.id===id),first=!S.me,mayCars=S.me?.admin,self=p&&p.id===S.me.id;
  const pin=(n,l,hint)=>big(n,l,{cls:'word',type:'password',inputmode:'numeric',autocomplete:'new-password',placeholder:hint});
  sheet({title:p?'Profil':'Nowy profil',
    body:big('pname','Imię',{cls:'word',value:p?.name,placeholder:'np. Ania'})+pin('pin','PIN',p?'bez zmian':'4–8 cyfr')+pin('pin2','Powtórz PIN','')
      +(mayCars&&S.admin.cars.length?`<div class="sec"><span>Auta tego profilu</span></div><div class="group">${S.admin.cars.map(v=>check('',`${esc(v.name)} ${esc(v.plate)}`,S.admin.links.some(l=>l.profile_id===id&&l.vehicle_id===v.id),{'data-car':v.id})).join('')}</div>`:'')
      +(first?'<p class="hint">To będzie główny profil: zarządza profilami, autami, powiadomieniami i kopiami. Dostaje wszystkie obecne auta. Zapamiętaj PIN.</p>':''),
    submit:async f=>{
      if(!f.pname.value.trim())need('Podaj imię',f.pname);
      if(f.pin.value!==f.pin2.value)need('PIN-y się różnią',f.pin2);
      const body={id:p?.id||0,name:f.pname.value,pin:f.pin.value};
      if(mayCars)body.cars=[...f.querySelectorAll('[data-car]:checked')].map(x=>+x.dataset.car);
      await api('POST','/api/profile',body);$('#dlg').close();await load();
    },
    delLabel:self?'Wyłącz profile':'Usuń profil',delAsk:self?'Wyłączyć profile? Każdy zobaczy wszystko.':'Usunąć profil? Auta zostaną.',
    del:p&&mayCars&&(!self||S.profiles.length===1)&&(async()=>{await api('DELETE','/api/profile/'+p.id);location.reload()})});
}
document.addEventListener('click',async e=>{
  const t=e.target.closest('[data-profile],#logout');if(!t)return;
  if(t.id==='logout'){await api('POST','/api/logout');location.reload()}else profileSheet(+t.dataset.profile);
});
