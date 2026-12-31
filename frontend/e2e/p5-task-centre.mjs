// Real-HTTP Playwright verification for P5.4a (Task Centre / BE-022) and
// P5.4b (non-blocking navigation E-13 & isolated API error recovery E-17).
// Spawns an isolated backend.desktop_runner + real Vite UI and forwards
// browser /api/* requests to the live Python/SQLite/sklearn backend.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from '@playwright/test';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND_DIR = path.resolve(__dirname, '..');
const REPO_ROOT = path.resolve(FRONTEND_DIR, '..');
const UI_PORT = 5187;
const UI_ORIGIN = `http://127.0.0.1:${UI_PORT}`;

function getFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      server.close(err => (err ? reject(err) : resolve(addr.port)));
    });
    server.on('error', reject);
  });
}

function cleanEnv() {
  const out = {};
  for (const [k, v] of Object.entries(process.env)) {
    if (!/^(?:PILOTODIN_|VITE_PILOTODIN_)/i.test(k)) out[k] = v;
  }
  return out;
}

function waitForBackend(port, token, proc, timeoutMs = 25000) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const tick = () => {
      if (proc.exitCode !== null) {
        reject(new Error(`backend.desktop_runner exited early (${proc.exitCode})`));
        return;
      }
      const req = http.request(
        {
          host: '127.0.0.1',
          port,
          path: '/api/health',
          method: 'GET',
          headers: { 'X-PilotODIN-Session': token, Origin: 'http://tauri.localhost' },
          timeout: 1500,
        },
        res => {
          res.resume();
          if (res.statusCode === 200) resolve();
          else retry();
        },
      );
      req.on('error', retry);
      req.on('timeout', () => { req.destroy(); retry(); });
      req.end();
    };
    const retry = () => {
      if (Date.now() > deadline) reject(new Error('Timed out waiting for backend.desktop_runner'));
      else setTimeout(tick, 150);
    };
    tick();
  });
}

function waitForVite(timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const tick = () => {
      const req = http.get(`${UI_ORIGIN}/`, res => {
        res.resume();
        if (res.statusCode === 200) resolve();
        else retry();
      });
      req.on('error', retry);
      req.setTimeout(1500, () => { req.destroy(); retry(); });
    };
    const retry = () => {
      if (Date.now() > deadline) reject(new Error('Timed out waiting for Vite server'));
      else setTimeout(tick, 150);
    };
    tick();
  });
}

function makeMultipartCsv(filename, csvBuffer) {
  const boundary = `----PilotODINP54${randomBytes(8).toString('hex')}`;
  const body = Buffer.concat([
    Buffer.from(`--${boundary}\r\nContent-Disposition: form-data; name="file"; filename="${filename}"\r\nContent-Type: text/csv\r\n\r\n`, 'utf8'),
    csvBuffer,
    Buffer.from(`\r\n--${boundary}--\r\n`, 'utf8'),
  ]);
  return { body, contentType: `multipart/form-data; boundary=${boundary}` };
}

function forwardToBackend(backendPort, token, req, uploadCsvBuffer) {
  const parsed = new URL(req.url());
  const forwardPath = parsed.pathname + parsed.search;
  const headers = {
    'X-PilotODIN-Session': token,
    Origin: 'http://tauri.localhost',
  };
  let body = req.postDataBuffer();
  const ct = req.headers()['content-type'];
  if (req.method() === 'POST' && parsed.pathname === '/api/projects' && uploadCsvBuffer) {
    // Playwright's request.postDataBuffer() omits FormData File contents in Chromium.
    const mp = makeMultipartCsv('p54_synthetic.csv', uploadCsvBuffer);
    body = mp.body;
    headers['Content-Type'] = mp.contentType;
  } else if (ct) {
    headers['Content-Type'] = ct;
  }
  if (body) headers['Content-Length'] = String(body.length);

  return new Promise((resolve, reject) => {
    const up = http.request(
      { host: '127.0.0.1', port: backendPort, path: forwardPath, method: req.method(), headers },
      res => {
        const chunks = [];
        res.on('data', c => chunks.push(c));
        res.on('end', () => {
          const outHeaders = {};
          for (const [k, v] of Object.entries(res.headers)) {
            if (typeof v === 'string' && !['transfer-encoding', 'connection'].includes(k.toLowerCase())) {
              outHeaders[k] = v;
            }
          }
          resolve({ status: res.statusCode || 500, headers: outHeaders, body: Buffer.concat(chunks) });
        });
      },
    );
    up.on('error', reject);
    if (body) up.write(body);
    up.end();
  });
}

