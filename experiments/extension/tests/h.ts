// Group H: the delay the extension adds, and whether browserd's recorder and wait work over it.

import { setTimeout as sleep } from 'node:timers/promises';
import { chromium, type BrowserContext, type Page } from 'playwright-core';
import { act, prepare } from '../../wait/actions.ts';
import { CASES } from '../../wait/cases.ts';
import type { Action } from '../../wait/recording.ts';
import { classify } from '../../wait/score.ts';
import type { Site } from '../../wait/server.ts';
import { ADDRESS } from '../config.ts';
import { html, PortKit, type Found, type Kit, type Test } from '../kit.ts';
import { Recorder } from './h/recorder.ts';
import { Wire, type CdpEvent } from './h/wire.ts';

declare global {
  interface Window {
    __waitReady?: boolean;
    __waitDone?: number;
  }
}

const at = (times: number[], part: number) => [...times].sort((a, b) => a - b)[Math.min(times.length - 1, Math.floor(times.length * part))];
const median = (times: number[]) => at(times, 0.5);
const ms = (time?: number) => time?.toFixed(Math.abs(time) < 10 ? 1 : 0) ?? '?';
const spread = (times: number[]) => ({ median: median(times), p90: at(times, 0.9), p99: at(times, 0.99) });

async function bareTab(kit: Kit, url: string): Promise<{ wire: Wire, session: string, tabId?: number }> {
  const wire = await Wire.open(kit);
  const attached = new Promise<CdpEvent>(resolve => wire.heard.add(event => {
    if (event.method === 'Target.attachedToTarget')
      resolve(event);
  }));
  const { targetId } = await wire.call('Target.createTarget', { url, background: true });
  kit['_closing'].push(() => wire.call('Target.closeTarget', { targetId }));
  if (kit instanceof PortKit)
    await wire.call('Target.attachToTarget', { targetId, flatten: true });
  const { sessionId: session, targetInfo } = (await attached).params;
  // As Playwright has every tab: a hidden one is told it has the focus.
  await wire.call('Emulation.setFocusEmulationEnabled', { enabled: true }, session);
  while (!(await wire.call('Runtime.evaluate', { expression: `location.href !== 'about:blank' && document.readyState === 'complete'` }, session)).result.value)
    await sleep(50);
  return { wire, session, tabId: targetInfo.tabId };
}

const PAGE = html(`<title>H1</title><button onclick="this.textContent = 'clicked ' + ++n">click me</button><input>
  <table>${'<tr><td>name<td>city<td><a href="#">more</a>'.repeat(200)}</table><script>let n = 0</script>`);
const TWO_BROWSERS = '(another browser: headless Chrome with an empty profile)';

