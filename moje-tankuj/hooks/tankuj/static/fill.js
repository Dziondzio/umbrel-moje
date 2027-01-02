/* Ekran tankowania. Wpisujesz kwotę ALBO litry, resztę liczy cena za litr. */
function fillForm(row,pre={}){
  const others=mine('fills').filter(x=>x.id!==row?.id).sort((a,b)=>a.date.localeCompare(b.date)||a.odo-b.odo);
  const lastPrice=t=>{const x=others.filter(x=>x.tank===t&&x.total).at(-1);return x?dot((x.total/x.liters).toFixed(2)):''};
  let mode=pre.mode||'total',dirty=false,memo=null;
  const tank0=row?.tank||pre.tank||others.at(-1)?.tank||1;
  const stations=[...new Set(others.map(x=>x.station).filter(Boolean).reverse())].slice(0,4);
  const f=sheet({title:row?'Tankowanie':'Nowe tankowanie',cta:row?'Zapisz zmiany':'Dodaj tankowanie',delAsk:'Usunąć to tankowanie?',body:`
    ${vehicle().fuel2?pick('tank',[[1,esc(fuelName(1))],[2,esc(fuelName(2))]],tank0):''}
    ${big('odo','Stan licznika',{unit:'km',value:row?.odo||'',placeholder:'0',inputmode:'numeric',hint:'<small id="odoHint"></small>'})}
    <div class="field">${pick('mode',[['total','Wpisuję kwotę'],['liters','Wpisuję litry']],mode)}
      <div class="in"><input name="amount" inputmode="decimal" placeholder="0" value="${dot(row?.total||pre.amount||'')}" aria-label="Kwota lub litry"><em id="unit">${mode==='total'?'zł':'l'}</em></div>
      <div id="quick"${mode==='total'?'':' hidden'}>${hints('amount',[50,100,200,300].map(x=>[x,x+' zł']))}</div></div>
    ${big('price','Cena za litr',{cls:'line2',unit:'zł/l',value:row?dot((row.total/row.liters).toFixed(2)):pre.price||lastPrice(tank0),placeholder:'0,00',inputmode:'decimal'})}
    ${pick('full',[[1,'Do pełna'],[0,'Częściowo']],row?+!!row.full:1)}
    <div class="result" id="result" aria-live="polite"></div>
    <details ${row||pre.station?'open':''}><summary>Data, stacja, zdjęcie</summary>
      <div class="group">${row1('date','Data',{type:'datetime-local',value:(row?.date||now()).replace(' ','T').slice(0,16)})}
      ${row1('station','Stacja',{value:row?.station||pre.station,placeholder:'opcjonalnie'})}${row1('notes','Notatka',{value:row?.notes,placeholder:'opcjonalnie'})}
      ${check('missed','Pominąłem poprzednie tankowanie',row?.missed)}</div>
      ${hints('station',stations.map(s=>[s,esc(s)]))}${photoBox('fills',row)}</details>`,
    submit:async()=>{
      const x=entry();
      if(!x.odo)need('Wpisz stan licznika',el.odo);
      if(!pnum(el.amount.value))need(mode==='total'?'Wpisz kwotę':'Wpisz litry',el.amount);
      if(!x.total||!x.liters)need('Wpisz cenę za litr',el.price);
      if(!el.date.value)need('Wybierz datę');
      const r=await api(row?'PUT':'POST','/api/fills'+(row?'/'+row.id:''),x);
      await uploadQueued('fills',r.id);$('#dlg').close();await load();
    },
    del:row&&(async()=>{await api('DELETE','/api/fills/'+row.id);$('#dlg').close();await load()})});
  const el=f.elements,tank=()=>+(el.tank?.value||tank0);
  const values=()=>{
    const a=pnum(el.amount.value),p=pnum(el.price.value);
    // przy edycji bez zmiany kwoty i ceny zostają dokładnie zapisane litry
    if(row&&!dirty)return{liters:row.liters,total:row.total};
    return mode==='total'?{total:a,liters:p?+(a/p).toFixed(2):0}:{liters:a,total:+(a*p).toFixed(2)};
  };
  const entry=()=>({...values(),id:row?.id??-1,vehicle_id:car,date:el.date.value.replace('T',' '),odo:pnum(el.odo.value),tank:tank(),full:+el.full.value,missed:+el.missed.checked,station:el.station.value,notes:el.notes.value});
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
  f.oninput=e=>{
    const n=e.target.name;
    if(n==='amount'||n==='price')dirty=true;
    if(n==='tank'&&!row)el.price.value=lastPrice(tank());
    if(n==='mode'&&mode!==el.mode.value){
      const was=values(),typed=el.amount.value;mode=el.mode.value;dirty=true;
      // powrót do poprzedniego trybu bez zmian oddaje dokładnie to, co było wpisane
      el.amount.value=memo&&memo.now===typed&&memo.price===el.price.value?memo.before:was[mode]?dot(was[mode]):'';
      memo={before:typed,now:el.amount.value,price:el.price.value};
      $('#unit').textContent=mode==='total'?'zł':'l';$('#quick').hidden=mode!=='total';
    }
    update();
  };
  update();
  if(!row)el.odo.focus();
}
