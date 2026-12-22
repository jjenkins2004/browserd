// Group E: staying connected. The relay's list of browsers shows whether the extension's worker is running; asking the
// extension itself would keep Chrome from stopping it.

import { execFileSync, spawn } from 'node:child_process';
import type { AddressInfo } from 'node:net';
import { cpus, loadavg } from 'node:os';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import type { Page } from 'playwright-core';
import { WebSocketServer } from 'ws';
import { ADDRESS, TOKEN } from '../config.ts';
import { html, Kit, targets, type Found, type Test } from '../kit.ts';

const IN_DEV_CHROME = !!process.env.EXTENSION_DIST;
const RELAY = new URL(ADDRESS);
const CHROMES_IDLE_LIMIT_MS = 30_000;
const QUIET_MS = CHROMES_IDLE_LIMIT_MS + 40_000;
const MOST_SECONDS_AWAY = 30;
const CLIFF_OF_A_HIDDEN_TAB_PX = 16_384;
const OVER_CHROMES_20_MB_LIMIT = '50 MB body';
const MiB = 2 ** 20;

async function connectedSince(kit: Kit): Promise<string | undefined> {
  const all = await targets().catch(() => []);
  return (all.find(({ id }) => id === kit.target.id) as { since: string } | undefined)?.since;
}

async function secondsUntil(ms: number, check: () => Promise<boolean>): Promise<number | undefined> {
  const start = performance.now();
  while (performance.now() - start < ms) {
    if (await check())
      return seconds(performance.now() - start);
    await sleep(50);
  }
}

const untilConnected = (kit: Kit, ms = 60_000) => secondsUntil(ms, async () => await connectedSince(kit) !== undefined);
const seconds = (ms: number) => Math.round(ms / 100) / 10;
const pngHeight = (png: Buffer) => png.readUInt32BE(20);
const median = (all: number[]) => all.toSorted((a, b) => a - b)[Math.floor(all.length / 2)];

const stillAnswers = (page: Page, title: string) => Promise.race([page.title().then(now => now === title, () => false), sleep(10_000, false)]);

async function closeTabAndSession(page: Page): Promise<void> {
  await page.close();
  await page.context().browser()!.close();
}

async function secondsOfDrops(kit: Kit, ms: number): Promise<number[]> {
  const start = performance.now();
  const dropped: number[] = [];
  for (let last = await connectedSince(kit); performance.now() - start < ms; await sleep(500)) {
    const now = await connectedSince(kit);
    if (last && now !== last)
      dropped.push(seconds(performance.now() - start));
    last = now;
  }
  return dropped;
}

async function loseWorkerWithTwoTabsOpen(kit: Kit, kill: () => Promise<unknown>, longest = 100_000): Promise<Found> {
  const { url } = await kit.serve(html('<input id=text>'));
  await kit.ask('eCloseTabsIn', { url, minutes: 5 });
  const browser = await kit.session();
  const pages = [await browser.contexts()[0].newPage(), await browser.contexts()[0].newPage()];
  for (const page of pages) {
    page.setDefaultTimeout(5000);
    await page.goto(url);
    await page.fill('#text', 'kept');
  }
  const running = pages[0].evaluate(() => new Promise(() => {})).catch(error => error.message.split('\n')[0]);
  const before = await kit.ask('eWorker');
  const since = await connectedSince(kit);

  const kills = kill().then(() => 'answered', error => error.message);
  const stopped = await secondsUntil(longest, async () => await connectedSince(kit) !== since);
  if (stopped === undefined)
    return { ok: false, found: `the worker was not stopped in ${longest / 1000} s`, data: { kills: await Promise.race([kills, 'nothing']) } };
  const back = await untilConnected(kit);
  if (back === undefined)
    return { ok: false, found: `not connected again 60 s after its worker stopped; the test's 2 tabs may still be open, at ${url}` };
  const after = await kit.ask('eWorker');
  const tabs = await kit.ask('eTabs', { url });
  const kept = await Promise.all(pages.map(page => page.inputValue('#text').catch(error => `lost: ${error.message.split('\n')[0]}`)));
  const works = kept.every(value => value === 'kept');
  if (!works)
    await kit.ask('eCloseTabs', { url });
  const next = await (await kit.tab(url)).locator('#text').count() === 1;
  return {
    ok: works && next && back <= MOST_SECONDS_AWAY,
    found: `stopped after ${stopped} s, connected again ${back} s later; ${tabs.length} of 2 tabs still open, `
      + `${tabs.filter((tab: any) => tab.attached).length} with the debugger on; the session ${works ? 'goes on' : 'lost them'}; a new session ${next ? 'works' : 'FAILS'}`,
    data: { kept, running: await Promise.race([running, sleep(1000, 'never told')]), told: !browser.isConnected(), before, after, tabs },
  };
}

