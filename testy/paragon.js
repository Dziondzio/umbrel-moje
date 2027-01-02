/* node testy/paragon.js */
const {parseReceipt:p}=require('../moje-domowy-sejf/hooks/sejf/static/paragon.js');
const eq=(a,b)=>{const x=JSON.stringify(a),y=JSON.stringify(b);require('assert').strictEqual(x,y)};
eq(p('JERONIMO MARTINS POLSKA S.A.\n62-025 Kostrzyn\nNIP 779-10-11-327\n2026-12-30 0123\nPARAGON FISKALNY\nMLEKO 2 x3,49 6,98A\nSPRZED. OPODATK. A 6,98\nKWOTA A 23,00% 1,31\nSUMA PTU 1,31\nSUMA PLN 6,98','2027-01-02'),{amount:6.98,date:'2026-12-30',shop:'Biedronka'});
eq(p('TERG S.A.\nul. Za Dworcem 1D\n77-400 Złotów\n14.11.2026\nPRALKA 1 * 1 899,00 = 1 899,00 A\nSuma PTU 355,10\nSUMA: PLN 1 899,00\nKarta płatnicza 1899,00','2027-01-02'),{amount:1899,date:'2026-11-14',shop:'Media Expert'});
eq(p('"ELEKTRO-DOM" Jan Kowalski Sp. z o.o.\nNIP: 123-456-78-90\n31-02-2026\n05-01-2026\nDO ZAPŁATY\n249 ,99','2027-01-02'),{amount:249.99,date:'2026-01-05',shop:'ELEKTRO-DOM Jan Kowalski'});
eq(p('xx','2027-01-02'),{amount:0,date:'',shop:''});
console.log('OK');
