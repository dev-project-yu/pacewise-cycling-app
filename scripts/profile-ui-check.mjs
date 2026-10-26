// Writes test workouts only to the explicitly isolated test backend on port 8013.
const native=process.argv.includes('--android');
const origin='http://127.0.0.1:8013';
const endpoint='http://127.0.0.1:'+(native?'9224':'9223');
const target=native?(await(await fetch(endpoint+'/json')).json()).find(p=>p.url.startsWith('https://localhost')):await(await fetch(endpoint+'/json/new?about:blank',{method:'PUT'})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(resolve=>ws.onopen=resolve);
let id=0;const waiting=new Map();ws.onmessage=event=>{const result=JSON.parse(event.data);if(result.id){waiting.get(result.id)(result);waiting.delete(result.id)}};
const call=(method,params={})=>new Promise(resolve=>{const key=++id;waiting.set(key,resolve);ws.send(JSON.stringify({id:key,method,params}))});
try{
 if(!native){await call('Page.enable');await call('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});await call('Page.navigate',{url:origin});}
 if(native){await call('Runtime.evaluate',{expression: "window.__originalTestServer=PacewiseConnection.server();PacewiseConnection.save('http://10.0.2.2:8013');"});}
 const result=await call('Runtime.evaluate',{expression:`(async()=>{
 const assert=(v,m)=>{if(!v)throw Error(m)};const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
 for(let i=0;i<100;i++){if(window.PacewisePicker&&document.getElementById('profileSelect').options.length===6)break;await wait(100)}
 const testNote='isolated-profile-ui-'+Date.now();
 const mineBefore=(await api('/api/workouts')).items.length;
 location.hash='dashboard';await wait(100);document.querySelector('.account-link').click();document.querySelector('[data-option-index="1"]').click();
 await wait(350);assert(activeProfile==='rider-a','Wrong selected profile');
 location.hash='allHistory';await wait(100);document.getElementById('addWorkoutBtn').click();await wait(100);
 assert(location.hash==='#allHistory'&&document.getElementById('workoutDialog').open&&!document.getElementById('entryPanel').hidden,'Profile entry form not visible');
 document.getElementById('minutes').value='30';document.getElementById('distanceKm').value='5';document.getElementById('hrMean').value='145';document.getElementById('hrMax').value='170';document.getElementById('note').value=testNote;
 document.getElementById('workoutForm').requestSubmit();
 for(let i=0;i<100;i++){if(fullWorkouts.some(w=>w.note===testNote))break;await wait(100)}
 assert(fullWorkouts.some(w=>w.note===testNote),'Profile save failed: '+document.getElementById('formStatus').textContent);
 assert(!document.getElementById('workoutDialog').open,'Saved form remains open');
 const added=fullWorkouts.find(w=>w.note===testNote);assert(added.avg_speed_kmh===10&&added.hr_mean===145&&added.hr_max_observed===170,'Metric roundtrip');assert(!document.getElementById('rpe')&&!document.getElementById('talk'),'Subjective inputs remain');
 assert(document.getElementById('weeklyMinutes').textContent==='30','Recent week did not move to new record');
 assert(document.getElementById('weeklySessions').textContent==='1','Wrong week count');
 const today=new Date().toISOString().slice(0,10);assert(document.getElementById('historyMonth').value===today.slice(0,7),'Month did not move to new record');
 document.querySelector('[data-day="'+today+'"]').click();document.querySelector('#fullHistoryList [data-detail]').click();
 assert(!document.getElementById('detailPanel').hidden,'Manual profile detail unavailable');
 for(const lang of ['zh','en','ko']){setLanguage(lang);await wait(100);assert(!document.getElementById('detailPanel').hidden,'Detail lost on language change');assert(document.documentElement.scrollWidth<=innerWidth+1,'Mobile overflow '+lang);assert(!/RPE|Talk Test/.test(document.getElementById('detailContent').textContent),'Legacy detail fields');if(lang==='en')assert(!/[가-힣]/.test(document.getElementById('modeDescription').textContent),'Untranslated profile description');}
 const selected=document.getElementById('profileSelect');selected.value='rider-b';selected.dispatchEvent(new Event('change'));for(let i=0;i<100&&fullWorkouts.some(w=>w.note===testNote);i++)await wait(100);assert(!fullWorkouts.some(w=>w.note===testNote),'Record leaked to another profile');
 assert((await api('/api/workouts')).items.length===mineBefore,'Profile record leaked into mine');
 const saved=await api('/api/demo/users/rider-a');assert(saved.analysis.mode==='live','Analysis not live');assert(saved.workouts.some(w=>w.source==='manual'&&w.note===testNote),'Record not persisted');
 return {profileEntry:'passed',analysis:'live',weeklyMinutes:30,calendar:today.slice(0,7),details:'passed',languages:3,ownerIsolation:'passed',productionDatabase:'untouched'};
 })()`,awaitPromise:true,returnByValue:true});
 if(result.error||result.result.exceptionDetails)throw Error(JSON.stringify(result));console.log(JSON.stringify(result.result.result.value,null,2));
}finally{if(native)await call('Runtime.evaluate',{expression:'PacewiseConnection.save(window.__originalTestServer)'});ws.close();if(!native)await fetch(endpoint+'/json/close/'+target.id)}
