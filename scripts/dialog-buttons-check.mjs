/* Read-only regression of all real demo profiles and simulation disclosure. */
import assert from 'node:assert/strict';
import {writeFile,mkdir} from 'node:fs/promises';
const base=process.env.APP_URL||'http://127.0.0.1:8000';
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
 await call('Runtime.enable');await call('Page.enable');await call('Page.navigate',{url:base});
 await wait('!!window.PacewisePhysiology && typeof openWorkoutDialog === "function"');
 for(const width of [320,390,760,1440]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<761});
  for(const lang of ['zh','en','ko']){
   await evaluate(`setLanguage('${lang}')`);
   for(const kind of ['workout','plan']){
    await evaluate(kind==='workout'?'openWorkoutDialog()':'PacewisePhysiology.openPlan()');
    const check=await evaluate(`(()=>{const d=document.getElementById('${kind}Dialog'),b=document.getElementById('${kind==='workout'?'submitBtn':'savePhysiology'}'),r=b.getBoundingClientRect(),form=b.closest('form').getBoundingClientRect();d.scrollLeft=50;return {overflow:d.scrollWidth>d.clientWidth+1,left:d.scrollLeft,white:getComputedStyle(b).color==='rgb(255, 255, 255)',full:Math.abs(r.width-form.width)<2,center:Math.abs((r.left+r.right)-(form.left+form.right))<3,label:b.textContent,arrow:!!b.querySelector('span')}})()`);
    assert.equal(check.overflow,false,`${width} ${lang} ${kind} overflow`);assert.equal(check.left,0);assert.equal(check.white,true);assert.equal(check.full,true);assert.equal(check.center,true);assert.equal(check.arrow,false);
    if(kind==='workout')assert.equal(check.label,await evaluate(`t('Save record')`));
    await evaluate(kind==='workout'?'closeWorkoutDialog()':'PacewisePhysiology.closePlan()');
   }
   passed.push(width+' '+lang+' dialogs: vertical-only, full-width white-label actions');
  }
 }
 assert.deepEqual(errors,[]);await mkdir('test-results',{recursive:true});await writeFile('test-results/dialog-buttons.json',JSON.stringify({passed,errors},null,2));
}finally{ws.close();await fetch(endpoint+'/json/close/'+target.id)}
