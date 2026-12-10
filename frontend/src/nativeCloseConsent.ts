/** One-purpose native window close consent. No fields or project data cross IPC.
 * The Rust close interceptor creates a one-use ticket and blocks native close
 * before this handler runs. Browser reload keeps its separate beforeunload guard.
 */
export const NATIVE_CLOSE_EVENT='pilotodin:native-close-requested';
export type NativeCloseRequest={token:string};
export const NATIVE_CLOSE_MESSAGE=
 'You have unsaved changes in the workspace. Closing this window will discard those changes. Close PilotODIN?';

export async function resolveNativeCloseRequest(
 payload:unknown,
 hasUnsavedForm:()=>boolean,
 ask:(message:string,token:string)=>boolean|Promise<boolean>,
 resolve:(token:string,approve:boolean)=>Promise<void>
):Promise<void> {
 if(!payload||typeof payload!=='object'||!('token' in payload))return;
 const token=(payload as {token:unknown}).token;
 // UUID v4 simple form from Rust, not an unrestricted native close command.
 if(typeof token!=='string'||!(/^[a-f0-9]{32}$/i.test(token)))return;
 let approve=false;
 try {
  // Await native dialog IPC: a Promise is never implicit consent.
  // Only the literal boolean true can authorize a native discard.
  approve=!hasUnsavedForm()||(await ask(NATIVE_CLOSE_MESSAGE,token))===true;
 }catch {
  // Faults in the dirty check or dialog must NEVER authorize discard.
  approve=false;
 }
 await resolve(token,approve);
}

/** Retry delivery of an outstanding native ticket without overlapping consent.
 * A completed attempt may be retried: Rust alone decides whether its token
 * is still current. No automatic approval or token generation happens here.
 */
export function createNativeCloseDelivery() {
 const active=new Set<string>();
 return async function deliver(payload:unknown,run:()=>Promise<void>):Promise<void>{
  if(!payload||typeof payload!=='object'||!('token' in payload))return;
  const token=(payload as {token:unknown}).token;
  if(typeof token!=='string'||!(/^[a-f0-9]{32}$/i.test(token))||active.has(token))return;
  active.add(token);
  try{await run();}finally{active.delete(token);}
 };
}

/** Poll only the native host's existing one-use ticket. No new ticket or
 * approval is manufactured by this fallback. One read/delivery at a time;
 * disposal also rejects a late read from a previous React effect. */
export function startNativeClosePolling(
 read:()=>Promise<unknown>,deliver:(payload:unknown)=>Promise<void>,delayMs=1250
):()=>void {
 let stopped=false;
 let timer:ReturnType<typeof setTimeout>|undefined;
 const tick=async()=>{
  if(stopped)return;
  try {
   const payload=await read();
   if(!stopped&&payload)await deliver(payload);
  }catch {/* Event delivery remains available; failed reads never approve. */}
  finally {if(!stopped)timer=setTimeout(()=>void tick(),delayMs);}
 };
 void tick();
 return ()=>{stopped=true;if(timer!==undefined)clearTimeout(timer);};
}
