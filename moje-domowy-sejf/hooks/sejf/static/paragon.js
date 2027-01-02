/* Czytanie paragonu. OCR (tesseract.js) działa w przeglądarce telefonu: zdjęcie nigdzie nie wychodzi, a Raspberry Pi nie ma z tym pracy. */
const SHOPS=[['Biedronka',/biedronk|jeronimo/],['Lidl',/\blidl\b/],['Kaufland',/kaufland/],['Auchan',/auchan/],['Carrefour',/carrefour/],['Żabka',/[zż]abka/],['Dino',/\bdino\b/],['Netto',/\bnetto sp|\bnetto\s*$/],['Stokrotka',/stokrotka/],['Aldi',/\baldi\b/],['Rossmann',/ros+man/],['Hebe',/\bhebe\b/],['Super-Pharm',/super.?pharm/],['Media Expert',/media ?expert|\bterg\b/],['RTV Euro AGD',/euro.?net|rtv euro/],['Media Markt',/media ?markt/],['Neonet',/neonet/],['x-kom',/x-kom/],['Komputronik',/komputronik/],['Morele',/morele/],['Leroy Merlin',/leroy/],['Castorama',/castorama/],['OBI',/\bobi\b/],['IKEA',/\bikea\b/],['Jysk',/\bjysk\b/],['Action',/\baction\b/],['Pepco',/pepco/],['Decathlon',/decathlon/],['Empik',/empik/],['CCC',/\bccc\b/],['Reserved',/reserved|\blpp\b/],['Orlen',/orlen/],['Allegro',/allegro/],['Amazon',/amazon/]];
const fold=s=>s.toLowerCase().replace(/[ąćęłńóśźż]/g,c=>'acelnoszz'['ąćęłńóśźż'.indexOf(c)]);

function parseReceipt(text,today){
  const lines=text.split(/\n/).map(l=>l.trim()).filter(Boolean),low=lines.map(fold);
  /* kwota: wiersz SUMA PLN albo DO ZAPŁATY; podsumowania podatku (PTU) pomijamy */
  const money=l=>[...l.replace(/(\d)\s*([.,])\s*(\d{2})(?!\d)/g,'$1$2$3').matchAll(/(?<![\d.,])(\d{1,3}(?: \d{3})+|\d{1,6})[.,](\d{2})(?![\d%]|[.,]\d)/g)].map(m=>+(m[1].replace(/ /g,'')+'.'+m[2]));
  const score=l=>/ptu|podat|opodat|rabat|opust|reszta|gotowk|kaucj/.test(l)?0:/[s5]um[ao4]\s*:?\s*(pln|pin|zl)/.test(l)?4:/do zap[l1i]/.test(l)?3:/\b(suma|sum4|razem|lacznie)\b/.test(l)?2:/karta|platnicz|zaplacono/.test(l)?1:0;
  let amount=0,best=0;
  low.forEach((l,i)=>{
    const s=score(l);if(s<=best)return;
    // kwota bywa w następnym wierszu, gdy drukarka ją powiększa
    const m=money(l).at(-1)??(s>1&&low[i+1]&&!score(low[i+1])?money(low[i+1]).at(-1):0);
    if(m>0){amount=m;best=s}
  });
  /* data */
  let date='';
  for(const m of text.matchAll(/(?<!\d)(20\d\d)\s?[-./]\s?(\d{1,2})\s?[-./]\s?(\d{1,2})(?!\d)|(?<!\d)(\d{1,2})\s?[-./]\s?(\d{1,2})\s?[-./]\s?(20\d\d)(?!\d)/g)){
    const [y,mo,d]=m[1]?[m[1],m[2],m[3]]:[m[6],m[5],m[4]],iso=`${y}-${mo.padStart(2,'0')}-${d.padStart(2,'0')}`,t=new Date(iso+'T00:00Z');
    if(!isNaN(t)&&t.toISOString().slice(0,10)===iso&&iso<=today&&iso>'2005'){date=iso;break}
  }
  /* sklep: najpierw znane sieci, potem pierwszy wiersz wyglądający na nazwę */
  const all=low.join('\n');
  let shop=(SHOPS.find(([,re])=>new RegExp(re.source,'m').test(all))||[])[0]||'';
  if(!shop){
    const i=low.findIndex((l,i)=>i<6&&(l.match(/[a-z]/g)||[]).length>=4&&!/paragon|fiskaln|nip|faktur|^ul[. ]|\bul\.|\d\d-\d{3}|tel[.:]|www|kasa/.test(l));
    if(i>=0)shop=lines[i].replace(/[^\p{L}\d&.\- ]/gu,' ').replace(/\b(sp\.? ?z ?o\.? ?o\.?|s\.? ?a\.?|sp\.? ?[jk]\.?)\s*$/i,'').replace(/\s+/g,' ').trim().slice(0,40);
  }
  return{amount,date,shop};
}

