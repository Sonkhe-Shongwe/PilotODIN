import React from 'react';
import {createRoot} from 'react-dom/client';
import {UnifiedShell} from './UnifiedShell';
import {isDesktop, startDesktopBackend} from './desktopBootstrap';
import {configureDevelopmentAPI,configureInterceptedFixtureAPI} from './api';
import {invoke} from '@tauri-apps/api/core';
import {listen} from '@tauri-apps/api/event';
import {NATIVE_CLOSE_EVENT,resolveNativeCloseRequest,createNativeCloseDelivery,startNativeClosePolling} from './nativeCloseConsent';
import type {NativeCloseRequest} from './nativeCloseConsent';
import './studio-fonts.css';
import './styles.css';
import './studio.css';
import './design-tokens.css';
import './finish-polish.css';

const root = createRoot(document.getElementById('root')!);

// Only the pre-workspace screen can approve a clean startup close. Once
// handoff starts, UnifiedShell owns the live draft-aware close listener.
let startupCloseStop:(()=>void)|undefined;
let startupClosing=false;
let initialising=false;
let handedOff=false;
const deliverStartupClose=createNativeCloseDelivery();
function nativeBootStage(stage:string){
 if(isDesktop())void invoke<void>('record_native_boot_stage',{stage}).catch(()=>{});
}
async function registerStartupClose(){
 if(startupCloseStop)return;
 const deliver=async(payload:unknown)=>{
  if(handedOff)return;
  await deliverStartupClose(payload,async()=>{
   startupClosing=true;
   try {
    await resolveNativeCloseRequest(payload,()=>false,()=>false,
     (token,approve)=>invoke<void>('resolve_native_close_request',{token,approve}));
   } catch {
    startupClosing=false;
    if(!handedOff)showStarting('Could not close the starting engine safely. Retry the window close, or try starting again.',true);
   }
  });
 };
 const unlisten=await listen<NativeCloseRequest>(NATIVE_CLOSE_EVENT,({payload})=>{void deliver(payload);});
 const stopPolling=startNativeClosePolling(()=>invoke<NativeCloseRequest|null>('pending_native_close'),deliver);
 startupCloseStop=()=>{stopPolling();unlisten();};
}

function showStarting(message: string, failed = false) {
  root.render(
    <div style={{minHeight:'100vh',display:'grid',placeItems:'center',padding:24,background:'#f7f9fd',color:'#202b40',fontFamily:'Inter,system-ui,sans-serif'}}>
      <section role="status" style={{maxWidth:540,width:'100%',padding:36,background:'white',border:'1px solid #e6e8f4',borderRadius:20,boxShadow:'0 12px 40px #1e28500c'}}>
        <div style={{fontSize:13,fontWeight:700,letterSpacing:2,color:'#7466ef',marginBottom:14}}>PILOTODIN STUDIO</div>
        <h1 style={{fontSize:26,margin:'0 0 10px'}}>{failed?'We could not start the engine':'Preparing your workspace'}</h1>
        <p style={{lineHeight:1.6,color:'#637089'}}>{message}</p>
        {failed && <button type="button" onClick={()=>void initialise()} style={{background:'#7466ef',color:'white',border:0,borderRadius:10,padding:'11px 20px',cursor:'pointer'}}>Try again</button>}
      </section>
    </div>);
}

async function initialise() {
  if(initialising||startupClosing||handedOff)return;
  initialising=true;
  if (isDesktop()) {
    showStarting('Starting the secure, local data science engine. Your datasets remain on this computer.');
    nativeBootStage('starting');
    try {
      await registerStartupClose();
      nativeBootStage('startup_close_ready');
      if(startupClosing){initialising=false;return;}
      await startDesktopBackend();
      nativeBootStage('engine_health_ready');
    }
    catch (error) {
      initialising=false;
      nativeBootStage('startup_failed');
      if(!startupClosing)showStarting(error instanceof Error ? error.message : 'An unexpected error occurred starting the desktop engine.', true);
      return;
    }
    // An approved clean-startup close must not race with mounting editable UI.
    if(startupClosing){initialising=false;return;}
    handedOff=true;
    startupCloseStop?.();
    startupCloseStop=undefined;
    nativeBootStage('workspace_handoff');
  }
  else {
    try {
      if(import.meta.env.DEV && import.meta.env.MODE==='intercepted-fixture' &&
         import.meta.env.VITE_PILOTODIN_AUTH_DEV===undefined &&
         import.meta.env.VITE_PILOTODIN_NATIVE_SMOKE===undefined){
        configureInterceptedFixtureAPI(window.location.origin);
      } else if(import.meta.env.DEV && import.meta.env.VITE_PILOTODIN_AUTH_DEV==='1'){
        configureDevelopmentAPI(window.location.origin);
      } else {
        throw new Error('Explicit API bootstrap required');
      }
    } catch {
      initialising=false;
      showStarting('Invalid isolated Live Dev connection. Restart both launcher consoles.',true);
      return;
    }
  }
  handedOff=true;
  initialising=false;
  root.render(<React.StrictMode><UnifiedShell/></React.StrictMode>);
}
void initialise();
