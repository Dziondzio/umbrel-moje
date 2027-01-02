/* Wspólne klocki aplikacji. Edytuj w wspolne/, potem uruchom: python wspolne/kopiuj.py
   Przed tym plikiem strona ustawia const APP={name,slug,head}. */
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nf=(n,d=2)=>n==null||!isFinite(n)?'–':n.toLocaleString('pl-PL',{minimumFractionDigits:d,maximumFractionDigits:d});
const zl=n=>nf(n)+' zł';
const pnum=x=>parseFloat(String(x).replace(/\s/g,'').replace(',','.'))||0;
const dot=x=>String(x??'').replace('.',',');
const now=()=>{const d=new Date();return new Date(d-d.getTimezoneOffset()*6e4).toISOString().slice(0,16).replace('T',' ')};
const today=()=>now().slice(0,10);
const day=d=>new Date(d.slice(0,10)+'T12:00').toLocaleDateString('pl-PL',{day:'numeric',month:'short'});
const plDate=d=>new Date(d.slice(0,10)+'T12:00').toLocaleDateString('pl-PL',{day:'numeric',month:'short',year:'numeric'});
const monthName=m=>new Date(m+'-15T12:00').toLocaleDateString('pl-PL',{month:'long',year:'numeric'});
const daysWord=n=>Math.abs(n)===1?'1 dzień':Math.abs(n)+' dni';
const addMonths=(iso,n)=>{const [y,m,d]=iso.split('-').map(Number),last=new Date(Date.UTC(y,m-1+n+1,0)).getUTCDate();return new Date(Date.UTC(y,m-1+n,Math.min(d,last))).toISOString().slice(0,10)};
const sum=(a,k)=>a.reduce((s,x)=>s+x[k],0);
const initial=n=>esc(n.trim().charAt(0).toUpperCase());

const GLYPH={
  wrench:'<path d="M15 4a5 5 0 0 0-5 6.5L4 16.5 7.500 20l6-6A5 5 0 0 0 20 9l-3 3-4-1-1-4z"/>',
  shield:'<path d="M12 3l8 3v5c0 5-3.500 8.500-8 10-4.500-1.500-8-5-8-10V6zM9 12l2 2 4-4"/>',
  drop:'<path d="M12 3s7 7.500 7 12a7 7 0 0 1-14 0c0-4.500 7-12 7-12z"/>',
  parking:'<path d="M8 20V4h5.500a4.500 4.500 0 0 1 0 9H8"/>',
  coin:'<circle cx="12" cy="12" r="9"/><path d="M12 7v10M15 9.500c-1-2-6-2-6 .5s6 1.500 6 4-5 2.500-6 .5"/>',
  down:'<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>',
  up:'<path d="M12 16V5M7 9l5-5 5 5M5 20h14"/>',
  car:'<path d="M4 16v-4l2-6h12l2 6v4zM4 12h16M7 16v3M17 16v3"/>',
  bell:'<path d="M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>',
  calendar:'<rect x="4" y="5" width="16" height="16" rx="3"/><path d="M4 10h16M8 3v4M16 3v4"/>',
  receipt:'<path d="M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6"/>',
  bin:'<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6"/>',
  repeat:'<path d="M4 12a8 8 0 0 1 14-5l2 2M20 4v5h-5M20 12a8 8 0 0 1-14 5l-2-2M4 20v-5h5"/>',
  camera:'<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/>',
  clip:'<path d="M19 11l-7.500 7.500a4.500 4.500 0 0 1-6.500-6.500L13 4a3 3 0 0 1 4.500 4.500L9.500 16.500a1.500 1.500 0 0 1-2-2L14 8"/>',
  star:'<path d="M12 3.500l2.600 5.500 6 .8-4.400 4.200 1.100 6-5.300-3-5.300 3 1.100-6L3.400 9.800l6-.8z"/>',
  close:'<path d="M6 6l12 12M18 6L6 18"/>',
  check:'<path d="M5 13l4.500 4.500L19 7"/>',
  tag:'<path d="M4 4h8l8.500 8.500-8 8L4 12zM8.500 8.500h.01" />',
  link:'<path d="M10 14a4 4 0 0 0 6 .5l3-3A4 4 0 0 0 13.500 6L12 7.500M14 10a4 4 0 0 0-6-.5l-3 3A4 4 0 0 0 10.500 18L12 16.500"/>',
  user:'<circle cx="12" cy="8" r="4"/><path d="M4 21c1-5 4-7 8-7s7 2 8 7"/>',
  plus:'<path d="M12 5v14M5 12h14"/>',
  home:'<path d="M4 11l8-7 8 7v9H4zM10 20v-6h4v6"/>',
  dots:'<circle cx="12" cy="12" r="9"/><path d="M8 12h.01M12 12h.01M16 12h.01" stroke-width="2.8"/>'};
