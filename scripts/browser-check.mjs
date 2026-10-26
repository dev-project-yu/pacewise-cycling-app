/* Node 22+, a running FastAPI, and Chrome --remote-debugging-port=9223.
   Uses a separate tab and performs no writes to the application's database. */
import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
const appURL=process.env.APP_URL||'http://127.0.0.1:8000';
const lanURL=process.env.LAN_URL;
const profileOptions=Number(process.env.PROFILE_COUNT||5)+1;
if(!lanURL)throw Error('Set LAN_URL to the computer Wi-Fi server URL, e.g. http://192.168.1.100:8000');
const debuggerURL=process.env.CHROME_DEBUG_URL||'http://127.0.0.1:9223';
const target=await(await fetch(debuggerURL+'/json/new?about:blank',{method:'PUT'})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(resolve=>ws.onopen=resolve);
let id=0;const pending=new Map(),errors=[],passed=[];
function call(method,params={}){return new Promise((resolve,reject)=>{const key=++id;pending.set(key,{resolve,reject});ws.send(JSON.stringify({id:key,method,params}));});}
ws.onmessage=async event=>{
 const message=JSON.parse(event.data);
 if(message.id){const task=pending.get(message.id);pending.delete(message.id);if(message.error)task.reject(Error(message.error.message));else task.resolve(message.result);}
 if(message.method==='Runtime.exceptionThrown')errors.push(message.params.exceptionDetails.text);
 if(message.method==='Runtime.bindingCalled'&&message.params.name==='__nativeRequest'){
  const {key,options}=JSON.parse(message.params.payload);
  try{
   const response=await fetch(options.url,{method:options.method,headers:options.headers,body:options.data?JSON.stringify(options.data):undefined,signal:AbortSignal.timeout(10000)});
   const data=await response.json();await call('Runtime.evaluate',{expression:`window.__nativeResolve(${key},${JSON.stringify({status:response.status,data})})`});
  }catch{await call('Runtime.evaluate',{expression:`window.__nativeResolve(${key},null)`});}
 }
};
async function evaluate(expression){const result=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(result.exceptionDetails)throw Error(result.exceptionDetails.exception?.description||result.exceptionDetails.text);return result.result.value;}
async function run(name,expression){await evaluate(expression);passed.push(name);console.log('PASS',name);}
await mkdir('test-results',{recursive:true});
try{
 await call('Runtime.enable');await call('Page.enable');await call('Network.enable');
 await call('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});
 await call('Page.navigate',{url:appURL});
 await evaluate(`(async()=>{for(let i=0;i<100;i++){if(document.querySelector('#profileSelect')?.options.length===${profileOptions})return;await new Promise(r=>setTimeout(r,100))}throw Error('App did not initialize')})()`);
 await run('Desktop layout and cycling profiles',`(async()=>{
 if(document.getElementById('analysisGrid'))throw Error('Obsolete physiological-label distribution');
 const select=document.getElementById('profileSelect');
 for(let i=1;i<select.options.length;i++){select.selectedIndex=i;select.dispatchEvent(new Event('change'));await load();if(document.getElementById('weeklySessions').textContent==='0')throw Error('Missing demo stats');}
 })()`);
 const shot=await call('Page.captureScreenshot',{format:'png'});await writeFile('test-results/desktop.png',Buffer.from(shot.data,'base64'));
 await run('Month boundaries, newest month, and day details',`(async()=>{
 const assert=(v,m)=>{if(!v)throw Error(m)};
 const dates=fullWorkouts.map(workoutDay).sort();assert(document.getElementById('historyMonth').value===dates.at(-1).slice(0,7),'Newest month');
 const originalRows=fullWorkouts;
 fullWorkouts=[{...originalRows[0],date:'2024-12-09',duration_min:11},{...originalRows[0],date:'2025-12-09',duration_min:45}];
 document.getElementById('historyMonth').value='2024-12';resetCalendarSelection();assert(document.querySelector('.calendar-day.has-workouts b').firstChild.textContent==='11','Year grouping mixed 2024');
 document.getElementById('historyMonth').value='2025-12';resetCalendarSelection();assert(document.querySelector('.calendar-day.has-workouts b').firstChild.textContent==='45','Year grouping mixed 2025');
 fullWorkouts=originalRows;

 document.getElementById('historyMonth').value='2024-12';document.getElementById('nextMonth').click();assert(document.getElementById('historyMonth').value==='2025-01','December rollover');
 document.getElementById('prevMonth').click();assert(document.getElementById('historyMonth').value==='2024-12','January rollover');
 document.getElementById('historyMonth').value='2024-02';resetCalendarSelection();assert(document.querySelectorAll('.calendar-day').length===29,'Leap year');
 document.getElementById('historyMonth').value=dates.at(-1).slice(0,7);resetCalendarSelection();
 assert(!document.getElementById('fullHistoryList').children.length,'Calendar default');
 document.querySelector('.calendar-day.has-workouts').click();document.querySelector('#fullHistoryList [data-detail]').click();
 assert(!document.getElementById('detailPanel').hidden,'Details');
 assert(document.querySelectorAll('.detail-facts>div').length===12,'Metrics');
 })()`);
 await run('Search and workout-type filters',`(()=>{
 document.getElementById('historySearch').value='no-such-workout';document.getElementById('historySearch').dispatchEvent(new Event('input'));if(document.querySelector('.calendar-day.has-workouts'))throw Error('Search ignored');
 document.getElementById('historySearch').value='';document.getElementById('historySearch').dispatchEvent(new Event('input'));
 document.getElementById('historyFilter').value='imported';document.getElementById('historyFilter').dispatchEvent(new Event('change'));
 if(filteredHistory().some(w=>w.source!=='imported'))throw Error('Filter ignored');
 document.getElementById('historyFilter').value='all';document.getElementById('historyFilter').dispatchEvent(new Event('change'));
 })()`);
 for(const width of [320,360,390,412]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:844,deviceScaleFactor:1,mobile:true});
  for(const lang of ['zh','en','ko']){
   await run(`Mobile ${width}px / ${lang}`,`(async()=>{
    const assert=(v,m)=>{if(!v)throw Error(m)};setLanguage('${lang}');
    document.getElementById('note').value='我的备注 / 운동 기록';
    for(const hash of ['dashboard','allHistory','analysis','settings','reference']){
     location.hash=hash;await new Promise(r=>setTimeout(r,25));
     assert(document.documentElement.scrollWidth<=${width}+1,'Overflow '+hash+' '+document.documentElement.scrollWidth);
     assert(document.querySelectorAll('.page-view:not([hidden])').length===1,'Page isolation '+hash);
    }
    for(const cls of ['ride-evaluation','physiology-load','ride-advice'])assert(document.querySelector('#personalReport .'+cls),'Personal report module '+cls);
    assert(document.getElementById('note').value==='我的备注 / 운동 기록','Form lost');
    assert(document.getElementById('settingsLanguage').value==='${lang}','Language settings mismatch');
   })()`);
  }
 }
 await run('Sensor chart and detail survive language switch',`(async()=>{
 const data=await (await fetch('/api/demo/users')).json();let candidate;
 for(const user of data.items){const details=await(await fetch('/api/demo/users/'+user.user_id)).json();for(const w of details.workouts){const response=await fetch('/api/demo/workouts/'+w.workout_id+'/sensor');if(response.ok){candidate={user,w};break}}if(candidate)break;}
 if(!candidate)throw Error('No sensor sample');
 activeProfile=candidate.user.user_id;document.getElementById('profileSelect').value=activeProfile;await load();
 location.hash='allHistory';document.getElementById('historyMonth').value=candidate.w.date.slice(0,7);resetCalendarSelection();
 document.querySelector('[data-day="'+candidate.w.date+'"]').click();
 const button=[...document.querySelectorAll('[data-detail]')].find(b=>b.dataset.detail===candidate.w.workout_id);button.click();
 await new Promise(r=>setTimeout(r,250));if(document.getElementById('detailSensor').hidden)throw Error('Missing sensor chart');
 setLanguage('zh');await new Promise(r=>setTimeout(r,250));if(document.getElementById('detailPanel').hidden)throw Error('Details lost');
 })()`);
 await run('Server outage keeps app shell and supports retry',`(async()=>{
 const original=window.fetch;window.fetch=async()=>{throw Error('offline')};await initialize();window.fetch=original;
 if(document.getElementById('connectionBanner').hidden||!document.querySelector('.mobile-nav'))throw Error('Missing offline recovery');
 await initialize();if(!document.getElementById('connectionBanner').hidden)throw Error('Retry did not recover');
 })()`);
 await call('Runtime.addBinding',{name:'__nativeRequest'});
 const injection=await call('Page.addScriptToEvaluateOnNewDocument',{source:`
 window.__nativePending=new Map();let nativeId=0;
 window.__nativeResolve=(key,data)=>{const task=window.__nativePending.get(key);window.__nativePending.delete(key);data?task.resolve(data):task.reject(Error('offline'));};
 window.PacewiseNative={isNative:true,allowHttp:true,request:options=>new Promise((resolve,reject)=>{const key=++nativeId;window.__nativePending.set(key,{resolve,reject});window.__nativeRequest(JSON.stringify({key,options}));})};
 localStorage.removeItem('pacewise.server');`});
 await call('Page.reload');await new Promise(r=>setTimeout(r,450));
 await run('Native bridge simulation: first launch and LAN connection',`(async()=>{
 if(location.hash!=='#settings')throw Error('Missing first-run settings');
 document.getElementById('serverAddress').value=${JSON.stringify(lanURL)};
 document.getElementById('serverForm').requestSubmit();
 for(let i=0;i<70;i++){if(document.getElementById('profileSelect').options.length===${profileOptions}&&document.getElementById('connectionBanner').hidden)return;await new Promise(r=>setTimeout(r,100))}throw Error('Native LAN connection failed');
 })()`);
 await run('Connection feedback is translated in three languages',`(async()=>{
 for(const lang of ['zh','en','ko']){setLanguage(lang);await new Promise(r=>setTimeout(r,25));if(document.getElementById('serverStatus').textContent!==t('Connected to Pacewise.'))throw Error('Untranslated connection feedback '+lang)}
 setLanguage('en');
 })()`);
 await call('Page.removeScriptToEvaluateOnNewDocument',{identifier:injection.identifier});
 await call('Page.reload');await new Promise(r=>setTimeout(r,450));
 await run('Language and server preferences persist after relaunch',`(()=>{if(currentLanguage!=='en'||localStorage.getItem('pacewise.server')!==${JSON.stringify(lanURL)})throw Error('Preference lost')})()`);
 await evaluate("location.hash='dashboard';window.scrollTo(0,0)");await new Promise(r=>setTimeout(r,100));
 const mobile=await call('Page.captureScreenshot',{format:'png'});await writeFile('test-results/mobile.png',Buffer.from(mobile.data,'base64'));
 assert.equal(errors.length,0,'Unhandled browser exceptions: '+errors.join(', '));
 await writeFile('test-results/browser-report.json',JSON.stringify({passed,errors,note:'Native HTTP is simulated through CDP to the real LAN backend; this is not a physical Android test.'},null,2));
 console.log(`${passed.length} browser checks passed. Screenshots and report: test-results/`);
}finally{ws.close();await fetch(debuggerURL+'/json/close/'+target.id);}
