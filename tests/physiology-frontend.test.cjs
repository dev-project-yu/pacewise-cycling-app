const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const dictionary=vm.runInNewContext(fs.readFileSync('static/translations.js','utf8')+';translations');
test('Physiology UI and recommendation messages have all three translations',()=>{
 const js=fs.readFileSync('static/physiology.js','utf8'),py=fs.readFileSync('app/physiology.py','utf8');
 const keys=[...js.matchAll(/\blabel\('([^']+)'/g)].map(x=>x[1]);
 const block=js.slice(js.indexOf('reason={'),js.indexOf('let current'));
 keys.push(...[...block.matchAll(/:'([^']+)'/g)].map(x=>x[1]));
 const messages=py.slice(py.indexOf('messages={'),py.indexOf("return {'reason':reason"));
 keys.push(...[...messages.matchAll(/:\s*'([^']+)'/g)].map(x=>x[1]));
 for(const key of keys)for(const lang of ['en','zh','ko'])assert.ok(dictionary[key]?.[lang],key+' '+lang);
});
