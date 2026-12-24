// Runs a command against a throwaway headless Chrome for Testing with its own build of the extension and its own relay,
// then stops both: for writing a test, never for a result (README.md says why).
//
//     node dev.ts <port> node run.ts b3 b4     a port nothing else uses, 9401 to 9489
//
// Three run at a time on this Mac and the rest wait: each holds one of SLOTS, ports the OS frees however it ends.

import { spawn, spawnSync } from 'node:child_process';
import { globSync, mkdtempSync, rmSync } from 'node:fs';
import { createServer } from 'node:net';
import { homedir, tmpdir } from 'node:os';
import { join } from 'node:path';

const SLOTS = [9497, 9498, 9499];

const takes = (slot: number) => new Promise<boolean>(resolve => {
  createServer().on('error', () => resolve(false)).listen(slot, '127.0.0.1', () => resolve(true));
});
for (let i = 0; !await takes(SLOTS[i % SLOTS.length]); i++)
  await new Promise(resolve => setTimeout(resolve, 200));

const [port, ...command] = process.argv.slice(2);
const HERE = import.meta.dirname;
const [chrome] = globSync(join(homedir(), 'Library/Caches/ms-playwright/chromium-*/*/*.app/Contents/MacOS/*')).sort().reverse();
const folder = mkdtempSync(join(tmpdir(), 'browserd-extension-'));
const dist = join(folder, 'dist');
const loaded = `${dist},${join(HERE, 'pages/a/frame-extension')}`;
const env = { ...process.env, EXTENSION_DIST: dist, NODE_NO_WARNINGS: '1' };

spawnSync('node', [join(HERE, 'build.ts'), dist, port], { env, stdio: ['ignore', 'ignore', 'inherit'] });
const relay = spawn('node', [join(HERE, 'relay.ts')], { env, stdio: ['ignore', 'pipe', 'inherit'] });
let browser: ReturnType<typeof spawn> | undefined;
const connected = new Promise<void>((resolve, reject) => {
  relay.stdout.on('data', data => {
    if (String(data).includes(' on ws:'))
      browser = spawn(chrome, ['--headless=new', '--no-first-run', '--use-mock-keychain', `--user-data-dir=${join(folder, 'profile')}`,
        `--load-extension=${loaded}`, `--disable-extensions-except=${loaded}`, 'about:blank'],
        { stdio: 'ignore', env: { ...process.env, CFFIXED_USER_HOME: folder } }); // or its downloads land in the user's folder
    if (String(data).includes(' connected '))
      resolve();
  });
  relay.on('exit', () => reject(new Error(`the relay stopped: is port ${port} taken?`)));
  setTimeout(() => reject(new Error('the extension did not connect in 20 s')), 20_000).unref();
});
let run: ReturnType<typeof spawn> | undefined;
const stopped = new Promise<never>((_, reject) => {
  for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP'] as const)
    process.on(signal, () => run ? run.kill(signal) : reject(new Error(`stopped by ${signal}`)));
});
try {
  await Promise.race([connected, stopped]);
  run = spawn(command[0], command.slice(1), { env, stdio: 'inherit' });
  process.exitCode = await new Promise<number>(resolve => run!.on('exit', code => resolve(code ?? 1)));
} finally {
  relay.kill();
  if (browser && browser.exitCode === null && browser.signalCode === null) {
    browser.kill();
    await new Promise(resolve => browser!.on('exit', resolve));
  }
  rmSync(folder, { recursive: true, force: true, maxRetries: 5 });
}
process.exit();
