'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const apiSrc = fs.readFileSync(path.join(__dirname, '..', 'src', 'api.ts'), 'utf8');
const mwSrc = fs.readFileSync(path.join(__dirname, '..', 'src', 'MasterWorkspace.tsx'), 'utf8');

test('P7.3 api.ts exposes typed explainMasterGate helper', () => {
  assert.match(apiSrc, /export type MasterGateExplanation\s*=/);
  assert.match(apiSrc, /export function explainMasterGate\(runId: string\): Promise<MasterGateExplanation>/);
  assert.match(apiSrc, /\/master\/runs\/\$\{encodeURIComponent\(runId\)\}\/explain-gate/);
});

test('P7.3 MasterWorkspace renders explicit on-click Explain this gate button with zero auto-burn', () => {
  assert.match(mwSrc, /Explain this gate/);
  assert.match(mwSrc, /mw-gate-explain/);
  assert.match(mwSrc, /onClick=\{\(\) => void handleExplainGate\(\)\}/);
  // Ensure explainMasterGate is NEVER invoked inside any useEffect hook.
  const effectBlocks = mwSrc.match(/useEffect\([\s\S]*?\n\s*\}, \[/g) || [];
  for (const block of effectBlocks) {
    assert.doesNotMatch(block, /explainMasterGate\(/, 'explainMasterGate must never auto-fire in useEffect');
    assert.doesNotMatch(block, /handleExplainGate\(/, 'handleExplainGate must never auto-fire in useEffect');
  }
});

test('H3 UI components display honest model-preparation and settling feedback', () => {
  const aiSrc = fs.readFileSync(path.join(__dirname, '..', 'src', 'AIWorkspace.tsx'), 'utf8');
  const asstSrc = fs.readFileSync(path.join(__dirname, '..', 'src', 'AssistantWorkspace.tsx'), 'utf8');
  assert.match(aiSrc, /Preparing local model & checking 8 GB memory headroom/);
  assert.match(aiSrc, /local_status==='resource_limited'/);
  assert.match(asstSrc, /Preparing local model & checking 8 GB memory headroom/);
  assert.match(asstSrc, /r\.local_status==='resource_limited'/);
  assert.match(mwSrc, /Preparing grounded gate explanation \(checking local model & 8 GB headroom\)/);
});
