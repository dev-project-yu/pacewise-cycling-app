const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const dictionary=vm.runInNewContext(fs.readFileSync('static/translations.js','utf8')+';translations');
const source=fs.readFileSync('static/report.js','utf8'),backend=fs.readFileSync('app/personal_report.py','utf8');
test('All report messages and static module labels reuse complete existing translations',()=>{
 const keys=[...backend.matchAll(/message\('([^']*)'/g),...source.matchAll(/\b(?:note|tr|t|labelled)\('([^']*)'/g)].map(m=>m[1]);
 keys.push('My cycling baseline','Recent performance changes','Heart rate and speed','Recent training volume','Findings and next-session guidance','Duration','Distance','Speed','Heart rate','Current report','Historical replay report','Next-session reference at the historical cutoff','Your next session');
 for(const key of keys){assert.ok(dictionary[key],key);for(const lang of ['zh','en','ko']){assert.ok(dictionary[key][lang],lang+': '+key);const expected=[...key.matchAll(/\{(\w+)\}/g)].map(m=>m[1]).sort();const actual=[...dictionary[key][lang].matchAll(/\{(\w+)\}/g)].map(m=>m[1]).sort();assert.deepEqual(actual,expected,key+' '+lang);}}
});
test('Report message formatting preserves nulls, numeric zero, integers and one decimal',()=>{
 const context={window:{addEventListener(){}},t:key=>key,formatMetric:v=>v==null?'—':String(Number(Number(v).toFixed(1)))};
 vm.runInNewContext(source,context);
 assert.equal(context.window.PacewiseReport.text({key:'{a} {b} {c} {d}',params:{a:0,b:30,c:1.26,d:null}}),'0 30 1.3 —');
});
