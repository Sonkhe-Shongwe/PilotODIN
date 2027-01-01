'use strict';
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const Module=require('node:module');
const ts=require('../node_modules/typescript');
const src=path.join(__dirname,'../src');
const read=name=>fs.readFileSync(path.join(src,name),'utf8');
const compiled=ts.transpileModule(read('shellClockFormat.ts'),{
 reportDiagnostics:true,compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}
});
assert.equal(compiled.diagnostics?.filter(x=>x.category===ts.DiagnosticCategory.Error).length||0,0);
const m=new Module(path.join(src,'shellClockFormat.ts'));
m.filename=path.join(src,'shellClockFormat.ts');
m.paths=Module._nodeModulePaths(src);
m._compile(compiled.outputText,m.filename);
const {formatShellClock,msUntilNextClockMinute}=m.exports;

test('clock always displays South African time with a stable 24-hour readout',()=>{
 const d=new Date('2026-11-10T21:34:59.000Z');
 const clock=formatShellClock(d,'en-GB');
 assert.equal(clock.time,'23:34');
 assert.equal(clock.date,'TUE · 10 NOV 2026');
 assert.match(clock.fullDescription,/2026/);
 assert.match(clock.fullDescription,/23:34/);
 assert.match(clock.fullDescription,/South Africa Standard Time/i);
});
test('clock rolls over at midnight in South Africa',()=>{
 assert.equal(formatShellClock(new Date('2026-11-10T21:59:59.999Z')).time,'23:59');
 const clock=formatShellClock(new Date('2026-11-10T22:00:00.000Z'));
 assert.equal(clock.time,'00:00');
 assert.equal(clock.date,'WED · 11 NOV 2026');
});
test('minute-boundary rescheduling accounts for drift after wake',()=>{
 assert.equal(msUntilNextClockMinute(0),60035);
 assert.equal(msUntilNextClockMinute(59999),36);
 assert.equal(msUntilNextClockMinute(60999),59036);
 assert.ok(msUntilNextClockMinute(179999)<100);
});
test('clock is a single persistent shell element before project controls',()=>{
 const shell=read('UnifiedShell.tsx');
 const clock=read('ShellClock.tsx');
 const css=read('identity.css');
 assert.match(shell,/import \{ShellClock\} from '\.\/ShellClock'/);
 assert.equal((shell.match(/<ShellClock\s*\/>/g)||[]).length,1);
 const header=shell.split('<header className="po-shell-title">')[1].split('</header>')[0];
 assert.ok(header.indexOf('<ShellClock/>')>header.indexOf('po-shell-brand'));
 assert.ok(header.indexOf('<ShellClock/>')<header.indexOf('po-project-switcher'));
 assert.match(clock,/dateTime=\{now\.toISOString\(\)\}/);
 assert.match(clock,/aria-label=\{display\.fullDescription\}/);
 assert.doesNotMatch(clock,/aria-live=|setInterval|fetch\(|localStorage|post\(/);
 assert.match(clock,/visibilitychange/);
 assert.match(clock,/window\.addEventListener\('focus',refresh\)/);
 assert.match(clock,/window\.removeEventListener\('focus',refresh\)/);
 assert.match(clock,/<small>SAST<\/small>/);
 assert.match(css,/font-variant-numeric:\s*tabular-nums/);
 assert.doesNotMatch(css,/\.po-shell-clock[^{}]*\{[^}]*display:\s*none/);
 assert.doesNotMatch(css,/backdrop-filter/);
});
