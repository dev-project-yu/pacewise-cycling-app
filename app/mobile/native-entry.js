import { Capacitor, CapacitorHttp, SystemBars } from '@capacitor/core';
import { App } from '@capacitor/app';
import { SplashScreen } from '@capacitor/splash-screen';
import { developmentServer } from './build-config.json';
window.PacewiseNative={
 isNative:Capacitor.isNativePlatform(),
 allowHttp:ALLOW_DEVELOPMENT_HTTP,
 defaultServer:ALLOW_DEVELOPMENT_HTTP?developmentServer:'',
 request:options=>CapacitorHttp.request(options)
};
if(Capacitor.isNativePlatform()){
 document.documentElement.classList.add('native-app');
 App.addListener('backButton',()=>{
  if(window.PacewisePicker?.close())return;
  if(window.PacewiseWorkoutDialog?.close())return;
  const detail=document.getElementById('detailPanel');
  if(detail&&!detail.hidden){detail.hidden=true;return;}
  if(document.activeElement?.matches('input,select,textarea')){document.activeElement.blur();return;}
  if(location.hash&&location.hash!=='#dashboard'){location.hash='dashboard';return;}
  App.minimizeApp();
 });
 App.addListener('appStateChange',({isActive})=>{if(isActive)window.dispatchEvent(new Event('appresume'));});
 SystemBars.setStyle({style:'DARK'}).catch(()=>{});
 window.addEventListener('DOMContentLoaded',()=>SplashScreen.hide().catch(()=>{}),{once:true});
}
