// Builds the extension into the folder the browser loads: extension/src with its types stripped, the manifest,
// Playwright's license and notice, and config.js, which holds the relay's address and a token kept across builds.
//
//     node build.ts                 into dist/, for the relay on port 9400
//     node build.ts <folder> <port> another copy, as dev.ts makes

import { randomUUID } from 'node:crypto';
import { copyFileSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { join } from 'node:path';

const FROM = join(import.meta.dirname, 'extension');
const [to = join(import.meta.dirname, 'dist'), port = '9400'] = process.argv.slice(2);

mkdirSync(to, { recursive: true });
for (const file of ['manifest.json', 'LICENSE', 'NOTICE'])
  copyFileSync(join(FROM, file), join(to, file));
for (const file of readdirSync(join(FROM, 'src')).filter(file => !file.endsWith('.d.ts'))) {
  const js = stripTypeScriptTypes(readFileSync(join(FROM, 'src', file), 'utf8'));
  writeFileSync(join(to, file.replace(/\.ts$/, '.js')), js.replace(/from '(\.\/[\w-]+)'/g, "from '$1.js'"));
}
if (!existsSync(join(to, 'config.js')))
  writeFileSync(join(to, 'config.js'), `export const ADDRESS = 'ws://127.0.0.1:${port}';\nexport const TOKEN = '${randomUUID()}';\n`);
console.log(`built ${to}`);
