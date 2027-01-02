/* Promocje na paliwo: ile zostaje w kieszeni przy tej liczbie litrów, z czym i jak. */
const FUELS=['Pb95','Pb98','ON','LPG'];
const NEEDS={kdr:'Karta Dużej Rodziny',tmobile:'T-Mobile'};
const promo={list:null,err:'',fuel:'',liters:'40',have:[],prices:{},...JSON.parse(localStorage.getItem('promo')||'{}')};
const savePromo=()=>localStorage.setItem('promo',JSON.stringify({fuel:promo.fuel,liters:promo.liters,have:promo.have,prices:promo.prices}));
const OTHER='Inna stacja';
function guessFuel(){
  const s=fuelName(1).toLowerCase();
  return/98/.test(s)?'Pb98':/lpg|gaz/.test(s)?'LPG':/^on|diesel|ropa|napęd/.test(s)?'ON':'Pb95';
}
const promoFuel=()=>promo.fuel||guessFuel();
// cena z pylonu liczy się tylko dziś, jutro byłaby myląca
const pylon=chain=>{const p=promo.prices[chain+'|'+promoFuel()];return p?.date===today()?p.price:0};
function setPylon(chain,price){
  for(const k in promo.prices)if(promo.prices[k].date!==today())delete promo.prices[k];
  if(price)promo.prices[chain+'|'+promoFuel()]={price,date:today()};else delete promo.prices[chain+'|'+promoFuel()];
  savePromo();
}
function deals(){
  const L=pnum(promo.liters),fuel=promoFuel(),price=x=>pylon(x);
  const worth=(o,t)=>t?t.gr*Math.min(L,o.limit||L)/100:0;
  return promo.list.offers.filter(o=>!o.until||o.until>=today()).map(o=>{
    const fit=o.tiers.filter(t=>t.fuels.includes(fuel)),free=fit.find(t=>!t.buy),buy=fit.find(t=>t.buy),main=free||buy;
    const save=worth(o,main),p=price(o.chain);
    return{o,main,buy:free&&buy,save,more:free&&buy?worth(o,buy):0,pay:p?p*L-save:0,ok:!o.need||promo.have.includes(o.need)};
  }).filter(d=>d.main).sort((a,b)=>b.save-a.save);
}
const names=a=>[...new Set(a)].join(' i ');
function dealRow(d){
  const{o,main}=d,end=o.until?`do ${day(o.until)}`:'bez daty końca';
  return`<div class="row" role="button" tabindex="0" data-deal="${o.id}"><span class="badge ${o.color}">${initial(o.chain)}</span>
    <div class="txt"><b>${esc(o.chain)}</b><small>${esc(o.how)} · ${end}${main.buy?`<br>wymaga: ${esc(main.buy)}`:''}${d.buy?`<br>−${zl(d.more)}, gdy dodasz ${esc(d.buy.buy)}`:''}</small></div>
    <div class="val"><b>−${zl(d.save)}</b>${d.pay?`<span class="pill">${zl(d.pay)}</span>`:`<small>${main.gr} gr/l</small>`}</div></div>`;
}
function promoResults(){
  const L=pnum(promo.liters),all=deals(),mine=all.filter(d=>d.ok),free=mine.filter(d=>!d.main.buy),buy=mine.filter(d=>d.main.buy),no=all.filter(d=>!d.ok);
  // koszt porównujemy tylko między stacjami z ceną wpisaną dzisiaj; rabat z zakupem nie jest darmowy, więc odpada
  const best=free.filter((d,i)=>free.findIndex(x=>x.o.chain===d.o.chain)===i);
  const paid=best.filter(d=>d.pay).map(d=>({name:d.o.chain,pay:d.pay,how:d.o.how}));
  for(const c of new Set([OTHER,...promo.list.offers.map(o=>o.chain)]))if(pylon(c)&&!paid.some(x=>x.name===c))paid.push({name:c,pay:pylon(c)*L,how:'bez rabatu'});
  paid.sort((a,b)=>a.pay-b.pay);
  let big='',trio='';
  if(!L)big=`<small>Wpisz, ile litrów tankujesz</small><div class="num">–</div>`;
  else if(paid.length>1){
    const top=paid.filter(x=>x.pay-paid[0].pay<.005);
    big=`<small>Najtaniej: ${esc(names(top.map(x=>x.name)))}${top.length===1?' · '+esc(top[0].how):''}</small><div class="num">${nf(paid[0].pay)}<span>zł za ${nf(L,L%1?1:0)} l</span></div>`;
    trio=paid.slice(0,3).map(x=>`<div><b>${zl(x.pay)}</b><small>${esc(x.name)}</small></div>`).join('');
  }else if(free.length){
    const top=free.filter(d=>free[0].save-d.save<.005);
    big=`<small>Największy rabat: ${esc(names(top.map(d=>d.o.chain)))}</small><div class="num">−${nf(free[0].save)}<span>zł na ${nf(L,L%1?1:0)} l</span></div>`;
    trio=best.slice(0,3).map(d=>`<div><b>${d.main.gr} gr/l</b><small>${esc(d.o.chain)}</small></div>`).join('');
  }else big=`<small>${esc(promoFuel())}</small><div class="num">–<span>brak rabatu bez zakupów</span></div>`;
  const list=(title,a)=>a.length?`<div class="sec"><span>${title}</span></div><div class="list">${a.map(dealRow).join('')}</div>`:'';
  const old=(new Date(today())-new Date(promo.list.updated))/864e5;
  $('#promoHero').innerHTML=big+(trio?`<div class="trio">${trio}</div>`:'');
  $('#promoList').innerHTML=(old>14?`<p class="hint bad">Lista ma ${nf(old,0)} dni. Sprawdź warunki w aplikacji stacji.</p>`:'')
    +(L?list('Bez dodatkowych zakupów',free)+list('Przy zakupach na stacji',buy)+list('Gdy masz kartę lub T-Mobile',no):'')
    +(all.length?'':empty(ICONS.fills,'Brak promocji',`Nie ma teraz rabatu na ${esc(promoFuel())}.`))
    +`<p class="hint">Stan z ${plDate(promo.list.updated)}. Rabaty zwykle się nie łączą.</p>`;
  $('#otherPrice').textContent=pylon(OTHER)?zl(pylon(OTHER))+'/l':'';
}
function promoView(V){
  const head=seg('fills',[['log','Dziennik'],['promo','Promocje']]);
  if(!promo.list){
    V.innerHTML=head+(promo.err?empty(ICONS.fills,'Nie udało się wczytać',esc(promo.err))+'<button class="wide" id="promoRetry">Spróbuj ponownie</button>':'<p class="hint">Wczytuję…</p>');
    if(!promo.err)api('GET','/api/promo').then(x=>{promo.list=x},x=>{promo.err=x.message}).then(()=>{if(tab==='fills'&&sub.fills==='promo')render()});
    return;
  }
  V.innerHTML=head+`<div class="cols"><div><section class="hero" id="promoHero"></section>
    <form id="promoForm" autocomplete="off">${pick('fuel',FUELS.map(x=>[x,x]),promoFuel())}${big('liters','Ile tankuję',{cls:'line2',unit:'l',value:promo.liters,placeholder:'0',inputmode:'decimal'})}</form>
    <div class="sec"><span>Mam</span></div><div class="chips">${Object.entries(NEEDS).map(([k,l])=>`<button data-have="${k}" class="${promo.have.includes(k)?'on':''}" aria-pressed="${promo.have.includes(k)}">${l}</button>`).join('')}</div>
    <div class="list"><div class="row" role="button" tabindex="0" id="otherStation">${badge(ICONS.fills,'gray')}<div class="txt"><b>Stacja bez rabatu</b><small>np. przy markecie, do porównania</small></div><div class="val"><b id="otherPrice"></b></div></div></div></div>
    <div id="promoList"></div></div>`;
  $('#promoForm').onsubmit=e=>e.preventDefault();
  $('#promoForm').oninput=e=>{promo[e.target.name]=e.target.value;savePromo();promoResults()};
  promoResults();
}
const priceField=chain=>big('price','Cena na pylonie dziś',{cls:'line2',unit:'zł/l',value:pylon(chain)?dot(pylon(chain).toFixed(2)):'',placeholder:'0,00',inputmode:'decimal'});
function otherSheet(){
  sheet({title:'Stacja bez rabatu',cta:'Porównaj',body:priceField(OTHER)+`<p class="hint">${esc(promoFuel())}. Wpisz też cenę przy stacji z rabatem, a zobaczysz, gdzie zapłacisz mniej.</p>`,
    submit:f=>{setPylon(OTHER,pnum(f.price.value));$('#dlg').close();promoResults()}});
}
function dealSheet(d){
  const{o}=d,L=pnum(promo.liters),fuel=promoFuel();
  const f=sheet({title:esc(o.chain),close:'Zamknij',cta:'Zapisz cenę',body:`<div class="result" id="dealSum"></div>${priceField(o.chain)}
    <div class="sec"><span>Jak skorzystać</span></div><ol class="steps">${o.steps.map(s=>`<li>${esc(s)}</li>`).join('')}</ol>
    <div class="sec"><span>Warunki</span></div><div class="card">${o.tiers.map(t=>`<p><b>${t.gr} gr/l</b> ${esc(t.fuels.join(', '))}${t.buy?`, ${esc(t.buy)}`:''}</p>`).join('')}
      <p>${o.limit?`Do ${o.limit} l na tankowanie. `:''}${o.until?`Ważne do ${plDate(o.until)}. `:''}${o.need?`Potrzebujesz: ${NEEDS[o.need]}. `:''}${esc(o.notes)}</p>
      <a href="${esc(o.src)}" target="_blank" rel="noopener noreferrer">Źródło</a></div>
    <button type="button" class="wide" id="dealFill">Zapisz tankowanie z tym rabatem</button>`,
    submit:f=>{setPylon(o.chain,pnum(f.price.value));$('#dlg').close();promoResults()}});
  const cell=(b,s)=>`<div><b>${b}</b><small>${s}</small></div>`;
  const draw=()=>{const p=pnum(f.price.value);$('#dealSum').innerHTML=cell('−'+zl(d.save),'rabat')+cell(p?zl(p*L-d.save):'–','do zapłaty')+cell(p&&L?zl(p-d.save/L):'–','za litr')};
  f.addEventListener('input',draw);draw();
  $('#dealFill').onclick=()=>{
    const p=pnum(f.price.value),t=vehicle().fuel2&&/lpg|gaz/i.test(vehicle().fuel2)===(fuel==='LPG')?2:1;
    if(p)setPylon(o.chain,p);
    // po rabacie liczy się cena faktycznie zapłacona
    fillForm(null,{station:o.chain,tank:t,mode:'liters',amount:L?dot(L):'',price:p&&L?dot((p-d.save/L).toFixed(2)):''});
  };
}
document.addEventListener('click',e=>{
  const t=e.target.closest('[data-have],[data-deal],#otherStation,#promoRetry');if(!t)return;
  if(t.dataset.have){const k=t.dataset.have,on=!promo.have.includes(k);promo.have=on?[...promo.have,k]:promo.have.filter(x=>x!==k);t.classList.toggle('on',on);t.setAttribute('aria-pressed',on);savePromo();promoResults()}
  else if(t.dataset.deal)dealSheet(deals().find(d=>d.o.id===t.dataset.deal));
  else if(t.id==='otherStation')otherSheet();
  else{promo.err='';render()}
});
