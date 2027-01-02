import test from 'node:test';
import assert from 'node:assert/strict';
import {pairedNetworkMode,networkModeHeaders,CSP} from '../scripts/local-only-policy.mjs';
const env={PILOTODIN_SERVER_MODE:'dev',PILOTODIN_DEV_ORIGIN:'http://127.0.0.1:5173',PILOTODIN_DEV_PORT:'8000',PILOTODIN_DEV_CAPABILITY:'a'.repeat(64),VITE_PILOTODIN_AUTH_DEV:'1'};
const trust={origin:env.PILOTODIN_DEV_ORIGIN,port:5173,capability:env.PILOTODIN_DEV_CAPABILITY};
test('legacy composition unchanged',()=>assert.deepEqual(networkModeHeaders(pairedNetworkMode({},null)),{}));
test('standard has mode witness but no CSP',()=>assert.deepEqual(networkModeHeaders(pairedNetworkMode({...env,PILOTODIN_NETWORK_MODE:'standard'},trust)),{'X-PilotODIN-Network-Mode':'standard'}));
test('restricted CSP uses exact admitted connection and denies defaults',()=>{
  const h=networkModeHeaders(pairedNetworkMode({...env,PILOTODIN_NETWORK_MODE:'local-only'},trust));
  assert.equal(h['Content-Security-Policy'],CSP);
  assert.match(CSP,/default-src 'none'/);
  assert.match(CSP,/connect-src 'self' ws:\/\/127\.0\.0\.1:5173/);
  assert.match(CSP,/form-action 'none'/);
  assert.match(CSP,/frame-ancestors 'none'/);
  assert.doesNotMatch(CSP,/unsafe-eval|https?:\/\/|\*/);
});
for(const [label,override,badTrust] of [
  ['invalid mode',{PILOTODIN_NETWORK_MODE:'invalid'},trust],
  ['hosted',{PILOTODIN_SERVER_MODE:'hosted-fixture'},trust],
  ['missing capability',{PILOTODIN_DEV_CAPABILITY:''},trust],
  ['missing trust',{},null],
  ['wrong port',{}, {...trust,port:5174}],
  ['wrong capability',{}, {...trust,capability:'b'.repeat(64)}],
])test(label,()=>assert.throws(()=>pairedNetworkMode({...env,PILOTODIN_NETWORK_MODE:'local-only',...override},badTrust),/Invalid paired/));
