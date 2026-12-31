// Real-HTTP Playwright verification for P6.2b (Master Analyst end-to-end UI + Task Centre + Deliver).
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
    const s = net.createServer();
    s.listen(0, '127.0.0.1', () => {
      const addr = s.address();
      s.close(err => (err ? reject(err) : resolve(addr.port)));
    });
    s.on('error', reject);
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
      if (proc.exitCode !== null) return reject(new Error(`backend exited early (${proc.exitCode})`));
      const req = http.request(
        { host: '127.0.0.1', port, path: '/api/health', method: 'GET', headers: { 'X-PilotODIN-Session': token, Origin: 'http://tauri.localhost' }, timeout: 1500 },
        res => { res.resume(); res.statusCode === 200 ? resolve() : retry(); },
      );
      req.on('error', retry);
      req.on('timeout', () => { req.destroy(); retry(); });
      req.end();
    };
    const retry = () => (Date.now() > deadline ? reject(new Error('backend timeout')) : setTimeout(tick, 150));
    tick();
  });
}

function waitForVite(timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const tick = () => {
      const req = http.get(`${UI_ORIGIN}/`, res => { res.resume(); res.statusCode === 200 ? resolve() : retry(); });
      req.on('error', retry);
      req.setTimeout(1500, () => { req.destroy(); retry(); });
    };
    const retry = () => (Date.now() > deadline ? reject(new Error('vite timeout')) : setTimeout(tick, 150));
    tick();
  });
}

function makeMultipartCsv(filename, csvBuffer) {
  const boundary = `----PilotODINP62${randomBytes(8).toString('hex')}`;
  const body = Buffer.concat([
    Buffer.from(`--${boundary}\r\nContent-Disposition: form-data; name="file"; filename="${filename}"\r\nContent-Type: text/csv\r\n\r\n`, 'utf8'),
    csvBuffer,
    Buffer.from(`\r\n--${boundary}--\r\n`, 'utf8'),
  ]);
  return { body, contentType: `multipart/form-data; boundary=${boundary}` };
}

