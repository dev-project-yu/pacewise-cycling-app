// Source strings stay stable across language changes, including async UI updates.
const supportedLanguages = ['zh', 'en', 'ko'];
let currentLanguage = 'ko';
try {
 const saved = localStorage.getItem('pacewise.language');
 const browser = navigator.language.split('-')[0];
 currentLanguage = supportedLanguages.includes(saved) ? saved : supportedLanguages.includes(browser) ? browser : 'ko';
} catch { /* Storage may be unavailable in private or embedded browsers. */ }
const locale = () => ({zh:'zh-CN', en:'en-US', ko:'ko-KR'}[currentLanguage]);
const translationPatterns = Object.entries(translations).filter(([key])=>key.includes('{')).map(([key, values])=>{
 const fields = [];
 const source = key.split(/(\{\w+\})/).map(part=>{
  if (/^\{\w+\}$/.test(part)) { fields.push(part.slice(1,-1)); return part==='{date}' ? '(\\d{4}-\\d{2}-\\d{2})' : ['count','year','month','sessions','days','minutes','pace','delta','case','id'].includes(part.slice(1,-1)) ? '([\\d.−-]+)' : '(.+?)'; }
  return part.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
 }).join('');
 return {regex:new RegExp('^'+source+'$'), fields, values};
});
function t(text, depth=0) {
 text=String(text);
 if(depth>6)return text;
 if(translations[text])return translations[text][currentLanguage];
 for(const {regex,fields,values} of translationPatterns){
  const match=text.match(regex);
  if(match){const variables=Object.fromEntries(fields.map((field,i)=>[field,t(match[i+1],depth+1)]));return values[currentLanguage].replace(/\{(\w+)\}/g,(_,field)=>variables[field]);}
 }
 return text;
}
const translationSources = new WeakMap();
const attributeSources = new WeakMap();
function translateUI(){
 const walker=document.createTreeWalker(document.documentElement,NodeFilter.SHOW_TEXT);
 let node;
 while((node=walker.nextNode())){
  if(node.parentElement?.closest('script,style,[data-user-content],#languageSelect,#settingsLanguage'))continue;
  const value=node.nodeValue;
  let entry=translationSources.get(node);
  if(!entry||value!==entry.last)entry={source:value,last:value};
  const trimmed=entry.source.trim();
  const next=trimmed?entry.source.replace(trimmed,t(trimmed)):entry.source;
  entry.last=next;translationSources.set(node,entry);
  if(value!==next)node.nodeValue=next;
 }
 document.querySelectorAll('[placeholder],[aria-label]').forEach(el=>{
  if(el.closest('[data-user-content],#languageSelect,#settingsLanguage'))return;
  const sources=attributeSources.get(el)||{};
  for(const name of ['placeholder','aria-label']){
   if(!el.hasAttribute(name))continue;
   const value=el.getAttribute(name);let entry=sources[name];
   if(!entry||value!==entry.last)entry={source:value,last:value};
   const next=t(entry.source);entry.last=next;sources[name]=entry;
   if(value!==next)el.setAttribute(name,next);
  }
  attributeSources.set(el,sources);
 });
 document.documentElement.lang=currentLanguage==='zh'?'zh-CN':currentLanguage;
 const picker=document.getElementById('languageSelect');
 if(picker.getAttribute('aria-label')!==t('Language'))picker.setAttribute('aria-label',t('Language'));
}
const languageSelect=document.getElementById('languageSelect');
languageSelect.value=currentLanguage;
function setLanguage(language){
 if(!supportedLanguages.includes(language))return;
 currentLanguage=language;
 document.getElementById('languageSelect').value=language;
 try{localStorage.setItem('pacewise.language',language)}catch{}
 window.dispatchEvent(new Event('languagechange'));
 translateUI();
}
languageSelect.addEventListener('change',e=>setLanguage(e.target.value));
translateUI();
new MutationObserver(()=>translateUI()).observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['placeholder','aria-label']});
