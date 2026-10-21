// Attach to the installed debug app after: adb forward tcp:9224 localabstract:webview_devtools_remote_<pid>
import {writeFile,mkdir} from 'node:fs/promises';
const endpoint=process.env.ANDROID_DEBUG_URL||'http://127.0.0.1:9224';
const server=process.env.ANDROID_TEST_SERVER||'http://10.0.2.2:8000';
const targets=await(await fetch(endpoint+'/json')).json();
const target=targets.find(item=>item.url.startsWith('https://localhost'));
if(!target)throw Error('Pacewise WebView was not found');
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(resolve=>ws.onopen=resolve);
let sequence=0;const pending=new Map();
ws.onmessage=event=>{const response=JSON.parse(event.data);if(response.id){pending.get(response.id)?.(response);pending.delete(response.id)}};
const call=(method,params={})=>new Promise(resolve=>{const id=++sequence;pending.set(id,resolve);ws.send(JSON.stringify({id,method,params}))});
const evaluate=async expression=>{const response=await call('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(response.error||response.result.exceptionDetails)throw Error(JSON.stringify(response));return response.result.result.value;};
try{
 const report=await evaluate(`(async()=>{
 const assert=(value,message)=>{if(!value)throw Error(message)};
 const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
 for(let i=0;i<150&&!window.PacewiseConnection;i++)await pause(200);
 assert(PacewiseConnection.isNative(),'Native bridge not active');
 const initial={url:location.href,native:PacewiseNative.isNative,language:document.documentElement.lang};
 document.getElementById('serverAddress').value=${JSON.stringify(server)};
 document.getElementById('serverForm').requestSubmit();
 for(let i=0;i<100;i++){if(document.getElementById('profileSelect').options.length===6&&document.getElementById('connectionBanner').hidden)break;await pause(150)}
 assert(document.getElementById('profileSelect').options.length===6,'Five profiles not loaded: '+document.getElementById('connectionMessage').textContent);
 await PacewiseConnection.check(PacewiseConnection.server());
 const selection=document.getElementById('profileSelect');selection.selectedIndex=1;selection.dispatchEvent(new Event('change'));
 for(let i=0;i<50;i++){if(fullWorkouts.length&&activeProfile!=='mine'&&document.querySelectorAll('.report-card').length===5)break;await pause(100)}
 assert(fullWorkouts.length>0,'Demo workouts not loaded');
 location.hash='allHistory';await pause(100);
 document.querySelector('.calendar-day.has-workouts').click();document.querySelector('[data-detail]').click();await pause(250);
 assert(!document.getElementById('detailPanel').hidden,'Workout details did not open');
 const languages=[];
 for(const lang of ['zh','en','ko']){setLanguage(lang);await pause(100);assert(document.documentElement.lang.startsWith(lang),'Language did not switch');assert(document.documentElement.scrollWidth<=innerWidth+1,'Horizontal overflow: '+lang);languages.push({lang,nav:document.querySelector('.mobile-nav').textContent});}
 setLanguage('zh');location.hash='dashboard';window.scrollTo(0,0);
 return {initial,server:PacewiseConnection.server(),health:'ok',profileCount:selection.options.length-1,demoWorkouts:fullWorkouts.length,month:document.getElementById('historyMonth').value,languages,nativeHttp:'CapacitorHttp on Android emulator',details:'passed'};
 })()`);
 await mkdir('.local/android-build',{recursive:true});
 await writeFile('.local/android-build/android-smoke-report.json',JSON.stringify(report,null,2));
 console.log(JSON.stringify(report,null,2));
}finally{ws.close()}
