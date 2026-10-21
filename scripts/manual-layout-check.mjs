import {execFile} from 'node:child_process';
// Read-only checks against Web or the installed Android WebView.
const native=process.argv.includes('--android'), endpoint=`http://127.0.0.1:${native?9224:9223}`;
const target=native?(await(await fetch(endpoint+'/json')).json()).find(p=>p.url.startsWith('https://localhost')):await(await fetch(endpoint+'/json/new?about:blank',{method:'PUT'})).json();
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let seq=0;const pending=new Map();ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){pending.get(m.id)(m);pending.delete(m.id)}};
const call=(method,params={})=>new Promise(r=>{const id=++seq;pending.set(id,r);ws.send(JSON.stringify({id,method,params}))});
const evaluate=async expression=>{const r=await call('Runtime.evaluate',{expression:'window.__pacewiseCheckPromise = '+expression,awaitPromise:true,returnByValue:true});if(r.error||r.result.exceptionDetails)throw Error(JSON.stringify(r));return r.result.result.value};
try{
 if(!native){await call('Page.enable');await call('Page.navigate',{url:'http://127.0.0.1:8000'});}
 await evaluate(`(async()=>{for(let i=0;i<100;i++){if(window.PacewisePicker&&document.getElementById('workoutDate')?.value)return;await new Promise(r=>setTimeout(r,100))}throw Error('New form not loaded')})()`);
 for(const width of native?[await evaluate('innerWidth')]:[320,390,760,1440]){
  if(!native)await call('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<761});
  for(const language of ['zh','en','ko'])console.log(await evaluate(`(async()=>{
   setLanguage('${language}');location.hash='record';await new Promise(r=>setTimeout(r,120));
   if(!document.getElementById('workoutDialog').open)throw Error('Entry modal not open');
   const add=document.getElementById('addWorkoutBtn'),box=add.getBoundingClientRect();
   if(Math.abs(box.width-box.height)>1||box.width<44||!add.closest('.records-title'))throw Error('Add button must be circular beside the title');
   if(document.getElementById('workoutDialog').scrollWidth>document.getElementById('workoutDialog').clientWidth+1)throw Error('Modal overflow');
   if(document.documentElement.scrollWidth>innerWidth+1)throw Error('Overflow ${width} ${language}');
   if(document.getElementById('rpe')||document.getElementById('talk'))throw Error('Legacy fields present');
   document.getElementById('minutes').value='30';document.getElementById('distanceKm').value='5';document.getElementById('distanceKm').dispatchEvent(new Event('input'));
   if(!document.getElementById('calculatedPace').textContent.includes('10 km/h'))throw Error('Speed preview');
   return '${native?'Android':'Web'} ${width}px ${language}: form and speed preview passed';
  })()`));
 }
 await evaluate(`(()=>{closeWorkoutDialog();location.hash='allHistory';if(document.getElementById('workoutDialog').open)throw Error('Modal stays open');if(document.getElementById('entryPanel').getClientRects().length)throw Error('Form remains on records page');document.getElementById('addWorkoutBtn').click();if(!document.getElementById('workoutDialog').open)throw Error('Add button failed');return true})()`);
 await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});await call('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});await new Promise(r=>setTimeout(r,200));
 if(await evaluate('document.getElementById("workoutDialog").open'))throw Error('Escape failed to close form');
 console.log('Records form hidden by default; add button and Escape passed.');
 if(native){
  await evaluate('openWorkoutDialog()');
  await new Promise((resolve,reject)=>execFile('/Users/Shared/Android/sdk/platform-tools/adb',['-s','emulator-5554','shell','input','keyevent','4'],error=>error?reject(error):resolve()));
  for(let i=0;i<20;i++){if(!await evaluate('document.getElementById("workoutDialog").open'))break;await new Promise(r=>setTimeout(r,150));}
  if(await evaluate('document.getElementById("workoutDialog").open'))throw Error('Android back did not close entry');
  console.log('Android back closes the form.');
 }
}finally{ws.close();if(!native)await fetch(endpoint+'/json/close/'+target.id);}