async function restartDevRelay(): Promise<void> {
  process.kill(Number(execFileSync('lsof', ['-ti', `tcp:${RELAY.port}`, '-sTCP:LISTEN'], { encoding: 'utf8' })));
  await sleep(1000);
  const relay = spawn('node', [join(import.meta.dirname, '../relay.ts')], { stdio: 'ignore' });
  process.on('exit', () => relay.kill());
}

async function withEchoServer(run: (port: number) => Promise<Found>): Promise<Found> {
  const servers: WebSocketServer[] = [];
  let port = 0;
  for (const host of ['127.0.0.1', '::1']) {
    const server = new WebSocketServer({ port, host, maxPayload: 0 });
    servers.push(server);
    server.on('connection', socket => socket.on('message', data => socket.send(data.toString())));
    await new Promise<void>((listening, failed) => server.on('listening', listening).on('error', failed));
    port = (server.address() as AddressInfo).port;
  }
  try {
    return await run(port);
  } finally {
    for (const server of servers)
      server.close();
  }
}

const QUEUE_PAGE = html(`<title>queue</title><button onclick="this.textContent=text.value">press</button><input id=text><ul>${'<li><a href="#">a link</a> and text</li>'.repeat(300)}</ul>`);

async function msOfQueue(page: Page, url: string, who: string): Promise<number> {
  const start = performance.now();
  await page.goto(url);
  const rows = (await page.locator('body').ariaSnapshot()).split('listitem').length - 1;
  await page.locator('#text').pressSequentially(who);
  await page.click('button');
  const said = await page.textContent('button');
  const { length } = await page.screenshot();
  if (rows !== 300 || said !== who || length < 1000)
    throw new Error(`session ${who} read ${rows} rows and "${said}"`);
  return performance.now() - start;
}

