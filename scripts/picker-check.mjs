import {mkdir,writeFile} from 'node:fs/promises';
const android=process.argv.includes('--android');
const endpoint=android?'http://127.0.0.1:9224':'http://127.0.0.1:9223';
const target=android?(await(await fetch(endpoint+'/json')).json()).find(page=>page.url.startsWith('https://localhost')):await(await fetch(endpoint+'/json/new?about:blank',{method:'PUT'})).json();
if(!target)throw Error('No app page available');
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(resolve=>ws.onopen=resolve);
let next=0;const pending=new Map();ws.onmessage=e=>{const message=JSON.parse(e.data);if(message.id){pending.get(message.id)(message);pending.delete(message.id)}};
const call=(method,params={})=>new Promise(resolve=>{const id=++next;pending.set(id,resolve);ws.send(JSON.stringify({id,method,params}))});
async function evaluate(expression){const response=await call('Runtime.evaluate',{expression:'window.__pacewiseCheckPromise = '+expression,awaitPromise:true,returnByValue:true});if(response.error||response.result.exceptionDetails)throw Error(JSON.stringify(response));return response.result.result.value;}
try{
 if(!android){await call('Page.enable');await call('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});await call('Page.navigate',{url:'http://127.0.0.1:8000'});}
 const report=await evaluate(`(async()=>{
 const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms)),assert=(v,m)=>{if(!v)throw Error(m)};
 for(let i=0;i<100;i++){if(window.PacewisePicker&&document.getElementById('profileSelect').options.length===6)break;await pause(100)}
 assert(document.querySelectorAll('#profileSelect').length===1,'Duplicate profile control');
 assert(document.getElementById('profilePanel').hidden,'Mobile profile not in accounts');
 location.hash='dashboard';await pause(100);assert(document.getElementById('profilePanel').getClientRects().length===0,'Profile visible on mobile home');
 const ids=['languageSelect','profileSelect','historyFilter','settingsLanguage'];const results=[];
 const profile=document.getElementById('profileSelect');profile.value='mine';profile.dispatchEvent(new Event('change'));await pause(300);
 for(const id of ids){
  const source=document.getElementById(id);const original=source.value;
  location.hash=id==='profileSelect'?'dashboard':id==='settingsLanguage'?'settings':['historyFilter'].includes(id)?'allHistory':'dashboard';await pause(80);
  const trigger=id==='profileSelect'?document.querySelector('.account-link'):document.getElementById(id+'Trigger');assert(trigger&&getComputedStyle(source).display==='none','Source not enhanced '+id);trigger.click();await pause(100);
  const modal=document.getElementById('pacewisePicker');assert(modal.open,'Picker not open '+id);
  assert(modal.querySelectorAll('[role=option]').length===source.options.length,'Options missing '+id);
  const index=[...source.options].findIndex(option=>!option.disabled&&option.value!==original);const value=source.options[index].value;
  modal.querySelector('[data-option-index="'+index+'"]').click();await pause(300);
  assert(!modal.open&&source.value===value,'Selection not committed '+id);assert(trigger.getAttribute('aria-expanded')==='false','Expanded state '+id);
  if(id!=='profileSelect')assert(trigger.querySelector('.pw-select-value').textContent===source.selectedOptions[0].textContent,'Label stale '+id);
  source.value=original;source.dispatchEvent(new Event('change'));await pause(250);results.push(id);
 }
 location.hash='allHistory';await pause(80);
 const source=document.getElementById('historyMonth'),original=source.value;
 document.getElementById('historyMonthTrigger').click();await pause(80);assert(document.querySelectorAll('.pw-picker-months button').length===12,'Month options');
 document.querySelector('.pw-picker-months button').click();await pause(80);assert(source.value.endsWith('-01'),'Month selection');
 document.getElementById('nextMonth').click();await pause(80);assert(document.getElementById('historyMonthTrigger').textContent.includes(new Intl.DateTimeFormat(locale(),{year:'numeric',month:'long',timeZone:'UTC'}).format(new Date(source.value+'-01T00:00:00Z'))),'Month trigger stale');
 source.value=original;source.dispatchEvent(new Event('change'));results.push('month');
 location.hash='dashboard';await pause(100);
 for(const language of ['zh','en','ko']){
  setLanguage(language);await pause(100);document.querySelector('.account-link').click();await pause(100);
  const modal=document.getElementById('pacewisePicker');assert(modal.scrollWidth<=innerWidth+1,'Modal overflow '+language);assert(document.documentElement.scrollWidth<=innerWidth+1,'Page overflow '+language);
  assert(modal.querySelectorAll('[role=option]').length===6,'Translated profile options');PacewisePicker.close();await pause(50);
 }
 setLanguage('zh');location.hash='dashboard';await pause(100);window.scrollTo(0,0);document.querySelector('.account-link').click();await pause(150);
 return {enhanced:results,languages:['zh','en','ko'],modalOpen:document.getElementById('pacewisePicker').open,native:window.PacewiseNative?.isNative||false};
 })()`);
 console.log(JSON.stringify(report,null,2));
 await mkdir('test-results',{recursive:true});
 const shot=await call('Page.captureScreenshot',{format:'png'});if(shot.result?.data)await writeFile(`test-results/pickers-${android?'android':'web-mobile'}.png`,Buffer.from(shot.result.data,'base64'));
 await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});await call('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
 await new Promise(r=>setTimeout(r,100));
 if(await evaluate('document.getElementById("pacewisePicker").open'))throw Error('Escape did not close picker');
 if(!android){
  await call('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});await evaluate("document.querySelector('.account-link').click()");await new Promise(r=>setTimeout(r,150));
  if(!await evaluate("document.getElementById('profilePanel').hidden"))throw Error('Desktop accounts profile position');
  const desktop=await call('Page.captureScreenshot',{format:'png'});await writeFile('test-results/pickers-web-desktop.png',Buffer.from(desktop.result.data,'base64'));
 }
 console.log('All picker interactions and Escape dismissal passed.');
}finally{ws.close();if(!android)await fetch(endpoint+'/json/close/'+target.id);}
