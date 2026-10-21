const target=await(await fetch('http://127.0.0.1:9223/json/new?about:blank',{method:'PUT'})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let seq=0;const pending=new Map();ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){pending.get(m.id)(m);pending.delete(m.id)}};
const call=(method,params={})=>new Promise(r=>{const id=++seq;pending.set(id,r);ws.send(JSON.stringify({id,method,params}))});
const evaluate=async expression=>{const r=await call('Runtime.evaluate',{expression:'window.__monthCheck='+expression,awaitPromise:true,returnByValue:true});if(r.error||r.result.exceptionDetails)throw Error(JSON.stringify(r));return r.result.result.value};
try{
 await call('Page.enable');await call('Page.navigate',{url:'http://127.0.0.1:8000'});
 await evaluate(`(async()=>{for(let i=0;i<100;i++){if(window.PacewisePicker&&document.getElementById('profileSelect').options.length===6)return;await new Promise(r=>setTimeout(r,100))}throw Error('Page not ready')})()`);
 for(const width of [390,1440]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:width<=760});
  console.log(await evaluate(`(async()=>{
   const wait=()=>new Promise(r=>setTimeout(r,120)),errors=[];
   for(const [value,expected] of [[30,'30'],[30.26,'30.3'],['8.895','8.9'],[30.01,'30'],[0,'0'],[null,'—'],['','—']])if(formatMetric(value)!==expected)throw Error('Number formatting '+value);window.addEventListener('unhandledrejection',e=>errors.push(String(e.reason)));
   for(const uid of ['rider-a','rider-b','rider-c','rider-d','rider-e','mine']){
    activeProfile=uid;await load();location.hash='allHistory';await wait();
    const w=fullWorkouts[0];if(!w)continue;
    const day=workoutDay(w);document.getElementById('historyMonth').value=day.slice(0,7);document.getElementById('historyMonth').dispatchEvent(new Event('change'));
    document.querySelector('[data-day="'+day+'"]').click();
    document.querySelector('#fullHistoryList [data-detail]').click();await wait();
    if(document.getElementById('detailPanel').hidden||document.querySelectorAll('#detailContent .detail-facts>div').length!==12||errors.length)throw Error('Detail failed '+uid+': '+errors.join(';'));
    const values=[...document.querySelectorAll('#detailContent .detail-facts>div')].slice(3,11).map(el=>el.querySelector('b').textContent);
    if(values.some(v=>v!=='—'&&!/^\\d+(?:\\.\\d)?(?:$| )/.test(v)))throw Error('Detail precision: '+values.join(','));
    if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Detail overflow '+uid);
    for(const lang of ['zh','en','ko']){setLanguage(lang);await wait();if(document.getElementById('detailPanel').hidden||errors.length)throw Error('Translated detail failed '+uid+': '+errors.join(';'));}
    document.getElementById('closeDetail').click();if(!document.getElementById('detailPanel').hidden)throw Error('Cannot close detail');
   }
   return '${width}px: five imported profiles and manual details, languages and close passed';
  })()`));
 }
}finally{ws.close();await fetch('http://127.0.0.1:9223/json/close/'+target.id);}
