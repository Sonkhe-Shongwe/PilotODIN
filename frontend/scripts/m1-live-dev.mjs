// Explicit synthetic M1 serving mode; normal vite.config.ts is unchanged.
import { createServer } from 'vite';
import { createLiveDevProxy, liveDevProxyTrust } from './live-dev-api-proxy.mjs';
import { lstatSync, realpathSync } from 'node:fs';
import { basename, dirname, isAbsolute, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const stage = process.env.PILOTODIN_M1_STAGE ?? '';
const id = process.env.PILOTODIN_M1_RUN_ID ?? '';
const frontend = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const fail = code => { throw new Error(code); };
if (process.platform !== 'win32' || process.env.PILOTODIN_M1_SCOPE !== 'SYNTHETIC_M1_ONLY' ||
    !/^[0-9a-f]{32}$/.test(id) || !isAbsolute(stage) || basename(stage) !== 'PilotODIN-M1-' + id ||
    frontend !== join(stage, 'source', 'frontend') ||
    process.env.PILOTODIN_HOME !== join(stage, 'workspace')) fail('M1_FRONTEND_SCOPE');
for (const dir of [stage, frontend, join(stage, 'vite-cache'), join(stage, 'frontend-env')]) {
  const info = lstatSync(dir);
  if (!info.isDirectory() || info.isSymbolicLink() || realpathSync(dir) !== dir) fail('M1_FRONTEND_PATH');
}
const trust = liveDevProxyTrust(process.env);
if (trust.origin !== 'http://127.0.0.1:5173' || trust.port !== 5173) fail('M1_FRONTEND_TRUST');
const server = await createServer({
  root: frontend, configFile: false, envFile: false,
  envDir: join(stage, 'frontend-env'), cacheDir: join(stage, 'vite-cache'),
  plugins: [{ name: 'pilotodin-live-dev-api', configureServer(s) { s.middlewares.use(createLiveDevProxy(trust)); } }],
  server: { host: '127.0.0.1', port: 5173, strictPort: true,
    fs: { strict: true, allow: [frontend, join(stage, 'vite-cache')] }, watch: { ignored: ['**/src-tauri/target', '**/src-tauri/target/**'] } }
});
let stopping = false;
async function stop(code) {
  if (stopping) return;
  stopping = true;
  process.stdin.pause();
  try { await server.close(); } catch { code = 1; }
  process.exitCode = code;
}
process.stdin.setEncoding('utf8');
let command = '';
process.stdin.on('data', chunk => {
  command += chunk;
  if (command.length > 32 || command.includes('\n')) void stop(command.trim() === 'M1_STOP' ? 0 : 1);
});
process.stdin.on('end', () => { void stop(1); });
try { await server.listen(); } catch { await stop(1); throw new Error('M1_VITE_LISTEN'); }
