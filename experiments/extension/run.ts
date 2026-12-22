// Runs tests by their row in unknowns.md, in every connected browser, one at a time.
//
//     node run.ts b3 c4a           row B3, all its parts, and one part of C4; a letter alone runs its group, and no row
//                                  runs them all. A test with a `longest` runs only when named in full.
//     node run.ts b --in 1b04642c  only the browser with that id
//     node run.ts c --compare      the same tests over a debugging port too, as browserd works today
//     node run.ts b --times 3      three rounds of them, each round running every test once
//
// Prints a line per test. Unless dev.ts started it, it also writes each to $BROWSERD_BENCH_DATA/extension/<time>/
// (browserd-bench/ beside the repo when unset), outside the repo, since a result can name pages of the user's.

import { globSync, mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { parseArgs } from 'node:util';
import { Kit, PortKit, targets, type Found, type Test } from './kit.ts';

const { positionals: rows, values } = parseArgs({ allowPositionals: true, options: {
  in: { type: 'string' }, compare: { type: 'boolean' }, times: { type: 'string', default: '1' },
} });
const LONGEST = 180_000; // ms a test may take, unless it gives its own

const tests: [string, Test][] = [];
for (const file of globSync('tests/*.ts', { cwd: import.meta.dirname }).sort())
  tests.push(...Object.entries<Test>((await import(join(import.meta.dirname, file))).tests));
const chosen = tests.filter(([row, { longest }]) =>
  rows.includes(row) || (!longest && (!rows.length || rows.includes(row.replace(/[a-z]$/, '')) || rows.includes(row.replace(/\d+.*/, '')))));

const DATA = process.env.BROWSERD_BENCH_DATA ?? join(import.meta.dirname, '../../../browserd-bench');
const results = join(DATA, 'extension', new Date().toISOString().replace(/:/g, '-').slice(0, 19));

let running: Kit | undefined;

async function run(row: string, test: Test, kit: Kit, round: number): Promise<void> {
  running = kit;
  const { target } = kit;
  if (test.user) {
    console.log(`${target.brand}  ${row}  FOR YOU: ${test.user}`);
    await sleep(5000); // for the user to go from the terminal to their own tab
  }
  const longest = test.longest ?? LONGEST;
  const start = performance.now();
  let timer: NodeJS.Timeout | undefined;
  const late = new Promise<Found>(resolve => timer = setTimeout(resolve, longest, { ok: false, found: `did not end in ${longest / 1000} s` }));
  const found = await Promise.race([test.run(kit), late]).catch(error => ({ ok: false, found: `threw: ${error.message.split('\n')[0]}`, data: error.stack }));
  clearTimeout(timer);
  await kit.close();
  const seconds = Math.round((performance.now() - start) / 100) / 10;
  console.log(`${target.brand}  ${row.padEnd(4)} ${found.ok === 'look' ? 'look' : found.ok ? 'ok  ' : 'BAD '} ${test.title}: ${found.found}  (${seconds} s)`);
  if (!process.env.EXTENSION_DIST) {
    mkdirSync(results, { recursive: true });
    writeFileSync(join(results, `${row}-${target.brand}-${target.id}-${round}.json`), JSON.stringify({ row, title: test.title, target, seconds, ...found }, null, 1));
  }
}

const browsers = (await targets()).filter(({ id }) => !values.in || id === values.in);
if (!chosen.length || !browsers.length)
  console.log(`nothing to run in a connected browser: ${chosen.length} tests chosen, ${browsers.length} browsers match`);
const starting = values.compare ? PortKit.start() : undefined;
for (const signal of ['SIGINT', 'SIGTERM', 'SIGHUP'] as const)
  process.on(signal, () => void Promise.resolve(running?.close()).then(() => starting).then(port => port?.stop()).finally(() => process.exit(1)));
const port = await starting;
for (let round = 1; round <= Number(values.times); round++) {
  for (const [row, test] of chosen) {
    for (const target of browsers)
      await run(row, test, new Kit(target), round);
    if (port && !test.needsExtension)
      await run(row, test, port.kit(), round);
  }
}
await port?.stop();
process.exit();