const small: Test = {
  title: 'the delay added to small commands',
  needsExtension: true,
  async run(kit) {
    const COUNT = 1000, ROUND = 50, BURST = 20;
    const { url } = await kit.serve(PAGE);
    const port = await PortKit.start();
    kit['_closing'].push(port.stop);
    const arms = { extension: await bareTab(kit, url), port: await bareTab(port.kit(), url) };
    const { root } = await arms.extension.wire.call('DOM.getDocument', { depth: 0 }, arms.extension.session);
    await arms.port.wire.call('DOM.getDocument', { depth: 0 }, arms.port.session); // or DOM.querySelector there has no nodes to search
    const mouse = (type: string) => ({ method: 'Input.dispatchMouseEvent', params: { type, x: 300, y: 10, button: 'left', clickCount: 1 } });
    const commands: { [name: string]: { method: string, params: object }[] } = {
      evaluate: [{ method: 'Runtime.evaluate', params: { expression: '1' } }],
      mouse: [mouse('mousePressed'), mouse('mouseReleased')],
      'DOM read': [{ method: 'DOM.querySelector', params: { nodeId: root.nodeId, selector: 'button' } }],
    };

    const took: { [what: string]: { extension: number[], port: number[] } } = {};
    const time = async (what: string, arm: 'extension' | 'port', run: () => Promise<unknown>) => {
      const start = performance.now();
      await run();
      (took[what] ??= { extension: [], port: [] })[arm].push(performance.now() - start);
    };
    // The arms take turns, so what else this Mac does falls on both alike.
    for (let round = 0; round < COUNT / ROUND; round++) {
      for (const arm of ['extension', 'port'] as const) {
        const { wire, session } = arms[arm];
        for (const [name, list] of Object.entries(commands)) {
          const send = (i: number) => wire.call(list[i % list.length].method, list[i % list.length].params, session);
          for (let i = 0; i < ROUND; i++)
            await time(name, arm, () => send(i));
          for (let i = 0; i < ROUND; i += BURST)
            await time(`${name} x${BURST}`, arm, () => Promise.all(Array.from({ length: BURST }, (_, i) => send(i))));
        }
        await time('one socket', arm, () => wire.ping());
        await time('no debugger', arm, () => wire.call('Browser.getVersion'));
      }
    }
    const { took: alone } = await kit.ask('hTime', { tabId: arms.extension.tabId, command: commands.evaluate[0], times: COUNT });

    const added = (what: string) => median(took[what].extension) - median(took[what].port);
    const socket = median(took['one socket'].extension), worker = median(took['no debugger'].extension);
    return {
      ok: Object.keys(commands).every(name => added(name) < 2),
      found: Object.keys(commands).map(name => {
        const { extension, port } = took[name];
        return `${name} ${ms(median(extension))} ms (p90 ${ms(at(extension, 0.9))}, p99 ${ms(at(extension, 0.99))}) against ${ms(median(port))} over a port, ${BURST} at once ${ms(median(took[`${name} x${BURST}`].extension))} against ${ms(median(took[`${name} x${BURST}`].port))}`;
      }).join('; ') + ` ${TWO_BROWSERS}. An evaluate's parts: client to relay ${ms(socket)}, relay to extension ${ms(worker - socket)}, chrome.debugger ${ms(median(alone))}`,
      data: Object.fromEntries([...Object.entries(took).map(([what, { extension, port }]) => [what, { extension: spread(extension), port: spread(port), count: extension.length }]),
        ['chrome.debugger alone', spread(alone)]]),
    };
  },
};

const STEP_MOST_MS = 50;
const steps: Test = {
  title: 'the delay added to whole steps',
  needsExtension: true,
  async run(kit) {
    const TIMES = 30;
    const { url } = await kit.serve(PAGE);
    const port = await PortKit.start();
    kit['_closing'].push(port.stop);
    const arms = { extension: await kit.tab(url), port: await port.kit().tab(url) };
    const kinds: { [name: string]: (page: Page, i: number) => Promise<unknown> } = {
      click: page => page.click('button'),
      fill: (page, i) => page.fill('input', `value ${i}`),
      ariaSnapshot: page => page.locator('body').ariaSnapshot(),
      screenshot: page => page.screenshot(),
    };
    const took: { [name: string]: { extension: number[], port: number[] } } = {};
    for (let i = -1; i < TIMES; i++) {
      for (const [name, step] of Object.entries(kinds)) {
        for (const arm of ['extension', 'port'] as const) {
          const start = performance.now();
          await step(arms[arm], i);
          if (i >= 0)
            (took[name] ??= { extension: [], port: [] })[arm].push(performance.now() - start);
        }
      }
    }
    return {
      ok: Object.values(took).every(({ extension, port }) => median(extension) - median(port) < STEP_MOST_MS),
      found: Object.entries(took).map(([name, { extension, port }]) =>
        `${name} ${ms(median(extension))} ms (p90 ${ms(at(extension, 0.9))}) against ${ms(median(port))} (${ms(at(port, 0.9))})`).join('; ') + ` ${TWO_BROWSERS}`,
      data: Object.fromEntries(Object.entries(took).map(([name, { extension, port }]) => [name, { extension: spread(extension), port: spread(port) }])),
    };
  },
};

