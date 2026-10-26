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
 await call('Runtime.enable');await call('Page.enable');await call('Page.navigate',{url:base});await wait('!!window.PacewisePhysiology && document.querySelectorAll("#profileSelect option").length===6');
 for(const suffix of 'abcde'){
  const key='rider-'+suffix,data=await(await fetch(base+'/api/demo/users/'+key)).json(),p=data.report.physiology;
  await evaluate(`(async()=>{document.querySelector('#profileSelect').value='${key}';activeProfile='${key}';await load();location.hash='analysis';showPage()})()`);
  assert.equal(await evaluate(`document.querySelector('.physiology-load-grid>div:last-child strong').textContent`),p.load.ratio==null?'—':p.load.ratio.toFixed(2));
  assert.equal(await evaluate(`document.querySelectorAll('.ride-assistant>section').length`),3);
  assert.equal(await evaluate(`document.querySelector('#rideAdviceTitle').textContent===t(${JSON.stringify(p.recommendation.headline)})`),true);
  await evaluate(`document.querySelector('#adviceWhy').open=true`);
  assert.equal(await evaluate(`document.querySelector('#adviceWhy').textContent.includes(${JSON.stringify(String(p.recommendation.activity_context.complete_week.count))})`),true);
  if(p.recommendation.target_hrr){
   const labelKey=p.recommendation.target_kind==='optional_light'?'If choosing a light ride: reference heart-rate range':p.recommendation.target_kind==='goal_upper_bound'?'Next ride: reference heart-rate upper limit':'Next ride: reference heart-rate range';
   assert.equal(await evaluate(`document.querySelector('.advice-target-label').textContent===t(${JSON.stringify(labelKey)})`),true);
   assert.equal(await evaluate(`document.querySelector('.ride-prescription strong').textContent.includes(formatMetric(${p.recommendation.target_bpm[p.recommendation.target_kind==='goal_upper_bound'?1:0]}))`),true);
  }else assert.equal(await evaluate(`document.querySelector('.advice-target-label')`),null);
  if(p.intensity_evaluation.latest.zones||p.intensity_evaluation.recent_five.zones)assert.equal(await evaluate(`document.querySelector('.goal-zone-table').closest('details').id==='goalEvaluationBasis'`),true);
  passed.push(key+' actual data: load state '+p.load.load_state+', advice '+p.recommendation.reason);
 }
 for(const width of [320,390,760,1440]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:width<761});
  for(const lang of ['zh','en','ko']){
   await evaluate(`setLanguage('${lang}');document.querySelector('#adviceWhy').open=true;document.querySelector('#goalEvaluationBasis').open=true`);
   assert.equal(await evaluate(`document.documentElement.scrollWidth<=document.documentElement.clientWidth+1`),true);
  }
 }
 passed.push('Three languages and four viewport widths, including expanded evidence');
 assert.deepEqual(errors,[]);await mkdir('test-results',{recursive:true});await writeFile('test-results/load-policy-ui.json',JSON.stringify({passed,errors},null,2));
}finally{ws.close();await fetch(endpoint+'/json/close/'+target.id)}
