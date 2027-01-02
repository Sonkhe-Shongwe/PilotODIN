'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const root = path.resolve(__dirname, '..');
const src = rel => fs.readFileSync(path.join(root, rel), 'utf8');

function loadTs(rel) {
  const full = path.join(root, rel);
  const ts = require('typescript');
  const code = ts.transpileModule(fs.readFileSync(full, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
  }).outputText;
  const mod = { exports: {} };
  const fn = new Function('require', 'module', 'exports', code);
  fn(id => (id.startsWith('.') ? loadTs(path.relative(root, path.resolve(path.dirname(full), id + '.ts'))) : require(id)), mod, mod.exports);
  return mod.exports;
}

test('P6 workspace layout exposes master as a secondary dockable view', () => {
  const layout = loadTs('src/workspaceLayout.ts');
  assert.ok(layout.WORKSPACE_VIEWS.includes('master'));
  assert.equal(layout.isWorkspaceView('master'), true);
  assert.equal(layout.isSecondaryView('master'), true);
});

test('P6 heavyLaneSummary formats master_analyst and master_scientist', () => {
  const tc = loadTs('src/taskCentreState.ts');
  const baseMem = { status: 'observed', total_gib: 7.8, available_gib: 2.1, available_bytes: 2_254_857_830, source: 'test', measured_at_utc: '2026-12-31T00:00:00Z', note: '' };
  const analystMsg = tc.heavyLaneSummary({
    policy: { mode: 'adaptive', source: 'default', warning: null },
    memory: baseMem,
    active_heavy_operation: null,
    heavy_lane: {
      busy: true,
      draining: false,
      phase: 'running',
      active_operation: { operation_id: 'master_analyst:1', kind: 'master_analyst', id: '1', project_id: 'p1', status: 'running' },
      ml_training_active: false,
      autonomy_active: false,
      local_inference_active: false,
      master_active: true,
      waiting_count: 0,
    },
  });
  assert.match(analystMsg.status, /Master Analyst/);
  const scientistMsg = tc.heavyLaneSummary({
    policy: { mode: 'adaptive', source: 'default', warning: null },
    memory: baseMem,
    active_heavy_operation: null,
    heavy_lane: {
      busy: true,
      draining: false,
      phase: 'running',
      active_operation: { operation_id: 'master_scientist:2', kind: 'master_scientist', id: '2', project_id: 'p1', status: 'running' },
      ml_training_active: false,
      autonomy_active: false,
      local_inference_active: false,
      master_active: true,
      waiting_count: 0,
    },
  });
  assert.match(scientistMsg.status, /Master Scientist/);
});

test('P6 TaskCentre labels and opens master_analyst and master_scientist in master view', () => {
  const code = src('src/TaskCentre.tsx');
  assert.match(code, /'master_analyst'/);
  assert.match(code, /'Master Analyst'/);
  assert.match(code, /'master_scientist'/);
  assert.match(code, /'Master Scientist'/);
  assert.match(code, /\?\s*'master'/);
});

test('P6 MasterWorkspace enforces A1 default unchecked, A2 holdout lock, A3 preflight & explicit target', () => {
  const code = src('src/MasterWorkspace.tsx');
  assert.match(code, /useState\(false\)/);
  assert.match(code, /auto_apply_safe_whitespace/);
  assert.match(code, /cleaning_approval/);
  assert.match(code, /target_selection/);
  assert.match(code, /preflight_plan/);
  assert.match(code, /model_selection/);
  assert.match(code, /confirm_holdout/);
  assert.match(code, /stop_without_holdout/);
  assert.match(code, /Abstain \(no model\)/);
  assert.match(code, /Open in Deliver/);
});