async function share(kit: Kit): Promise<{ wire: Wire, context: BrowserContext }> {
  const wire = await Wire.open(kit);
  return { wire, context: (await chromium.connectOverCDP(wire.transport)).contexts()[0] };
}

async function openTab(kit: Kit, { wire, context }: { wire: Wire, context: BrowserContext }): Promise<{ page: Page, session: string, targetId: string, tabId?: number }> {
  let attached: any;
  const hear = ({ method, params }: CdpEvent) => {
    if (method === 'Target.attachedToTarget' && params.targetInfo.type === 'page')
      attached = params;
  };
  wire.heard.add(hear);
  const page = await context.newPage();
  kit['_closing'].push(() => Promise.race([page.close(), sleep(5000)]));
  wire.heard.delete(hear);
  page.setDefaultTimeout(10_000);
  const { sessionId: session, targetInfo: { targetId, tabId } } = attached;
  return { page, session, targetId, tabId };
}

const CASE_LONGEST_MS = 12_000;
const LATE_MOST_MS = 250;
const SITE_PORT = 4570 + Number(new URL(ADDRESS).port) - 9400; // so that runs of dev.ts do not meet

const REQUEST = ['Network.requestWillBeSent Fetch', 'Network.responseReceived Fetch', 'Network.loadingFinished'];
const NAVIGATION = ['Page.frameStartedNavigating', 'Network.requestWillBeSent Document', 'Network.responseReceived Document',
  'Page.frameNavigated', 'Page.lifecycleEvent DOMContentLoaded', 'Page.lifecycleEvent load'];
type Case = [id: string, variation: string, wanted: string[], ends?: 'early'];
const QUIET_CASES: Case[] = [
  ['c01', 'dead-button', []],
  ['c03', 'menu', ['changed main']],
  ['c06', 'default', [...REQUEST, 'changed main']],
  ['c08', 'default', [...REQUEST, ...REQUEST, ...REQUEST, 'changed main']],
  ['c11', 'debounce-30', [...REQUEST, 'changed main']],
  ['c13', 'click-1000', NAVIGATION],
  ['c14', 'ms-200', [...NAVIGATION.slice(0, -1), ...REQUEST, 'changed main']],
  ['c15', 'default', ['Page.navigatedWithinDocument', ...REQUEST, 'changed main']],
  ['c16', '302x2-100', [...NAVIGATION.slice(0, 2), NAVIGATION[1], ...NAVIGATION.slice(1)]],
  ['c17', 'refused', [...NAVIGATION.slice(0, 2), 'Network.loadingFailed Document', 'Page.frameNavigated']],
  ['c22', 'fetch-500-tick16', [...REQUEST, 'changed main']],
  ['c24', 'fetch-200', [...REQUEST, 'changed oopif']],
  ['c24', 'autocomplete', [...REQUEST, 'changed oopif'], 'early'],
];
const OUTSIDE_CASES: Case[] = [
  ['c18', 'blank-link', ['Page.windowOpen', 'Page.lifecycleEvent DOMContentLoaded']],
  ['c18', 'after-fetch', [...REQUEST, 'Page.windowOpen', 'Page.lifecycleEvent DOMContentLoaded']],
  ['c19', 'alert', ['Page.javascriptDialogOpening', 'Page.javascriptDialogClosed']],
  ['c20', 'ms-200', [...NAVIGATION.slice(0, 2), 'Page.downloadWillBegin']],
];

function missing(wanted: string[], heard: string[]): string[] {
  let from = 0;
  return wanted.filter(name => {
    const place = heard.indexOf(name, from);
    if (place >= 0)
      from = place + 1;
    return place < 0;
  });
}

type Ran = { case: string, outcome: string, right: boolean, missing: string[], over?: number, lags?: number[], opened?: string, [more: string]: unknown };

