const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const root = path.resolve(__dirname, '../..');
const read = p => fs.readFileSync(path.join(root, p), 'utf8');

function loadTaskCentreState() {
  const source = read('frontend/src/taskCentreState.ts');
  const compiled = ts.transpileModule(source, {
    compilerOptions: {
      target: ts.ScriptTarget.ES2022,
      module: ts.ModuleKind.CommonJS,
      strict: true,
    },
    reportDiagnostics: true,
  });
  const errors = (compiled.diagnostics || []).filter(
    d => d.category === ts.DiagnosticCategory.Error,
  );
  assert.equal(errors.length, 0, 'taskCentreState.ts must compile cleanly');
  const mod = { exports: {} };
  new Function('exports', 'module', compiled.outputText)(mod.exports, mod);
  return mod.exports;
}

test('taskCentreState formats observed elapsed time honestly', () => {
  const { formatElapsed } = loadTaskCentreState();
  assert.equal(formatElapsed(null), '—');
  assert.equal(formatElapsed(undefined), '—');
  assert.equal(formatElapsed(-5), '—');
  assert.equal(formatElapsed(Number.NaN), '—');
  assert.equal(formatElapsed(0.4), '< 1s');
  assert.equal(formatElapsed(12.9), '12s');
  assert.equal(formatElapsed(65), '1m 05s');
  assert.equal(formatElapsed(3661), '1h 01m');
});

test('taskCentreState maps every canonical status to clear label and tone', () => {
  const { statusPresentation } = loadTaskCentreState();
  const statuses = [
    'queued',
    'running',
    'waiting_for_resources',
    'waiting_for_approval',
    'cancel_requested',
    'completed',
    'failed',
    'cancelled',
    'interrupted',
    'timed_out',
    'unsupported',
    'stale',
  ];
  for (const status of statuses) {
    const info = statusPresentation(status);
    assert.ok(info && typeof info.label === 'string' && info.label.length > 0, status);
    assert.ok(['active', 'waiting', 'success', 'danger', 'neutral'].includes(info.tone), status);
  }
  assert.equal(statusPresentation('cancel_requested').label, 'Cancelling…');
  assert.equal(statusPresentation('waiting_for_approval').label, 'Ready for review');
  assert.equal(statusPresentation('unsupported').label, 'Unsupported');
  assert.equal(statusPresentation('stale').label, 'Stale');
  // Parity check against backend CANONICAL_STATUSES
  const opsPy = read('backend/operations.py');
  for (const status of statuses) {
    assert.ok(opsPy.includes(`"${status}"`), `Missing backend canonical status: ${status}`);
  }
});

test('taskCentreState partitions, filters, summarizes heavy lane, and guards fixture polling', () => {
  const {
    partitionOperations,
    filterOperations,
    shouldPollOperationsBackground,
    heavyLaneSummary,
  } = loadTaskCentreState();

  const items = [
    { operation_id: 'ml_training:1', project_id: 'p1', is_terminal: false },
    { operation_id: 'autonomy_run:2', project_id: 'p2', is_terminal: true },
    { operation_id: 'ml_training:3', project_id: 'p1', is_terminal: true },
  ];
  const { active, recent } = partitionOperations(items);
  assert.deepEqual(active.map(x => x.operation_id), ['ml_training:1']);
  assert.deepEqual(recent.map(x => x.operation_id), ['autonomy_run:2', 'ml_training:3']);

  assert.equal(filterOperations(items, 'all', 'p1').length, 3);
  assert.deepEqual(filterOperations(items, 'active', 'p1').map(x => x.operation_id), ['ml_training:1']);
  assert.deepEqual(filterOperations(items, 'project', 'p1').map(x => x.operation_id), ['ml_training:1', 'ml_training:3']);
  assert.deepEqual(filterOperations(items, 'project', '').length, 0);

  assert.equal(shouldPollOperationsBackground(true, false), false);
  assert.equal(shouldPollOperationsBackground(false, true), false);
  assert.equal(shouldPollOperationsBackground(false, false), true);

  assert.deepEqual(
    heavyLaneSummary({
      policy: { mode: 'adaptive', source: 'default', warning: null },
      memory: {
        status: 'observed',
        total_gib: 8,
        available_gib: 1.5,
        available_bytes: 1.5 * 1024 ** 3,
        source: 'fixture',
        measured_at_utc: '2026-12-30T00:00:00Z',
        note: '',
      },
      active_heavy_operation: null,
      heavy_lane: {
        busy: true,
        active_operation: null,
        ml_training_active: true,
        autonomy_active: false,
        waiting_count: 2,
      },
    }),
    { status: 'Heavy lane busy · ML training · 2 waiting', memory: '1.50 GiB free' },
  );
  assert.deepEqual(
    heavyLaneSummary({
      policy: { mode: 'adaptive', source: 'default', warning: null },
      memory: {
        status: 'unavailable',
        total_gib: null,
        available_gib: null,
        available_bytes: null,
        source: 'unavailable',
        measured_at_utc: '2026-12-30T00:00:00Z',
        note: '',
      },
      active_heavy_operation: null,
      heavy_lane: {
        busy: false,
        active_operation: null,
        ml_training_active: false,
        autonomy_active: false,
        waiting_count: 0,
      },
    }),
    { status: 'Heavy lane idle', memory: 'RAM unavailable' },
  );
});

