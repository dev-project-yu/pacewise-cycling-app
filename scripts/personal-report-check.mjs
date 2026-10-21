import {mkdir,writeFile} from 'node:fs/promises';
const native=process.argv.includes('--android'),endpoint='http://127.0.0.1:'+(native?'9224':'9223');
const target=native?(await(await fetch(endpoint+'/json')).json()).find(p=>p.url.startsWith('https://localhost')):await(await fetch(endpoint+'/json/new?about:blank',{method:'PUT'})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let seq=0;const pending=new Map();ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){pending.get(m.id)(m);pending.delete(m.id)}};
const call=(method,params={})=>new Promise(r=>{const id=++seq;pending.set(id,r);ws.send(JSON.stringify({id,method,params}))});
const evaluate=async expression=>{const r=await call('Runtime.evaluate',{expression:'window.__monthCheck='+expression,awaitPromise:true,returnByValue:true});if(r.error||r.result.exceptionDetails)throw Error(JSON.stringify(r));return r.result.result.value};
try{
 if(!native){await call('Page.enable');await call('Page.navigate',{url:'http://127.0.0.1:8000'});}
 await evaluate(`(async()=>{for(let i=0;i<100;i++){if(window.PacewiseReport&&document.getElementById('profileSelect').options.length===6&&document.querySelector('#personalReport .report-card'))return;await new Promise(r=>setTimeout(r,100))}throw Error('Report not initialized')})()`);
 console.log(await evaluate(`(async()=>{
  const snapshots=[];
  for(const uid of ['rider-a','rider-b','rider-c','rider-d','rider-e','mine']){
   activeProfile=uid;await load();location.hash='analysis';await new Promise(r=>setTimeout(r,100));
   if(document.querySelectorAll('#personalReport .report-card').length!==5)throw Error('Missing modules '+uid);
   if(document.getElementById('legacyAnalysis').getClientRects().length)throw Error('Old analysis visible');
   const report=await api('/api/report?profile_id='+uid);
   const dots=document.querySelectorAll('.compact-scatter circle').length;
   if(dots!==(report.heart_rate_speed.points.length>=3?report.heart_rate_speed.points.length:0))throw Error('Wrong scatter points '+uid);
   if(document.querySelectorAll('#fullAnalysis .report-findings li').length>3)throw Error('Too many findings');
   if(uid==='mine'&&report.valid_count>0&&report.valid_count<=2&&!document.getElementById('fullAnalysis').textContent.includes(t('Latest ride: {minutes} effective min, {distance} km, {speed} km/h and {hr} bpm. More comparable history is needed.').split('{')[0]))throw Error('Missing single-session interpretation');
   snapshots.push([uid,report.baseline.metrics.duration_min.median,report.recommendation.reason,dots]);
  }
  activeProfile='rider-a';await load();return snapshots;
 })()`));
 for(const width of native?[await evaluate('innerWidth')]:[320,390,760,1440]){
  if(!native)await call('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:width<=760});
  for(const language of ['zh','en','ko'])console.log(await evaluate(`(async()=>{
   setLanguage('${language}');location.hash='analysis';await new Promise(r=>setTimeout(r,150));
   if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Report overflow ${width} ${language}');
   if(document.getElementById('reportTitle1').textContent!==t('My cycling baseline'))throw Error('Untranslated heading');
   if(document.querySelectorAll('#personalReport .report-card').length!==5)throw Error('Modules lost on language change');
   if(document.querySelector('#personalReport [data-user-content]')?.textContent?.includes('undefined'))throw Error('Undefined content');
   if('${language}'==='zh'&&/[가-힣]/.test(document.getElementById('personalReport').textContent))throw Error('Korean leaked into Chinese report');
   if('${language}'==='ko'&&/[\\u4e00-\\u9fff]/.test(document.getElementById('personalReport').textContent))throw Error('Chinese leaked into Korean report');
   location.hash='dashboard';await new Promise(r=>setTimeout(r,70));if(document.getElementById('homeReport').getClientRects().length===0)throw Error('Home summary missing');
   return '${width}px ${language}: five report modules, scatter, home summary and no overflow passed';
  })()`));
 }
 await evaluate("setLanguage('zh');location.hash='analysis';window.scrollTo(0,0)");await new Promise(r=>setTimeout(r,200));
 await mkdir('test-results',{recursive:true});
 const shot=await call('Page.captureScreenshot',{format:'png'});if(shot.result?.data)await writeFile('test-results/personal-report-'+(native?'android':'web')+'.png',Buffer.from(shot.result.data,'base64'));
}finally{ws.close();if(!native)await fetch(endpoint+'/json/close/'+target.id);}