async function waitCase(kit: Kit, shared: Awaited<ReturnType<typeof share>>, { slots: [origins], marks: sent }: Site, [id, name, wanted, ends]: Case): Promise<Ran> {
  const run = `${id}-${name}-${kit.target.id}`;
  const variation = CASES.find(each => each.id === id)!.variations.find(each => each.name === name)!;
  const fill = (text: string) => text.replaceAll('{a}', origins.a).replaceAll('{b}', origins.b).replaceAll('{refused}', origins.refused).replaceAll('{run}', run);
  const query = new URLSearchParams(Object.entries({ ...variation.q, run }).map(([key, value]) => [key, fill(String(value))]));
  const action: Action = { ...variation.action, url: variation.action.url && fill(variation.action.url) };

  const { page, session, targetId } = await openTab(kit, shared);
  const recorder = await Recorder.on(shared.wire, session, targetId);
  const popups: Page[] = [];
  page.on('popup', popup => popups.push(popup));
  page.on('dialog', dialog => dialog.dismiss().catch(() => {}));
  await page.goto(`${origins.a}/pages/${variation.page}?${query}`);
  await page.waitForFunction(() => window.__waitReady);
  // A tab never drawn can drop its first input, which is B3's to answer; whether a screenshot works is B6's.
  await page.screenshot({ timeout: 4000 }).catch(() => {});
  const theirs = page as unknown as Parameters<typeof prepare>[0]; // ../wait/ has a Playwright of its own
  await prepare(theirs, action);
  // The downloads folder is the user's own here, where Playwright has its own over a port.
  const cancelled = variation.gt === 'download' && !(kit instanceof PortKit)
    ? kit.ask('hDownload', { from: `${origins.a}/` }).then(() => [], error => [`the download it was to cancel (${error.message})`]) : [];
  await sleep(200); // what the page did as it loaded ends before the action
  const cdp = { send: (method: string, params: object) => shared.wire.call(method, params, session) } as unknown as Parameters<typeof act>[1];
  const { recording, verdict, known } = await recorder.settle(action, () => act(theirs, cdp, action));
  await sleep(1500); // so an effect that comes after a wait that ended too early is still seen
  await recorder.read();

  const marks = await Promise.all([page, ...popups].flatMap(each => each.frames()).map(frame => frame.evaluate(() => window.__waitDone ?? 0).catch(() => 0)));
  const { actionStart, actionEnd } = recording;
  const truth = variation.mark === false ? actionEnd
    : variation.gt === 'download' ? Number(sent(run).download)
    : variation.gt === 'errorpage' ? actionStart + (recorder.log.find(({ name }) => name === 'Page.lifecycleEvent load')?.at ?? NaN)
    : Math.max(...marks.filter(mark => mark >= actionStart));
  recording.gt = Number.isFinite(truth) ? Math.max(actionEnd, truth) : null;
  recording.end = Date.now();
  // Judged by when the step went on, not by the end the rule gives, which it learns of only after the next read.
  const { outcome, over } = classify(recording, 'design1', { ...verdict, end: known }, LATE_MOST_MS);
  recorder.stop();
  await Promise.all([page, ...popups].map(each => each.close()));

  const place = (name: string) => recorder.log.findIndex(each => each.name === name);
  const tab = place('opened tab attached');
  const opened = tab < 0 || place('Page.windowOpen') < 0 ? undefined : `the tab ${id} ${name} opened was attached to ${recorder.log[tab].at - recorder.log[place('Page.windowOpen')].at} ms after, `
    + `and its document's request was ${place('Network.requestWillBeSent Document') < 0 ? 'never ' : ''}heard`;
  return { case: `${id} ${name}`, outcome, right: outcome === (ends ?? 'pass'), over: over ?? undefined, saw: verdict.saw, late: known - verdict.end!,
    missing: [...missing(wanted, recorder.log.map(({ name }) => name)), ...await cancelled],
    acted: actionEnd - actionStart, reads: spread(recorder.reads), lags: recorder.log.flatMap(({ lag }) => lag ?? []), opened, log: recorder.log };
}