function makeCsvBuffer(rows = 900) {
  const lines = ['Region,F1,F2,F3,F4,Outcome'];
  for (let i = 0; i < rows; i += 1) {
    const reg = ['North', 'South', 'East', 'West'][i % 4];
    const f1 = ((i * 1.37) % 100).toFixed(2);
    const f2 = ((i * 2.91) % 50).toFixed(2);
    const f3 = (((i % 19) - 9) * 1.4).toFixed(2);
    const f4 = ((i * 0.77) % 25).toFixed(2);
    const out = Number(f1) + Number(f2) + (reg === 'North' || reg === 'East' ? 10 : -8) > 70 ? 'Y' : 'N';
    lines.push(`${reg},${f1},${f2},${f3},${f4},${out}`);
  }
  return Buffer.from(`${lines.join('\n')}\n`, 'utf8');
}

function stopBackend(proc) {
  return new Promise(resolve => {
    if (!proc || proc.exitCode !== null) {
      resolve();
      return;
    }
    const timer = setTimeout(() => {
      try { proc.kill('SIGKILL'); } catch {}
    }, 8000);
    proc.once('exit', code => {
      clearTimeout(timer);
      resolve(code);
    });
    try {
      proc.stdin.write('PILOTODIN_STOP\n');
      proc.stdin.end();
    } catch {
      try { proc.kill('SIGKILL'); } catch {}
    }
  });
}

function stopProcess(proc) {
  return new Promise(resolve => {
    if (!proc || proc.exitCode !== null) {
      resolve();
      return;
    }
    const timer = setTimeout(() => {
      try { proc.kill('SIGKILL'); } catch {}
    }, 4000);
    proc.once('exit', () => {
      clearTimeout(timer);
      resolve();
    });
    try { proc.kill(); } catch {}
  });
}