test('P5.4 Task Centre avoids fabricated progress, isolates errors, and preserves E-13 active runs', () => {
  const api = read('frontend/src/api.ts');
  const tc = read('frontend/src/TaskCentre.tsx');
  const state = read('frontend/src/taskCentreState.ts');
  const shell = read('frontend/src/UnifiedShell.tsx');
  const app = read('frontend/src/App.tsx');

  for (const [name, src] of [['api.ts', api], ['TaskCentre.tsx', tc], ['taskCentreState.ts', state]]) {
    assert.doesNotMatch(
      src,
      /percent_complete|estimated_percent|eta_seconds/i,
      `${name} must not invent percentages or ETAs`,
    );
  }

  // Operations client exports & bundled AI resume hook
  assert.match(api, /export function listOperations\(/);
  assert.match(api, /export function cancelOperation\(/);
  assert.match(api, /export function resumeOperation\(/);
  assert.match(api, /operations\\\/autonomy_run\\\/\[\^\/\]\+\\\/resume/);

  // Accessible Task Centre drawer with Retry error isolation (E-17)
  assert.match(tc, /role="dialog"/);
  assert.match(tc, /aria-modal="true"/);
  assert.match(tc, /event\.key === 'Escape'/);
  assert.match(tc, /role="alert"/);
  assert.match(tc, /Retry/);
  assert.match(tc, /handleCancel/);
  assert.match(tc, /handleResume/);
  assert.match(tc, /onOpenTarget/);

  // Shell guards background polling away from intercepted/native-smoke fixtures
  assert.match(shell, /shouldPollOperationsBackground\(usesInterceptedFixtureAPI\(\),isNativeA4SmokeMode\(\)\)/);
  assert.match(shell, /<TaskCentre/);
  assert.match(shell, /po-tasks-action/);

  // App restores queued/running experiment on remount (E-13) and notifies shell
  assert.match(app, /verifiedProject\.experiments\.find\(e=>e\.status==='queued'\|\|e\.status==='running'\)/);
  assert.match(app, /notifyOperationsChanged\(\)/);
  // Shell pauses background polling while drawer is open (no duplicate requests)
  assert.match(shell, /&&!taskCentreOpen/);
  assert.match(shell, /createOperationsPoller\(/);
  assert.match(tc, /createOperationsPoller\(/);
});

test('P5H.4 createOperationsPoller prevents overlap, drops stale responses, pauses when hidden, and adapts interval', async () => {
  const { createOperationsPoller, adaptivePollIntervalMs } = loadTaskCentreState();

  assert.equal(adaptivePollIntervalMs({ active_count: 3, running_count: 0 }, false), 6000);
  assert.equal(adaptivePollIntervalMs({ active_count: 3, running_count: 0 }, true), 5000);
  assert.equal(adaptivePollIntervalMs({ active_count: 1, running_count: 1 }, true), 1500);

  let hidden = false;
  let calls = 0;
  const resolvers = [];
  const timers = [];
  const received = [];
  const errors = [];

  const poller = createOperationsPoller({
    fetchSnapshot: signal => {
      calls += 1;
      const idx = calls;
      return new Promise((resolve, reject) => {
        resolvers.push({ idx, resolve, reject, signal });
      });
    },
    onData: snap => received.push(snap.total),
    onError: err => errors.push(err),
    isHidden: () => hidden,
    getIntervalMs: () => 1000,
    setTimeoutFn: cb => {
      const id = timers.length + 1;
      timers.push({ id, cb, cleared: false });
      return id;
    },
    clearTimeoutFn: id => {
      const t = timers.find(x => x.id === id);
      if (t) t.cleared = true;
    },
  });

  // 1. Start issues 1 request; non-preempting trigger skips while in-flight (no overlap).
  poller.start();
  assert.equal(calls, 1);
  assert.equal(poller.isInFlight(), true);
  poller.triggerNow(false);
  assert.equal(calls, 1);

  // 2. Preempting trigger aborts request #1 and starts #2; late resolution of #1 is dropped!
  poller.triggerNow(true);
  assert.equal(calls, 2);
  assert.equal(resolvers[0].signal.aborted, true);
  resolvers[1].resolve({ total: 22, active_count: 0, running_count: 0, operations: [], counts_by_status: {}, resource: {} });
  await Promise.resolve();
  resolvers[0].resolve({ total: 11, active_count: 9, running_count: 9, operations: [], counts_by_status: {}, resource: {} });
  await Promise.resolve();
  assert.deepEqual(received, [22]);

  // 3. Hidden tab pauses polling; visibility restore catches up.
  hidden = true;
  poller.onVisibilityChange();
  poller.triggerNow(true);
  assert.equal(calls, 2);
  hidden = false;
  poller.onVisibilityChange();
  assert.equal(calls, 3);

  // 4. Error is isolated and next scheduled poll recovers cleanly.
  resolvers[2].reject(new Error('transient 500'));
  await Promise.resolve();
  await Promise.resolve();
  assert.equal(errors.length, 1);
  const nextTimer = timers.filter(t => !t.cleared).at(-1);
  assert.ok(nextTimer, 'Poller should schedule recovery poll after error');
  nextTimer.cb();
  assert.equal(calls, 4);
  resolvers[3].resolve({ total: 44, active_count: 0, running_count: 0, operations: [], counts_by_status: {}, resource: {} });
  await Promise.resolve();
  assert.deepEqual(received, [22, 44]);

  poller.stop();
  assert.equal(poller.isInFlight(), false);
});
