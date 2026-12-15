import { test } from 'node:test';
import assert from 'node:assert/strict';
import { planNativeResume } from './rapid_recovery.mjs';

const stages=['frontend','engine','runtime','resources','kit','qa'];
const fp=x=>x.repeat(64);
function fixture(mode='HOT'){
 const current=Object.fromEntries(stages.map((k,i)=>[k,fp(String(i+1))]));
 const previous={...current};
 const retained=Object.fromEntries(stages.slice(0,-1).map(k=>[k,{
   fingerprint:current[k],producerRun:mode==='WARM'?'old':'new',manifestSha256:fp('a'),bytes:10,
   integrityVerified:true,provenanceVerified:true,rightsVerified:true,settlementVerified:true,
   sameJobVerified:true,storageAdmitted:true,sharingAdmitted:true,capacityVerified:true,exactKeyVerified:true
 }]));
 return {mode,run:'new',settlement:'OBSERVED_SETTLED',current,previous,retained};
}
const cases=[
 ['QA-only correction retains all compatible build stages',()=>{const x=fixture();x.current.qa=fp('b');const p=planNativeResume(x);assert.equal(p.earliest,'qa');for(const k of stages.slice(0,-1))assert.equal(p.stages[k].action,'REUSE');assert.equal(p.stages.qa.action,'VERIFY');}],
 ['frontend change rebuilds frontend and dependent kit only',()=>{const x=fixture();x.current.frontend=fp('b');const p=planNativeResume(x);assert.equal(p.earliest,'frontend');assert.equal(p.stages.frontend.action,'BUILD');assert.equal(p.stages.kit.action,'BUILD');for(const k of ['engine','runtime','resources'])assert.equal(p.stages[k].action,'REUSE');}],
 ['engine change invalidates kit and QA',()=>{const x=fixture();x.current.engine=fp('b');const p=planNativeResume(x);assert.equal(p.stages.engine.action,'BUILD');assert.equal(p.stages.kit.action,'BUILD');assert.equal(p.stages.qa.invalidated,true);assert.equal(p.stages.frontend.action,'REUSE');}],
 ['runtime and resources changes invalidate kit',()=>{for(const k of ['runtime','resources']){const x=fixture();x.current[k]=fp('b');const p=planNativeResume(x);assert.equal(p.stages[k].action,'BUILD');assert.equal(p.stages.kit.action,'BUILD');}}],
 ['runtime change invalidates resource stage even with unchanged resource fingerprint',()=>{for(const mode of ['HOT','WARM']){const x=fixture(mode);x.current.runtime=fp('b');const p=planNativeResume(x);assert.equal(p.stages.resources.action,'BUILD');assert.equal(p.stages.resources.invalidated,true);assert.equal(p.stages.resources.reason,'DEPENDENCY_INVALIDATED');assert.equal(p.stages.kit.action,'BUILD');assert.equal(p.stages.qa.action,'VERIFY');}}],
 ['unadmitted runtime output prevents retained resources',()=>{for(const mode of ['HOT','WARM']){const x=fixture(mode);delete x.retained.runtime;const p=planNativeResume(x);assert.equal(p.stages.resources.action,'BUILD');assert.equal(p.stages.resources.reason,'DEPENDENCY_OUTPUT_NOT_RETAINED');assert.equal(p.stages.kit.action,'BUILD');}}],
 ['unknown settlement blocks HOT and WARM',()=>{for(const mode of ['HOT','WARM']){const x=fixture(mode);x.settlement='UNKNOWN';const p=planNativeResume(x);for(const k of stages)assert.equal(p.stages[k].action,'BLOCKED');}}],
 ['fresh cold build does not claim previous outputs',()=>{const x=fixture('COLD');x.settlement='UNKNOWN';const p=planNativeResume(x);for(const k of stages.slice(0,-1))assert.equal(p.stages[k].action,'BUILD');assert.equal(p.stages.qa.action,'VERIFY');assert.equal(p.executionAuthorized,false);}],
 ['WARM restore requires separate run and every admission fact',()=>{const x=fixture('WARM');let p=planNativeResume(x);assert.equal(p.stages.kit.action,'RESTORE');assert.equal(p.restoreBytes,50);for(const key of ['storageAdmitted','sharingAdmitted','capacityVerified','exactKeyVerified','rightsVerified','integrityVerified','provenanceVerified','settlementVerified']){const y=fixture('WARM');y.retained.engine[key]=false;p=planNativeResume(y);assert.equal(p.stages.engine.action,'BUILD');assert.equal(p.stages.kit.action,'BUILD');}}],
 ['missing retained dependency prevents kit reuse',()=>{const x=fixture();delete x.retained.engine;const p=planNativeResume(x);assert.equal(p.stages.engine.action,'BUILD');assert.equal(p.stages.kit.reason,'DEPENDENCY_OUTPUT_NOT_RETAINED');}],
 ['same run cannot be WARM producer',()=>{const x=fixture('WARM');x.retained.engine.producerRun='new';assert.equal(planNativeResume(x).stages.engine.action,'BUILD');}],
 ['different run cannot be HOT producer',()=>{const x=fixture();x.retained.engine.producerRun='old';assert.equal(planNativeResume(x).stages.engine.action,'BUILD');}],
 ['manifest and fingerprint drift refuse reuse',()=>{for(const key of ['manifestSha256','fingerprint']){const x=fixture();x.retained.engine[key]='bad';assert.equal(planNativeResume(x).stages.engine.action,'BUILD');}}],
 ['no retained artifacts forces build',()=>{const x=fixture();x.retained={};const p=planNativeResume(x);for(const k of stages.slice(0,-1))assert.equal(p.stages[k].action,'BUILD');}],
 ['aggregate restore budget refusal',()=>{const x=fixture('WARM');for(const k of stages.slice(0,-1))x.retained[k].bytes=2*1024**3;assert.throws(()=>planNativeResume(x),/NATIVE_RESUME_AGGREGATE_BOUND/);}],
 ['incomplete or unknown fingerprint scope refused',()=>{const x=fixture();delete x.current.engine;assert.throws(()=>planNativeResume(x),/NATIVE_RESUME_FINGERPRINT/);const y=fixture();y.previous.extra=fp('a');assert.throws(()=>planNativeResume(y),/NATIVE_RESUME_INPUT/);}],
 ['QA always fresh and plan never grants execution or credit',()=>{const x=fixture();x.retained.qa={};const p=planNativeResume(x);assert.equal(p.stages.qa.action,'VERIFY');assert.equal(p.executionAuthorized,false);assert.equal(p.formalCredit,0);}]
];
for(const [name,fn] of cases)test(name,fn);
