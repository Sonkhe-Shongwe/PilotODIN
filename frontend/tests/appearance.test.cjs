const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const ts = require('typescript');

const source = readFileSync(join(__dirname, '../src/appearance.ts'), 'utf8');
const moduleText = ts.transpileModule(source, {compilerOptions: {module: ts.ModuleKind.CommonJS}}).outputText;

function setup(stored, dark, canWrite = true) {
  const window = new EventTarget();
  const media = new EventTarget();
  media.matches = dark;
  window.matchMedia = () => media;
  const document = {documentElement: {dataset: {}}};
  const localStorage = {
    getItem: () => stored,
    setItem: (_, value) => { if (!canWrite) throw new Error('Storage unavailable'); stored = value; },
  };
  const exports = {};
  new Function('exports', 'window', 'document', 'localStorage', moduleText)(exports, window, document, localStorage);
  exports.initializeAppearance();
  return {appearance:exports, media, window, document, stored:() => stored};
}

test('System follows OS appearance and rejects invalid stored preferences', () => {
  const {appearance, media, document} = setup('other', true);
  assert.equal(appearance.currentTheme(), 'system');
  assert.equal(document.documentElement.dataset.theme, 'dark');
  media.matches = false;
  media.dispatchEvent(new Event('change'));
  assert.equal(document.documentElement.dataset.theme, 'light');
});

test('Explicit appearance persists and synchronizes to another document', () => {
  const {appearance, media, window, document, stored} = setup('light', true);
  assert.equal(appearance.setTheme('dark'), true);
  assert.equal(stored(), 'dark');
  let updates = 0;
  const unsubscribe = appearance.subscribeToTheme(() => updates++);
  window.dispatchEvent(Object.assign(new Event('storage'), {key:'pilotodin-theme-v1', newValue:'light'}));
  media.dispatchEvent(new Event('change'));
  assert.equal(document.documentElement.dataset.theme, 'light');
  assert.equal(updates, 1);
  unsubscribe();
});

test('Appearance still works when preference storage is unavailable', () => {
  const {appearance, document} = setup(null, false, false);
  assert.equal(appearance.setTheme('dark'), false);
  assert.equal(document.documentElement.dataset.theme, 'dark');
});
