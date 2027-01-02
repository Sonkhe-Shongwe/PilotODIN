const {test}=require('node:test');
const assert=require('node:assert/strict');
const {readFileSync}=require('node:fs');
const {join}=require('node:path');
const ts=require('typescript');

const source=readFileSync(join(__dirname,'../src/navigationMotion.ts'),'utf8');
const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS}});
function harness(){
 const events=[];
 const location={hash:'#/studio/prepare'};
 const window={dispatchEvent:event=>events.push([event.type,location.hash])};
 const exports={};
 const requireMock=id=>id==='react-dom'?{flushSync:fn=>fn()}:require(id);
 new Function('exports','require','window','location','Event',compiled.outputText)(exports,requireMock,window,location,Event);
 return {navigate:exports.navigateHashSmoothly,events,location};
}

test('the route, approved callback and observer update in one synchronous commit',()=>{
 const h=harness();
 h.navigate('#/studio/model',()=>h.events.push(['callback',h.location.hash]));
 assert.equal(h.location.hash,'#/studio/model');
 assert.deepEqual(h.events,[['callback','#/studio/model'],['pilotodin:route-commit','#/studio/model']]);
});

test('same-route actions still run without a duplicate route notification',()=>{
 const h=harness();
 h.navigate('#/studio/prepare',()=>h.events.push('callback'));
 assert.deepEqual(h.events,['callback']);
});

test('rapid route changes leave the newest destination selected',()=>{
 const h=harness();
 h.navigate('#/studio/model');
 h.navigate('#/studio/evaluate');
 assert.equal(h.location.hash,'#/studio/evaluate');
 assert.deepEqual(h.events,[['pilotodin:route-commit','#/studio/model'],['pilotodin:route-commit','#/studio/evaluate']]);
});
