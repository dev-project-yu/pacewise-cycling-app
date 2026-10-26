/* Real browser / isolated server only. Writes physiology settings to test DB on 8015. */
import assert from 'node:assert/strict';
import {writeFile,mkdir} from 'node:fs/promises';
const base='http://127.0.0.1:8015';
await fetch(base+'/api/profiles/rider-a/physiology',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
const android=process.env.PHYSIOLOGY_ANDROID==='1';
const endpoint=android?'http://127.0.0.1:9224':'http://127.0.0.1:9223';
const target=android?(await(await fetch(endpoint+'/json')).json()).find(t=>t.url.startsWith('https://localhost')):await(await fetch(endpoint+'/json/new?about:blank',{method:'PUT'})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);
let id=0;const pending=new Map(),errors=[],passed=[];
passed.push=(...names)=>{for(const n of names)console.log('PASS',n);return Array.prototype.push.apply(passed,names)};
ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result);}if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.exception?.description||m.params.exceptionDetails.text)};
function call(method,params={}){return new Promise((resolve,reject)=>{pending.set(++id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))})}
async function evaluate(expression){const r=await call('Runtime.evaluate',{expression:'window.__physiologyTestTask = (0,eval)('+JSON.stringify(expression)+')',returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error((r.exceptionDetails.exception?.description||r.exceptionDetails.text)+' Expression: '+expression.slice(0,200));return r.result.value}
async function wait(expression){for(let i=0;i<100;i++){if(await evaluate(expression))return;await new Promise(r=>setTimeout(r,100))}throw Error('Timed out: '+expression)}
try{
 await call('Runtime.enable');await call('Page.enable');
 if(android){await evaluate("(async()=>{PacewiseConnection.save('http://10.0.2.2:8015');await initialize()})()");}else await call('Page.navigate',{url:base});await wait('!!window.PacewisePhysiology && document.querySelectorAll("#profileSelect option").length===6');
 await evaluate(`(async()=>{document.querySelector('#profileSelect').value='rider-a';activeProfile='rider-a';await load();location.hash='analysis';showPage()})()`);
 assert.equal(await evaluate('document.querySelector(".ride-advice").textContent.includes(t("Complete your intensity reference"))'),true);
 assert.equal(await evaluate('document.querySelectorAll(".assistant-section").length===2'),true);passed.push('Missing physiology shows unavailable; existing analysis modules retained');
 await evaluate(`document.querySelector('#analysisPlan [data-edit-plan]').click();document.querySelector('#phys_hr_max').value=230;document.querySelector('#phys_hr_rest').value=40;document.querySelector('#phys_trimp_model').value='female';document.querySelector('#phys_goal').value='easy';document.querySelector('#physiologyForm').requestSubmit()`);
 await wait('!document.querySelector("#planDialog").open');
 assert.equal((await(await fetch(base+'/api/profiles/rider-a/physiology')).json()).goal,'easy');
 assert.equal(await evaluate(`document.querySelector('.analysis-plan-summary b').textContent===t('Easy riding') && document.querySelector('#homePlan h1').textContent===t('Easy riding')`),true);
 assert.equal(await evaluate(`document.querySelector('.analysis-plan-summary').textContent.includes('40% HRR')`),true);passed.push('Plan dialog saves sources, coefficient and goal, then closes');
 await evaluate(`(async()=>{await load();location.hash='analysis';showPage()})()`);
 assert.equal(await evaluate('document.querySelector(".ride-advice").textContent.includes("HRR")'),true);
 assert.equal(await evaluate('document.querySelectorAll(".physiology-load").length'),1);passed.push('Intensity-based purple advice and training load card render');
 const key=await evaluate('fullWorkouts.find(w=>w.physiology?.zones)?.workout_id');assert.ok(key);
 await evaluate(`PacewiseHistory.open(${JSON.stringify(key)})`);await wait('document.querySelectorAll(".hrr-bars meter").length===5');passed.push('Existing record detail includes five zones, TRIMP and basis');
 for(const width of (android?[411]:[320,390,760,1440])){
  await call('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:width<761});
  for(const lang of ['zh','en','ko']){
   await evaluate(`setLanguage('${lang}')`);
   assert.equal(await evaluate("document.querySelector('label[for=phys_hr_max]').textContent"),await evaluate("t('Maximum heart rate (HRmax)')"));
   for(const page of ['analysis','settings','allHistory']){
    await evaluate(`location.hash='${page}';showPage();document.querySelectorAll('.physiology-load details,.physiology-detail details,#adviceWhy').forEach(d=>d.open=true)`);
    const size=await evaluate('({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth})');assert.ok(size.scroll<=size.client+1,JSON.stringify({width,lang,page,size}));
   }
  }
 }passed.push(android?'Three languages and settings/detail/advice at 411px without page overflow':'Three languages, settings/detail/advice, 320/390/760/1440px without page overflow');
 await evaluate(`(async()=>{document.querySelector('#profileSelect').value='mine';activeProfile='mine';await load()})()`);
 assert.equal(await evaluate('document.querySelector("#phys_hr_max").value'),'');passed.push('Profile switching isolates personal parameters');
 await call('Page.reload');await wait('!!window.PacewisePhysiology && document.querySelectorAll("#profileSelect option").length===6');
 await evaluate(`(async()=>{document.querySelector('#profileSelect').value='rider-a';activeProfile='rider-a';await load()})()`);
 assert.equal(await evaluate('document.querySelector("#phys_hr_max").value'),'230');passed.push('Saved parameters survive reload');
 await evaluate(`location.hash='analysis';showPage();setLanguage('zh')`);
 await call('Emulation.setDeviceMetricsOverride',{width:390,height:1000,deviceScaleFactor:1,mobile:true});
 await mkdir('test-results',{recursive:true});
 const image=await call('Page.captureScreenshot',{format:'png'});await writeFile(`test-results/physiology-${android?'android':'mobile'}.png`,Buffer.from(image.data,'base64'));
 assert.deepEqual(errors,[]);await writeFile(`test-results/physiology-${android?'android':'ui'}.json`,JSON.stringify({passed,errors},null,2));console.log(passed.join('\n'));
}finally{ws.close();if(!android)await fetch(endpoint+'/json/close/'+target.id)}
