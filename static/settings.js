(function(){
 const $=id=>document.getElementById(id),connection=window.PacewiseConnection;
 function sourceStatus(text){$('serverStatus').textContent=text;}
 function refresh(){
  const app=connection.isNative();
  $('serverAddress').disabled=!app;
  $('serverAddress').placeholder=app&&!window.PacewiseNative.allowHttp?'https://api.example.com':'http://192.168.1.100:8000';
  $('serverAddress').value=app?connection.server():location.origin;
  $('saveServer').hidden=!app;
  $('serverHelp').textContent=app?'Use the computer’s Wi-Fi address. Keep FastAPI running on the same network.':'Web uses the same server as this page. No address setting is needed.';
  $('serverStatus').textContent=app&&!connection.server()?'Set your server address to load workouts.':'Not checked yet.';
 }
 async function testConnection(save){
  const buttons=[$('testServer'),$('saveServer')];buttons.forEach(b=>b.disabled=true);sourceStatus('Checking connection…');
  try{
   if(save){connection.save($('serverAddress').value);sourceStatus('Server address saved.');}
   await connection.check($('serverAddress').value);sourceStatus('Connected to Pacewise.');
  }catch(error){sourceStatus(error.message)}finally{buttons.forEach(b=>b.disabled=false)}
 }
 $('serverForm').addEventListener('submit',e=>{e.preventDefault();testConnection(true)});
 $('testServer').addEventListener('click',()=>testConnection(false));
 $('settingsLanguage').value=currentLanguage;
 $('settingsLanguage').addEventListener('change',e=>{languageSelect.value=e.target.value;setLanguage(e.target.value)});
 window.addEventListener('languagechange',()=>{$('settingsLanguage').value=currentLanguage});
 refresh();
 window.addEventListener('serverchange',()=>{$('serverAddress').value=connection.server()});
 window.addEventListener('offline',()=>{$('connectionBanner').hidden=false;$('connectionMessage').textContent='You are offline. Connect to Wi-Fi and try again.';});
 let focusedViewportHeight=window.visualViewport?.height||window.innerHeight;
 document.addEventListener('focusin',()=>{focusedViewportHeight=window.visualViewport?.height||window.innerHeight});
 document.addEventListener('focusout',()=>document.body.classList.remove('keyboard-open'));
 window.visualViewport?.addEventListener('resize',()=>{
  const editing=document.activeElement?.matches('input,textarea');
  const height=window.visualViewport.height;
  const keyboard=editing&&(focusedViewportHeight-height>120||window.innerHeight-height>150);
  document.body.classList.toggle('keyboard-open',Boolean(keyboard));
 });
})();