/* Szare zdjęcie z wyrównanym oświetleniem: cień i zagięcie nie zlewają się z drukiem. */
async function prepare(file){
  const url=URL.createObjectURL(file),img=new Image();
  try{await new Promise((ok,no)=>{img.onload=ok;img.onerror=()=>no(new Error('Nie udało się otworzyć zdjęcia'));img.src=url})}finally{URL.revokeObjectURL(url)}
  const k=Math.min(2,2200/Math.max(img.width,img.height)),w=Math.round(img.width*k),h=Math.round(img.height*k);
  const c=document.createElement('canvas');c.width=w;c.height=h;const g=c.getContext('2d',{willReadFrequently:true});
  g.drawImage(img,0,0,w,h);const im=g.getImageData(0,0,w,h),p=im.data,n=w*h,y=new Uint8Array(n),sum=new Float64Array((w+1)*(h+1));
  for(let i=0;i<n;i++)y[i]=(p[i*4]*77+p[i*4+1]*150+p[i*4+2]*29)>>8;
  for(let r=0;r<h;r++){let s=0;for(let x=0;x<w;x++){s+=y[r*w+x];sum[(r+1)*(w+1)+x+1]=sum[r*(w+1)+x+1]+s}}
  const R=Math.round(Math.max(w,h)/40);
  for(let r=0;r<h;r++)for(let x=0;x<w;x++){
    const x0=Math.max(0,x-R),x1=Math.min(w,x+R),y0=Math.max(0,r-R),y1=Math.min(h,r+R);
    const mean=(sum[y1*(w+1)+x1]-sum[y0*(w+1)+x1]-sum[y1*(w+1)+x0]+sum[y0*(w+1)+x0])/((x1-x0)*(y1-y0));
    const i=r*w+x,v=Math.max(0,Math.min(255,(y[i]/(mean||1)-.55)*560));p[i*4]=p[i*4+1]=p[i*4+2]=v;
  }
  g.putImageData(im,0,0);return c;
}
let ocrWorker,ocrStep=()=>{};
async function readReceipt(file,step){
  ocrStep=step;
  ocrWorker??=(async()=>{
    if(!window.Tesseract)await new Promise((ok,no)=>{const s=document.createElement('script');s.src='/ocr/tesseract.min.js';s.onload=ok;s.onerror=()=>no(new Error('Nie udało się wczytać OCR'));document.head.append(s)});
    const w=await Tesseract.createWorker('pol',1,{workerPath:'/ocr/worker.min.js',corePath:'/ocr/tesseract-core-simd-lstm.wasm.js',langPath:'/ocr',workerBlobURL:false,
      logger:m=>ocrStep(m.status==='recognizing text'?m.progress:0)});
    await w.setParameters({tessedit_pageseg_mode:'4',preserve_interword_spaces:'0'});return w;
  })().catch(x=>{ocrWorker=null;throw x instanceof Error?x:new Error('OCR nie działa w tej przeglądarce')});
  const w=await ocrWorker,{data}=await w.recognize(await prepare(file));
  return{...parseReceipt(data.text,today()),text:data.text};
}
if(typeof module!=='undefined')module.exports={parseReceipt};