function forwardToBackend(backendPort, token, req, uploadCsvBuffer) {
  const parsed = new URL(req.url());
  const headers = { 'X-PilotODIN-Session': token, Origin: 'http://tauri.localhost' };
  let body = req.postDataBuffer();
  const ct = req.headers()['content-type'];
  if (req.method() === 'POST' && parsed.pathname === '/api/projects' && uploadCsvBuffer) {
    const mp = makeMultipartCsv('p62_sales.csv', uploadCsvBuffer);
    body = mp.body;
    headers['Content-Type'] = mp.contentType;
  } else if (ct) {
    headers['Content-Type'] = ct;
  }
  if (body) headers['Content-Length'] = String(body.length);
  return new Promise((resolve, reject) => {
    const up = http.request(
      { host: '127.0.0.1', port: backendPort, path: parsed.pathname + parsed.search, method: req.method(), headers },
      res => {
        const chunks = [];
        res.on('data', c => chunks.push(c));
        res.on('end', () => {
          const outHeaders = {};
          for (const [k, v] of Object.entries(res.headers)) {
            if (typeof v === 'string' && !['transfer-encoding', 'connection'].includes(k.toLowerCase())) outHeaders[k] = v;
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

function stopBackend(proc) {
  return new Promise(resolve => {
    if (!proc || proc.exitCode !== null) return resolve();
    const timer = setTimeout(() => { try { proc.kill('SIGKILL'); } catch {} }, 8000);
    proc.once('exit', code => { clearTimeout(timer); resolve(code); });
    try { proc.stdin.write('PILOTODIN_STOP\n'); proc.stdin.end(); } catch { try { proc.kill('SIGKILL'); } catch {} }
  });
}

const DIRTY_CSV = Buffer.from([
  'Region,Segment,Revenue,Units',
  'North ,Retail,120,3',
  'North,retail,150,4',
  'South,Retail,,5',
  'South,Retail,180,4',
  'East,Online,220,6',
  'East,Online,210,5',
  'West,Online,190,4',
  'West,Online,200,5',
  'North,Retail,140,3',
  'South,Online,175,4',
  'East,Retail,230,6',
  'West,Retail,195,5',
  'North,Retail,135,3',
  'South,Online,185,4',
  'East,Online,215,5',
  'West,Online,205,5',
].join('\n') + '\n', 'utf8');

async function main() {
  const tmpHome = fs.mkdtempSync(path.join(os.tmpdir(), 'pilotodin-p62-'));
  const tmpCsv = path.join(tmpHome, 'p62_sales.csv');
  fs.writeFileSync(tmpCsv, DIRTY_CSV);
  const backendPort = await getFreePort();
  const token = randomBytes(32).toString('hex');
  const pythonExe = path.join(REPO_ROOT, '.venv-live', 'Scripts', 'python.exe');
  const backend = spawn(pythonExe, ['-B', '-m', 'backend.desktop_runner'], {
    cwd: tmpHome,
    env: {
      ...cleanEnv(),
      PYTHONPATH: REPO_ROOT,
      PILOTODIN_HOME: tmpHome,
      PILOTODIN_DESKTOP_SESSION: token,
      PILOTODIN_DESKTOP_PORT: String(backendPort),
      PILOTODIN_DESKTOP_ALLOW_DEV: '0',
      PILOTODIN_DESKTOP_WATCH_STDIN: '1',
    },
    stdio: ['pipe', 'ignore', 'pipe'],
  });
  let backendErr = '';
  backend.stderr.on('data', d => { backendErr += d.toString(); });
  const viteBin = path.join(FRONTEND_DIR, 'node_modules', 'vite', 'bin', 'vite.js');
  const vite = spawn(process.execPath, [viteBin, '--mode', 'intercepted-fixture'], {
    cwd: FRONTEND_DIR,
    env: cleanEnv(),
    stdio: 'ignore',
  });
  let browser;
  try {
    await Promise.all([waitForBackend(backendPort, token, backend), waitForVite()]);
    browser = await chromium.launch({ headless: true });
    const context = await browser.newContext({ viewport: { width: 1400, height: 900 }, serviceWorkers: 'block' });
    await context.route('**/*', async route => {
      const req = route.request();
      const url = new URL(req.url());
      if (url.origin === UI_ORIGIN && url.pathname.startsWith('/api/')) {
        try {
          const res = await forwardToBackend(backendPort, token, req, DIRTY_CSV);
          await route.fulfill({ status: res.status, headers: res.headers, body: res.body });
        } catch (err) {
          await route.fulfill({ status: 502, contentType: 'application/json', body: JSON.stringify({ detail: String(err) }) });
        }
        return;
      }
      if (url.origin === UI_ORIGIN || url.protocol === 'data:' || url.protocol === 'blob:') return route.continue();
      return route.abort();
    });
    const page = await context.newPage();
    page.on('dialog', d => d.accept());
    page.on('pageerror', err => console.error('[pageerror]', err));

    await page.goto(UI_ORIGIN, { waitUntil: 'domcontentloaded' });
    await page.locator('.landing input[type="file"]').setInputFiles(tmpCsv);
    await page.locator('.landing button', { hasText: 'Analyse dataset' }).click();
    await page.waitForSelector('.po-project-switcher select option:not([disabled])', { state: 'attached', timeout: 15000 });
    await page.locator('nav[aria-label="Workspace navigation"] button[aria-label="Master"]').click();
    await page.getByRole('button', { name: /Run Master Analyst/i }).waitFor({ timeout: 10000 });

    // Start Master Analyst with default Policy A1 (opt-in unchecked).
    await page.getByRole('button', { name: /Run Master Analyst/i }).click();
    await page.locator('[aria-label="Cleaning approval gate"]').waitFor({ timeout: 20000 });
    assert.equal(await page.locator('[aria-label="Cleaning approval gate"]').isVisible(), true);

    // Approve safe whitespace fix and continue.
    await page.getByRole('button', { name: /Approve selected & continue/i }).click();
    await page.locator('[aria-label="Workflow result"]').waitFor({ timeout: 25000 });
    const resultText = await page.locator('[aria-label="Workflow result"]').textContent();
    assert.match(resultText || '', /checksummed report ready/i);

    // Task Centre shows completed Master Analyst run.
    await page.locator('button.po-tasks-action').click();
    await page.locator('[role="dialog"][aria-label="Task Centre"] .po-tc-card').first().waitFor({ timeout: 10000 });
    const tcText = await page.locator('[role="dialog"][aria-label="Task Centre"]').textContent();
    assert.match(tcText || '', /Master Analyst/i);
    await page.keyboard.press('Escape');

    // Open in Deliver confirms report exists.
    await page.getByRole('button', { name: /Open in Deliver/i }).click();
    await page.waitForFunction(() => /Master Analyst Report/i.test(document.body.textContent || ''), { timeout: 10000 });

    console.log('P6_2B_MASTER_ANALYST_PLAYWRIGHT_PASS');
  } catch (err) {
    console.error('P6_2B_BACKEND_STDERR:', backendErr.slice(-1500));
    throw err;
  } finally {
    if (browser) await browser.close();
    vite.kill('SIGTERM');
    await stopBackend(backend);
    try { fs.rmSync(tmpHome, { recursive: true, force: true }); } catch {}
  }
}

main().catch(err => { console.error(err); process.exit(1); });
