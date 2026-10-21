/* Shared presentation for existing select/month controls; values and events stay native. */
(function(){
 const controls=new Map();let active=null,returnFocus=null,shownYear=0,typeahead='',typeTimer;
 const dialog=document.createElement('dialog');dialog.className='pw-picker';dialog.id='pacewisePicker';dialog.setAttribute('aria-labelledby','pwPickerTitle');
 dialog.innerHTML='<div class="pw-picker-grip" aria-hidden="true"></div><div class="pw-picker-heading"><h2 id="pwPickerTitle"></h2><button type="button" class="pw-picker-close" aria-label="Close">×</button></div><div class="pw-picker-body"></div>';
 document.body.append(dialog);
 const heading=dialog.querySelector('h2'),body=dialog.querySelector('.pw-picker-body');
 function title(source){
  if(source.getAttribute('aria-label'))return source.getAttribute('aria-label');
  const label=source.labels?.[0]?.cloneNode(true);label?.querySelectorAll('input,select,button,.pw-select').forEach(el=>el.remove());
  return label?.textContent.trim()||t('Choose an option');
 }
 function monthLabel(value){
  if(!/^\d{4}-\d{2}$/.test(value))return t('운동 월');
  return new Intl.DateTimeFormat(locale(),{year:'numeric',month:'long',timeZone:'UTC'}).format(new Date(value+'-01T00:00:00Z'));
 }
 function sync(source){
  const control=controls.get(source);if(!control)return;
  const text=source.tagName==='SELECT'?(source.selectedOptions[0]?.textContent||title(source)):monthLabel(source.value);
  if(control.text.textContent!==text)control.text.textContent=text;
  control.trigger.disabled=source.disabled;
  const name=title(source)+': '+text;
  if(control.trigger.getAttribute('aria-label')!==name)control.trigger.setAttribute('aria-label',name);
 }
 function syncAll(){controls.forEach((_,source)=>sync(source));}
 function finishClose(){
  const previous=active;active=null;document.body.classList.remove('pw-picker-open');
  controls.get(previous)?.trigger.setAttribute('aria-expanded','false');document.querySelector('.account-link')?.setAttribute('aria-expanded','false');returnFocus?.focus({preventScroll:true});returnFocus=null;
 }
 function close(){if(!dialog.open)return false;dialog.close();finishClose();return true;}
 dialog.addEventListener('close',()=>{if(!dialog.open)finishClose();});
 dialog.querySelector('.pw-picker-close').addEventListener('click',close);
 dialog.addEventListener('click',e=>{if(e.target===dialog){const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)close();}});
 window.addEventListener('hashchange',close);
 function select(value){
  const source=active;if(!source)return;
  const changed=source.value!==value;source.value=value;sync(source);close();
  if(changed){source.dispatchEvent(new Event('input',{bubbles:true}));source.dispatchEvent(new Event('change',{bubbles:true}));}
 }
 function renderOptions(){
  body.replaceChildren();body.classList.remove('pw-month-body');
  const list=document.createElement('div');list.className='pw-picker-options';list.setAttribute('role','listbox');list.setAttribute('aria-label',title(active));
  [...active.options].forEach((option,index)=>{
   if(option.hidden)return;
   const button=document.createElement('button');button.type='button';button.className='pw-picker-option';button.setAttribute('role','option');button.setAttribute('aria-selected',String(option.selected));
   button.dataset.optionIndex=index;button.disabled=option.disabled||option.parentElement?.disabled===true;
   const text=document.createElement('span');text.textContent=option.textContent;text.dataset.userContent='';
   const check=document.createElement('span');check.className='pw-picker-check';check.setAttribute('aria-hidden','true');check.textContent=option.selected?'✓':'';
   button.append(text,check);button.addEventListener('click',()=>select(option.value));list.append(button);
  });body.append(list);
 }
 function renderMonths(){
  body.replaceChildren();body.classList.add('pw-month-body');
  const yearRow=document.createElement('div');yearRow.className='pw-picker-year';
  for(const delta of [-1,0,1]){
   if(!delta){const year=document.createElement('strong');year.textContent=shownYear;yearRow.append(year);continue;}
   const button=document.createElement('button');button.type='button';button.textContent=delta<0?'←':'→';button.setAttribute('aria-label',t(delta<0?'Previous year':'Next year'));button.disabled=shownYear+delta<1||shownYear+delta>9999;
   button.addEventListener('click',()=>{shownYear+=delta;renderMonths();body.querySelector('.pw-picker-year button').focus({preventScroll:true})});yearRow.append(button);
  }
  const grid=document.createElement('div');grid.className='pw-picker-months';
  for(let month=1;month<=12;month++){
   const value=String(shownYear).padStart(4,'0')+'-'+String(month).padStart(2,'0');const button=document.createElement('button');button.type='button';
   const date=new Date(value+'-01T00:00:00Z');button.textContent=new Intl.DateTimeFormat(locale(),{month:'short',timeZone:'UTC'}).format(date);button.setAttribute('aria-pressed',String(active.value===value));
   button.disabled=Boolean((active.min&&value<active.min)||(active.max&&value>active.max));button.addEventListener('click',()=>select(value));grid.append(button);
  }
  body.append(yearRow,grid);
 }
 function render(){if(!active)return;heading.textContent=title(active);dialog.querySelector('.pw-picker-close').setAttribute('aria-label',t('Close'));active.tagName==='SELECT'?renderOptions():renderMonths();}
 function open(source){
  if(source.disabled)return;
  if(dialog.open)close();active=source;returnFocus=controls.get(source).trigger;shownYear=Number(source.value.slice(0,4))||new Date().getFullYear();
  const account=source.id==='profileSelect';
  dialog.classList.toggle('pw-account-menu',account);
  if(account){returnFocus=document.querySelector('.account-link');const rect=returnFocus.getBoundingClientRect();const width=Math.min(320,innerWidth-24);dialog.style.setProperty('--account-left',Math.max(12,Math.min(rect.right-width,innerWidth-width-12))+'px');dialog.style.setProperty('--account-top',Math.min(rect.bottom+8,innerHeight-180)+'px');}
  render();dialog.showModal();document.body.classList.add('pw-picker-open');returnFocus.setAttribute('aria-expanded','true');
  const focused=body.querySelector('[aria-selected="true"], [aria-pressed="true"]')||body.querySelector('button:not(:disabled)');
  focused?.focus({preventScroll:true});focused?.scrollIntoView({block:'nearest'});
 }
 dialog.addEventListener('keydown',e=>{
  if(active?.tagName!=='SELECT')return;
  const buttons=[...body.querySelectorAll('[role="option"]:not(:disabled)')];if(!buttons.length)return;
  let index=buttons.indexOf(document.activeElement);
  if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){
   e.preventDefault();index=e.key==='Home'?0:e.key==='End'?buttons.length-1:(index+(e.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length;buttons[index].focus();
  }else if(e.key.length===1&&!e.ctrlKey&&!e.altKey&&!e.metaKey&&e.key!==' '){
   typeahead+=e.key.toLocaleLowerCase();clearTimeout(typeTimer);typeTimer=setTimeout(()=>typeahead='',700);
   buttons.find(button=>button.textContent.trim().toLocaleLowerCase().startsWith(typeahead))?.focus();
  }
 });
 document.querySelectorAll('select,input[type="month"]').forEach(source=>{
  const wrapper=document.createElement('span');wrapper.className='pw-select';source.before(wrapper);wrapper.append(source);
  const trigger=document.createElement('button');trigger.type='button';trigger.className='pw-select-trigger';trigger.id=source.id+'Trigger';trigger.setAttribute('aria-haspopup','dialog');trigger.setAttribute('aria-controls',dialog.id);trigger.setAttribute('aria-expanded','false');
  const text=document.createElement('span');text.className='pw-select-value';text.dataset.userContent='';
  const arrow=document.createElement('span');arrow.className='pw-select-arrow';arrow.setAttribute('aria-hidden','true');arrow.textContent='⌄';trigger.append(text,arrow);wrapper.append(trigger);
  controls.set(source,{trigger,text});source.classList.add('pw-select-source');source.tabIndex=-1;source.setAttribute('aria-hidden','true');
  trigger.addEventListener('click',event=>{event.preventDefault();open(source)});
  trigger.addEventListener('keydown',event=>{if(['ArrowDown','ArrowUp'].includes(event.key)){event.preventDefault();open(source)}});
  source.addEventListener('change',()=>queueMicrotask(syncAll));
  [...source.labels].forEach(label=>label.addEventListener('click',event=>{if(!event.target.closest('button,input,select,a')){event.preventDefault();open(source)}}));
  new MutationObserver(()=>{sync(source);if(active===source&&dialog.open)render()}).observe(source,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['disabled','selected','label','value','aria-label']});
  sync(source);
 });
 document.addEventListener('click',()=>queueMicrotask(syncAll));
 document.addEventListener('reset',()=>queueMicrotask(syncAll));
 window.addEventListener('languagechange',()=>queueMicrotask(()=>{syncAll();if(dialog.open)render()}));
 // Month navigation updates .value programmatically; keep its display in sync.
 const summary=document.getElementById('monthSummary');if(summary)new MutationObserver(syncAll).observe(summary,{childList:true,characterData:true,subtree:true});
 document.querySelector('.account-link')?.addEventListener('click',()=>open(document.getElementById('profileSelect')));
 window.PacewisePicker={close,sync:syncAll};
})();