const svg=(d,c='')=>`<svg class="ic ${c}" viewBox="0 0 24 24" aria-hidden="true">${d}</svg>`;
const badge=(icon,color)=>`<span class="badge ${color}">${svg(icon)}</span>`;
const empty=(icon,title,text)=>`<div class="empty">${badge(icon,'blue')}<b>${title}</b><p>${text}</p></div>`;
const tile=(icon,color,label,val)=>`<div class="tile">${badge(icon,color)}<b>${val}</b><small>${label}</small></div>`;
const actionRow=(attr,icon,color,title,text='')=>`<div class="row" role="button" tabindex="0" ${attr}>${badge(icon,color)}<div class="txt"><b>${title}</b>${text?`<small>${text}</small>`:''}</div></div>`;

async function api(method,url,body){
  const r=await fetch(url,{method,headers:{[APP.head]:'1','Content-Type':'application/json'},body:body&&JSON.stringify(body)});
  const j=await r.json().catch(()=>({error:'Błąd serwera ('+r.status+')'}));
  if(r.status===401&&APP.locked){APP.locked(j.profiles);throw new Error('Zaloguj się')}
  if(!r.ok)throw new Error(j.error);return j;
}

function line(values){
  if(values.length<2)return'';
  const W=320,H=70,min=Math.min(...values),max=Math.max(...values),r=max-min||1;
  const pts=values.map((v,i)=>[6+i*(W-12)/(values.length-1),H-10-(v-min)/r*(H-22)]);
  const d='M'+pts.map(p=>p.map(n=>n.toFixed(1)).join(' ')).join(' L');
  const [x,y]=pts.at(-1);
  return`<svg class="spark" viewBox="0 0 ${W} ${H}" aria-hidden="true"><defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="currentColor" stop-opacity=".35"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
  <path d="${d} L${W-6} ${H} L6 ${H}Z" fill="url(#fade)"/><path d="${d}" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/><circle cx="${x}" cy="${y}" r="4.5" fill="currentColor"/></svg>`;
}

/* ---------- komunikaty ---------- */
function toast(text,bad){
  document.querySelector('.toast')?.remove();
  const t=document.createElement('div');t.className='toast'+(bad?' bad':'');t.setAttribute('role','status');t.textContent=text;
  // otwarte okno dialogowe leży nad stroną, więc komunikat musi trafić do niego
  ($('#dlg').open?$('#dlg'):document.body).append(t);setTimeout(()=>t.remove(),bad?6000:3500);
}
const oops=x=>toast(x.message,true);
function ask(text,yes='Usuń',danger=true){
  const d=$('#ask');
  d.innerHTML=`<p>${esc(text)}</p><button class="wide ${danger?'bad':''}" value="1">${esc(yes)}</button><button class="wide" value="">Anuluj</button>`;
  return new Promise(ok=>{let r=false;d.onclick=e=>{const b=e.target.closest('button');if(b){r=!!b.value;d.close()}};d.onclose=()=>ok(r);d.showModal()});
}

