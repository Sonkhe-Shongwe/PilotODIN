const {test} = require('node:test');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');

test('Odin Eye shell and favicon use the approved local masters', () => {
  const assets = {
    'pilotodin-lockup-dark.svg': '11f4a35129f4a05ed41510f646fe5c8afc566747ce6c89ccd006572248fabd5e',
    'odin-eye-dark.svg': '8235fb93db481b759ced24a8e9a03cc376ad188633ade19894d1ffb1c7c2ebdd',
    'pilotodin-favicon.svg': '6aae984e396b27106c780fc35211202e7a0e51dcfba46bdcd423ab0dbd13bec5',
    'favicon.ico': '5e3e75fff913e6f89af50ed2bfcd06265efe4841779d889b00cd0b25fcba24d0',
  };
  for (const [name, digest] of Object.entries(assets)) {
    const bytes = readFileSync(join(__dirname, '../public/brand', name));
    assert.equal(createHash('sha256').update(bytes).digest('hex'), digest, name);
  }
  const html = readFileSync(join(__dirname, '../index.html'), 'utf8');
  assert.match(html, /rel="icon" href="\/brand\/favicon\.ico" sizes="16x16 32x32 48x48"/);
  assert.match(html, /rel="icon" href="\/brand\/pilotodin-favicon\.svg" sizes="any"/);
});

test('Final palette overlays existing system and remains accessible', () => {
  const main = readFileSync(join(__dirname, '../src/main.tsx'), 'utf8');
  assert.match(main, /finish-polish\.css/);
  assert.match(readFileSync(join(__dirname, '../src/finish-polish.css'), 'utf8'), /focus-visible/);
});
