/* Reuses Pacewise's existing t(), language preference, and translation dictionary. */
(function(){
 let current=null;
 const esc=value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const metric=(value,unit='')=>formatMetric(value,unit);
 function text(message){
  if(!message)return '';
  return t(message.key).replace(/\{(\w+)\}/g,(_,key)=>typeof message.params[key]==='number'?metric(message.params[key]):message.params[key]??'—');
 }
 const tr=(key,params={})=>esc(text({key,params}));
 const titles={duration_min:'Duration',distance_km:'Distance',avg_speed_kmh:'Speed',hr_mean:'Heart rate'};
 const units={duration_min:'min',distance_km:'km',avg_speed_kmh:'km/h',hr_mean:'bpm'};
 function card(number,title,content){return `<section class="panel report-card" aria-labelledby="reportTitle${number}"><div class="panel-heading"><h3 id="reportTitle${number}">${esc(t(title))}</h3><span class="panel-tag">0${number}</span></div>${content}</section>`;}
 const note=key=>`<p class="report-note">${esc(t(key))}</p>`;
 function baseline(report){
  const b=report.baseline;
  const rows=Object.entries(b.metrics).map(([key,v])=>`<div class="report-metric"><span>${esc(t(titles[key]))}</span><strong>${metric(v.median)} <small>${units[key]}</small></strong><p>${tr('Middle 50%: {low}–{high}',{low:v.q1,high:v.q3})}</p><small>${tr('{count} measured sessions',{count:v.count})}</small></div>`).join('');
  return card(1,'My cycling baseline',`<p>${tr('Reference: {start} to {end}; {count} sessions.',{start:b.start,end:b.end,count:b.count})}</p><div class="report-metrics">${rows}</div><p>${tr('Recorded frequency: {frequency} rides per observed week; median gap {gap} days.',{frequency:b.habits.sessions_per_observed_week,gap:b.habits.median_gap_days})}</p>${b.insufficient?note('Your baseline grows with each ride. Start with the recorded values below.'):''}${b.historical_fallback?note('This reference uses your earlier rides.'):''}`);
 }
 function speedTrend(rows){
  const valid=rows.filter(p=>p.speed!=null);if(!valid.length)return note('Speed unavailable');
  if(valid.length<3)return `<p>${esc(t('Speed'))}: ${valid.map(p=>metric(p.speed)+' km/h').join(' · ')}</p>`;
  const vals=rows.map(p=>p.speed),lo=Math.min(...valid.map(p=>p.speed)),hi=Math.max(...valid.map(p=>p.speed));
  let segments=[],current=[];vals.forEach((v,i)=>{if(v==null){if(current.length)segments.push(current);current=[];}else current.push(`${35+i/Math.max(1,vals.length-1)*510},${125-(v-lo)/Math.max(1,hi-lo)*90}`)});if(current.length)segments.push(current);
  return `<p>${esc(t('Cycling speed trend'))} · km/h</p><svg class="report-scatter" viewBox="0 0 600 160" role="img" aria-label="${esc(t('Cycling speed trend'))}">${segments.map(v=>`<polyline points="${v.join(' ')}" fill="none" stroke="#8b79c6" stroke-width="3"/>`).join('')}<text x="5" y="20">${metric(lo)}–${metric(hi)} km/h</text><text x="35" y="153">${esc(rows[0].date)}</text><text x="545" y="153" text-anchor="end">${esc(rows.at(-1).date)}</text></svg>`;
 }
 function performance(report){
  const p=report.performance;
  const trend=speedTrend(report.speed_trend||[]);
  if(!p.count)return card(2,'Recent performance changes',note('Record a few more rides to compare recent and earlier performance.')+trend);
  const explanations=Object.entries(p.metrics).map(([key,v])=>{
   const change=v.change_pct,params={metric:t(titles[key])};
   if(change==null)return `<li>${tr('{metric}: collecting comparison records.',params)}</li>`;
   if(Math.abs(change)<.05)return `<li>${tr('{metric}: approximately unchanged versus the earlier median.',params)}</li>`;
   const direction=key==='avg_speed_kmh'?(change>0?'Faster':'Slower'):(change<0?'Lower':'Higher');
   return `<li>${tr('{metric}: {direction} by {change}% versus the earlier median.',{...params,direction:t(direction),change:Math.abs(change)})}</li>`;
  }).join('');
  const rows=Object.entries(p.metrics).map(([key,v])=>`<tr><th scope="row">${esc(t(titles[key]))} (${units[key]})</th><td>${metric(v.recent.median)}<small>n=${v.recent.count}</small></td><td>${metric(v.prior.median)}<small>n=${v.prior.count}</small></td><td>${v.change_pct==null?'—':metric(v.change_pct)+'%'}</td></tr>`).join('');
  return card(2,'Recent performance changes',`<p>${tr('Recent {count} rides versus {prior} earlier rides.',{count:p.count,prior:p.prior_count})} <span>${esc(t('사이클링'))}</span></p><p class="report-note">${tr('Targets: {start} to {end}; reference ends {date}.',{start:p.target_start.slice(0,10),end:p.target_end.slice(0,10),date:p.reference_end.slice(0,10)})}</p><table class="report-table"><thead><tr><th>${esc(t('Metric'))}</th><th>${esc(t('Recent median'))}</th><th>${esc(t('Earlier median'))}</th><th>%</th></tr></thead><tbody>${rows}</tbody></table><ul class="report-change-list">${explanations}</ul>${trend}${note('Compare speed alongside route, wind and time spent riding.')}`);
 }
 function scatter(points){
  if(points.length<3)return '';
  const xs=points.map(p=>p.speed),ys=points.map(p=>p.hr),xmin=Math.min(...xs),xmax=Math.max(...xs),ymin=Math.min(...ys),ymax=Math.max(...ys);
  const x=v=>55+(v-xmin)/Math.max(xmax-xmin,.2)*490,y=v=>230-(v-ymin)/Math.max(ymax-ymin,2)*180;
  const dots=points.map(p=>`<circle cx="${x(p.speed)}" cy="${y(p.hr)}" r="5" fill="${({recorded_speed:'#89a45f',gps_derived:'#8b79c6',mixed_speed:'#d59665',manual_distance_time:'#798b90'})[p.type]||'#798b90'}"><title>${esc(p.date)} · ${metric(p.speed)} km/h · ${metric(p.hr)} bpm · ${esc(t(p.type||'unavailable'))}</title></circle>`).join('');
  return `<svg class="report-scatter" viewBox="0 0 610 295" role="img" aria-label="${esc(t('Heart rate versus speed; each dot is one ride.'))}"><title>${esc(t('Heart rate versus speed; each dot is one ride.'))}</title><path d="M55 40V230H550" fill="none" stroke="#ced7c3"/>${[0,.5,1].map(f=>`<text x="48" y="${230-f*180}" text-anchor="end">${metric(ymin+f*(ymax-ymin))}</text><text x="${55+f*490}" y="252" text-anchor="middle">${metric(xmin+f*(xmax-xmin))}</text>`).join('')}${dots}<text x="55" y="20">${esc(t('Heart rate'))} (bpm)</text><text x="300" y="282" text-anchor="middle">${esc(t('Speed'))} (km/h)</text></svg>`;
 }
 function heartRate(report){
  const h=report.heart_rate_speed;
  let content='';
  if(h.sufficient)content+=`<div class="report-highlight">${tr('Matched median heart-rate difference: {delta} bpm',{delta:h.delta_bpm})}</div><p>${tr('{targets} target sessions; {references} unique earlier reference sessions.',{targets:h.matched_targets,references:h.unique_references})}</p>`;
  else content+=note('Collecting rides on similar routes for a heart-rate comparison.');
  content+=scatter(h.points);
  if(h.matches.length)content+=`<table class="report-table"><thead><tr><th>${esc(t('Date'))}</th><th>${esc(t('Heart rate'))}</th><th>${esc(t('Earlier median'))}</th><th>Δ bpm / n</th></tr></thead><tbody>${h.matches.map(p=>`<tr><td>${esc(p.date)}</td><td>${metric(p.hr)}</td><td>${metric(p.reference_hr)}</td><td>${metric(p.delta_bpm)} / ${p.reference_count}</td></tr>`).join('')}</tbody></table>`;
  if(h.points.length)content+=`<details><summary>${esc(t('Measured sessions behind the scatter plot'))} (${h.points.length})</summary><table class="report-table"><thead><tr><th>${esc(t('Date'))}</th><th>km/h</th><th>bpm</th></tr></thead><tbody>${h.points.map(p=>`<tr><td>${esc(p.date)}</td><td>${metric(p.speed)}</td><td>${metric(p.hr)}</td></tr>`).join('')}</tbody></table></details>`;
  content+=note('Each dot is a ride; colors show the speed source.');
  return card(3,'Heart rate and speed',content);
 }
 function volume(report){
  const v=report.volume;
  const boxes=[['Recorded last 7 days',v.week],['Recorded last 28 days',v.month]].map(([key,w])=>`<div class="report-metric"><span>${esc(t(key))}</span><strong>${metric(w.minutes)} <small>min</small></strong><p>${tr('{count} sessions',{count:w.count})}</p><small>${esc(w.start.slice(0,10))} — ${esc(w.end.slice(0,10))}</small></div>`).join('');
  const prior=v.prior_week_median==null?note('Weekly comparisons appear as your riding history grows.'): `<p>${tr('Seven-day recorded duration changed by {change}% versus {count} earlier weeks (median {minutes} min).',{change:v.week_change_pct,count:v.prior_weeks.length,minutes:v.prior_week_median})}</p>`;
  const month=v.prior_month?`<p>${tr('Previous 28 days: {minutes} min in {count} sessions; duration change {change}%.',{minutes:v.prior_month.minutes,count:v.prior_month.count,change:v.month_change_pct})}</p>`:note('Keep recording to see changes between 28-day periods.');
  return card(4,'Recent training volume',`<div class="report-metrics">${boxes}</div>${prior}${month}${note('Totals use effective cycling time. See ride details for elapsed and moving time.')}`);
 }
 function summary(report){
  return card(5,'Findings and next-session guidance',`<ul class="report-findings">${report.findings.map(f=>`<li>${esc(text(f))}</li>`).join('')}</ul><div class="report-advice"><h4>${esc(t(report.recommendation.context==='historical'?'Next-session reference at the historical cutoff':'Your next session'))}</h4><p>${esc(text(report.recommendation.message))}</p></div>`);
 }

 const adviceTitles={no_records:'Start with a comfortable ride',stale_reference:'Find your riding rhythm again',small_sample:'Build your riding rhythm',volume_above_reference:'Keep your rhythm, hold the volume',repeat_comparable_route:'Repeat a familiar route',speed_outside_reference:'Keep a comfortable rhythm',repeat_reference:'Stay with your usual rhythm'};
 let rideRows=[],profileKey=null,trendMetric='avg_speed_kmh',trendRange='7',trendRows=[],selectedRide=null;
 const labelled=(key)=>esc(t(key));
 const shortDate=value=>String(value||'—').slice(0,10);
 const signed=value=>value==null?'—':(value>0?'+':'')+metric(value);
 const section=(cls,title,body)=>`<section class="assistant-section ${cls}"><h3>${labelled(title)}</h3>${body}</section>`;
 function advice(report){
  const rec=report.recommendation,p=rec.message.params,reason=rec.reason;
  const duration=reason==='volume_above_reference'?p.typical:p.minutes;
  let because;
  if(reason==='volume_above_reference')because=report.volume.week_change_pct==null?tr('This week: {minutes} min in {count} rides.',{minutes:report.volume.week.minutes,count:report.volume.week.count}):tr('Riding time is {change}% above your usual week.',{change:report.volume.week_change_pct});
  else if(reason==='speed_outside_reference')because=tr('Recent speed changed {change}% from your earlier rides.',{change:report.performance.metrics.avg_speed_kmh.change_pct});
  else if(reason==='repeat_comparable_route')because=tr('Heart rate differs by {delta} bpm on similar routes.',{delta:report.heart_rate_speed.delta_bpm});
  else if(reason==='stale_reference')because=tr('Last recorded ride: {date}.',{date:p.date});
  else if(reason==='no_records')because=labelled('Your first ride starts your personal report.');
  else because=tr('{count} rides shape this reference.',{count:report.baseline.count});
  return `<section class="ride-advice" aria-labelledby="rideAdviceTitle"><div class="advice-eyebrow"><span>${labelled('Your next ride')}</span><small class="advice-date">${report.recommendation.context==='historical'?tr('History reference · {date}',{date:shortDate(report.cutoff_utc)}):''}</small></div><h3 id="rideAdviceTitle">${labelled(adviceTitles[reason]||'Your next ride')}</h3><div class="ride-prescription">${duration!=null?`<div><small>${labelled('Ride duration')}</small><strong>${tr(reason==='small_sample'?'Up to {minutes} min':'About {minutes} min',{minutes:duration})}</strong></div>`:''}<div><small>${labelled('Effort')}</small><strong class="effort-value">${labelled('Your usual comfortable effort')}</strong></div></div><p class="advice-reason">${because}</p><details id="adviceWhy"><summary>${labelled('Why this suggestion?')}</summary><p>${esc(text(rec.message))}</p><ul>${report.findings.map(f=>`<li>${esc(text(f))}</li>`).join('')}</ul><small>${tr('Analysis cutoff: {date} (UTC).',{date:shortDate(report.cutoff_utc)})}</small></details></section>`;
 }
 function changes(report){
  const p=report.performance;
  if(!p.count)return section('ride-changes','Recent performance changes',`<p class="assistant-muted">${labelled('Record a few more rides to compare recent and earlier performance.')}</p>`);
  const cards=Object.entries(p.metrics).map(([key,v])=>`<details class="number-tile" id="change-${key}"><summary><span>${labelled(titles[key])}</span><strong>${v.change_pct==null?labelled('No data yet'):`<span class="change-arrow" aria-hidden="true">${v.change_pct>0?'↗':v.change_pct<0?'↘':'→'}</span>${signed(v.change_pct)}<small>%</small>`}</strong><span class="tile-action">${labelled('View comparison')} +</span></summary><div class="tile-detail"><p>${labelled('Recent median')}: ${metric(v.recent.median)} ${units[key]} · n=${v.recent.count}</p><p>${labelled('Earlier median')}: ${metric(v.prior.median)} ${units[key]} · n=${v.prior.count}</p><p>${tr('Targets: {start} to {end}; reference ends {date}.',{start:shortDate(p.target_start),end:shortDate(p.target_end),date:shortDate(p.reference_end)})}</p><p>${labelled('Change compares the recent and earlier typical values.')}</p></div></details>`);
  const h=report.heart_rate_speed;
  if(h.sufficient)cards.push(`<details class="number-tile" id="change-hr"><summary><span>${labelled('Heart rate')}</span><strong>${signed(h.delta_bpm)}<small>bpm</small></strong><span class="tile-action">${labelled('View comparison')} +</span></summary><div class="tile-detail">${tr('{targets} target sessions; {references} unique earlier reference sessions.',{targets:h.matched_targets,references:h.unique_references})}<p>${labelled('Heart-rate matches use similar routes, speed and duration.')}</p>${h.matches.map(m=>`<p>${esc(m.date)}<br>${labelled('Heart rate')}: ${metric(m.hr)} bpm<br>${labelled('Earlier median')}: ${metric(m.reference_hr)} bpm · n=${m.reference_count}</p>`).join('')}</div></details>`);
  return section('ride-changes','Recent performance changes',`<p class="assistant-scope">${tr('Recent {count} rides versus {prior} earlier rides.',{count:p.count,prior:p.prior_count})}</p><div class="number-grid">${cards.join('')}</div>`);
 }
 function levels(report){
  const b=report.baseline;
  if(!b.count)return section('ride-levels','My riding level',note('Your first ride starts your personal report.'));
  const tiles=Object.entries(b.metrics).map(([key,v])=>`<details class="number-tile" id="level-${key}"><summary><span>${labelled(titles[key])}</span><strong>${metric(v.median)}<small>${units[key]}</small></strong><span class="tile-action">${labelled('Usual range')} +</span></summary><div class="tile-detail"><p>${tr('Middle 50%: {low}–{high}',{low:v.q1,high:v.q3})} ${units[key]}</p><p>${tr('{count} measured sessions',{count:v.count})}</p>${v.count<report.config.minimum_baseline?note('Collecting your personal range.'):''}</div></details>`).join('');
  return section('ride-levels','My riding level',`<div class="number-grid">${tiles}</div><p class="assistant-scope">${tr('Reference: {start} to {end}; {count} sessions.',{start:b.start,end:b.end,count:b.count})}</p>${b.insufficient?note('Your baseline grows with each ride. Start with the recorded values below.'):''}${b.historical_fallback?note('This reference uses your earlier rides.'):''}`);
 }
 function trends(){
  if(!rideRows.length)return section('ride-trends','My riding trends',note('Your first ride starts your personal report.'));
  return section('ride-trends','My riding trends',`<div class="chart-controls" role="group" aria-label="${labelled('Chart metric')}">${['avg_speed_kmh','hr_mean','duration_min','distance_km'].map(key=>`<button type="button" data-trend-metric="${key}" aria-pressed="${trendMetric===key}">${labelled(titles[key])}</button>`).join('')}</div><div class="chart-controls range-controls" role="group" aria-label="${labelled('Chart range')}">${[['7','Last 7 rides'],['28','Last 28 days'],['all','All history']].map(([key,title])=>`<button type="button" data-trend-range="${key}" aria-pressed="${trendRange===key}">${labelled(title)}</button>`).join('')}</div><div id="rideTrendPlot"></div><div id="rideTrendReadout" class="trend-readout" aria-live="polite"></div>`);
 }
 function relationship(report){
  const h=report.heart_rate_speed;
  if(h.points.length<3)return section('ride-relationship','Heart rate and speed',`<p class="assistant-muted">${labelled('Add speed and heart rate to your next rides to build this chart.')}</p>${h.points.length?`<details id="relationshipDetails"><summary>${labelled('View available rides')}</summary>${scatterTable(h.points)}</details>`:''}`);
  const colors={recorded_speed:'#89a45f',gps_derived:'#8b79c6',mixed_speed:'#d59665',manual_distance_time:'#798b90'};
  return section('ride-relationship','Heart rate and speed',`<p class="assistant-scope">${h.sufficient?tr('Matched median heart-rate difference: {delta} bpm',{delta:h.delta_bpm}):tr('{count} rides with speed and heart rate.',{count:h.points.length})}</p><details id="relationshipDetails"><summary>${labelled('Explore the relationship')}</summary><div class="compact-scatter">${scatter(h.points)}</div><div class="scatter-legend">${[...new Set(h.points.map(p=>p.type))].map(type=>`<span><i style="background:${colors[type]||'#798b90'}"></i>${labelled(type||'unavailable')}</span>`).join('')}</div><p class="assistant-muted">${labelled('Each dot is a ride; colors show the speed source.')}</p><details id="scatterRecords"><summary>${labelled('Measured sessions behind the scatter plot')} (${h.points.length})</summary>${scatterTable(h.points)}</details>${h.sufficient?'':note('Collecting rides on similar routes for a heart-rate comparison.')}</details>`);
 }
 function scatterTable(points){return `<table class="report-table"><thead><tr><th>${labelled('Date')}</th><th>km/h</th><th>bpm</th><th>${labelled('Ride')}</th></tr></thead><tbody>${points.map(p=>`<tr><td>${esc(p.date)}</td><td>${metric(p.speed)}</td><td>${metric(p.hr)}</td><td><button type="button" class="ride-text-link" data-open-ride="${esc(p.id)}">${labelled('View ride')}</button></td></tr>`).join('')}</tbody></table>`;}
 function trainingVolume(report){
  const v=report.volume,periods=[...v.prior_weeks].reverse().map(w=>({...w,label:shortDate(w.start)})).concat({...v.week,label:labelled('Recorded last 7 days')});
  const maximum=Math.max(1,...periods.map(w=>w.minutes));
  const bars=periods.length>1?`<div class="week-bars" role="img" aria-label="${labelled('Weekly riding time')}">${periods.map((w,i)=>`<div class="week-bar"><span>${metric(w.minutes)}<small> min</small></span><div class="week-track"><i style="height:${100*w.minutes/maximum}%" class="${i===periods.length-1?'current-week':''}"></i></div><small>${esc(w.label)}</small></div>`).join('')}</div>`:'';
  return section('ride-volume','Recent training volume',`<div class="volume-top"><div class="volume-numbers">${[['Recorded last 7 days',v.week],['Recorded last 28 days',v.month]].map(([label,w])=>`<div><span>${labelled(label)}</span><strong>${metric(w.minutes)}<small> min</small></strong><p>${tr('{count} sessions',{count:w.count})}</p><small>${shortDate(w.start)} — ${shortDate(w.end)}</small></div>`).join('')}</div>${bars}</div><p class="assistant-scope">${v.week_change_pct==null?labelled('Weekly comparisons appear as your riding history grows.'):tr('Weekly riding time changed {change}% from your usual weeks.',{change:v.week_change_pct})}</p><details id="volumeBasis"><summary>${labelled('View volume comparison')}</summary>${v.prior_month?`<p>${tr('Previous 28 days: {minutes} min in {count} sessions; duration change {change}%.',{minutes:v.prior_month.minutes,count:v.prior_month.count,change:v.month_change_pct})}</p>`:note('Keep recording to see changes between 28-day periods.')}<table class="report-table"><thead><tr><th>${labelled('Date')}</th><th>min</th><th>${labelled('Rides')}</th></tr></thead><tbody>${periods.map(w=>`<tr><td>${shortDate(w.start)} — ${shortDate(w.end)}</td><td>${metric(w.minutes)}</td><td>${w.count}</td></tr>`).join('')}</tbody></table></details>`);
 }
 function evidence(report){return `<details class="ride-evidence" id="fullAnalysis"><summary>${labelled('View full analysis')}</summary><p>${tr('Analysis cutoff: {date} (UTC).',{date:shortDate(report.cutoff_utc)})}</p>${report.single_session?`<p>${tr('Latest ride: {minutes} effective min, {distance} km, {speed} km/h and {hr} bpm. More comparable history is needed.',{minutes:report.single_session.duration_min,distance:report.single_session.distance_km,speed:report.single_session.avg_speed_kmh,hr:report.single_session.hr_mean})}</p>`:''}<div class="report-grid">${baseline(report)}${performance(report)}${heartRate(report)}${volume(report)}${summary(report)}</div><div class="report-method"><h4>${labelled('How this report is calculated')}</h4><p>${labelled('Matching requires the same approximate route, direction and speed source, speed within 10%, time within 25%, and earlier rides within 90 days.')}</p><p>${labelled('Baseline: prefer 90 days and five rides. Changes: three to five recent rides versus at least three strictly earlier rides. Quartiles use linear interpolation.')}</p><p>${labelled('Volume compares the current seven-day window with up to four preceding complete weeks (minimum two). The 28-day comparison requires a full preceding window. All boundaries use UTC calendar dates.')}</p><p>${labelled('Suggestions use weekly riding time, typical speed ranges and heart rate on similar routes.')}</p><p>${labelled('Typical values use the median; ranges show the 25th–75th percentiles.')}</p><p>${tr('{count} invalid-duration records and {future} future records excluded.',{count:report.excluded_invalid_count,future:report.excluded_future_count})}</p></div></details>`;}
 function rowsInRange(){
  const end=new Date(current.cutoff_utc);end.setUTCHours(0,0,0,0);const begin=end.getTime()-27*86400000;
  return trendRange==='7'?rideRows.slice(-7):trendRange==='28'?rideRows.filter(w=>new Date(w.start_utc).getTime()>=begin):rideRows;
 }
 function selectPoint(index){
  const w=trendRows[index];if(!w)return;selectedRide=w.workout_id;
  document.querySelectorAll('#rideTrendPlot [data-trend-point]').forEach(el=>el.classList.toggle('is-selected',Number(el.dataset.trendPoint)===index));
  $('rideTrendReadout').innerHTML=`<div><span>${esc(w.date)} · ${labelled(titles[trendMetric])}${trendMetric==='avg_speed_kmh'&&w.speed_source?' · '+labelled(w.speed_source):''}</span><strong>${metric(w[trendMetric])} <small>${units[trendMetric]}</small></strong></div><button type="button" class="ride-text-link" data-open-ride="${esc(w.workout_id)}">${labelled('View ride')} ↗</button>`;
 }
 function updateTrend(){
  const host=document.getElementById('rideTrendPlot');if(!host||!current)return;
  trendRows=rowsInRange();const valid=trendRows.map((w,i)=>({w,i})).filter(p=>typeof p.w[trendMetric]==='number'&&Number.isFinite(p.w[trendMetric]));
  document.querySelectorAll('[data-trend-metric]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.trendMetric===trendMetric)));
  document.querySelectorAll('[data-trend-range]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.trendRange===trendRange)));
  if(!valid.length){host.innerHTML=`<p class="assistant-empty">${labelled('No data in this range')}</p>`;$('rideTrendReadout').replaceChildren();return;}
  const width=Math.max(320,Math.min(760,host.clientWidth||640)),height=230,left=48,right=width-16,top=22,bottom=182;
  const values=valid.map(p=>p.w[trendMetric]),lo=Math.min(...values),hi=Math.max(...values),span=Math.max(hi-lo,1),times=trendRows.map(w=>new Date(w.start_utc).getTime()),t0=times[0],t1=times.at(-1);
  const padding=(hi===lo?.5:.1)*span,domainLow=lo-padding,domainHigh=hi+padding;
  const x=i=>t0===t1?(left+right)/2:left+(times[i]-t0)/Math.max(1,t1-t0)*(right-left),y=v=>top+(domainHigh-v)/(domainHigh-domainLow)*(bottom-top);
  let segments=[],path=[];trendRows.forEach((w,i)=>{if(w[trendMetric]==null){if(path.length)segments.push(path);path=[];}else path.push(`${x(i)},${y(w[trendMetric])}`)});if(path.length)segments.push(path);
  const ticks=[0,.5,1].map(f=>{const value=hi===lo?domainLow+f*(domainHigh-domainLow):lo+f*(hi-lo);return `<line x1="${left}" x2="${right}" y1="${y(value)}" y2="${y(value)}" stroke="#e7ebdf"/><text x="${left-7}" y="${y(value)+4}" text-anchor="end">${metric(value)}</text>`}).join('');
  host.innerHTML=`<div class="plot-caption"><span>${labelled(titles[trendMetric])} · ${units[trendMetric]}</span><span>${tr('{count} sessions',{count:valid.length})}</span></div><svg class="interactive-trend" viewBox="0 0 ${width} ${height}" role="group" aria-label="${labelled('My riding trends')}">${ticks}${segments.filter(p=>p.length>1&&valid.length>=3).map(p=>`<polyline points="${p.join(' ')}" fill="none" stroke="#7e8f65" stroke-width="2"/>`).join('')}${valid.map(({w,i})=>`<g data-trend-point="${i}" tabindex="0" role="button" aria-label="${esc(w.date+' · '+t(titles[trendMetric])+' '+metric(w[trendMetric])+' '+units[trendMetric])}"><circle cx="${x(i)}" cy="${y(w[trendMetric])}" r="14" fill="transparent"/><circle class="trend-dot" cx="${x(i)}" cy="${y(w[trendMetric])}" r="4"/><title>${esc(w.date)} · ${metric(w[trendMetric])} ${units[trendMetric]}</title></g>`).join('')}<text x="${left}" y="211">${esc(shortDate(trendRows[0].date))}</text><text x="${right}" y="211" text-anchor="end">${esc(shortDate(trendRows.at(-1).date))}</text><text x="${(left+right)/2}" y="228" text-anchor="middle">${labelled('Date')} · UTC</text></svg>`;
  const selected=valid.find(p=>p.w.workout_id===selectedRide)||valid.at(-1);selectPoint(selected.i);
 }
 function render(report,workouts=rideRows,profile=profileKey){
  if(!report)return;
  const sameProfile=profile===profileKey,opened=sameProfile?[...document.querySelectorAll('#personalReport details[open][id]')].map(d=>d.id):[];
  if(!sameProfile){trendMetric='avg_speed_kmh';trendRange='7';selectedRide=null;}
  current=report;profileKey=profile;
  rideRows=(workouts||[]).filter(w=>new Date(w.end_utc||w.start_utc)<=new Date(report.cutoff_utc)).slice().sort((a,b)=>new Date(a.start_utc)-new Date(b.start_utc)||String(a.workout_id).localeCompare(String(b.workout_id)));
  if(!sameProfile&&!rideRows.some(w=>typeof w[trendMetric]==='number'&&Number.isFinite(w[trendMetric])))trendMetric='duration_min';
  $('personalReport').innerHTML=`<div class="ride-assistant">${advice(report)}${changes(report)}${levels(report)}${trends()}${relationship(report)}${trainingVolume(report)}</div>`;
  opened.forEach(id=>{const el=document.getElementById(id);if(el)el.open=true});updateTrend();
  $('homeReport').innerHTML=`<div class="panel-heading"><h3>${labelled('Your cycling summary')}</h3></div><p>${esc(text(report.findings[0]))}</p><a class="back-dashboard" href="#analysis">${labelled('View my full report')} ↗</a>`;
  $('equivalent').textContent=metric(report.baseline.metrics.duration_min.median);$('equivCaption').textContent=t('Median recorded session duration');
  const label=$('equivalent').closest('.stat').querySelector(':scope > span');if(label)label.textContent=t('Typical session duration');
 }
 const root=typeof document==='undefined'?null:document.getElementById('personalReport');
 root?.addEventListener('click',event=>{
  const metricButton=event.target.closest('[data-trend-metric]'),rangeButton=event.target.closest('[data-trend-range]'),point=event.target.closest('[data-trend-point]'),ride=event.target.closest('[data-open-ride]');
  if(metricButton){trendMetric=metricButton.dataset.trendMetric;updateTrend()}
  if(rangeButton){trendRange=rangeButton.dataset.trendRange;updateTrend()}
  if(point)selectPoint(Number(point.dataset.trendPoint));
  if(ride)window.PacewiseHistory?.open(ride.dataset.openRide);
 });
 root?.addEventListener('pointerover',event=>{const p=event.target.closest('[data-trend-point]');if(p)selectPoint(Number(p.dataset.trendPoint))});
 root?.addEventListener('focusin',event=>{const p=event.target.closest('[data-trend-point]');if(p)selectPoint(Number(p.dataset.trendPoint))});
 root?.addEventListener('keydown',event=>{const p=event.target.closest('[data-trend-point]');if(p&&['Enter',' '].includes(event.key)){event.preventDefault();selectPoint(Number(p.dataset.trendPoint))}});
 window.PacewiseReport={render,text,resize:updateTrend};
 window.addEventListener('resize',()=>{if(document.getElementById('analysisPage')?.hidden===false)updateTrend()});
 window.addEventListener('languagechange',()=>{if(current)render(current,rideRows,profileKey)});
})();
