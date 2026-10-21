const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
function setup({native=false,allowHttp=true,defaultServer='',fetchImpl,requestImpl,online=true,instantTimeout=false}={}){
 const data=new Map(),events=[];
 const root={localStorage:{getItem:key=>data.get(key),setItem:(key,value)=>data.set(key,value)},fetch:fetchImpl||(async()=>({ok:true,json:async()=>({status:'ok'})})),navigator:{onLine:online},dispatchEvent:event=>events.push(event.type)};
 if(native)root.PacewiseNative={isNative:true,allowHttp,defaultServer,request:requestImpl||(async()=>({status:200,data:{status:'ok'}}))};
 const context=vm.createContext({window:root,URL,AbortController,Event,module:{exports:{}},setTimeout:instantTimeout?(fn)=>setTimeout(fn,0):setTimeout,clearTimeout});
 vm.runInContext(fs.readFileSync('static/connection.js','utf8'),context);
 return {api:root.PacewiseConnection,root,data,events};
}
test('Web ignores a persisted app address and uses same-origin API',async()=>{
 let target;const {api,data}=setup({fetchImpl:async url=>{target=url;return {ok:true,json:async()=>({status:'ok'})}}});
 data.set('pacewise.server','http://192.168.1.100:8000');await api.request('/api/health');assert.equal(target,'/api/health');
});
test('Android normalizes, persists, and uses the configured LAN address',async()=>{
 let options;const {api,data,events}=setup({native:true,requestImpl:async value=>{options=value;return {status:200,data:{id:3}}}});
 api.save(' http://192.168.1.100:8000/ ');await api.request('/api/workouts',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"minutes":30}'});
 assert.equal(options.url,'http://192.168.1.100:8000/api/workouts');assert.equal(options.data.minutes,30);assert.equal(data.get('pacewise.server'),'http://192.168.1.100:8000');assert.deepEqual(events,['serverchange']);
});
test('Android never falls back to localhost before setup',async()=>{
 const {api}=setup({native:true});await assert.rejects(api.request('/api/workouts'),/Set your server/);
 for(const host of ['localhost','127.0.0.1','127.5.3.2','[::1]','0.0.0.0'])assert.throws(()=>api.save(`http://${host}:8000`),/Wi-Fi IP/);
});
test('Release accepts HTTPS and rejects development HTTP',()=>{
 const {api}=setup({native:true,allowHttp:false});assert.throws(()=>api.save('http://192.168.1.100:8000'),/HTTPS/);assert.equal(api.save('https://pacewise.example/api-root/'),'https://pacewise.example/api-root');
});
test('Rejects credentials, fragments, queries, and non-HTTP protocols',()=>{
 const {api}=setup({native:true});for(const value of ['https://user:password@example.com','https://example.com/#hash','https://example.com/?q=1','file:///tmp','bad address'])assert.throws(()=>api.save(value),/valid server/);
});
test('Timeout and offline errors are actionable and do not hang',async()=>{
 const {api}=setup({instantTimeout:true,fetchImpl:()=>new Promise(()=>{})});await assert.rejects(api.request('/api/health'),/timed out/);
 const offline=setup({online:false,fetchImpl:async()=>{throw Error('network')}});await assert.rejects(offline.api.request('/api/health'),/offline/);
});
test('Native failure and health mismatch are handled',async()=>{
 const {api}=setup({native:true,requestImpl:async()=>{throw Error('native failure')}});api.save('http://192.168.1.100:8000');await assert.rejects(api.check(api.server()),/Cannot reach/);
 const bad=setup({fetchImpl:async()=>({ok:true,json:async()=>({status:'unexpected'})})});await assert.rejects(bad.api.check(),/invalid response/);
});
test('Every new mobile string has all three translations',()=>{
 const context=vm.createContext({});vm.runInContext(fs.readFileSync('static/translations.js','utf8')+';globalThis.catalog=translations;',context);
 const extra=fs.readFileSync('static/connection.js','utf8').match(/(?:ConnectionError)\('([^']+)'/g)||[];
 for(const expression of extra){const source=expression.match(/\('([^']+)'/)[1];for(const lang of ['en','zh','ko'])assert.ok(context.catalog[source]?.[lang],source+' '+lang);}
 for(const source of ['Home','Records','Analysis','Settings','Server connection','Connected to Pacewise.','Checking connection…','Server address saved.','Not checked yet.'])for(const lang of ['en','zh','ko'])assert.ok(context.catalog[source]?.[lang]);
});
test('Release manifest blocks cleartext; debug overlay permits LAN HTTP',()=>{
 assert.match(fs.readFileSync('android/app/src/main/res/xml/network_security_config.xml','utf8'),/cleartextTrafficPermitted="false"/);
 assert.match(fs.readFileSync('android/app/src/debug/res/xml/network_security_config.xml','utf8'),/cleartextTrafficPermitted="true"/);
 assert.match(fs.readFileSync('android/app/src/main/AndroidManifest.xml','utf8'),/usesCleartextTraffic="false"/);
});
test('Compatible uuid override still supports Capacitor CLI’s xcode helper',()=>{
 const xcode=require('xcode');const project=xcode.project('/tmp/unused.pbxproj');project.hash={project:{objects:{}}};assert.equal(project.generateUuid().length,24);
});

test('Fresh debug install uses bundled server; a saved preference takes priority',async()=>{
 const address=JSON.parse(fs.readFileSync('mobile/build-config.json','utf8')).developmentServer;
 let target;const {api}=setup({native:true,defaultServer:address,requestImpl:async options=>{target=options.url;return {status:200,data:{status:'ok'}}}});
 assert.equal(api.server(),'http://192.168.219.100:8000');
 await api.request('/api/health');assert.equal(target,address+'/api/health');
 api.save('http://192.168.1.100:8000');assert.equal(api.server(),'http://192.168.1.100:8000');
 const web=setup({defaultServer:address});assert.equal(web.api.server(),'');
});