/* ---------- formularze ---------- */
const attrs=o=>Object.entries(o).filter(([,v])=>v!=null&&v!==false).map(([k,v])=>v===true?k:`${k}="${esc(v)}"`).join(' ');
/* duże pole: big('odo','Stan licznika',{unit:'km',value}) ; cls: 'word' tekst, 'line2' w jednym wierszu */
function big(name,label,{unit='',cls='',hint='',before='',after='',area,value='',...rest}={}){
  const a=attrs({name,...rest});
  return`<label class="field ${cls}"><span>${label}</span>${before}<div class="in">${area?`<textarea ${a}>${esc(value)}</textarea>`:`<input ${a} value="${esc(value)}">`}${unit?`<em>${unit}</em>`:''}</div>${hint}${after}</label>`;
}
const row1=(name,label,{value='',...rest}={})=>`<label>${label}<input ${attrs({name,value,...rest})}></label>`;
const check=(name,label,on,rest={})=>`<label class="check">${label}<input type="checkbox" ${attrs({name,checked:!!on,...rest})}></label>`;
/* wybór jednego z kilku; wartość siedzi w ukrytym polu i wysyła zwykłe zdarzenie input */
const pick=(name,items,on,{chips,...rest}={})=>`<div class="${chips?'chips':'seg'}" data-pick>${items.map(([v,l])=>`<button type="button" data-v="${esc(v)}" class="${String(on)===String(v)?'on':''}" aria-pressed="${String(on)===String(v)}">${l}</button>`).join('')}<input type="hidden" ${attrs({name,value:String(on),...rest})}></div>`;
function setPick(input,v){
  input.value=v;
  input.parentElement.querySelectorAll('button').forEach(b=>{const on=b.dataset.v===String(v);b.classList.toggle('on',on);b.setAttribute('aria-pressed',on)});
}
/* podpowiedzi, które wpisują gotową wartość do pola */
const hints=(name,items)=>items.length?`<div class="chips">${items.map(([v,l])=>`<button type="button" data-set="${name}" data-v="${esc(v)}">${l}</button>`).join('')}</div>`:'';
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-pick]>button,[data-set]');if(!b)return;
  e.preventDefault();
  const input=b.dataset.set?b.closest('form').elements[b.dataset.set]:b.parentElement.querySelector('input');
  if(b.dataset.set)input.value=b.dataset.v;else setPick(input,b.dataset.v);
  input.dispatchEvent(new Event('input',{bubbles:true}));
});
function sheet({title,body,submit,cta='Zapisz',del,delLabel='Usuń',delAsk='Usunąć ten wpis?',close='Anuluj'}){
  const d=$('#dlg');
  d.innerHTML=`<form novalidate autocomplete="off"><div class="bar"><button type="button" data-close>${close}</button><b>${title}</b>${submit?'<button>Zapisz</button>':'<span></span>'}</div>
    ${body}<p class="bad" id="err" role="alert"></p>${submit?`<button class="cta">${cta}</button>`:''}${del?`<button type="button" class="wide bad" data-del>${delLabel}</button>`:''}</form>`;
  const f=d.querySelector('form');let busy=false;
  const fail=x=>{$('#err').textContent=x.message;$('#err').scrollIntoView({block:'center'});x.input?.focus()};
  f.addEventListener('input',()=>{$('#err').textContent=''});
  f.onsubmit=async e=>{
    e.preventDefault();if(busy||!submit)return;
    busy=true;const b=f.querySelectorAll('.cta,.bar>button:last-child');b.forEach(x=>x.disabled=true);
    try{await submit(f)}catch(x){fail(x)}finally{busy=false;b.forEach(x=>x.disabled=false)}
  };
  f.querySelector('[data-close]').onclick=()=>d.close();
  if(del)f.querySelector('[data-del]').onclick=async()=>{if(await ask(delAsk,delLabel))try{await del()}catch(x){fail(x)}};
  if(!d.open)d.showModal();d.scrollTop=0;
  return f;
}
const need=(msg,input)=>{throw Object.assign(new Error(msg),{input})};