const waits = (title: string, cases: Case[]): Test => ({
  title,
  async run(kit): Promise<Found> {
    const { start } = await import('../../wait/server.ts'); // not at the top: run.ts loads every test, and this needs ../wait's npm install
    const site = await start(SITE_PORT);
    kit['_closing'].push(site.close);
    const shared = await share(kit);
    const ran: Ran[] = [];
    for (const each of cases) {
      const stuck = sleep(CASE_LONGEST_MS).then(() => { throw new Error(`not done in ${CASE_LONGEST_MS / 1000} s`); });
      ran.push(await Promise.race([waitCase(kit, shared, site, each), stuck])
          .catch(error => ({ case: `${each[0]} ${each[1]}`, outcome: `failed: ${error.message.split('\n')[0]}`, right: false, missing: [] })));
    }
    const wrong = ran.filter(({ right }) => !right), unheard = ran.filter(({ missing }) => missing.length);
    const over = ran.filter(({ outcome }) => outcome !== 'early').flatMap(({ over }) => over ?? []), lags = ran.flatMap(({ lags }) => lags ?? []);
    return {
      ok: !wrong.length && !unheard.length,
      found: [`${ran.length - wrong.length} of ${ran.length} waits ended as the rule should`,
        ...wrong.map(each => `${each.case} ${each.outcome}`),
        `a step went on a median of ${ms(median(over))} ms after its effect (most ${ms(at(over, 1))})`,
        ...unheard.map(each => `${each.case} never heard ${each.missing.join(', ')} in order`),
        ...ran.flatMap(({ opened }) => opened ?? []),
        `a request's events came ${ms(median(lags))} ms after Chrome timed them (p99 ${ms(at(lags, 0.99))})`].join('; '),
      data: ran,
    };
  },
});

const order: Test = {
  title: 'every event comes, in order and before a later answer',
  async run(kit) {
    const COUNT = 1000, BURST = 20;
    const { url } = await kit.serve((request, response) =>
      request.url === '/' ? html('<title>H2</title><link rel=icon href="data:,">')(request, response) : response.writeHead(204).end());
    const { wire, session } = await bareTab(kit, url);
    await wire.call('Network.enable', {}, session);
    const sent: number[] = [], numbers = new Map<string, number>(), others = new Set<string>();
    const answered = new Set<number>(), ended = new Set<number>();
    let early = 0;
    wire.heard.add(({ method, params }) => {
      if (method === 'Network.requestWillBeSent' && !params.request.url.startsWith(`${url}n?`))
        others.add(params.requestId); // the page's own, or another extension's
      if (others.has(params.requestId))
        return;
      if (method === 'Network.requestWillBeSent') {
        const number = Number(new URL(params.request.url).search.slice(1));
        numbers.set(params.requestId, number);
        sent.push(number);
      }
      const later = { 'Network.responseReceived': answered, 'Network.loadingFinished': ended }[method];
      const number = numbers.get(params.requestId);
      if (later && number === undefined)
        early++;
      else
        later?.add(number!);
    });
    let overtook = 0;
    const fetchOne = async (number: number) => {
      await wire.call('Runtime.evaluate', { expression: `void fetch('/n?${number}')` }, session);
      if (!sent.includes(number))
        overtook++;
    };
    for (let i = 0; i < COUNT / 2; i++)
      await fetchOne(i);
    const alone = overtook;
    for (let i = COUNT / 2; i < COUNT; i += BURST)
      await Promise.all(Array.from({ length: BURST }, (_, j) => fetchOne(i + j)));
    for (let tries = 0; ended.size < COUNT && tries < 50; tries++)
      await sleep(100);
    const swapped = sent.filter((number, i) => i && number < sent[i - 1]).length;
    return {
      ok: !overtook && !early && !swapped && [sent.length, answered.size, ended.size].every(count => count === COUNT),
      found: `of ${COUNT} fetches, half of them ${BURST} at once, ${sent.length} were heard to start, ${answered.size} to be answered and ${ended.size} to end; ${swapped} out of order, ${early} heard to end before they started; the answer to the command overtook its own event ${alone} times one at a time and ${overtook - alone} times in bursts`,
    };
  },
};

