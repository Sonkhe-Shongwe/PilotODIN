import {prepareHostedHttp,hostedBrowserEnvironment} from './hosted-http-config.ts';
import {pairedNetworkMode,networkModeHeaders} from './local-only-policy.mjs';
import assert from 'node:assert/strict';
const cap='a'.repeat(64);
// Pure config function inputs only: never launch any server or impersonate a CI job.
Object.assign(process.env,{CI:'true',GITHUB_ACTIONS:'true',P1_REAL_HTTP_E2E:'1',GITHUB_RUN_ID:'1',RUNNER_TEMP:'/synthetic-config-only',PILOTODIN_HOME:'/synthetic-config-only/pilotodin-p1-real-http-1',PILOTODIN_DEV_CAPABILITY:cap});
prepareHostedHttp();
const base=Object.fromEntries(Object.entries(process.env).filter(([k])=>k.startsWith('PILOTODIN_')||k==='VITE_PILOTODIN_AUTH_DEV'));
const dev={...base,PILOTODIN_SERVER_MODE:'dev',PILOTODIN_DEV_ORIGIN:'http://127.0.0.1:5173'};
const cases=[['hosted default',base,'standard',null],['hosted explicit local-only',{...base,PILOTODIN_NETWORK_MODE:'local-only'},'REFUSED','REFUSED'],['hosted explicit standard',{...base,PILOTODIN_NETWORK_MODE:'standard'},'REFUSED','REFUSED'],['paired dev local-only',{...dev,PILOTODIN_NETWORK_MODE:'local-only'},'local-only','local-only'],['paired dev standard',{...dev,PILOTODIN_NETWORK_MODE:'standard'},'standard','standard'],['dev mode wrong origin',{...dev,PILOTODIN_NETWORK_MODE:'local-only',PILOTODIN_DEV_ORIGIN:'http://127.0.0.1:5178'},'REFUSED','REFUSED'],['hosted mode correct origin',{...dev,PILOTODIN_NETWORK_MODE:'local-only',PILOTODIN_SERVER_MODE:'hosted-fixture'},'REFUSED','REFUSED']];
const results=[];
for(const [name,env,py,wanted] of cases){const trust={origin:env.PILOTODIN_DEV_ORIGIN,port:Number(env.PILOTODIN_DEV_ORIGIN.slice(-4)),capability:cap};let actual;try{actual=pairedNetworkMode(env,trust)}catch(e){assert.match(e.message,/Invalid paired Live Dev network mode/);actual='REFUSED'}assert.equal(actual,wanted,name);results.push({name,env,expected_backend:py,frontend:actual});}
assert.equal(networkModeHeaders(null)['Content-Security-Policy'],undefined);assert.equal(networkModeHeaders('standard')['Content-Security-Policy'],undefined);assert.match(networkModeHeaders('local-only')['Content-Security-Policy'],/connect-src 'self' ws:\/\/127\.0\.0\.1:5173/);assert.equal(hostedBrowserEnvironment(process.env).PILOTODIN_DEV_CAPABILITY,undefined);
// Only synthetic input values are written, no ambient env.
console.log(JSON.stringify(results));
