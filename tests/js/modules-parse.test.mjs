// Every page module must parse as an ES module. The view modules touch
// `document` when imported, so the other suites cannot load them; a syntax
// error there (an apostrophe closing a quoted string, say) would blank a
// whole page with no test failing. Plain `node --check file.js` does not
// catch it either: without "type": "module" it checks the file as CommonJS.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('../../static/js/', import.meta.url));

function modules(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return modules(path);
    return entry.name.endsWith('.js') ? [path] : [];
  });
}

const files = modules(ROOT);

test('the page has modules to check', () => {
  assert.ok(files.length >= 10, `found only ${files.length}`);
});

for (const file of files) {
  test(`${relative(ROOT, file).replace(/\\/g, '/')} parses as an ES module`, () => {
    const run = spawnSync(process.execPath, ['--input-type=module', '--check'], {
      input: readFileSync(file, 'utf8'),
      encoding: 'utf8',
    });
    assert.equal(run.status, 0, run.stderr);
  });
}