/* ---------- zdjęcia ---------- */
let queued=[];
const shrink=(file,side=1600)=>new Promise((ok,no)=>{
  const url=URL.createObjectURL(file),i=new Image();
  i.onload=()=>{const k=Math.min(1,side/Math.max(i.width,i.height)),c=document.createElement('canvas');c.width=i.width*k;c.height=i.height*k;
    c.getContext('2d').drawImage(i,0,0,c.width,c.height);URL.revokeObjectURL(url);ok(c.toDataURL('image/jpeg',.82))};
  i.onerror=()=>{URL.revokeObjectURL(url);no(new Error('Nie udało się otworzyć zdjęcia'))};i.src=url;
});
function photoBox(kind,row,label='Dodaj zdjęcie paragonu / faktury'){
  queued=[];
  const have=row?S.photos.filter(p=>p.kind===kind&&p.ref_id===row.id):[];
  return`<div class="thumbs" id="thumbs">${have.map(p=>`<span><a href="/photo/${p.id}" target="_blank" rel="noopener"><img src="/photo/${p.id}" alt="zdjęcie"></a><button type="button" data-unphoto="${p.id}" aria-label="Usuń zdjęcie">${svg(GLYPH.close)}</button></span>`).join('')}</div>
    <label class="wide">${svg(GLYPH.camera)} ${label}<input type="file" id="pic" accept="image/*" multiple hidden></label>`;
}
function queuePhoto(data){
  queued.push(data);
  $('#thumbs').insertAdjacentHTML('beforeend',`<span><img src="${data}" alt="nowe zdjęcie"><button type="button" aria-label="Usuń zdjęcie">${svg(GLYPH.close)}</button></span>`);
  const s=$('#thumbs').lastElementChild;s.querySelector('button').onclick=()=>{queued=queued.filter(x=>x!==data);s.remove()};
}
async function uploadQueued(kind,id){
  try{while(queued.length){await api('POST','/api/photo',{kind,ref_id:id,data:queued[0]});queued.shift()}}
  catch(x){queued=[];setTimeout(()=>toast('Wpis zapisany, ale zdjęcie nie: '+x.message,true),300)}
}
document.addEventListener('change',async e=>{
  if(e.target.id==='pic'){
    const files=[...e.target.files];e.target.value='';
    try{for(const f of files){const data=await shrink(f);queuePhoto(data);if(APP.photo)APP.photo(f)}}catch(x){oops(x)}
  }
  if(e.target.id==='restore'&&e.target.files[0]){
    const file=e.target.files[0];e.target.value='';
    if(!await ask('Przywrócić kopię? Obecne dane zostaną zastąpione.','Przywróć'))return;
    try{
      const r=await fetch('/api/restore',{method:'POST',headers:{[APP.head]:'1'},body:file});
      const j=await r.json().catch(()=>({error:'Błąd serwera'}));
      if(!r.ok)throw new Error(j.error);
      await load();toast('Przywrócono kopię');
    }catch(x){oops(x)}
  }
});
document.addEventListener('click',async e=>{
  const t=e.target.closest('[data-unphoto]');if(!t)return;
  e.preventDefault();if(!await ask('Usunąć zdjęcie?'))return;
  try{await api('DELETE','/api/photo/'+t.dataset.unphoto);S.photos=S.photos.filter(p=>p.id!==+t.dataset.unphoto);t.parentElement.remove()}catch(x){oops(x)}
});
document.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches('[role=button]')){e.preventDefault();e.target.click()}});

