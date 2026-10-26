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
 await call('Runtime.enable');await call('Page.enable');
 if(android)await wait('!!window.PacewiseConnection && typeof initialize==="function"');
 if(android)await evaluate(`window.__demoInitialize=(async()=>{PacewiseConnection.save(${JSON.stringify(process.env.ANDROID_TEST_SERVER||'http://10.0.2.2:8000')});await initialize()})()`);
 else await call('Page.navigate',{url:base});
 await wait('!!window.PacewisePhysiology && document.querySelectorAll("#profileSelect option").length===6');
 for(const suffix of 'abcde'){
  const key='rider-'+suffix;
  const data=await(await fetch(base+'/api/demo/users/'+key)).json(),p=data.report.physiology;
  assert.ok(p.recommendation.target_hrr);assert.ok(p.load.ratio==null||p.load.ratio>0);
  await evaluate(`(async()=>{document.querySelector('#profileSelect').value='${key}';activeProfile='${key}';await load();location.hash='analysis';showPage()})()`);
  assert.equal(await evaluate(`document.querySelector('.ride-advice .physiology-simulation').textContent===t('Simulated personal parameters and goals · actual recorded heart rate')`),true);
  assert.equal(await evaluate(`document.querySelector('.ride-advice').textContent.includes('HRR')`),true);
  assert.equal(await evaluate(`document.querySelector('#phys_experience').value`),p.parameters.experience);
  assert.equal(await evaluate(`document.querySelector('#phys_is_simulated,#phys_hr_max_source,#phys_hr_rest_source,#physiologyDemoNote')`),null);
  assert.equal(await evaluate(`document.querySelector('#homePlan .plan-goal').textContent.includes(t(${JSON.stringify({health:'General health',endurance:'Endurance routine',easy:'Easy riding'}[p.parameters.goal])}))`),true);
  assert.equal(await evaluate(`document.querySelector('#homePlan .plan-sources').textContent.includes(formatMetric(${p.parameters.hr_max}))`),true);
  assert.equal(await evaluate(`document.querySelector('#homePlan .plan-range').textContent.includes('${p.intensity_evaluation.latest.thresholds.lower_hrr*100}–${p.intensity_evaluation.latest.thresholds.upper_hrr*100}% HRR')`),true);
  await evaluate(`location.hash='dashboard';showPage();document.querySelector('#homePlan .primary-link').click()`);
  assert.equal(await evaluate(`location.hash`),'#dashboard');
  assert.equal(await evaluate(`document.querySelector('#planDialog').open`),true);
  assert.equal(await evaluate(`document.querySelector('#settingsPage #physiologyForm')===null`),true);
  assert.equal(await evaluate(`document.querySelector('#planDialog #physiologyForm')!==null`),true);
  assert.equal(await evaluate(`document.querySelector('#phys_hr_max').value`),String(p.parameters.hr_max));
  const saved=await evaluate(`(async()=>{const oldApi=api,oldLoad=load;let body;try{api=async(path,options)=>{body=JSON.parse(options.body);return {}};load=async()=>{};document.querySelector('#phys_hr_max').value=230;document.querySelector('#physiologyForm').requestSubmit();for(let n=0;n<30&&document.querySelector('#planDialog').open;n++)await new Promise(r=>setTimeout(r,10));if(document.querySelector('#planDialog').open)throw Error('Plan did not close after save');return body}finally{api=oldApi;load=oldLoad}})()`);
  assert.equal(saved.hr_max,230);assert.equal(saved.hr_max_source,'manual');
  assert.equal(saved.hr_rest,p.parameters.hr_rest);assert.equal(saved.hr_rest_source,p.parameters.hr_rest_source);
  assert.equal(saved.trimp_model,p.parameters.trimp_model);assert.equal(saved.goal,p.parameters.goal);
  assert.equal(saved.is_simulated,p.parameters.is_simulated);
  await evaluate(`load()`);

  await evaluate(`PacewisePhysiology.closePlan();location.hash='allHistory';showPage()`);
  await new Promise(r=>setTimeout(r,100));
  await evaluate(`document.querySelector('#addWorkoutBtn').click()`);
  assert.equal(await evaluate(`document.querySelector('#workoutDialog').open`),true);
  await evaluate(`closeWorkoutDialog();location.hash='analysis';showPage()`);

  assert.equal(await evaluate(`document.querySelector('#phys_history_start,#phys_log_complete')`),null);
  assert.equal(data.workouts[0].physiology.heart_rate_source,'endomondo_recorded_series');
  const matchLabels={matches_goal:'Intensity fits your goal',deviates_goal:'Intensity differs from your goal',insufficient_data:'Not enough data'};
  for(const [i,window] of ['latest','recent_five'].entries()){
   assert.equal(await evaluate(`document.querySelectorAll('.goal-status strong')[${i}].textContent`),await evaluate(`t(${JSON.stringify(matchLabels[p.intensity_evaluation[window].status])})`));
  }
  assert.equal(await evaluate(`document.querySelectorAll('.goal-zone-table tbody tr').length`),5);
  assert.equal(await evaluate(`Array.from(document.querySelector('.ride-assistant').children).slice(0,3).map(n=>n.matches('.ride-advice')?'advice':n.matches('.ride-evaluation')?'evaluation':n.matches('.physiology-load')?'load':'other').join(',')`),'advice,evaluation,load');
  assert.equal(await evaluate(`document.querySelectorAll('.ride-assistant>section').length`),3);
  assert.equal(await evaluate(`document.querySelectorAll('#advancedAnalysis,.ride-changes,.ride-levels,.ride-trends,.ride-relationship,.ride-volume,.trimp-bars').length`),0);
  assert.equal(await evaluate(`document.querySelector('.physiology-load-grid>div:first-child strong').textContent`),p.load.week.daily_average.toFixed(2)+' AU');
  assert.equal(await evaluate(`document.querySelector('.physiology-load-grid>div:nth-child(2) strong').textContent`),p.load.month.daily_average.toFixed(2)+' AU');
  assert.equal(await evaluate(`document.querySelector('.physiology-load-grid>div:last-child strong').textContent`),(p.load.ratio==null?'—':p.load.ratio.toFixed(2)));
  assert.equal(await evaluate(`document.querySelector('.ride-advice').textContent.includes(PacewiseReport.text(${JSON.stringify(p.recommendation.evaluation_message)}))`),true);
  await evaluate(`document.querySelector('#adviceWhy').open=true;document.querySelector('[data-show-evaluation]').click()`);
  assert.equal(await evaluate('location.hash'),'#analysis');
  assert.equal(await evaluate(`document.querySelector('#adviceWhy').textContent.includes('${(p.load.ratio==null?'—':p.load.ratio.toFixed(2))}')`),true);
  const id=data.workouts[0].workout_id;
  await evaluate(`PacewiseHistory.open(${JSON.stringify(id)})`);
  await wait('document.querySelectorAll(".hrr-bars meter").length===5');
  assert.equal(await evaluate(`document.querySelector('.physiology-detail').textContent.includes(formatMetric(${data.workouts[0].physiology.trimp}))`),true);
  assert.equal(await evaluate(`document.querySelector('.physiology-detail .physiology-simulation').textContent===t('Simulated personal parameters and goals · actual recorded heart rate')`),true);
  assert.equal(await evaluate(`document.querySelector('.physiology-detail').textContent.includes(t('Heart rate source: recorded Endomondo series'))`),true);
  passed.push(key+' real HR: numeric zones/TRIMP/load/advice and simulation label');
 }
 for(const width of android?[411]:[320,390,760,1440]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:width<761});
  for(const lang of ['zh','en','ko']){
   await evaluate(`setLanguage('${lang}')`);
   for(const page of ['dashboard','analysis','allHistory','settings']){
    await evaluate(`location.hash='${page}';showPage();document.querySelectorAll('.physiology-load details,.physiology-detail details,#adviceWhy').forEach(d=>d.open=true)`);
    assert.equal(await evaluate(`document.documentElement.scrollWidth<=document.documentElement.clientWidth+1`),true,`${width} ${lang} ${page}`);
   }
   await evaluate(`PacewisePhysiology.openPlan()`);
   assert.equal(await evaluate(`document.querySelector('#planDialog').scrollWidth<=document.querySelector('#planDialog').clientWidth+1`),true);
   assert.equal(await evaluate(`getComputedStyle(document.querySelector('#savePhysiology')).color`),'rgb(255, 255, 255)');
   await evaluate(`document.querySelector('#closePlanDialog').click()`);
   assert.equal(await evaluate(`document.querySelector('#planDialog').open`),false);
   await evaluate(`openWorkoutDialog()`);
   assert.equal(await evaluate(`document.querySelector('#workoutDialog').scrollWidth<=document.querySelector('#workoutDialog').clientWidth+1`),true);
   assert.equal(await evaluate(`document.querySelector('#submitBtn').textContent===t('Save record')`),true);
   assert.equal(await evaluate(`getComputedStyle(document.querySelector('#submitBtn')).color`),'rgb(255, 255, 255)');
   assert.equal(await evaluate(`Math.abs(document.querySelector('#submitBtn').offsetWidth-document.querySelector('#workoutForm').clientWidth)<2`),true);
   await evaluate(`closeWorkoutDialog()`);


  }
 }
 assert.equal(await evaluate(`PacewisePhysiology.formatRatio(1.224728)`),'1.22');
 assert.equal(await evaluate(`PacewisePhysiology.formatRatio(0)`),'0.00');
 assert.equal(await evaluate(`PacewisePhysiology.formatRatio(null)`),'—');
 passed.push('Three-language goal evaluation, two-decimal ratios, settings and responsive layout');
 await evaluate(`(async()=>{document.querySelector('#profileSelect').value='mine';activeProfile='mine';await load();location.hash='analysis';showPage()})()`);

 assert.equal(await evaluate(`document.querySelector('#phys_hr_max').value`),'');
 assert.equal(await evaluate(`document.querySelector('#homePlan h1').textContent===t('Build my riding plan')`),true);
 assert.equal(await evaluate(`document.querySelectorAll('#dashboard a[href="#record"]').length`),0);
 assert.equal(await evaluate(`document.querySelector('.ride-advice').textContent.includes(t('Complete your intensity reference'))`),true);
 assert.equal(await evaluate(`document.querySelectorAll('.goal-status.insufficient_data').length`),2);
 assert.equal(await evaluate(`document.querySelectorAll('.goal-zone-table').length`),0);
 passed.push('Personal profile remains unconfigured; insufficient goal data without empty chart');
 assert.deepEqual(errors,[]);
 await evaluate(`(async()=>{document.querySelector('#profileSelect').value='rider-c';activeProfile='rider-c';await load();location.hash='analysis';showPage();setLanguage('zh')})()`);
 await mkdir('test-results',{recursive:true});
 await call('Emulation.setDeviceMetricsOverride',{width:390,height:1000,deviceScaleFactor:1,mobile:true});
 const shot=await call('Page.captureScreenshot',{format:'png'});
 await writeFile(`test-results/demo-physiology-${android?'android':'web'}.png`,Buffer.from(shot.data,'base64'));
 await writeFile(`test-results/demo-physiology-${android?'android':'web'}.json`,JSON.stringify({passed,errors},null,2));
 if(android)await call('Emulation.clearDeviceMetricsOverride',{});
}finally{ws.close();if(!android)await fetch(endpoint+'/json/close/'+target.id)}
