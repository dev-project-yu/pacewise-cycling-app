const $ = id => document.getElementById(id);
const names = {easy:'가벼움',moderate:'중간',vigorous:'높음',unknown:'Insufficient data'};
const activity = {cycling:'사이클링'};
const tell = (text) => {const el=$('toast');el.textContent=String(text).split('\n').map(line=>line.startsWith('✓ ')?'✓ '+t(line.slice(2)):t(line)).join('\n');el.classList.add('visible');clearTimeout(window.toastTimer);window.toastTimer=setTimeout(()=>el.classList.remove('visible'),5500)};
async function api(path,options={}){
 try{return await PacewiseConnection.request(path,options)}catch(error){
  if(!error.status||error.status>=500){$('connectionBanner').hidden=false;$('connectionMessage').textContent=error.message;}
  throw error;
 }
}
function escapeHtml(str){return String(str).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function formatMetric(value,unit=''){
 if(value==null||String(value).trim()==='')return '—';
 const number=Number(value);return Number.isFinite(number)?String(Number(number.toFixed(1)))+unit:'—';
}
function dateFormat(v){return new Date(v).toLocaleDateString(locale(),{month:'short',day:'numeric',timeZone:'UTC'});}
let activeProfile="mine";
let fullWorkouts=[];
let historyPage=1;
let selectedDay=null;
let openDetailId=null;
let loadGeneration=0;
const PAGE_SIZE=10;
function historyCard(w, full=false){
 const demo=activeProfile!=="mine"&&w.source!=="manual";
 const title=`${t('사이클링')} · ${formatMetric(w.duration_min??w.minutes)} ${t('분')}`;
 const desc=`${dateFormat(w.start_utc||w.created_at)} · ${formatMetric(w.distance_km)} km · ${formatMetric(w.hr_mean)} bpm · ${formatMetric(w.avg_speed_kmh)} km/h${w.note?' · <span data-user-content>'+escapeHtml(w.note)+'</span>':''}`;
 return `<div class="history-item"><div class="history-icon">◉</div><div class="history-meta"><b>${title}</b><small>${desc}</small></div><span class="chip">${t(w.source==='manual'?'Manual workouts':w.speed_source)}</span>${full?`<button class="detail-button" data-detail="${escapeHtml(w.workout_id)}" aria-label="운동 상세 보기">상세 ↗</button>`:(!demo?`<button class="delete" aria-label="기록 삭제" data-id="${w.id}">×</button>`:'')}</div>`;
}
function updateHistory(workouts){
 fullWorkouts=workouts; historyPage=1;
 $('historyList').innerHTML=workouts.length?workouts.slice(0,3).map(w=>historyCard(w)).join(''):'<div class="empty">아직 기록이 없어요.<br>첫 번째 운동을 기록해 보세요.</div>';
 const opts=[['all','전체 보기'],['imported','Historical demo data'],['manual','Manual workouts'],['speed','Speed available'],['no-speed','Speed unavailable']];
 $('historyFilter').innerHTML=opts.map(([v,n])=>`<option value="${v}">${n}</option>`).join('');
 $('historySearch').value=''; selectedDay=null;
 const latest=workouts.map(workoutDay).sort().at(-1);
 $('historyMonth').value=latest?latest.slice(0,7):new Date().toLocaleDateString('sv-SE').slice(0,7);
 $('detailPanel').hidden=true;renderFullHistory();
}
function filteredHistory(){const type=$('historyFilter').value,q=$('historySearch').value.trim().toLowerCase();return fullWorkouts.filter(w=>{if(type==='imported'&&w.source!=='imported'||type==='manual'&&w.source!=='manual'||type==='speed'&&w.avg_speed_kmh==null||type==='no-speed'&&w.avg_speed_kmh!=null)return false;return `${w.date} ${w.distance_km??''} ${w.hr_mean??''} ${w.note||''} ${t(w.speed_source||'unavailable')}`.toLowerCase().includes(q);});}
function workoutDay(w){return String(w.date||w.created_at).slice(0,10);}
function renderFullHistory(){
 const month=$('historyMonth').value;
 const matching=filteredHistory(),monthRows=matching.filter(w=>workoutDay(w).startsWith(month));
 const byDay=new Map();monthRows.forEach(w=>{const day=workoutDay(w);if(!byDay.has(day))byDay.set(day,[]);byDay.get(day).push(w)});
 const minutes=rows=>rows.reduce((sum,w)=>sum+(activeProfile==='mine'?w.minutes:w.duration_min),0);
 $('historyCount').textContent=`전체 ${fullWorkouts.length}건 · ${activeProfile==='mine'?'직접 입력':'Profile history'}`;
 $('monthSummary').textContent=`${t('{month} · {sessions} sessions · {days} active days · {minutes} min').replace('{month}',new Intl.DateTimeFormat(locale(),{year:'numeric',month:'long',timeZone:'UTC'}).format(new Date(month+'-01T00:00:00Z'))).replace('{sessions}',monthRows.length).replace('{days}',byDay.size).replace('{minutes}',formatMetric(minutes(monthRows)))}`;
 const [year,m]=month.split('-').map(Number),offset=new Date(Date.UTC(year,m-1,1)).getUTCDay(),days=new Date(Date.UTC(year,m,0)).getUTCDate();
 let cells='<span class="calendar-blank" aria-hidden="true"></span>'.repeat(offset);
 for(let d=1;d<=days;d++){
  const key=`${month}-${String(d).padStart(2,'0')}`,rows=byDay.get(key)||[],total=minutes(rows);
  cells+=`<button type="button" class="calendar-day ${rows.length?'has-workouts':''} ${selectedDay===key?'selected':''}" data-day="${key}" aria-pressed="${selectedDay===key}" aria-label="${key}, 운동 ${rows.length}회, ${formatMetric(total)}분"><span>${d}</span>${rows.length?`<b>${formatMetric(total)}<small>분</small></b><small>${rows.length}회</small>`:'<small class="rest-day">—</small>'}</button>`;
 }
 $('workoutCalendar').innerHTML=cells;
 $('calendarHint').textContent=monthRows.length?'날짜를 선택하면 해당 날짜의 운동 기록을 볼 수 있어요.':'이 달에는 조건에 맞는 기록이 없어요. 다른 달이나 필터를 선택해 주세요.';
 const rows=selectedDay?(byDay.get(selectedDay)||[]):[],pages=Math.max(1,Math.ceil(rows.length/PAGE_SIZE));historyPage=Math.min(historyPage,pages);const start=(historyPage-1)*PAGE_SIZE;
 $('selectedDayTitle').hidden=!selectedDay;$('selectedDayTitle').textContent=selectedDay?`${selectedDay} · ${rows.length}건`:'';
 $('fullHistoryList').innerHTML=selectedDay?(rows.length?rows.slice(start,start+PAGE_SIZE).map(w=>historyCard(w,true)).join(''):'<div class="empty">이 날짜에는 조건에 맞는 기록이 없습니다.</div>'):'';
 $('historyPagination').hidden=rows.length<=PAGE_SIZE;
 $('pageStatus').textContent=`${rows.length?start+1:0}–${Math.min(start+PAGE_SIZE,rows.length)} / ${rows.length} · ${historyPage}/${pages} 페이지`;
 $('prevPage').disabled=historyPage<=1;$('nextPage').disabled=historyPage>=pages;
}
function resetCalendarSelection(){selectedDay=null;historyPage=1;$('detailPanel').hidden=true;renderFullHistory();}
$('historyMonth').addEventListener('change',()=>{if(!$('historyMonth').value)$('historyMonth').value=new Date().toLocaleDateString('sv-SE').slice(0,7);resetCalendarSelection()});
function changeMonth(delta){const [y,m]=$('historyMonth').value.split('-').map(Number);const date=new Date(Date.UTC(y,m-1+delta,1));$('historyMonth').value=date.toISOString().slice(0,7);resetCalendarSelection();}
$('prevMonth').addEventListener('click',()=>changeMonth(-1));
$('nextMonth').addEventListener('click',()=>changeMonth(1));
$('workoutCalendar').addEventListener('click',e=>{const b=e.target.closest('[data-day]');if(!b)return;selectedDay=selectedDay===b.dataset.day?null:b.dataset.day;historyPage=1;$('detailPanel').hidden=true;renderFullHistory();});
const pageRoutes = {
 dashboard: {id:'dashboard', label:'OVERVIEW'},
 allHistory: {id:'historyPage', label:'WORKOUT HISTORY'},
 record: {id:'historyPage', label:'WORKOUT HISTORY'},
 reference: {id:'referencePage', label:'DATA REFERENCE'},
 analysis: {id:'analysisPage', label:'Analysis'},
 settings: {id:'settingsPage', label:'Settings'}
};
let pageBeforeSettings="dashboard";
function showPage(){
 const hash=location.hash.slice(1),route=pageRoutes[hash]||pageRoutes.dashboard;
 if(hash!=='settings')pageBeforeSettings=hash==='record'?'allHistory':pageRoutes[hash]?hash:'dashboard';
 document.querySelectorAll('.page-view').forEach(el=>el.hidden=el.id!==route.id);
 document.querySelectorAll('.sidebar .nav,.mobile-nav a').forEach(link=>{
  const selected=pageRoutes[link.hash.slice(1)]?.id===route.id;
  link.classList.toggle('active',selected);
  if(selected)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');
 });
 $('pageLabel').textContent=route.label;
 const settingsButton=document.querySelector('.settings-link'),settingsOpen=route.id==='settingsPage';
 settingsButton.classList.toggle('is-open',settingsOpen);
 settingsButton.setAttribute('aria-expanded',String(settingsOpen));
 settingsButton.setAttribute('aria-label',settingsOpen?'Close':'Settings');
 placeSharedPanels();
 window.scrollTo({top:0,behavior:'instant'});
 if(hash==='record')openWorkoutDialog();else closeWorkoutDialog();
}
function placeSharedPanels(){


}
window.addEventListener('hashchange',showPage);
showPage();
$('viewAllBtn').addEventListener('click',()=>{location.hash='allHistory'});
$('historyFilter').addEventListener('change',resetCalendarSelection);
$('historySearch').addEventListener('input',resetCalendarSelection);
$('prevPage').addEventListener('click',()=>{historyPage--;renderFullHistory()});
$('nextPage').addEventListener('click',()=>{historyPage++;renderFullHistory()});
$('closeDetail').addEventListener('click',()=>{$('detailPanel').hidden=true});
$('fullHistoryList').addEventListener('click',async e=>{
 const b=e.target.closest('[data-detail]');if(!b)return;const w=fullWorkouts.find(x=>String(x.workout_id)===b.dataset.detail);if(!w)return;
 openDetailId=b.dataset.detail;const detailProfile=activeProfile;const demo=activeProfile!=='mine'&&w.source!=='manual';$('detailPanel').hidden=false;$('detailSensor').hidden=true;
 const facts=[['날짜',new Date(w.start_utc||w.created_at).toLocaleString(locale(),{timeZone:'UTC'})+' UTC'],['운동','사이클링'],['Effective cycling time (min)',formatMetric(w.duration_min??w.minutes)],['Elapsed time (min)',formatMetric(w.elapsed_duration_min)],['Moving time (min)',formatMetric(w.moving_duration_min)],['거리',formatMetric(w.distance_km,' km')],['Average speed (km/h)',formatMetric(w.avg_speed_kmh)],['평균 심박',formatMetric(w.hr_mean)],['Maximum observed heart rate (bpm)',formatMetric(w.hr_max_observed)],['Heart rate standard deviation (bpm)',formatMetric(w.hr_std)],['Altitude gain (m)',formatMetric(w.altitude_gain_m)],['Speed source',w.speed_source||'unavailable']];
 const rel=w.relative_analysis;
 $('detailContent').innerHTML=`<div class="detail-facts">${facts.map(([a,v])=>`<div><small>${escapeHtml(t(a))}</small><b>${escapeHtml(t(v))}</b></div>`).join('')}</div><p class="detail-explain">${t('GPS-derived speed and elevation gain are estimates.')}</p>${rel?`<p>${t('Earlier rides')}: ${rel.baseline_sessions} · ${t('Heart rate difference')}: ${formatMetric(rel.hr_delta_bpm)} bpm · ${t('Earlier speed median')}: ${formatMetric(rel.prior_median_speed)} km/h</p>`:''}`;
 $('detailContent').insertAdjacentHTML('beforeend','<div id="ridePhysiology">'+PacewisePhysiology.details(w.physiology)+'</div>');
 $('detailPanel').scrollIntoView({behavior:'smooth',block:'nearest'});
 if(demo){try{const r=await api('/api/demo/workouts/'+encodeURIComponent(w.workout_id)+'/sensor');if(activeProfile!==detailProfile||openDetailId!==b.dataset.detail||$('detailPanel').hidden)return;detailSeries=r.series;$('detailSensor').hidden=false;renderSensor();}catch{/* some demo workouts have no sensor samples; stats remain available */}}
});

let detailSeries=null;
function renderSensor(){if(!detailSeries)return;const key=$('sensorMetric').value;$('detailSensorChart').setAttribute('aria-label',t($('sensorMetric').selectedOptions[0].textContent));plot('detailSensorChart',detailSeries[key]||[],'#7b6bd9',detailSeries.timestamp);}
$('sensorMetric').addEventListener('change',renderSensor);
function renderState(d){
 $('connectionBanner').hidden=true;$('entryPanel').hidden=false;
 $('profileBadge').textContent=activeProfile==='mine'?'LIVE · EDITABLE':'Historical demo data';
 $('modeDescription').textContent=d.label||'My rides';
 $('weekLabel').textContent=d.report.mode==='live'?'YOUR LAST 7 DAYS':'HISTORICAL 7-DAY WINDOW';
 $('liveLabel').textContent=d.report.mode==='live'?'Current cycling records':'Historical demo data';
 $('weeklyMinutes').textContent=formatMetric(d.summary.weekly_minutes);$('weeklySessions').textContent=d.summary.weekly_sessions;
 PacewisePhysiology.render(d.report.physiology);
 updateHistory(d.workouts);PacewiseReport.render(d.report,d.workouts,activeProfile);
}
async function load(){
 const generation=++loadGeneration,profile=activeProfile;
 const d=profile==='mine'?await Promise.all([api('/api/summary'),api('/api/workouts')]).then(([summary,history])=>({summary,workouts:history.items,report:summary.report,label:'My rides'})):await api('/api/demo/users/'+encodeURIComponent(profile));
 if(generation!==loadGeneration||profile!==activeProfile)return;
 renderState(d);
}
$('workoutForm').addEventListener('submit',async e=>{e.preventDefault();const button=$('submitBtn');button.disabled=true;$('formStatus').textContent='';try{const data=await api(activeProfile==='mine'?'/api/workouts':'/api/demo/users/'+encodeURIComponent(activeProfile)+'/workouts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({activity:'cycling',duration_min:Number($('minutes').value),start_utc:new Date($('workoutDate').value).toISOString(),...Object.fromEntries([['elapsed_duration_min','elapsedMinutes'],['moving_duration_min','movingMinutes'],['distance_km','distanceKm'],['hr_mean','hrMean'],['hr_max_observed','hrMax'],['hr_std','hrStd'],['altitude_gain_m','altitudeGain']].map(([key,id])=>[key,$(id).value===''?null:Number($(id).value)])),note:$('note').value.trim()})});await load();closeWorkoutDialog();location.hash='allHistory';showPage();tell('✓ '+PacewiseReport.text(data.report.physiology?.recommendation.message||data.report.recommendation.message));$('note').value='';$('record').scrollIntoView({behavior:'smooth',block:'start'});}catch(err){$('formStatus').textContent=t(err.message);}finally{button.disabled=false;}});
$('historyList').addEventListener('click',async e=>{const button=e.target.closest('[data-id]');if(!button)return;if(!confirm(t('이 운동 기록을 삭제할까요?')))return;try{await api((activeProfile==='mine'?'/api/workouts/':'/api/demo/users/'+encodeURIComponent(activeProfile)+'/workouts/')+button.dataset.id,{method:'DELETE'});await load();tell('운동 기록을 삭제했습니다.')}catch(err){tell(err.message)}});

function plot(id, values, color, times=null){
 const svg=$(id);svg.replaceChildren();const vals=values.filter(v=>typeof v==='number'&&Number.isFinite(v));
 if(!vals.length){svg.innerHTML='<text x="20" y="80" fill="#888">시각화할 값이 없습니다.</text>';return;}
 const min=Math.min(...vals),max=Math.max(...vals),span=Math.max(1,max-min),l=values.length;
 const coords=values.map((v,i)=>v==null?null:[18+(times?(times[i]-times[0])/Math.max(1,times.at(-1)-times[0]):i/Math.max(l-1,1))*584,132-((v-min)/span)*112]);
 const ns='http://www.w3.org/2000/svg';
 for(const y of [25,78,132]){const line=document.createElementNS(ns,'line');line.setAttribute('x1','15');line.setAttribute('x2','605');line.setAttribute('y1',y);line.setAttribute('y2',y);line.setAttribute('stroke','#e9eae7');svg.append(line);}
 let seg=[];function flush(){if(seg.length){let poly=document.createElementNS(ns,'polyline');poly.setAttribute('points',seg.map(a=>a.join(',')).join(' '));poly.setAttribute('fill','none');poly.setAttribute('stroke',color);poly.setAttribute('stroke-width','3');poly.setAttribute('stroke-linejoin','round');poly.setAttribute('stroke-linecap','round');svg.append(poly);}seg=[];}
 coords.forEach((c,i)=>{if(times&&i&&times[i]-times[i-1]>60)flush();c?seg.push(c):flush()});flush();
 let txt=document.createElementNS(ns,'text');txt.setAttribute('x','18');txt.setAttribute('y','14');txt.setAttribute('font-size','12');txt.setAttribute('fill','#666');txt.textContent=`${formatMetric(min)} – ${formatMetric(max)}`;svg.append(txt);
}
$('profileSelect').addEventListener('change',async e=>{activeProfile=e.target.value;try{await load()}catch(err){tell('데이터 로딩 오류: '+err.message)}});
let initializationGeneration=0;
async function initialize(){
 const initialization=++initializationGeneration;
 try{
  const result=await api('/api/demo/users');
  if(initialization!==initializationGeneration)return;
  const mine=$('profileSelect').options[0];$('profileSelect').replaceChildren(mine);
  result.items.forEach(u=>{const o=document.createElement('option');o.value=u.user_id;o.textContent=`${u.label} (${u.workouts}회)`;$('profileSelect').append(o)});
  if(!result.items.some(u=>u.user_id===activeProfile))activeProfile='mine';
  $('profileSelect').value=activeProfile;await load();
 }catch(error){if(initialization===initializationGeneration){$('connectionBanner').hidden=false;$('connectionMessage').textContent=error.message;}}
}
$('retryConnection').addEventListener('click',initialize);
window.addEventListener('serverchange',()=>{loadGeneration++;initialize();});
window.addEventListener('online',()=>{if(!$('connectionBanner').hidden)initialize();});
window.addEventListener('appresume',()=>{if(!$('connectionBanner').hidden&&PacewiseConnection.server())initialize();});
if(PacewiseConnection.isNative()&&!PacewiseConnection.server())location.hash='settings';
initialize();

window.addEventListener('languagechange',()=>{
 const scrollY=window.scrollY;
 const wasOpen=!$('detailPanel').hidden;
 $('historyList').innerHTML=fullWorkouts.length?fullWorkouts.slice(0,3).map(w=>historyCard(w)).join(''):'<div class="empty">아직 기록이 없어요.<br>첫 번째 운동을 기록해 보세요.</div>';
 if($('historyMonth').value)renderFullHistory();
 if(wasOpen){const button=[...document.querySelectorAll('#fullHistoryList [data-detail]')].find(b=>b.dataset.detail===openDetailId);button?.click();}
 window.scrollTo({top:scrollY,behavior:'instant'});
});

function resetWorkoutDate(){const now=new Date();$('workoutDate').value=new Date(now.getTime()-now.getTimezoneOffset()*60000).toISOString().slice(0,16);}
resetWorkoutDate();
function updateCalculatedPace(){const distance=Number($('distanceKm').value),minutes=Number($('minutes').value);$('calculatedPace').textContent=distance>0&&minutes>0?`${t('Calculated speed')}: ${formatMetric(60*distance/minutes)} km/h`:'';}
$('distanceKm').addEventListener('input',updateCalculatedPace);$('minutes').addEventListener('input',updateCalculatedPace);

function openWorkoutDialog(){
 if($('workoutDialog').open)return;
 $('workoutDialog').showModal();document.body.classList.add('workout-entry-open');
}
function closeWorkoutDialog(){
 if($('workoutDialog').open)$('workoutDialog').close();
 document.body.classList.remove('workout-entry-open');
 if(location.hash==='#record')history.replaceState(null,'','#allHistory');
}
document.querySelector('#dashboard .welcome').addEventListener('click',event=>{event.preventDefault();PacewisePhysiology.openPlan();});
$('addWorkoutBtn').addEventListener('click',openWorkoutDialog);
$('closeWorkoutDialog').addEventListener('click',closeWorkoutDialog);
$('workoutDialog').addEventListener('close',closeWorkoutDialog);
$('workoutDialog').addEventListener('click',e=>{if(e.target!==$('workoutDialog'))return;const r=e.target.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)closeWorkoutDialog();});
window.PacewiseWorkoutDialog={close:()=>{if(!$('workoutDialog').open)return false;closeWorkoutDialog();return true;}};

document.querySelectorAll('.settings-link,.mobile-nav a[href="#settings"]').forEach(button=>{
 button.addEventListener('click',event=>{
  event.preventDefault();
  location.hash=location.hash==='#settings'?pageBeforeSettings:'settings';
 });
});

// Use the existing calendar/detail flow for analysis chart drill-down.
window.PacewiseHistory={open(workoutId){
 const workout=fullWorkouts.find(w=>String(w.workout_id)===String(workoutId));if(!workout)return;
 location.hash='allHistory';showPage();$('historyFilter').value='all';$('historySearch').value='';
 $('historyMonth').value=workoutDay(workout).slice(0,7);selectedDay=workoutDay(workout);historyPage=1;renderFullHistory();
 const rows=filteredHistory().filter(w=>workoutDay(w)===selectedDay);const index=rows.findIndex(w=>String(w.workout_id)===String(workoutId));historyPage=Math.floor(Math.max(0,index)/PAGE_SIZE)+1;renderFullHistory();
 [...document.querySelectorAll('#fullHistoryList [data-detail]')].find(b=>b.dataset.detail===String(workoutId))?.click();
}};

$('historyFilterToggle').addEventListener('click',()=>{const button=$('historyFilterToggle'),panel=$('historyFilters');panel.hidden=!panel.hidden;button.setAttribute('aria-expanded',String(!panel.hidden));if(!panel.hidden)$('historySearch').focus();});
