/* Read-only UI regression against real API records; no POST/DELETE requests. */
import {mkdir,writeFile,readFile} from 'node:fs/promises';
const native=process.argv.includes('--android');
const endpoint=native?'http://127.0.0.1:9224':process.env.CHROME_DEBUG_URL||'http://127.0.0.1:9223',origin=process.env.APP_URL||'http://127.0.0.1:8000';
const target=native?(await(await fetch(endpoint+'/json')).json()).find(t=>t.url.startsWith('https://localhost')):await(await fetch(endpoint+'/json/new?about:blank',{method:'PUT'})).json();const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let seq=0;const pending=new Map(),errors=[],passed=[];
ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){pending.get(m.id)(m);pending.delete(m.id)}if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.exception?.description||m.params.exceptionDetails.text)};
const call=(method,params={})=>new Promise(r=>{const id=++seq;pending.set(id,r);ws.send(JSON.stringify({id,method,params}))});
const evaluate=async expression=>{const r=await call('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.error||r.result.exceptionDetails)throw Error(JSON.stringify(r));return r.result.result.value};
const run=async(name,code)=>{const result=await evaluate(code);passed.push({name,result});console.log('PASS',name,JSON.stringify(result))};
try{
 await call('Page.enable');await call('Runtime.enable');if(!native)await call('Page.navigate',{url:origin});
 await evaluate(`(async()=>{for(let i=0;i<150;i++){if(window.PacewiseReport&&window.PacewiseHistory&&document.getElementById('profileSelect').options.length===6&&document.querySelector('.ride-advice'))return;await new Promise(r=>setTimeout(r,100))}throw Error('Analysis did not initialize')})()`);
 await run('All real profiles retain capabilities and backend values',`(async()=>{
 const out=[],assert=(v,m)=>{if(!v)throw Error(m)};
 const users=(await api('/api/demo/users')).items;
 for(const user of users){activeProfile=user.user_id;await load();location.hash='analysis';await new Promise(r=>setTimeout(r,60));const d=await api('/api/demo/users/'+activeProfile),r=d.report;
 assert(document.querySelector('.ride-assistant').firstElementChild.classList.contains('ride-advice'),'Advice is not first');
 assert(document.querySelectorAll('#fullAnalysis .report-card').length===5,'Detailed capabilities lost');
 assert(!document.getElementById('fullAnalysis').open,'Evidence should start collapsed');
 for(const [field,v] of Object.entries(r.baseline.metrics)){assert(document.querySelector('#level-'+field+' strong').firstChild.textContent===formatMetric(v.median),'Wrong baseline '+field)}
 for(const [field,v] of Object.entries(r.performance.metrics)){const tile=document.getElementById('change-'+field);if(r.performance.count&&v.change_pct!=null)assert(tile.textContent.includes(formatMetric(v.change_pct>0?v.change_pct:Math.abs(v.change_pct)))||tile.textContent.includes(formatMetric(v.change_pct)),'Wrong change '+field)}
 assert(document.querySelectorAll('.compact-scatter circle').length===(r.heart_rate_speed.points.length>=3?r.heart_rate_speed.points.length:0),'Scatter points changed');
 document.getElementById('adviceWhy').open=true;assert(document.getElementById('adviceWhy').textContent.includes(PacewiseReport.text(r.recommendation.message)),'Complete advice lost');
 document.getElementById('adviceWhy').open=false;out.push({profile:user.label,rides:d.workouts.length,reason:r.recommendation.reason});}
 return out})()`);
 await run('Real 66-ride historical replay',`(async()=>{
 const all=await api('/api/demo/users/rider-c');let replay;
 for(const w of all.trend.slice(60,72)){const d=await api('/api/demo/users/rider-c?as_of='+encodeURIComponent(w.end_utc));if(d.workouts.length===66){replay=d;break}}
 if(!replay)throw Error('No exact real 66-ride replay');window.analysisReplay66=replay;
 PacewiseReport.render(replay.report,replay.workouts,'replay-66');location.hash='analysis';await new Promise(r=>setTimeout(r,80));
 document.querySelector('[data-trend-range="all"]').click();document.querySelector('[data-trend-metric="duration_min"]').click();
 if(document.querySelectorAll('[data-trend-point]').length!==66)throw Error('66 real points not shown');return {rides:replay.workouts.length,cutoff:replay.report.cutoff_utc,recent:replay.report.performance.count,prior:replay.report.performance.prior_count}})()`);
 await run('Four chart metrics, three ranges, points and record drill-down',`(async()=>{
 activeProfile='rider-c';document.getElementById('profileSelect').value=activeProfile;await load();location.hash='analysis';await new Promise(r=>setTimeout(r,80));
 const d=await api('/api/demo/users/rider-c'),assert=(v,m)=>{if(!v)throw Error(m)};
 for(const range of ['7','28','all'])for(const metric of ['avg_speed_kmh','hr_mean','duration_min','distance_km']){
 document.querySelector('[data-trend-range="'+range+'"]').click();document.querySelector('[data-trend-metric="'+metric+'"]').click();const points=[...document.querySelectorAll('[data-trend-point]')];assert(points.length===(range==='7'?7:range==='28'?d.report.volume.month.count:d.workouts.length),'Wrong range count '+range+' '+metric);
 points.at(-1).dispatchEvent(new PointerEvent('pointerover',{bubbles:true}));assert(document.getElementById('rideTrendReadout').textContent.includes(points.at(-1).getAttribute('aria-label').slice(0,10)),'Hover readout');
 points[0].dispatchEvent(new MouseEvent('click',{bubbles:true}));assert(document.getElementById('rideTrendReadout').textContent.includes(points[0].getAttribute('aria-label').slice(0,10)),'Point readout did not update');}
 const point=document.querySelector('[data-trend-point]');point.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
 document.querySelector('#rideTrendReadout [data-open-ride]').click();await new Promise(r=>setTimeout(r,100));assert(location.hash==='#allHistory'&&!document.getElementById('detailPanel').hidden,'Ride detail drill-down lost');
 location.hash='analysis';await new Promise(r=>setTimeout(r,80));document.getElementById('relationshipDetails').open=true;document.getElementById('scatterRecords').open=true;document.querySelector('#scatterRecords [data-open-ride]').click();await new Promise(r=>setTimeout(r,80));assert(!document.getElementById('detailPanel').hidden,'Scatter record detail failed');return '12 chart modes, pointer/keyboard readout and both detail links passed'})()`);
 await run('Real one/two-ride replay and missing metrics',`(async()=>{
 const empty=await api('/api/demo/users/rider-a?as_of=2000-01-01');PacewiseReport.render(empty.report,empty.workouts,'empty');if(document.querySelector('.ride-prescription>div:first-child').textContent.includes('min')||document.querySelector('.ride-trends svg'))throw Error('Empty data invented duration or chart');
 const all=await api('/api/demo/users/rider-a'),out=[];
 for(const count of [1,2]){const d=await api('/api/demo/users/rider-a?as_of='+encodeURIComponent(all.trend[count-1].end_utc));if(d.workouts.length!==count)throw Error('Replay size');PacewiseReport.render(d.report,d.workouts,'small-'+count);if(document.querySelector('.ride-changes .number-tile'))throw Error('Invented change');if(document.querySelector('.ride-relationship svg'))throw Error('Empty scatter');out.push(d.workouts.length)}
 activeProfile='mine';await load();const r=await api('/api/report');document.querySelector('[data-trend-metric="hr_mean"]').click();if(r.baseline.metrics.hr_mean.count===0&&document.querySelector('#rideTrendPlot svg'))throw Error('Missing HR plotted');
 if(r.baseline.metrics.distance_km.count===0&&document.querySelector('#level-distance_km strong').firstChild.textContent!=='—')throw Error('Missing distance became zero');return {smallSamples:out,manualMetrics:r.baseline.metrics}})()`);
 if(process.env.ANALYSIS_MATCH_FIXTURE){
  const fixture=JSON.parse(await readFile(process.env.ANALYSIS_MATCH_FIXTURE,'utf8'));
  await run('Matched HR rendering branch (isolated backend unit fixture)',`(()=>{const f=${JSON.stringify(fixture)};PacewiseReport.render(f.report,f.workouts,'unit-fixture');const card=document.getElementById('change-hr');if(!card||document.querySelectorAll('.ride-changes .number-tile').length!==4)throw Error('Matched HR card missing');card.open=true;if(!card.textContent.includes(String(f.report.heart_rate_speed.unique_references)))throw Error('HR sample detail lost');return {fixtureOnly:true,matchedTargets:f.report.heart_rate_speed.matched_targets}})()`);
 }
 for(const width of native?[await evaluate('innerWidth')]:[320,390,760,1440]){
  if(!native)await call('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:width<761});
  await run('Responsive layout and three languages at '+width,`(async()=>{
 activeProfile='rider-c';await load();location.hash='analysis';const assert=(v,m)=>{if(!v)throw Error(m)};await new Promise(r=>setTimeout(r,80));
 for(const lang of ['zh','en','ko']){setLanguage(lang);await new Promise(r=>setTimeout(r,80));assert(document.documentElement.scrollWidth<=innerWidth+1,'Page overflow '+lang);assert(document.querySelector('.ride-advice').textContent.includes(t('Your next ride')),'Advice language');
 for(const id of ['adviceWhy','change-duration_min','level-duration_min','relationshipDetails','scatterRecords','volumeBasis','fullAnalysis']){const el=document.getElementById(id);if(el)el.open=true;}await new Promise(r=>setTimeout(r,50));assert(document.documentElement.scrollWidth<=innerWidth+1,'Expanded overflow '+lang);for(const el of document.querySelectorAll('#personalReport details'))el.open=false;
 assert(document.querySelectorAll('#fullAnalysis .report-card').length===5,'Lost details');}
 setLanguage('zh');await new Promise(r=>setTimeout(r,60));return 'No overflow with all evidence expanded; three languages passed'})()`);
  if(native||width===390||width===1440){const shot=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await mkdir('test-results',{recursive:true});await writeFile('test-results/analysis-redesign-'+width+'.png',Buffer.from(shot.result.data,'base64'));await evaluate("document.getElementById('relationshipDetails').open=true;window.scrollTo({top:document.querySelector('.ride-trends').getBoundingClientRect().top+window.scrollY,behavior:'instant'})");await new Promise(r=>setTimeout(r,80));const chartShot=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await writeFile('test-results/analysis-redesign-charts-'+width+'.png',Buffer.from(chartShot.result.data,'base64'));await evaluate("window.scrollTo(0,0);document.getElementById('relationshipDetails').open=false");}
 }
 if(errors.length)throw Error(errors.join('\n'));
 await mkdir('test-results',{recursive:true});await writeFile('test-results/analysis-ui-redesign'+(native?'-android':'')+'.json',JSON.stringify({passed,errors,note:'Read-only real data including API as_of replay; no production writes.'},null,2));
}finally{ws.close();if(!native)await fetch(endpoint+'/json/close/'+target.id)}