/* ---------- powiadomienia i kopie ---------- */
function extraOptions(){
  return`<div class="sec"><span>Powiadomienia i kopie</span></div><div class="list">
    ${actionRow('data-notif',GLYPH.bell,'red','Powiadomienia',[S.settings.ntfy_topic&&'ntfy',S.settings.tg_chat&&'Telegram'].filter(Boolean).join(' i ')||'wyłączone')}
    <a class="row" href="/api/backup">${badge(GLYPH.up,'purple')}<div class="txt"><b>Pełna kopia</b><small>${APP.backupText||'wszystko ze zdjęciami (.zip)'}</small></div></a>
    <label class="row">${badge(GLYPH.down,'gray')}<div class="txt"><b>Przywróć z kopii</b><small>zastąpi obecne dane</small></div><input type="file" id="restore" accept=".zip,application/zip" hidden></label></div>
    <p class="note">Baza kopiuje się też sama co dzień (14 ostatnich dni) na Raspberry Pi. Od awarii karty czy dysku chroni tylko kopia poza nim.</p>`;
}
function notifSheet(){
  const s=S.settings;
  const suggested=APP.slug+'-'+Array.from(crypto.getRandomValues(new Uint8Array(8)),x=>x.toString(16).padStart(2,'0')).join('');
  const save=f=>api('POST','/api/do/settings',{ntfy_topic:f.ntfy_topic.value,ntfy_server:f.ntfy_server.value,tg_token:f.tg_token.value,tg_backup:f.tg_backup.checked,tg_off:!!f.tg_off?.checked,...Object.fromEntries([...f.querySelectorAll('[data-extra]')].map(x=>[x.name,x.value]))});
  const f=sheet({title:'Powiadomienia',body:`${APP.notifExtra?APP.notifExtra(s):''}
    <div class="sec"><span>ntfy (najprościej)</span></div>
    ${big('ntfy_topic','Temat',{cls:'word',value:s.ntfy_topic,placeholder:'pusty = wyłączone',autocapitalize:'off',after:hints('ntfy_topic',[[suggested,'Wylosuj temat']])})}
    <div class="group">${row1('ntfy_server','Serwer',{value:s.ntfy_server,placeholder:'https://ntfy.sh',autocapitalize:'off',inputmode:'url'})}</div>
    <p class="hint">Zainstaluj aplikację ntfy i zasubskrybuj ten sam temat. Kto zna temat, widzi powiadomienia, więc niech będzie losowy.</p>
    <div class="sec"><span>Telegram</span></div>
    ${big('tg_token','Token bota',{cls:'word',placeholder:s.tg_set?'zapisany':'z @BotFather',autocapitalize:'off'})}
    <div class="group">${check('tg_backup','Co tydzień wyślij mi kopię',s.tg_backup)}${s.tg_set?check('tg_off','Wyłącz Telegram'):''}</div>
    ${s.tg_set?`<button type="button" class="wide" id="detect">${s.tg_chat?'Połączono. Połącz ponownie':'Napisz do bota, potem kliknij tutaj'}</button>`:''}
    <button type="button" class="wide" id="test">Wyślij testowe powiadomienie</button>`,
    submit:async f=>{const token=f.tg_token.value.trim();await save(f);await load();if(token)notifSheet();else $('#dlg').close()}});
  const run=(id,fn)=>{const b=$(id);if(b)b.onclick=async()=>{b.disabled=true;try{$('#err').textContent='';await save(f);await fn();await load()}catch(x){$('#err').textContent=x.message}b.disabled=false}};
  run('#detect',async()=>{await api('POST','/api/do/detect');setTimeout(()=>{notifSheet();toast('Połączono z Telegramem')},0)});
  run('#test',async()=>{await api('POST','/api/do/test');toast('Wysłano. Sprawdź telefon')});
}
document.addEventListener('click',e=>{if(e.target.closest('[data-notif]'))notifSheet()});
/* kilka naraz, np. progi przypomnień; w polu zostaje lista po przecinku */
const multi=(name,items,on)=>{const have=String(on??'').split(',').filter(Boolean);return`<div class="chips" data-multi>${items.map(([v,l])=>`<button type="button" data-v="${v}" class="${have.includes(String(v))?'on':''}" aria-pressed="${have.includes(String(v))}">${l}</button>`).join('')}<input type="hidden" name="${name}" value="${esc(have.join(','))}"></div>`};
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-multi]>button');if(!b)return;e.preventDefault();
  const on=b.classList.toggle('on'),i=b.parentElement.querySelector('input'),s=new Set(i.value.split(',').filter(Boolean));
  b.setAttribute('aria-pressed',on);s[on?'add':'delete'](b.dataset.v);i.value=[...s].join(',');
});
