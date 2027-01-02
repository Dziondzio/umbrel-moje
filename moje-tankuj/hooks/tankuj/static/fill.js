/* Ekran tankowania. Wpisujesz kwotę ALBO litry, resztę liczy cena za litr. */
function fillForm(row){
  const d=$('#dlg');
  const others=mine('fills').filter(x=>x.id!==row?.id).sort((a,b)=>a.date.localeCompare(b.date)||a.odo-b.odo);
  const dot=x=>String(x??'').replace('.',',');
  const lastPrice=t=>{const x=others.filter(x=>x.tank===t&&x.total).at(-1);return x?dot((x.total/x.liters).toFixed(2)):''};
  let tank=row?.tank||others.at(-1)?.tank||1,full=row?!!row.full:true,mode='total',dirty=false,saving=false,memo=null;
  const stations=[...new Set(others.map(x=>x.station).filter(Boolean).reverse())].slice(0,4);
  const pair=(name,items,on)=>`<div class="seg" data-pick="${name}">${items.map(([v,l])=>`<button type="button" data-v="${v}" class="${String(on)===String(v)?'on':''}">${l}</button>`).join('')}</div>`;
  d.className='fill';
  d.innerHTML=`<form novalidate autocomplete="off">
    <div class="bar"><button type="button" id="cancel">Anuluj</button><b>${row?'Edycja tankowania':'Nowe tankowanie'}</b><button>Zapisz</button></div>
    ${vehicle().fuel2?pair('tank',[[1,esc(fuelName(1))],[2,esc(fuelName(2))]],tank):''}
    <label class="field"><span>Stan licznika</span><div><input name="odo" inputmode="numeric" placeholder="0" value="${row?.odo||''}"><em>km</em></div><small id="odoHint"></small></label>
    <div class="field">${pair('mode',[['total','Wpisuję kwotę'],['liters','Wpisuję litry']],mode)}
      <div><input name="amount" inputmode="decimal" placeholder="0" value="${dot(row?.total||'')}" aria-label="Kwota lub litry"><em id="unit">zł</em></div>
      <div class="chips" id="quick">${[50,100,200,300].map(x=>`<button type="button" data-q="${x}">${x} zł</button>`).join('')}</div></div>
    <label class="field line2"><span>Cena za litr</span><div><input name="price" inputmode="decimal" placeholder="0,00" value="${row?dot((row.total/row.liters).toFixed(2)):lastPrice(tank)}"><em>zł/l</em></div></label>
    ${pair('full',[[1,'⛽ Do pełna'],[0,'Częściowo']],+full)}
    <div class="result" id="result" aria-live="polite"></div>
    <p class="bad" id="err" role="alert"></p>
    <details ${row?'open':''}><summary>Data, stacja, zdjęcie</summary>
      <div class="group"><label>Data<input type="datetime-local" name="date" value="${(row?.date||now()).replace(' ','T').slice(0,16)}"></label>
      <label>Stacja<input name="station" placeholder="opcjonalnie" value="${esc(row?.station)}"></label>
      <label>Notatka<input name="notes" placeholder="opcjonalnie" value="${esc(row?.notes)}"></label>
      <label class="check">Pominąłem poprzednie tankowanie<input type="checkbox" name="missed" ${row?.missed?'checked':''}></label></div>
      ${stations.length?`<div class="chips">${stations.map(s=>`<button type="button" data-station="${esc(s)}">${esc(s)}</button>`).join('')}</div>`:''}
      ${photoBox('fills',row)}</details>
    <button class="cta">${row?'Zapisz zmiany':'Dodaj tankowanie'}</button>
    ${row?'<button type="button" class="wide bad" id="del" style="margin-top:12px">Usuń</button>':''}</form>`;
  const f=d.querySelector('form'),el=f.elements;
  const values=()=>{
    const a=pnum(el.amount.value),p=pnum(el.price.value);
    // przy edycji bez zmiany kwoty i ceny zostają dokładnie zapisane litry
    if(row&&!dirty)return{liters:row.liters,total:row.total};
    return mode==='total'?{total:a,liters:p?+(a/p).toFixed(2):0}:{liters:a,total:+(a*p).toFixed(2)};
  };
  const entry=()=>({...values(),id:row?.id??-1,vehicle_id:car,date:el.date.value.replace('T',' '),odo:pnum(el.odo.value),tank,full:+full,missed:+el.missed.checked,station:el.station.value,notes:el.notes.value});
  function update(){
    const x=entry(),prev=others.filter(o=>o.date<=x.date&&o.odo>0).at(-1);
    const hint=$('#odoHint');hint.className='';
    if(!prev)hint.textContent='Pierwsze tankowanie: spalanie pokaże się przy następnym';
    else if(x.odo&&x.odo<=prev.odo){hint.textContent=`Mniej niż ostatnio (${nf(prev.odo,0)} km). Sprawdź licznik`;hint.className='bad'}
    else hint.textContent=x.odo?`+${nf(x.odo-prev.odo,0)} km od ostatniego`:`Ostatnio: ${nf(prev.odo,0)} km`;
    let cons='';
    if(x.liters&&x.odo){
      const list=analyze([...others,x]);if(!vehicle().fuel2)estimate(list,5);
      const me=list.find(o=>o.id===x.id);
      cons=me?.cons?`${nf(me.cons)} l/100`:me?.est?`≈ ${nf(me.est)} l/100`:'';
    }
    const cell=(b,s)=>`<div><b>${b}</b><small>${s}</small></div>`;
    $('#result').innerHTML=cell(x.liters?nf(x.liters)+' l':'–','litry')+cell(x.total?zl(x.total):'–','do zapłaty')+cell(cons||'–','spalanie');
  }
  f.oninput=e=>{if(e.target.name==='amount'||e.target.name==='price')dirty=true;$('#err').textContent='';update()};
  f.onclick=e=>{
    const t=e.target.closest('button');if(!t)return;
    const group=t.parentElement.dataset.pick;
    if(group){
      t.parentElement.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b===t));
      if(group==='full')full=t.dataset.v==='1';
      if(group==='tank'){tank=+t.dataset.v;if(!row)el.price.value=lastPrice(tank)}
      if(group==='mode'&&mode!==t.dataset.v){
        const was=values(),typed=el.amount.value;mode=t.dataset.v;dirty=true;
        el.amount.value=memo&&memo.now===typed&&memo.price===el.price.value?memo.before:was[mode]?dot(was[mode]):'';
        memo={before:typed,now:el.amount.value,price:el.price.value};
        $('#unit').textContent=mode==='total'?'zł':'l';$('#quick').hidden=mode!=='total';
      }
    }else if(t.dataset.q){el.amount.value=t.dataset.q;dirty=true}
    else if(t.dataset.station)el.station.value=t.dataset.station;
    else return;
    update();
  };
  f.onsubmit=async e=>{
    e.preventDefault();if(saving)return;
    const x=entry(),bad=(msg,input)=>{$('#err').textContent=msg;input?.focus()};
    if(!x.odo)return bad('Wpisz stan licznika',el.odo);
    if(!pnum(el.amount.value))return bad(mode==='total'?'Wpisz kwotę':'Wpisz litry',el.amount);
    if(!x.total||!x.liters)return bad('Wpisz cenę za litr',el.price);
    if(!el.date.value)return bad('Wybierz datę');
    saving=true;f.querySelectorAll('.cta,.bar button:last-child').forEach(b=>b.disabled=true);
    try{
      const r=await api(row?'PUT':'POST','/api/fills'+(row?'/'+row.id:''),x);
      await uploadQueued('fills',r.id).catch(er=>alert('Tankowanie zapisane, ale zdjęcie nie: '+er.message));
      d.close();await load();
    }catch(er){saving=false;f.querySelectorAll('button:disabled').forEach(b=>b.disabled=false);bad(er.message)}
  };
  $('#cancel').onclick=()=>d.close();
  if(row)$('#del').onclick=async()=>{
    if(!confirm('Usunąć to tankowanie?'))return;
    try{await api('DELETE','/api/fills/'+row.id);d.close();await load()}catch(er){$('#err').textContent=er.message}
  };
  update();d.showModal();d.scrollTop=0;
  if(!row)el.odo.focus();
}
