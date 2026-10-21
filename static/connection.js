/* Shared transport. Web uses its origin; the installed app uses the saved server. */
(function (root) {
 const STORAGE_KEY='pacewise.server';
 const TIMEOUT_MS=10000;
 const native=()=>Boolean(root.PacewiseNative?.isNative);
 const read=()=>{try{return root.localStorage.getItem(STORAGE_KEY)||''}catch{return ''}};
 class ConnectionError extends Error {
  constructor(message,status=0){super(message);this.name='ConnectionError';this.status=status;}
 }
 function normalizeServer(value,{allowHttp=false}={}){
  let url;try{url=new URL(String(value).trim())}catch{throw new ConnectionError('Enter a valid server URL, such as http://192.168.1.100:8000.');}
  if(!['http:','https:'].includes(url.protocol)||url.username||url.password||url.search||url.hash)throw new ConnectionError('Enter a valid server URL, such as http://192.168.1.100:8000.');
  if(['localhost','127.0.0.1','[::1]','0.0.0.0'].includes(url.hostname)||/^127\./.test(url.hostname))throw new ConnectionError('Use your computer’s Wi-Fi IP address, not localhost.');
  if(url.protocol==='http:'&&!allowHttp)throw new ConnectionError('This release requires an HTTPS server.');
  return url.href.replace(/\/+$/,'');
 }
 function server(){return native()?(read()||root.PacewiseNative.defaultServer||''):'';}
 function save(value){
  if(!native())return '';
  const normalized=normalizeServer(value,{allowHttp:root.PacewiseNative.allowHttp});
  try{root.localStorage.setItem(STORAGE_KEY,normalized)}catch{throw new ConnectionError('Could not save settings on this device.');}
  root.dispatchEvent(new Event('serverchange'));return normalized;
 }
 async function request(path,options={}){
  const base=options.serverOverride??server();
  if(native()&&!base)throw new ConnectionError('Set your server address to load workouts.');
  if(native())normalizeServer(base,{allowHttp:root.PacewiseNative.allowHttp});
  const url=base+path;
  let timer;const controller=new AbortController();
  try{
   const transport=async()=>{
    if(native()){
     const response=await root.PacewiseNative.request({url,method:options.method||'GET',headers:options.headers||{},data:options.body?JSON.parse(options.body):undefined,connectTimeout:TIMEOUT_MS,readTimeout:TIMEOUT_MS,responseType:'json'});
     if(response.status<200||response.status>=300)throw new ConnectionError(typeof response.data?.detail==='string'?response.data.detail:'Request failed',response.status);
     return response.data;
    }
    const response=await root.fetch(url,{...options,signal:controller.signal});
    let payload;try{payload=await response.json()}catch{throw new ConnectionError('The server returned an invalid response.');}
    if(!response.ok)throw new ConnectionError(typeof payload.detail==='string'?payload.detail:'Please check your input.',response.status);
    return payload;
   };
   return await Promise.race([transport(),new Promise((_,reject)=>{timer=setTimeout(()=>{controller.abort();reject(new ConnectionError('Connection timed out. Check the address and Wi-Fi.'));},TIMEOUT_MS)})]);
  }catch(error){
   if(error instanceof ConnectionError)throw error;
   throw new ConnectionError(root.navigator?.onLine===false?'You are offline. Connect to Wi-Fi and try again.':'Cannot reach the server. Check the address, Wi-Fi, and that FastAPI is running.');
  }finally{clearTimeout(timer)}
 }
 async function check(value){
  const base=native()?normalizeServer(value,{allowHttp:root.PacewiseNative.allowHttp}):'';
  const payload=await request('/api/health',{serverOverride:base});
  if(payload?.status!=='ok')throw new ConnectionError('The server returned an invalid response.');
  return payload;
 }
 root.PacewiseConnection={request,check,save,server,isNative:native,normalizeServer,ConnectionError};
 if(typeof module!=='undefined')module.exports=root.PacewiseConnection;
})(typeof window==='undefined'?globalThis:window);
