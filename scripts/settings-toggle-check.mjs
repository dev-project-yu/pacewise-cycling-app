const target=await(await fetch('http://127.0.0.1:9223/json/new?about:blank',{method:'PUT'})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let seq=0;const pending=new Map();ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){pending.get(m.id)(m);pending.delete(m.id)}};
const call=(method,params={})=>new Promise(r=>{const id=++seq;pending.set(id,r);ws.send(JSON.stringify({id,method,params}))});
const evaluate=async expression=>{const r=await call('Runtime.evaluate',{expression:'window.__monthCheck='+expression,awaitPromise:true,returnByValue:true});if(r.error||r.result.exceptionDetails)throw Error(JSON.stringify(r));return r.result.result.value};
try{
 await call('Page.enable');await call('Page.navigate',{url:'http://127.0.0.1:8000'});
 await evaluate(`(async()=>{for(let i=0;i<100;i++){if(window.PacewisePicker)return;await new Promise(r=>setTimeout(r,100))}throw Error('Page not ready')})()`);
 for(const width of [390,1440]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<761});
  console.log(await evaluate(`(async()=>{
   const wait=()=>new Promise(r=>setTimeout(r,80));
   const selectors=${width<761?JSON.stringify(['.settings-link','.mobile-nav a[href="#settings"]']):JSON.stringify(['.settings-link'])};
   for(const route of ['dashboard','allHistory','analysis'])for(const entry of selectors)for(const exit of selectors){
    location.hash=route;await wait();document.querySelector(entry).click();await wait();
    if(location.hash!=='#settings'||document.getElementById('settingsPage').hidden)throw Error('Settings not opened');
    document.querySelector(exit).click();await wait();
    if(location.hash!=='#'+route||document.getElementById(pageRoutes[route].id).hidden)throw Error('Wrong return tab '+route);
   }
   return '${width}px: home, records, analysis settings toggle passed';
  })()`));
 }
}finally{ws.close();await fetch('http://127.0.0.1:9223/json/close/'+target.id);}
