/* Read-only action-first UI acceptance: actual A–E, all languages and widths. */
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
  assert.equal(await evaluate(`document.querySelector('.analysis-plan-summary b').textContent===t(${JSON.stringify({health:'General health',endurance:'Endurance routine',easy:'Easy riding'}[p.parameters.goal])})`),true);
  assert.equal(await evaluate(`!!document.querySelector('#analysisPlan [data-edit-plan]')`),true);
  assert.equal(await evaluate(`document.querySelector('#goalEvaluationBasis').open`),false);
  assert.equal(await evaluate(`document.querySelector('#loadCalculationBasis').open`),false);
  assert.equal(await evaluate(`document.querySelector('.load-state').textContent===t(${JSON.stringify({decreased:'Recent load decreased',maintaining:'Recent load maintained',progressive:'Recent load increasing gradually',increased:'Recent load increased markedly',insufficient_data:'Not enough data'}[p.load.load_state])})`),true);
  assert.equal(await evaluate(`document.querySelectorAll('.advice-options>li').length`),p.recommendation.target_kind==='optional_light'?3:0);
  if(p.recommendation.target_kind==='optional_light')assert.equal(await evaluate(`document.querySelector('.ride-prescription').closest('.advice-options>li')===document.querySelector('.advice-options>li')`),true);
  for(const [index,w] of [p.intensity_evaluation.latest,p.intensity_evaluation.recent_five].entries()){
   const bars=await evaluate(`document.querySelectorAll('.goal-status')[${index}].querySelectorAll('.goal-share-bar>span').length`);
   assert.equal(bars,w.zones?(w.thresholds.lower_hrr===0?2:3):0);
   if(w.zones){
    const inside=w.zones.filter(z=>w.thresholds.focus_zones.includes(z.key)).reduce((n,z)=>n+z.percent,0);
    const above=w.zones.filter(z=>z.lower_hrr>=w.thresholds.upper_hrr).reduce((n,z)=>n+z.percent,0);
    assert.ok(Math.abs(inside-w.focus_percent)<.0001);assert.ok(Math.abs(above-w.above_percent)<.0001);
    const widths=await evaluate(`[...document.querySelectorAll('.goal-status')[${index}].querySelectorAll('.goal-share-bar>span')].map(s=>parseFloat(s.style.width))`);(w.thresholds.lower_hrr===0?[w.focus_percent,w.above_percent]:[w.below_percent,w.focus_percent,w.above_percent]).forEach((v,i)=>assert.ok(Math.abs(widths[i]-v)<.0001));}
  }
  if(p.parameters.goal==='easy'){
   assert.equal(await evaluate(`document.querySelectorAll('.goal-share-values .share-below,.goal-share-bar .share-below').length`),0);
  }
  // Preserve an explicit expansion on a same-profile refresh; never force it closed.
  await evaluate(`(async()=>{document.querySelector('#goalEvaluationBasis summary').click();document.querySelector('#loadCalculationBasis summary').click();await load()})()`);
  assert.equal(await evaluate(`document.querySelector('#goalEvaluationBasis').open&&document.querySelector('#loadCalculationBasis').open`),true);
  await evaluate(`document.querySelector('#goalEvaluationBasis summary').click();document.querySelector('#loadCalculationBasis summary').click()`);
  await evaluate(`document.querySelector('[data-edit-plan]').click()`);await wait('document.querySelector("#planDialog").open');
  assert.equal(await evaluate(`document.querySelector('#phys_goal').value`),p.parameters.goal);
  await evaluate(`document.querySelector('#closePlanDialog').click()`);
  for(const width of [320,390,760,1440]){
   await call('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:width<761});
   for(const lang of ['zh','en','ko']){
    await evaluate(`setLanguage('${lang}')`);
    for(const [index,w] of [p.intensity_evaluation.latest,p.intensity_evaluation.recent_five].entries()){
     if(w.zones){
      const shares=w.thresholds.lower_hrr===0?[w.focus_percent,w.above_percent]:[w.below_percent,w.focus_percent,w.above_percent];
      assert.equal(await evaluate(`JSON.stringify([...document.querySelectorAll('.goal-status')[${index}].querySelectorAll('.goal-share-values dd')].map(e=>e.textContent))===JSON.stringify(${JSON.stringify(shares)}.map(v=>formatMetric(v)+'%'))`),true);
     }
     for(let z=0;z<5;z++)assert.equal(await evaluate(`document.querySelectorAll('.goal-zone-table tbody tr')[${z}].cells[${index+1}].firstChild.textContent===formatMetric(${JSON.stringify(w.zones?.[z]?.percent??null)})+'%'`),true);
    }

    for(const expanded of [false,true]){
     await evaluate(`document.querySelectorAll('#personalReport details').forEach(d=>d.open=${expanded})`);
     assert.equal(await evaluate(`document.documentElement.scrollWidth<=document.documentElement.clientWidth+1`),true,key+' '+width+' '+lang);
    }
   }
  }
  await evaluate(`document.querySelectorAll('#personalReport details').forEach(d=>d.open=false);document.querySelector('#goalEvaluationBasis summary').click();document.querySelector('#loadCalculationBasis summary').click()`);
  assert.equal(await evaluate(`document.querySelector('#goalEvaluationBasis').open&&document.querySelector('#loadCalculationBasis').open`),true);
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
 await evaluate(`(async()=>{
  const data=await api('/api/demo/users/rider-b'),fixture=structuredClone(data.report);
  fixture.physiology.intensity_evaluation.latest.status='deviates_goal';
  fixture.physiology.intensity_evaluation.latest.direction='target_time_shortfall';
  const html=PacewisePhysiology.evaluationCard(fixture);
  if(!html.includes(t('Not enough time in the goal band')))throw Error('Shortfall wording missing');
  const names={decreased:'Recent load decreased',maintaining:'Recent load maintained',progressive:'Recent load increasing gradually',increased:'Recent load increased markedly',insufficient_data:'Not enough data'};
  for(const [state,key] of Object.entries(names)){
   fixture.physiology.load.load_state=state;
   if(!PacewisePhysiology.loadCard(fixture).includes(t(key)))throw Error('Load state wording missing '+state);
  }
 })()`);
 passed.push('Presentation-only shortfall and all five load labels; no algorithm calls or data writes');
 await evaluate(`(async()=>{activeProfile='rider-a';document.querySelector('#profileSelect').value=activeProfile;await load();location.hash='analysis';showPage();setLanguage('zh');document.querySelectorAll('#personalReport details').forEach(d=>d.open=false)})()`);
 await mkdir('test-results',{recursive:true});
 for(const width of [390,1440]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:1100,deviceScaleFactor:1,mobile:width<761});
  const shot=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});
  await writeFile('test-results/analysis-focus-'+width+'.png',Buffer.from(shot.data,'base64'));
  await evaluate(`location.hash='dashboard';showPage();window.scrollTo(0,0)`);
  const home=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await writeFile('test-results/home-focus-'+width+'.png',Buffer.from(home.data,'base64'));
  await evaluate(`location.hash='analysis';showPage();window.scrollTo(0,0)`);
 }
 passed.push('Three languages and four viewport widths, including expanded evidence');
 assert.deepEqual(errors,[]);await mkdir('test-results',{recursive:true});await writeFile('test-results/final-ui-polish.json',JSON.stringify({passed,errors},null,2));
}finally{ws.close();await fetch(endpoint+'/json/close/'+target.id)}
