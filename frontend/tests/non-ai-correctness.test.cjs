const{test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');const read=(n)=>fs.readFileSync(path.join(__dirname,'../src',n),'utf8');
test('Model selection requires held-out evaluation first',()=>{const a=read('App.tsx');const s=a.slice(a.indexOf('async function chooseModel'),a.indexOf('async function runPrediction'));assert.match(s,/go\('evaluate'\)/);assert.doesNotMatch(s,/go\('predict'\)/)});
test('Manually excluded fields remain excluded when high-risk suggestions are applied',()=>{
 const app=read('App.tsx');
 // Preserve existing user exclusions, merge backend flags, then append only
 // frontend high-risk hints that are actual features. Never replace the list.
 assert.match(app,/const proposed=\[\s*\.\.\.prep\.high_risk_features,\s*\.\.\.featureHints\.filter\(f=>f\.risk==='high'\)\.map\(f=>f\.column\)\s*\.filter\(column=>prep\.available_features\.includes\(column\)\),?\s*\]/);
 assert.match(app,/const additions=proposed\.filter\(column=>!excluded\.includes\(column\)\)/);
 assert.match(app,/setExcluded\(current=>\[\.\.\.new Set\(\[\.\.\.current,\.\.\.additions\]\)\]\)/);
});
test('Verified ties and numeric chart axis',()=>{const s=read('InvestigationCanvas.tsx');assert.match(s,/tiedLeaders\.length>1/);assert.match(s,/Equal medians do not establish equal distributions/);assert.match(s,/on a numeric axis/);assert.doesNotMatch(s,/<span>100%<\/span><span>75%<\/span>/)});
test('automatic Investigation restore preserves an explicitly opened draft',()=>{
 const source=read('InvestigationCanvas.tsx');
 assert.match(source,/const restoreRevision=selectionRevision\.current/);
 assert.match(source,/if\(current&&selectionRevision\.current===restoreRevision\)setInvestigation\(loaded\)/);
 assert.match(source,/function startNewInvestigation\(\)\{\s*selectionRevision\.current\+=1;\s*setInvestigation\(null\)/);
 assert.match(source,/onClick=\{startNewInvestigation\}/);
});
