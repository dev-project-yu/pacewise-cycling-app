const target=await(await fetch('http://127.0.0.1:9223/json/new?about:blank',{method:'PUT'})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let seq=0;const pending=new Map();ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){pending.get(m.id)(m);pending.delete(m.id)}};
const call=(method,params={})=>new Promise(r=>{const id=++seq;pending.set(id,r);ws.send(JSON.stringify({id,method,params}))});
const evaluate=async expression=>{const r=await call('Runtime.evaluate',{expression:'window.__monthCheck='+expression,awaitPromise:true,returnByValue:true});if(r.error||r.result.exceptionDetails)throw Error(JSON.stringify(r));return r.result.result.value};
try{
 await call('Page.enable');await call('Page.navigate',{url:'http://127.0.0.1:8000'});
 await evaluate(`(async()=>{for(let i=0;i<100;i++){if(window.PacewisePicker&&document.getElementById('historyMonthTrigger'))return true;await new Promise(r=>setTimeout(r,100))}throw Error('Page not ready')})()`);
 for(const width of [320,390,760,1024,1440]){
  await call('Emulation.setDeviceMetricsOverride',{width,height:1000,deviceScaleFactor:1,mobile:width<=760});
  for(const language of ['zh','en','ko'])console.log(await evaluate(`(async()=>{
   location.hash='allHistory';setLanguage('${language}');const source=document.getElementById('historyMonth');source.value='2026-09';source.dispatchEvent(new Event('change'));await new Promise(r=>setTimeout(r,100));
   const trigger=document.getElementById('historyMonthTrigger'),label=trigger.querySelector('.pw-select-value'),arrow=document.getElementById('nextMonth');
   if(trigger.clientWidth<120)throw Error('Month trigger squeezed');
   if(label.getBoundingClientRect().height>parseFloat(getComputedStyle(label).lineHeight)+1)throw Error('Month label wrapped');
   if(label.scrollWidth>label.clientWidth+1)throw Error('Month label clipped');
   if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Page overflow');
   arrow.click();if(source.value!=='2026-10')throw Error('Month navigation broken');
   trigger.click();if(!document.getElementById('pacewisePicker').open)throw Error('Month picker unavailable');PacewisePicker.close();
   return '${width}px ${language}: single line month label and navigation passed';
  })()`));
 }
}finally{ws.close();await fetch('http://127.0.0.1:9223/json/close/'+target.id);}