async function run() {
  const pythonExe = path.join(REPO_ROOT, '.venv-live', 'Scripts', 'python.exe');
  assert.ok(fs.existsSync(pythonExe), `Expected venv python at ${pythonExe}`);

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'pilotodin-p54-e2e-'));
  const backendPort = await getFreePort();
  const token = randomBytes(32).toString('hex');
  const csvPath = path.join(tmpDir, 'p54_synthetic.csv');
  const csvBuffer = makeCsvBuffer(900);
  fs.writeFileSync(csvPath, csvBuffer);

  let backendStderr = '';
  const backend = spawn(pythonExe, ['-B', '-m', 'backend.desktop_runner'], {
    cwd: tmpDir,
    env: {
      ...cleanEnv(),
      PYTHONPATH: REPO_ROOT,
      PILOTODIN_HOME: tmpDir,
      PILOTODIN_DESKTOP_SESSION: token,
      PILOTODIN_DESKTOP_PORT: String(backendPort),
      PILOTODIN_DESKTOP_ALLOW_DEV: '0',
      PILOTODIN_DESKTOP_WATCH_STDIN: '1',
    },
    stdio: ['pipe', 'ignore', 'pipe'],
  });
  backend.stderr.on('data', chunk => { backendStderr += chunk.toString('utf8'); });

  const vite = spawn(
    process.execPath,
    [path.join(FRONTEND_DIR, 'node_modules', 'vite', 'bin', 'vite.js'), '--mode', 'intercepted-fixture'],
    {
      cwd: FRONTEND_DIR,
      env: cleanEnv(),
      stdio: ['ignore', 'ignore', 'pipe'],
    },
  );

  let browser;
  const blockedExternal = [];
  let failNextOperations = false;

  try {
    await Promise.all([
      waitForBackend(backendPort, token, backend),
      waitForVite(),
    ]);

    // Configure isolated workspace to performance mode so transient laptop RAM
    // dips never block this UI verification.
    await new Promise((resolve, reject) => {
      const payload = Buffer.from(JSON.stringify({ mode: 'performance' }));
      const req = http.request(
        {
          host: '127.0.0.1',
          port: backendPort,
          path: '/api/resource/policy',
          method: 'PUT',
          headers: {
            'X-PilotODIN-Session': token,
            Origin: 'http://tauri.localhost',
            'Content-Type': 'application/json',
            'Content-Length': String(payload.length),
          },
        },
        res => {
          res.resume();
          res.statusCode === 200 ? resolve() : reject(new Error(`Policy PUT failed: ${res.statusCode}`));
        },
      );
      req.on('error', reject);
      req.write(payload);
      req.end();
    });

    browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({ viewport: { width: 1366, height: 860 }, serviceWorkers: 'block' });
    await context.route('**/*', async route => {
      const req = route.request();
      const url = new URL(req.url());
      if (url.origin === UI_ORIGIN && url.pathname.startsWith('/api/')) {
        if (failNextOperations && url.pathname === '/api/operations') {
          await route.fulfill({
            status: 500,
            contentType: 'application/json',
            body: JSON.stringify({ detail: 'Simulated operations outage (E-17)' }),
          });
          return;
        }
        try {
          const proxied = await forwardToBackend(backendPort, token, req, csvBuffer);
          if (proxied.status >= 400) {
            console.error('[proxy]', req.method(), url.pathname, proxied.status, proxied.body.toString('utf8').slice(0, 300));
          }
          await route.fulfill(proxied);
        } catch (err) {
          await route.fulfill({ status: 502, contentType: 'application/json', body: JSON.stringify({ detail: String(err) }) });
        }
        return;
      }
      if (url.origin === UI_ORIGIN) {
        await route.continue();
        return;
      }
      if (url.origin === 'https://fonts.googleapis.com') {
        await route.fulfill({ status: 200, contentType: 'text/css', body: '' });
        return;
      }
      blockedExternal.push(`${req.method()} ${url.href}`);
      await route.abort('blockedbyclient');
    });

    const page = await context.newPage();
    page.setDefaultTimeout(20000);
    page.on('console', msg => { if (msg.type() === 'error') console.error('[browser error]', msg.text()); });
    page.on('pageerror', err => console.error('[page error]', err));
    await page.goto(UI_ORIGIN, { waitUntil: 'domcontentloaded' });

    // 1. Wait for workspace & import synthetic CSV through real POST /api/projects
    await page.locator('.landing input[type="file"]').setInputFiles(csvPath);
    await page.getByRole('button', { name: 'Analyse dataset' }).click();
    await page.waitForSelector('.po-project-switcher select option:not([disabled])', { state: 'attached' });
    await page.waitForFunction(() => {
      const sel = document.querySelector('.po-project-switcher select');
      return sel instanceof HTMLSelectElement && sel.value.length > 0;
    });
    console.log('PASS project imported via real POST /api/projects');

    // Also verify Task Centre button exists in header
    const tasksBtn = page.locator('button.po-tasks-action');
    await tasksBtn.waitFor({ state: 'visible' });

    // 2. Configure Prepare (target = Outcome) & open Model Lab
    await page.locator('nav[aria-label="Workspace navigation"] button[aria-label="Prepare"]').click();
    const targetSelect = page.getByRole('combobox', { name: /target variable/i });
    await targetSelect.waitFor({ state: 'visible' });
    await targetSelect.selectOption('Outcome');
    await page.getByRole('button', { name: /open model lab/i }).click();

    // Confirm random split checkbox & start training
    await page.locator('input[type="checkbox"]').first().check();
    await page.getByRole('button', { name: /train models/i }).click();

    // 3. Open Task Centre during active training (BE-022 / P5.4a)
    await tasksBtn.click();
    const dialog = page.getByRole('dialog', { name: 'Task Centre' });
    await dialog.waitFor({ state: 'visible' });
    await dialog.locator('.po-tc-card').first().waitFor({ state: 'visible' });
    const cardText = await dialog.locator('.po-tc-card').first().textContent();
    assert.ok(cardText && cardText.includes('ML Training'), `Expected ML Training card, got: ${cardText}`);
    assert.doesNotMatch(cardText, /%\s*complete|ETA/i, 'Task Centre must not invent % or ETA');

    // Expand checkpoints if present
    const cpBtn = dialog.locator('.po-tc-card button', { hasText: /checkpoints/i }).first();
    if (await cpBtn.isVisible().catch(() => false)) {
      await cpBtn.click();
      await dialog.locator('.po-tc-events').first().waitFor({ state: 'visible' });
    }

    // 4. E-13: close Task Centre, switch to Explore & Investigate (unmounts App), return to Evaluate
    await page.keyboard.press('Escape');
    await dialog.waitFor({ state: 'hidden' });
    await page.locator('nav[aria-label="Workspace navigation"] button[aria-label="Explore"]').click();
    await page.waitForTimeout(300);
    await page.locator('nav[aria-label="Workspace navigation"] button[aria-label="Investigate"]').click();
    await page.waitForTimeout(400);
    await page.locator('nav[aria-label="Workspace navigation"] button[aria-label="Evaluate"]').click();

    // Verify training was NOT cancelled and finishes with CV leaderboard!
    await page.getByRole('heading', { name: /cross-validation leaderboard/i }).waitFor({ state: 'visible', timeout: 30000 });
    console.log('PASS E-13 non-blocking navigation & active run restoration');

    // 5. E-17: simulate transient 500 on /api/operations -> isolated alert + Retry recovery
    failNextOperations = true;
    await tasksBtn.click();
    await dialog.waitFor({ state: 'visible' });
    await dialog.locator('.po-tc-error[role="alert"]').waitFor({ state: 'visible' });
    // Underlying workspace heading remains intact while Task Centre shows an isolated error!
    assert.ok(
      await page.getByRole('heading', { name: /cross-validation leaderboard/i }).isVisible(),
      'Underlying workspace must remain operational during Task Centre error (E-17)',
    );
    failNextOperations = false;
    await dialog.getByRole('button', { name: 'Retry' }).click();
    await dialog.locator('.po-tc-error[role="alert"]').waitFor({ state: 'hidden' });
    await dialog.locator('.po-tc-card').first().waitFor({ state: 'visible' });
    console.log('PASS E-17 isolated error alert and Retry recovery');

    // 6. Cancel from Task Centre (BE-022): start a second heavier job and strictly assert real cancel
    await page.keyboard.press('Escape');
    await dialog.waitFor({ state: 'hidden' });
    await page.locator('nav[aria-label="Workspace navigation"] button[aria-label="Model"]').click();
    // Add extra tree model so the job runs long enough for live in-flight cancellation.
    const gradBoost = page.locator('button.model-choice', { hasText: /gradient boosting/i }).first();
    if (await gradBoost.isVisible().catch(() => false)) {
      const pressed = await gradBoost.getAttribute('aria-pressed');
      if (pressed !== 'true') await gradBoost.click();
    }
    const ackBox = page.locator('input[type="checkbox"]').first();
    if (!(await ackBox.isChecked())) await ackBox.check();
    await page.getByRole('button', { name: /train models/i }).click();
    await tasksBtn.click();
    await dialog.waitFor({ state: 'visible' });
    const cancelBtn = dialog.locator('.po-tc-card button', { hasText: /^Cancel$/ }).first();
    await cancelBtn.waitFor({ state: 'visible', timeout: 5000 });
    const targetCard = dialog.locator('.po-tc-card').first();
    const targetOpId = await targetCard.getAttribute('data-operation-id');
    assert.ok(targetOpId && targetOpId.startsWith('ml_training:'), `Expected ml_training card, got ${targetOpId}`);
    const cancelEid = targetOpId.slice('ml_training:'.length);
    await cancelBtn.click();
    await page.waitForFunction(() => {
      const text = document.querySelector('.po-tc-card .po-tc-status')?.textContent || '';
      return /Cancelling…|Cancelled/.test(text);
    }, { timeout: 10000 });
    // Confirm on the real backend that the job actually settles to 'cancelled' (never 'completed').
    const finalStatus = await new Promise((resolve, reject) => {
      const deadline = Date.now() + 25000;
      const poll = () => {
        const req = http.request(
          {
            host: '127.0.0.1',
            port: backendPort,
            path: `/api/operations/ml_training/${cancelEid}`,
            method: 'GET',
            headers: { 'X-PilotODIN-Session': token, Origin: 'http://tauri.localhost' },
          },
          res => {
            let raw = '';
            res.on('data', d => { raw += d.toString('utf8'); });
            res.on('end', () => {
              try {
                const body = JSON.parse(raw);
                if (body.is_terminal) resolve(body.status);
                else if (Date.now() > deadline) reject(new Error(`Cancel did not settle: ${body.status}`));
                else setTimeout(poll, 150);
              } catch (err) { reject(err); }
            });
          },
        );
        req.on('error', reject);
        req.end();
      };
      poll();
    });
    assert.equal(finalStatus, 'cancelled', `Expected backend final status 'cancelled', got '${finalStatus}'`);
    console.log('PASS BE-022 Task Centre strict live cancel & backend settlement');

    assert.deepEqual(blockedExternal, [], `Unexpected external requests: ${blockedExternal.join(', ')}`);
    console.log('P5_4_PLAYWRIGHT_PASS');
  } finally {
    if (browser) await browser.close();
    await stopProcess(vite);
    const exitCode = await stopBackend(backend);
    try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {}
    if (exitCode !== undefined && exitCode !== 0) {
      throw new Error(`Expected clean backend exit 0, got ${exitCode}\n${backendStderr}`);
    }
  }
}

run().catch(err => {
  console.error('P5_4_PLAYWRIGHT_FAIL:', err);
  process.exit(1);
});