const frames: Test = {
  title: 'a cross-site frame is heard from its start',
  async run(kit) {
    const COUNT = 10;
    const { url, other } = await kit.serve((request, response) => ({
      '/': html('<title>H2</title>'),
      '/frame': html(`<body>text<script>fetch('/first')</script>`),
    }[request.url!] ?? ((_, response) => response.writeHead(204).end()))(request, response));
    const connection = await share(kit);
    const { page, session, targetId } = await openTab(kit, connection);
    const recorder = await Recorder.on(connection.wire, session, targetId);
    await page.goto(url);
    recorder.begin();
    for (let i = 0; i < COUNT; i++) {
      await page.evaluate(src => new Promise(loaded => document.body.append(Object.assign(document.createElement('iframe'), { src, onload: loaded }))), `${other}frame`);
      await recorder.read();
    }
    const first = recorder.log.filter(({ name }) => name === 'Network.requestWillBeSent Fetch').length;
    const parsed = new Set(recorder.events.filter(({ type, frame }) => type === 'mut' && frame === 'oopif').map(({ els }) => els[0].split(':')[0])).size;
    return { ok: first === COUNT && parsed === COUNT, found: `of ${COUNT} frames added to a page, the first request was heard of ${first} and the first change of ${parsed}` };
  },
};

const tried = (promise: Promise<unknown>) => promise.then(() => 'allowed', error => error.message.split('\n')[0]);

const second: Test = {
  title: 'a second CDP session on one tab',
  async run(kit) {
    const { url } = await kit.serve(html('<title>H3</title>'));
    const shared = await share(kit);
    const { page, session, targetId, tabId } = await openTab(kit, shared);
    await page.goto(url);
    const ways: { [way: string]: string } = {
      newCDPSession: await tried(page.context().newCDPSession(page)),
      ...kit instanceof PortKit ? {} : await kit.ask('hAttachAgain', { tabId, targetId }),
      "today's recorder's Browser.getWindowForTarget": await tried(shared.wire.call('Browser.getWindowForTarget', {}, session)),
      'the same session beside Playwright': await tried(shared.wire.call('Target.getTargetInfo', {}, session)),
    };
    const still = await page.title() === 'H3';
    return { ok: still && ways['the same session beside Playwright'] === 'allowed', found: `${Object.entries(ways).map(([way, answer]) => `${way}: ${answer}`).join('; ')}. The first session ${still ? 'went on' : 'BROKE'}` };
  },
};

