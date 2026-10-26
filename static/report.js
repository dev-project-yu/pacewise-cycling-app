/* Reuses Pacewise's existing t(), language preference, and translation dictionary. */
(function(){
 let current=null;
 const esc=value=>String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const metric=(value,unit='')=>formatMetric(value,unit);
 function text(message){
  if(!message)return '';
  return t(message.key).replace(/\{(\w+)\}/g,(_,key)=>typeof message.params[key]==='number'?metric(message.params[key]):message.params[key]??'—');
 }
 let profileKey=null;
 const labelled=key=>esc(t(key));
 function render(report,workouts=[],profile=profileKey){
  if(!report)return;
  const sameProfile=profile===profileKey,opened=sameProfile?[...document.querySelectorAll('#personalReport details[open][id]')].map(d=>d.id):[];
  current=report;profileKey=profile;
  $('personalReport').innerHTML=report.physiology&&window.PacewisePhysiology
   ? `<div class="ride-assistant">${PacewisePhysiology.advice(report)}${PacewisePhysiology.evaluationCard(report)}${PacewisePhysiology.loadCard(report)}</div>`
   : `<p class="assistant-muted">${labelled('Unable to assess')}</p>`;
  opened.forEach(id=>{const el=document.getElementById(id);if(el)el.open=true});
  $('homeReport').innerHTML=`<div class="panel-heading"><h3>${labelled('Your cycling summary')}</h3></div><p>${esc(text(report.findings[0]))}</p><a class="back-dashboard" href="#analysis">${labelled('View my full report')} ↗</a>`;
  $('equivalent').textContent=metric(report.baseline.metrics.duration_min.median);$('equivCaption').textContent=t('Median recorded session duration');
  const label=$('equivalent').closest('.stat').querySelector(':scope > span');if(label)label.textContent=t('Typical session duration');
 }
 window.PacewiseReport={render,text};
 window.addEventListener('languagechange',()=>{if(current)render(current,[],profileKey)});
})();
