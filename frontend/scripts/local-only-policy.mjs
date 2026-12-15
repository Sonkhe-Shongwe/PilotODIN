// Paired Live Dev only. Does not claim browser-process or OS isolation.
export const MODE_KEY='PILOTODIN_NETWORK_MODE';
export const CSP=[
  "default-src 'none'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self'",
  "connect-src 'self' ws://127.0.0.1:5173",
  "frame-src 'self'",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
  "frame-ancestors 'none'",
].join('; ');
export function pairedNetworkMode(env,trust){
  const mode=env[MODE_KEY];
  if(mode===undefined)return null;
  if(!['standard','local-only'].includes(mode)||env.PILOTODIN_SERVER_MODE!=='dev'||
     env.PILOTODIN_HOSTED_NATIVE_AUTH!==undefined||env.PILOTODIN_DESKTOP_SESSION||
     env.VITE_PILOTODIN_AUTH_DEV!=='1'||env.PILOTODIN_DEV_ORIGIN!=='http://127.0.0.1:5173'||
     env.PILOTODIN_DEV_PORT!=='8000'||!trust||trust.origin!=='http://127.0.0.1:5173'||
     trust.port!==5173||!/^[a-f0-9]{64}$/.test(env.PILOTODIN_DEV_CAPABILITY??'')||
     trust.capability!==env.PILOTODIN_DEV_CAPABILITY)
    throw new Error('Invalid paired Live Dev network mode');
  return mode;
}
export function networkModeHeaders(mode){
  return mode===null?{}:{
    'X-PilotODIN-Network-Mode':mode,
    ...(mode==='local-only'?{'Content-Security-Policy':CSP,'Cache-Control':'no-store'}:{})
  };
}