const SLOWER_MOST_MS = 10;
// Which page is clicked first alternates, and the first one is slower.
const perPair = (took: number[]) => took.flatMap((time, i) => i % 2 ? [(time + took[i - 1]) / 2] : []);
const TODAYS_NETWORK = { maxTotalBufferSize: 0, maxResourceBufferSize: 0, maxPostDataSize: 0 };
const both: Test = {
  title: 'the recorder and Playwright on one connection',
  async run(kit) {
    const TIMES = 40;
    let served = 0;
    const { url } = await kit.serve((request, response) => {
      if (request.url === '/')
        return html(`<title>H3</title><link rel=icon href="data:,"><button>go</button><p></p><script>let n = 0;
          document.querySelector('button').onclick = async () => { document.querySelector('p').textContent = await (await fetch('/n?' + ++n)).text(); }</script>`)(request, response);
      response.end(`answer ${++served}`);
    });
    const connection = await share(kit);
    const { wire } = connection;
    const shared = await openTab(kit, connection);
    const pages: { [arm: string]: { page: Page, recorder?: Recorder, took: number[], bodies: number } } = {
      alone: { page: (await openTab(kit, connection)).page, took: [], bodies: 0 },
      shared: { page: shared.page, recorder: await Recorder.on(wire, shared.session, shared.targetId), took: [], bodies: 0 },
    };
    if (kit instanceof PortKit) {
      const { page, targetId } = await openTab(kit, connection);
      const own = await Wire.open(kit);
      const { sessionId } = await own.call('Target.attachToTarget', { targetId, flatten: true });
      await own.call('Page.enable', {}, sessionId);
      await own.call('Page.setLifecycleEventsEnabled', { enabled: true }, sessionId);
      await own.call('Network.enable', TODAYS_NETWORK, sessionId);
      pages['its own connection'] = { page, recorder: await Recorder.on(own, sessionId, targetId), took: [], bodies: 0 };
    }
    let reading = true, turn: Page | undefined;
    const readers = [];
    for (const { page, recorder } of Object.values(pages)) {
      await page.goto(url);
      page.setDefaultTimeout(3_000);
      recorder?.begin();
      if (recorder)
        // A read that fails ends its reader, and what that misses shows in the counts.
        readers.push((async () => { for (; reading; await sleep(20)) if (turn === page) await recorder.read(); })().catch(() => {}));
    }
    const step = async (page: Page) => {
      const [answered] = await Promise.all([page.waitForResponse(/n\?/), page.click('button')]);
      return (await answered.text()).startsWith('answer');
    };
    const turns = Object.values(pages);
    for (let i = 0; i < TIMES; i++) {
      turns.push(turns.shift()!);
      for (const each of turns) {
        turn = each.page;
        const start = performance.now();
        each.bodies += Number(await step(each.page).catch(() => false));
        each.took.push(performance.now() - start);
      }
    }
    await sleep(300);
    reading = false;
    await Promise.all(readers);
    await Promise.all(Object.values(pages).map(({ recorder }) => recorder?.read().catch(() => {})));

    const heard = Object.entries(pages).filter(([, { recorder }]) => recorder).map(([arm, { recorder, took, bodies }]) => ({
      arm, bodies, slower: median(perPair(took).map((time, i) => time - perPair(pages.alone.took)[i])), reads: spread(recorder!.reads),
      requests: recorder!.events.filter(({ phase }) => phase === 'start').length, answers: recorder!.events.filter(({ phase }) => phase === 'response').length,
      changes: recorder!.events.filter(({ type }) => type === 'mut').length }));
    await wire.call('Network.enable', TODAYS_NETWORK, shared.session);
    const kept = await step(shared.page).catch(() => false);
    return {
      ok: heard.every(({ bodies, slower, requests, answers, changes }) =>
        [bodies, requests, answers, changes].every(count => count === TIMES) && slower < SLOWER_MOST_MS),
      found: heard.map(({ arm, bodies, slower, requests, answers, changes, reads }) =>
        `${arm === 'shared' ? 'on one connection' : `on ${arm}`}, ${TIMES} clicks: the recorder heard ${requests} requests, ${answers} answers and ${changes} changes, Playwright read ${bodies} bodies, a click took ${ms(Math.abs(slower))} ms ${slower < 0 ? 'less' : 'more'} than without it, a read of the page ${ms(reads.median)} ms`).join('; ')
        + `. If the recorder sends today's Network.enable there, Playwright can ${kept ? 'still' : 'no longer'} read a body`,
      data: { heard, took: Object.fromEntries(Object.entries(pages).map(([arm, { took }]) => [arm, took])) },
    };
  },
};

export const tests: { [row: string]: Test } = {
  h1a: small,
  h1b: steps,
  h2a: waits("the wait's cases, a page at a time", QUIET_CASES),
  h2b: { ...waits("the wait's cases that open a tab, a dialog or a download", OUTSIDE_CASES),
    user: 'Leave the Mac alone for half a minute. Two tabs may come to the front and go again.' },
  h2c: order,
  h2d: frames,
  h3a: second,
  h3b: both,
};
