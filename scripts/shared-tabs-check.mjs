const target=await(await fetch('http://127.0.0.1:9223/json/new?about:blank',{method:'PUT'})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let seq=0;const pending=new Map();ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){pending.get(m.id)(m);pending.delete(m.id)}};
const call=(method,params={})=>new Promise(r=>{const id=++seq;pending.set(id,r);ws.send(JSON.stringify({id,method,params}))});
const evaluate=async expression=>{const r=await call('Runtime.evaluate',{expression:'window.__monthCheck='+expression,awaitPromise:true,returnByValue:true});if(r.error||r.result.exceptionDetails)throw Error(JSON.stringify(r));return r.result.result.value};
try{
 await call('Page.enable');await call('Page.navigate',{url:'http://127.0.0.1:8000'});
 await evaluate(`(async()=>{for(let i=0;i<100;i++){if(window.PacewisePicker)return;await new Promise(r=>setTimeout(r,100))}throw Error('Page not ready')})()`);
 for(const width of [390,1440]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:width<=760});
  console.log(await evaluate(`(async()=>{
   const wait=()=>new Promise(r=>setTimeout(r,100)),assert=(v,m)=>{if(!v)throw Error(m)};
   const links=[...document.querySelectorAll('.sidebar .nav')];
   assert(links.map(a=>a.hash).join(',')==='#dashboard,#allHistory,#analysis','Sidebar routes differ');
   for(const language of ['zh','en','ko']){
    setLanguage(language);await wait();
    for(const [index,key] of ['Home','Records','Analysis'].entries())assert(links[index].textContent.trim().endsWith(t(key)),'Translated navigation mismatch');
    for(const route of ['dashboard','allHistory','analysis','settings']){
     location.hash=route;await wait();
     assert(!document.getElementById(pageRoutes[route].id).hidden,'Wrong visible page');
     assert(document.querySelectorAll('#personalReport .report-card').length===5,'Five cycling report modules missing');
     assert(document.getElementById('profilePanel').hidden,'Profile not in accounts');
     assert(!document.getElementById('dashboard').contains(document.getElementById('personalReport')),'Home includes analysis');
     if(route==='allHistory')assert(!document.getElementById('workoutDialog').open,'Form permanently visible');
     assert(document.documentElement.scrollWidth<=innerWidth+1,'Page overflow');
    }
   }
   assert(document.querySelector('#settingsPage a[href="#reference"]'),'Reference access lost');
   return '${width}px: shared home/records/analysis contents, settings profile and 3 languages passed';
  })()`));
 }
}finally{ws.close();await fetch('http://127.0.0.1:9223/json/close/'+target.id);}