export const tests: { [row: string]: Test } = {
  e1a: {
    title: 'the worker lives while no tab is attached, with the ping',
    needsExtension: true,
    async run(kit: Kit) {
      const before = await kit.ask('eWorker');
      const idle = await secondsOfDrops(kit, QUIET_MS);
      await closeTabAndSession(await kit.tab('about:blank'));
      const closed = await secondsOfDrops(kit, QUIET_MS);
      const after = await kit.ask('eWorker');
      return {
        ok: after.id === before.id && !idle.length && !closed.length,
        found: `idle for ${QUIET_MS / 1000} s: ${idle.length ? `STOPPED at ${idle.join(', ')} s` : 'lived'}; after its last tab closed: ${closed.length ? `STOPPED at ${closed.join(', ')} s` : 'lived'}`,
        data: { idle, closed, before, after },
      };
    },
  },
  e1b: {
    title: 'the worker without the ping',
    needsExtension: true,
    longest: 420_000,
    async run(kit: Kit) {
      const { url } = await kit.serve(html('<title>quiet</title>'));
      const found: { [state: string]: number[] } = {};
      const minutes = QUIET_MS / 60_000;
      // The attached tab comes last: it stays open until the test ends.
      for (const [state, tab, alarm] of [['no tab', 'none', minutes], ['no tab, with the 30 s alarm', 'none', 0.5],
        ['its last tab just closed', 'closed', minutes], ['a tab attached', 'open', minutes]] as const) {
        const page = tab === 'none' ? undefined : await kit.tab(url);
        if (tab === 'closed')
          await closeTabAndSession(page!);
        await kit.ask('eHoldAlarm', { minutes: alarm });
        const response = await fetch(`http://${RELAY.host}/quiet/${kit.target.id}?ms=${QUIET_MS}&token=${TOKEN}`);
        if (!response.ok)
          throw new Error('this relay has no /quiet, which holds back its ping');
        found[state] = await secondsOfDrops(kit, QUIET_MS);
        await untilConnected(kit);
      }
      await kit.ask('eCloseTabs', { url });
      const aStopIsSeen = found['no tab'].length > 0;
      return {
        ok: found['a tab attached'].length ? false : aStopIsSeen || 'look',
        found: Object.entries(found).map(([state, at]) => `${state}: ${at.length ? `stopped at ${at.join(', ')} s` : 'lived'}`).join('; '),
        data: { found, ...await kit.ask('eWorker') },
      };
    },
  },
  e1c: {
    title: 'the worker over 2 hours',
    user: 'nothing to do, but the Mac must stay awake for 2 hours: run caffeinate -i in another terminal, and stop it when this test ends.',
    needsExtension: true,
    longest: 130 * 60_000,
    async run(kit: Kit) {
      const { url } = await kit.serve(html('<title>quiet</title>'));
      const before = await kit.ask('eWorker');
      const rounds: object[] = [];
      let bad = 0;
      for (let round = 0; round < 12; round++) {
        const state = ['no tab', 'a tab attached', 'its last tab just closed'][round % 3];
        const page = state === 'no tab' ? undefined : await kit.tab(url);
        if (state === 'its last tab just closed')
          await closeTabAndSession(page!);
        const dropped = await secondsOfDrops(kit, 10 * 60_000);
        const answers = state !== 'a tab attached' || await stillAnswers(page!, 'quiet');
        if (state === 'a tab attached') {
          await Promise.race([closeTabAndSession(page!).catch(() => {}), sleep(5000)]);
          await untilConnected(kit);
          await kit.ask('eCloseTabs', { url });
        }
        bad += Number(!!dropped.length || !answers);
        rounds.push({ state, dropped, answers });
      }
      const after = await kit.ask('eWorker');
      return {
        ok: !bad && after.id === before.id,
        found: `${bad} of 12 quiet spells of 10 minutes had a stop or a tab that no longer answered; ${after.workers.length - before.workers.length} new workers`,
        data: { rounds, before, after },
      };
    },
  },
  e2a: {
    title: 'Chrome killing the worker with tabs open',
    needsExtension: true,
    run: (kit: Kit) => loseWorkerWithTwoTabsOpen(kit, () => kit.ask('eHang', { ms: 110_000 }), 110_000),
  },
  e2b: {
    title: 'the user stopping the worker with tabs open',
    user: 'within 2 minutes, open chrome://serviceworker-internals, find chrome-extension://ldggenlifpgakibbolaefjbajcmchlgj/ on it, and press its Stop button.',
    needsExtension: true,
    longest: 240_000,
    run: (kit: Kit) => loseWorkerWithTwoTabsOpen(kit, async () => {}, 120_000),
  },
  e3a: {
    title: 'the relay restarting with a tab open',
    user: IN_DEV_CHROME ? undefined : 'within 2 minutes, stop the relay (Ctrl+C where node relay.ts runs) and start it again.',
    needsExtension: true,
    longest: 240_000,
    async run(kit: Kit) {
      const { url } = await kit.serve(html('<title>open</title>'));
      await kit.ask('eCloseTabsIn', { url, minutes: 5 });
      const page = await kit.tab(url);
      const restarted = IN_DEV_CHROME ? restartDevRelay() : undefined;
      const down = await secondsUntil(120_000, async () => !await connectedSince(kit));
      if (down === undefined)
        return { ok: 'look', found: 'the relay was not stopped in 2 minutes' };
      const up = await secondsUntil(60_000, () => targets().then(() => true, () => false));
      const back = await untilConnected(kit);
      await restarted;
      if (back === undefined)
        return { ok: false, found: `not connected ${up === undefined ? '2 minutes after the relay was stopped' : '60 s after the relay was back'}` };
      const tabs = await kit.ask('eTabs', { url });
      const goesOn = await stillAnswers(page, 'open');
      if (!goesOn)
        await kit.ask('eCloseTabs', { url });
      return {
        ok: back <= MOST_SECONDS_AWAY,
        found: `connected ${back} s after the relay was back; the session ${goesOn ? 'goes on' : 'is lost'}, and its tab was ${tabs.length ? 'left open' : 'closed'}`,
        data: { up, tabs, worker: await kit.ask('eWorker') },
      };
    },
  },
  e3b: {
    title: 'the Mac sleeping with a tab open',
    user: 'within 5 minutes, put the Mac to sleep from the Apple menu, leave it for 2 minutes, then wake and unlock it.',
    needsExtension: true,
    longest: 900_000,
    async run(kit: Kit) {
      const { url } = await kit.serve(html('<title>open</title>'));
      await kit.ask('eCloseTabsIn', { url, minutes: 16 });
      const page = await kit.tab(url);
      const before = await kit.ask('eWorker');
      const since = await connectedSince(kit);
      let slept = 0;
      for (let last = Date.now(), tries = 0; slept < 20_000 && tries < 300; tries++) {
        await sleep(1000);
        slept = Date.now() - last;
        last = Date.now();
      }
      if (slept < 20_000)
        return { ok: 'look', found: 'the Mac did not sleep' };
      const answered = await secondsUntil(10_000, () => stillAnswers(page, 'open'));
      await sleep(QUIET_MS); // a worker can stop some seconds after the Mac wakes
      const dropped = await connectedSince(kit) !== since;
      const back = await untilConnected(kit);
      if (back === undefined)
        return { ok: false, found: `not connected 60 s after ${seconds(slept)} s asleep; the test's tab may still be open, at ${url}` };
      const goesOn = answered !== undefined && await stillAnswers(page, 'open');
      const tabs = await kit.ask('eTabs', { url });
      if (!goesOn)
        await kit.ask('eCloseTabs', { url });
      const after = await kit.ask('eWorker');
      return {
        ok: goesOn,
        found: `after ${seconds(slept)} s asleep the session ${answered === undefined ? 'is lost' : `answered in ${answered} s${goesOn ? '' : ' and WAS LOST after that'}`}; its worker ${after.id === before.id ? 'is the same' : 'is a new one'}; the connection ${dropped ? 'DROPPED' : 'held'}`,
        data: { before, after, tabs },
      };
    },
  },
  e3c: {
    title: 'the browser restarting with a tab open',
    user: 'within 5 minutes, quit this browser completely (Cmd+Q) and open it again.',
    needsExtension: true,
    longest: 900_000,
    async run(kit: Kit) {
      const { url } = await kit.serve(html('<title>open</title>'));
      await kit.ask('eCloseTabsIn', { url, minutes: 16 });
      const page = await kit.tab(url);
      if (await secondsUntil(300_000, async () => !await connectedSince(kit)) === undefined)
        return { ok: 'look', found: 'the browser was not quit in 5 minutes' };
      const away = await untilConnected(kit, 300_000);
      if (away === undefined)
        return { ok: false, found: `not connected 5 minutes after the browser quit, and it may have opened the test's tab again, at ${url}` };
      const forTheBrowserToRestoreTabs = 5000;
      await sleep(forTheBrowserToRestoreTabs);
      const { workers } = await kit.ask('eWorker');
      const took = seconds(Date.parse((await connectedSince(kit))!) - workers[0].started);
      const tabs = await kit.ask('eTabs', { url });
      if (tabs.length)
        await kit.ask('eCloseTabs', { url });
      const told = await page.title().catch(error => error.message.split('\n')[0]);
      return {
        ok: away <= MOST_SECONDS_AWAY || 'look',
        found: `connected ${away} s after the browser quit and ${took} s after its first worker started, which ${workers[0].woke ?? 'an unknown event'} woke; the browser opened ${tabs.length} of the session's 1 tab again${tabs.length ? ', now closed' : ''}`,
        data: { told, workers, tabs },
      };
    },
  },
  e3d: {
    title: 'the extension reloading, as an update of it does, with tabs open',
    needsExtension: true,
    longest: 200_000, // keeps it out of group runs: with Developer mode off, Chrome disables a reloaded extension
    run: (kit: Kit) => loseWorkerWithTwoTabsOpen(kit, () => kit.ask('reload')),
  },
  e4: {
    title: 'reaching 127.0.0.1 without the user being asked',
    needsExtension: true,
    run: (kit: Kit) => withEchoServer(async port => {
      const names = ['local-network-access', 'local-network', 'loopback-network'];
      const extension = await kit.ask('eLocalNetwork', { names });
      const page = await kit.tab('https://example.com/');
      const site = await page.evaluate(names => Promise.all(names.map(
          name => navigator.permissions.query({ name: name as PermissionName }).then(({ state }) => `${name} ${state}`, () => `${name} unknown`))), names);
      const sockets: { [host: string]: any } = Object.fromEntries(await Promise.all(['127.0.0.1', 'localhost', '[::1]'].map(
          async host => [host, await kit.ask('eTimeEcho', { url: `ws://${host}:${port}/` })])));
      const nothingHeldThemUp = Object.values(sockets).every(({ echoedSize, openedMs }) => echoedSize === 1 && openedMs < 1000);
      return {
        ok: nothingHeldThemUp,
        found: `the extension's sockets opened in ${Object.entries(sockets).map(([host, { openedMs, closeCode }]) => `${openedMs === undefined ? `NEVER (${closeCode})` : `${openedMs} ms`} on ${host}`).join(', ')}; a public page's own permission is: ${site.join(', ')}`,
        data: { extension, site, sockets },
      };
    }),
  },
  e5: {
    title: 'several sessions at once',
    async run(kit: Kit) {
      const { url } = await kit.serve(QUEUE_PAGE);
      const [processesWaiting] = loadavg();
      const rounds: { sessions: number, ms: number, slowest: number }[] = [];
      for (const sessions of [1, 3, 6, 12, 1]) {
        const pages = await Promise.all(Array.from({ length: sessions }, () => kit.tab(url)));
        const times = await Promise.all(pages.map(async (page, i) => {
          const took: number[] = [];
          for (let time = 0; time <= Math.max(3, 9 / sessions); time++)
            took.push(await msOfQueue(page, url, `s${i}t${time}`));
          const [, ...onceWarm] = took;
          return onceWarm;
        }));
        await Promise.all(pages.map(closeTabAndSession));
        rounds.push({ sessions, ms: Math.round(median(times.flat())), slowest: Math.round(Math.max(...times.flat())) });
      }
      const alone = (rounds[0].ms + rounds[4].ms) / 2;
      const six = rounds[2].ms / alone;
      return {
        ok: six <= 1.5 || (processesWaiting > cpus().length && 'look'),
        found: `a queue took ${rounds.map(({ sessions, ms }) => `${ms} ms with ${sessions}`).join(', ')}; ${six.toFixed(1)} times as long with 6 as alone, on a Mac with ${processesWaiting.toFixed(0)} processes waiting`,
        data: rounds,
      };
    },
  },
  e6a: {
    title: 'large messages each way',
    async run(kit: Kit) {
      const { url } = await kit.serve(html('<title>big</title>'));
      const other = await kit.tab(url);
      const results: { [size: string]: { ms?: number, wrong?: string, othersWaited: number } } = {};
      for (const size of [1, 10, 50, 99, 101]) {
        for (const way of ['from', 'to']) {
          const page = await kit.tab(url); // not shared: too large a message ends its session
          const text = '0123456789abcdef'.repeat(size * MiB / 16);
          let done = false;
          let othersWaited = 0;
          const waits = (async () => {
            while (!done) {
              const start = performance.now();
              await other.title();
              othersWaited = Math.max(othersWaited, Math.round(performance.now() - start));
            }
          })().catch(error => `the other session was lost: ${error.message.split('\n')[0]}`);
          const start = performance.now();
          const arrives = way === 'from'
            ? page.evaluate(times => '0123456789abcdef'.repeat(times), text.length / 16).then(got => got === text)
            : page.evaluate(({ got, times }) => got === '0123456789abcdef'.repeat(times), { got: text, times: text.length / 16 });
          const wrong = await Promise.race([arrives, sleep(30_000, 'NO ANSWER in 30 s')])
              .then(whole => whole === true ? undefined : whole || 'CHANGED on the way', error => error.message.split('\n')[0]);
          const ms = Math.round(performance.now() - start);
          done = true;
          const lost = await waits;
          results[`${size} MiB ${way} the page`] = { ms, wrong: wrong ?? (lost || undefined), othersWaited };
          await Promise.race([closeTabAndSession(page).catch(() => {}), sleep(5000)]);
        }
      }
      const bad = Object.entries(results).filter(([, { wrong }]) => wrong);
      const { ms, othersWaited } = results['50 MiB from the page'];
      return {
        ok: !bad.length,
        found: `${bad.length ? bad.map(([what, { wrong }]) => `${what}: ${wrong}`).join('; ') : 'all arrived whole, up to 101 MiB'}; 50 MiB from the page took ${ms} ms and kept another session waiting ${othersWaited} ms`,
        data: results,
      };
    },
  },
  e6b: {
    title: 'long screenshots, large bodies and a 30,000-element snapshot',
    async run(kit: Kit) {
      const row = '<li><b>bold</b> <a href="#">link</a></li>';
      const { url } = await kit.serve((request, response) => request.url!.startsWith('/body')
        ? response.writeHead(200, { 'content-type': 'text/plain' }).end('x'.repeat(Number(request.url!.slice(5)) * 1e6))
        : html(`<style>body { margin: 0 } li { height: 2px; overflow: hidden; background: linear-gradient(90deg, red, blue) }</style><ul>${row.repeat(10_000)}</ul>`)(request, response));
      const page = await kit.tab(url);
      page.setDefaultTimeout(20_000);
      const times: { [what: string]: string } = {};
      const time = async (what: string, run: () => Promise<boolean>) => {
        const start = performance.now();
        const whole = await run().then(whole => whole ? '' : ' but NOT WHOLE', error => ` and FAILED: ${error.message.split('\n')[0]}`);
        times[what] = `${Math.round(performance.now() - start)} ms${whole}`;
      };
      await time('snapshot', async () => (await page.locator('body').ariaSnapshot()).split('- link').length - 1 === 10_000);
      for (const size of [5, 15, 50]) {
        await time(`${size} MB body`, async () => {
          const [response] = await Promise.all([page.waitForResponse(`${url}body${size}`), page.evaluate(async path => { await (await fetch(path)).text(); }, `/body${size}`)]);
          return (await response.body()).length === size * 1e6;
        });
      }
      const scale = await page.evaluate(() => devicePixelRatio);
      for (const height of [CLIFF_OF_A_HIDDEN_TAB_PX, 17_000]) {
        const clip = { x: 0, y: 0, width: 700, height: height / scale };
        await time(`${height} px screenshot`, async () => pngHeight(await page.screenshot({ fullPage: true, clip })) === height);
      }
      const failed = Object.keys(times).filter(what => /NOT|FAILED/.test(times[what]));
      return {
        ok: failed.some(what => what !== OVER_CHROMES_20_MB_LIMIT) ? false : !failed.length || 'look',
        found: Object.entries(times).map(([what, said]) => `${what} in ${said}`).join(', '),
        data: { times, scale },
      };
    },
  },
  e6c: {
    title: 'large messages on the socket alone, without the relay or the debugger',
    needsExtension: true,
    run: (kit: Kit) => withEchoServer(async port => {
      const results: { [size: string]: any } = {};
      for (const size of [1, 50, 101])
        results[`${size} MiB`] = await kit.ask('eTimeEcho', { url: `ws://127.0.0.1:${port}/`, size: size * MiB });
      return {
        ok: Object.entries(results).every(([size, { echoedSize }]) => echoedSize === parseInt(size) * MiB),
        found: Object.entries(results).map(([size, { echoedSize, endedMs, closeCode }]) => `${size} there and back ${echoedSize ? `in ${endedMs} ms` : `NEVER (closed: ${closeCode})`}`).join(', '),
        data: results,
      };
    }),
  },
  e7: {
    title: 'each request reaching its own profile (opens a tab in every connected one, --in or not)',
    needsExtension: true,
    async run(kit: Kit) {
      const { url } = await kit.serve(html('<title>whose</title>'));
      const kits = (await targets()).map(target => new Kit(target));
      try {
        const profiles = await Promise.all(kits.map(each => each.ask('eProfile')));
        await Promise.all(kits.map(each => each.tab(url + each.target.id)));
        const tabs = await Promise.all(kits.map(each => each.ask('eTabs', { url })));
        const wrong = kits.filter(({ target }, i) => profiles[i].id !== target.id
          || tabs[i].map((tab: any) => tab.url).join() !== url + target.id);
        const names = kits.map(({ target }) => `${target.brand} ${target.id}`).join(', ');
        return {
          ok: wrong.length ? false : kits.length > 1 || 'look',
          found: wrong.length ? `${wrong.length} of ${names} answered as another`
            : kits.length > 1 ? `${names}: each answered as itself and opened its own tab` : `only ${names} is connected: connect another profile`,
          data: { profiles, tabs },
        };
      } finally {
        await Promise.all(kits.map(each => each.close()));
      }
    },
  },
};
