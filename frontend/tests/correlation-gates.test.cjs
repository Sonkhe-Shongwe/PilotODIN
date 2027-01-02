const{test}=require('node:test');const assert=require('node:assert/strict');const fs=require('node:fs');const path=require('node:path');const s=fs.readFileSync(path.join(__dirname,'../src/ExploreWorkspace.tsx'),'utf8');
test('Correlation cells open and focus the configured scatter comparison',()=>{
 assert.match(s,/Correlation heatmap/);
 assert.match(s,/onClick=\{\(\)=>\{setX\(column\);setY\(row\);setKind\('scatter'\);revealChart\(\)\}\}/);
 assert.match(s,/chartRef\.current\?\.focus/);
 assert.match(s,/correlationTone/);
});
