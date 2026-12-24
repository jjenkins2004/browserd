// Group B of unknowns.md: agents work in the background, at full speed, and nothing they do comes in front.

import type { RequestListener } from 'node:http';
import { setTimeout as sleep } from 'node:timers/promises';
import type { Browser, Page } from 'playwright-core';
import { html, type Found, type Kit, type Test } from '../kit.ts';
import { Front, TAB_SETTLE, told } from './b/front.ts';
import { clickOpeningHidden } from './b/openHidden.ts';
import { Raw, type Command, type RawTab } from './b/raw.ts';

const median = (all: number[]) => Math.round(all.toSorted((a, b) => a - b)[Math.floor(all.length / 2)]);
const until = async (ms: number, done: () => Promise<boolean>) => {
  for (const end = Date.now() + ms; Date.now() < end; await sleep(500)) {
    if (await done())
      return true;
  }
  return false;
};

const screenLocked = (front: Front) => front.appAtStart === 'loginwindow';
const judged = (front: Front, ok: boolean) => ok && screenLocked(front) ? 'look' : ok;

const STEPS_PAGE = `<title>steps</title><button>press</button><input id=text value=hello><input id=check type=checkbox><input id=file type=file>
<select><option>one<option>two</select><a href="?linked">link</a><button id=alert onclick="alert(1)">alert</button><div id=drag draggable=true>drag</div><div id=drop>drop</div>
<div id=area contenteditable>words</div><iframe srcdoc="<button>inside</button>"></iframe><div style="height:3000px"></div><p id=end>end`;

const steps = (kit: Kit, url: string, other: string): [string, () => Promise<unknown>, settle?: number][] => {
  let session: Browser, page: Page, second: Page;
  return [
    ['connect', async () => session = await kit.session()],
    ['open a tab', async () => (page = await session.contexts()[0].newPage()).setDefaultTimeout(5000), TAB_SETTLE],
    ['go to a page', () => page.goto(url)],
    ['read the page', () => page.locator('body').ariaSnapshot()],
    ['click', () => page.click('button')],
    ['double click', () => page.dblclick('button')],
    ['hover', () => page.hover('a')],
    ['focus', () => page.focus('#text')],
    ['fill', () => page.fill('#text', 'filled')],
    ['type', () => page.type('#text', 'typed')],
    ['press Tab', () => page.keyboard.press('Tab')],
    ['press Escape', () => page.keyboard.press('Escape')],
    ['select all', () => page.press('#text', 'Meta+A')],
    ['type in rich text', () => page.type('#area', 'typed')],
    ['check a box', () => page.check('#check')],
    ['pick from a list', () => page.selectOption('select', 'two')],
    ['drag', () => page.dragAndDrop('#drag', '#drop')],
    ['scroll by wheel', () => page.mouse.wheel(0, 500)],
    ['scroll to an element', () => page.locator('#end').scrollIntoViewIfNeeded()],
    ['click in a frame', () => page.frameLocator('iframe').locator('button').click()],
    ['upload', () => page.setInputFiles('#file', import.meta.filename)],
    ['answer a dialog', async () => {
      page.once('dialog', dialog => dialog.accept());
      await page.click('#alert');
    }],
    ['run a script', () => page.evaluate(() => document.title)],
    ['screenshot', () => page.screenshot()],
    ['screenshot of the whole page', () => page.screenshot({ fullPage: true })],
    ['screenshot of an element', () => page.locator('button').first().screenshot()],
    ['resize', () => page.setViewportSize({ width: 800, height: 600 })],
    ['bring to the front', () => page.bringToFront()],
    ['follow a link', () => page.click('a')],
    ['go to another site', () => page.goto(other)],
    ['back', () => page.goBack({ waitUntil: 'commit' })],
    ['reload', () => page.reload()],
    ['open a second tab', async () => (second = await session.contexts()[0].newPage()).goto(url), TAB_SETTLE],
    ['work in both tabs', () => Promise.all([page, second].map(tab => tab.click('button')))],
    ['right click', () => second.click('button', { button: 'right' }), 1000], // after every other step on a page: a menu it opens can hold up what follows
    ['close a tab', () => second.close(), TAB_SETTLE],
    ['disconnect', () => session.close(), TAB_SETTLE],
  ];
};

const SCENES: { [scene: string]: (windows: { focused: boolean, state: string }[]) => boolean } = {
  behind: windows => !windows.some(({ focused }) => focused) && windows.some(({ state }) => state !== 'minimized'),
  minimised: windows => windows.every(({ state }) => state === 'minimized'),
  front: windows => windows.some(({ focused }) => focused),
};

const everyStep = (scene: string, name: string, ask: string): Test => ({
  title: `no step moves the screen, with ${name}`,
  user: `${ask} You have up to 60 seconds; the test starts 5 seconds after that is so. Then leave the Mac alone for a minute. If a menu opens near the end and stays, press Escape.`,
  needsExtension: true,
  async run(kit: Kit) {
    if (!await until(60_000, async () => SCENES[scene]((await kit.ask('screen')).windows)))
      return { ok: 'look', found: `not run: after 60 s it was not so that ${name}` };
    await sleep(5000);
    const { url, other } = await kit.serve(html(STEPS_PAGE));
    const front = await Front.watch(kit);
    if ((scene === 'front') !== front.appAtStart.endsWith('(this browser)')) {
      await front.stop();
      return { ok: 'look', found: `not run: ${front.appAtStart} was the app in front` };
    }
    const all = steps(kit, url, other);
    for (const [step, action, settle] of all)
      await front.step(step, action, { settle });
    const gap = await front.stop();
    return {
      ok: front.moves.length ? false : front.notRun.length ? 'look' : judged(front, true),
      found: `${all.length - front.notRun.length} kinds of step with ${front.appAtStart} in front: ${front.report}`,
      data: { inFront: front.appAtStart, gap, moves: front.moves, failed: front.notRun },
    };
  },
});

const OPENERS: [string, string][] = [
  ['a target=_blank link', '<a target=_blank href="?opened">go</a>'],
  ['window.open', `<button onclick="window.open('?opened')">go</button>`],
  ['window.open with a size', `<button onclick="window.open('?opened', '', 'width=300,height=300')">go</button>`],
  ['window.open and focus', `<button onclick="window.open('?opened', 'named').focus()">go</button>`],
  ['window.focus', '<button onclick="window.focus()">go</button>'],
  ['alert', '<button onclick="alert(1)">go</button>'],
  ['confirm', '<button onclick="confirm(1)">go</button>'],
  ['print', '<button onclick="setTimeout(print)">go</button>'],
  ['a file chooser, intercepted', '<input type=file>'],
  ['a list', '<select><option>one<option>two</select>'],
  ['a date picker', '<input type=date><button onclick="this.previousSibling.showPicker()">go</button>'],
  ['a colour picker', '<input type=color>'],
  ['full screen', '<button onclick="document.documentElement.requestFullscreen()">go</button>'],
];

async function openers(kit: Kit, { putBack = false, minimised = false, held = false } = {}): Promise<Found> {
  const pressed = new Set<string>();
  const { url } = await kit.serve((request, response) => {
    if (request.method === 'POST') {
      pressed.add(request.url!);
      return void response.end();
    }
    html(`<title>opens</title><script>addEventListener('mousedown', () => navigator.sendBeacon('pressed' + location.search), true)</script>${OPENERS[Number(request.url!.slice(2))]?.[1] ?? 'opened'}`)(request, response);
  });
  const windows = minimised ? [await minimisedWindow(kit)] : [];
  const session = minimised ? await sessionInWindow(kit, windows[0]) : await kit.session();
  const front = await Front.watch(kit, { putBackSite: putBack ? url : undefined, staysMinimised: windows });
  const results: { [name: string]: { away: number, asBefore: boolean, found: string } } = {};
  for (const [index, [name]] of OPENERS.entries()) {
    const page = await session.contexts()[0].newPage();
    await page.goto(`${url}?${index}`);
    page.on('dialog', dialog => setTimeout(() => void dialog.accept().catch(() => {}), 500));
    page.on('filechooser', () => {}); // Playwright intercepts the chooser only while something listens
    const act = () => page.locator('a, button, input, select').last().click({ timeout: 3000, noWaitAfter: true, modifiers: held ? ['Meta'] : [] });
    const { moves, asBefore } = await front.step(name, act, { settle: 1000, restoreSite: url });
    if (!pressed.has(`/pressed?${index}`))
      front.notRun.push(`${name} (the click did not arrive)`);
    results[name] = { away: moves.length ? moves.at(-1)!.at - moves[0].at : 0, asBefore, found: told(moves) };
    for (const { id } of (await kit.ask('bTabs', { url })).tabs)
      await kit.ask('bCall', { name: 'tabs.remove', args: [id] }).catch(() => {});
    await sleep(200);
  }
  const gap = await front.stop();
  for (const [name, result] of Object.entries(results)) {
    const all = told(front.moves.filter(({ step }) => step === name));
    if (all !== result.found) // some came after its step
      Object.assign(result, { found: all, asBefore: false });
  }
  for (const id of windows)
    await kit.ask('bCall', { name: 'windows.remove', args: [id] });
  const moved = Object.entries(results).filter(([, { found }]) => found);
  const kept = moved.filter(([, { asBefore }]) => asBefore);
  const data = { inFront: front.appAtStart, gap, results, moves: front.moves };
  const list = (some: typeof moved) => some.length ? `: ${some.map(([, { found }]) => found).join('; ')}` : '';
  const start = `with ${front.appAtStart} in front, ${moved.length} of ${OPENERS.length} moved the screen`;
  if (!putBack)
    return { ok: judged(front, !moved.length && !front.notRun.length), found: `${start}${list(moved)}${front.failures}`, data };
  const stuck = moved.filter(([, { asBefore }]) => !asBefore);
  const longest = Math.round(Math.max(0, ...kept.map(([, { away }]) => away)));
  return { ok: judged(front, !stuck.length && !front.notRun.length), found: `${start}; ${kept.length} were put back, the longest after ${longest} ms, and ${stuck.length} were not${list(stuck)}${front.failures}`, data };
}

const NEW_TABS: { [name: string]: { page: string, opens?: string[], clicks?: number, title?: string } } = {
  'a link': { page: '<a id=go target=_blank href="there">go</a>', opens: ['there'] },
  'a link clicked twice': { page: '<a id=go target=_blank href="there">go</a>', clicks: 2, opens: ['there', 'there'] },
  'a link that names its tab': { page: '<a id=go target=shop.1 href="there">go</a>', opens: ['there'] },
  'a word inside a link': { page: '<a target=_blank href="there"><b><span id=go>go</span></b></a>', opens: ['there'] },
  'a link of a page that opens all in new tabs': { page: '<base target=_blank><a id=go href="there">go</a>', opens: ['there'] },
  'a link to another site': { page: `<a id=go target=_blank>go</a><script>go.href = Object.assign(new URL('there', location), { hostname: 'localhost' })</script>`, opens: ['there, no referer'] },
  'window.open': { page: `<button id=go onclick="window.open('there')">go</button>`, opens: ['there'] },
  'window.open with noopener': { page: `<button id=go onclick="window.open('there', '_blank', 'noopener, noreferrer')">go</button>`, opens: ['there, no referer'] },
  'window.open after a request': { page: `<button id=go onclick="fetch('slow').then(() => window.open('there'))">go</button>`, opens: ['there'] },
  'a link its page handles': { page: `<a id=go target=_blank href="there" onclick="event.preventDefault(); document.title = 'handled'">go</a>`, title: 'handled' },
  'a link into a frame': { page: '<iframe name=shop.1></iframe><a id=go target=shop.1 href="there">go</a>' },
  'a link in the same tab': { page: '<a id=go href="there">go</a>', title: 'there' },
};

async function openedHidden(kit: Kit): Promise<Found> {
  const { url } = await kit.serve((request, response) => {
    const { pathname, search } = new URL(request.url!, 'http://localhost');
    const page = NEW_TABS[decodeURIComponent(search.slice(1))]?.page ?? '';
    setTimeout(() => html(pathname === '/' ? `<title>opens</title>${page}` : `<title>there</title>${request.headers.referer ? '' : ', no referer'}`)(request, response), pathname === '/slow' ? 300 : 0);
  });
  const front = await Front.watch(kit);
  const wrong: string[] = [];
  for (const [name, { opens = [], clicks = 1, title = 'opens' }] of Object.entries(NEW_TABS)) {
    const session = await kit.session();
    const page = await session.contexts()[0].newPage();
    await page.goto(`${url}?${encodeURIComponent(name)}`);
    await front.step(name, async () => {
      for (let click = 0; click < clicks; click++)
        await clickOpeningHidden(page, '#go');
    }, { settle: 1000 });
    const opened = await Promise.all(session.contexts()[0].pages().filter(other => other !== page)
        .map(async other => `${await other.title()}${await other.evaluate('document.body.innerText')}`));
    const itsOwn = await page.evaluate(`window.open.toString().includes('native code')`);
    if (await page.title() !== title || opened.join() !== opens.join() || !itsOwn)
      wrong.push(`${name}: the page says ${await page.title()}, opened ${opened.join(' and ') || 'nothing'}${itsOwn ? '' : ', window.open not given back'}`);
    await session.close();
  }
  await front.stop();
  return {
    ok: judged(front, !wrong.length && !front.moves.length && !front.notRun.length),
    found: `with ${front.appAtStart} in front, ${front.report}; ${wrong.length} of ${Object.keys(NEW_TABS).length} went wrong${wrong.length ? `: ${wrong.join('; ')}` : ''}`,
    data: { inFront: front.appAtStart, moves: front.moves, wrong },
  };
}

const INPUT_PAGE = `<title>first input</title><script>
arrived = { click: 0, key: 0 };
addEventListener('click', event => event.isTrusted && arrived.click++);
addEventListener('input', event => event.isTrusted && event.target.value === 'a' && arrived.key++);
</script><style></style><button style="position:fixed;left:0;top:0;width:200px;height:200px">press</button>
<input id=text style="position:fixed;left:0;top:300px"><script>text.focus()</script>`;
const UNDRAWN_PAGE = INPUT_PAGE.replace('<style></style>', '<link rel=stylesheet href=slow.css>');
type Input = 'click' | 'key';
type Tab = {
  goto(url: string): Promise<unknown>;
  send(input: Input): Promise<unknown>;
  evaluate(expression: string): Promise<any>;
  close(): Promise<unknown>;
};
type Opens = () => Promise<Tab>;
type Arrived = { inFreshTab: number, onNextPage?: number, count: number };
const TABS_AT_A_TIME = 10;
const ARRIVAL_MS = 1000;

async function playwrightTab(session: Browser, byElement: boolean, afterFrame = false): Promise<Tab> {
  const page = await session.contexts()[0].newPage();
  page.setDefaultTimeout(2000);
  return {
    goto: url => page.goto(url, { waitUntil: 'domcontentloaded' }),
    async send(input) {
      if (afterFrame && !await page.evaluate(FRAME))
        throw new Error('no frame was drawn');
      await (input === 'click' ? byElement ? page.click('button') : page.mouse.click(50, 50)
        : byElement ? page.press('#text', 'a') : page.keyboard.press('a'));
    },
    evaluate: expression => page.evaluate(expression),
    close: () => page.close(),
  };
}

async function arrivals(open: Opens, url: string, input: Input, { again = true } = {}): Promise<Arrived> {
  const count = 40;
  const got = { inFreshTab: 0, onNextPage: again ? 0 : undefined, count };
  for (let done = 0; done < count; done += TABS_AT_A_TIME) {
    const tabs: Tab[] = [];
    const round = async (tab: Tab, page: string) => {
      await tab.goto(page);
      await tab.send(input).catch(() => {}); // then it counts as not arrived
    };
    const arrived = async () => {
      await sleep(ARRIVAL_MS);
      return (await Promise.all(tabs.map(tab => tab.evaluate(`arrived.${input}`)))).filter(times => times === 1).length;
    };
    for (let opened = 0; opened < TABS_AT_A_TIME; opened++) {
      tabs.push(await open());
      await round(tabs.at(-1)!, url);
    }
    got.inFreshTab += await arrived();
    if (again) {
      for (const tab of tabs)
        await round(tab, `${url}?next`);
      got.onNextPage! += await arrived();
    }
    for (const tab of tabs)
      await tab.close();
  }
  return got;
}

async function inputBeforeDrawn(kit: Kit): Promise<Found> {
  const { url } = await kit.serve((request, response) => {
    if (request.url === '/slow.css')
      setTimeout(() => response.writeHead(200, { 'content-type': 'text/css', 'cache-control': 'no-store' }).end('body { color: #111 }'), 1000);
    else
      html(UNDRAWN_PAGE)(request, response);
  });
  const session = await kit.session();
  const ways: { [name: string]: [Input, (page: Page) => Promise<unknown>] } = {
    'a click at a point': ['click', page => page.mouse.click(50, 50)],
    'a click on an element': ['click', page => page.click('button')],
    'a key press on an element': ['key', page => page.press('#text', 'a')],
  };
  const data: { [name: string]: Arrived } = {};
  for (const [name, [input, send]] of Object.entries(ways)) {
    const pages: Page[] = [];
    for (let opened = 0; opened < TABS_AT_A_TIME; opened++) {
      const page = await session.contexts()[0].newPage();
      pages.push(page);
      await page.goto(url, { waitUntil: 'commit' });
      await page.locator('#text').waitFor({ state: 'attached' });
      await send(page);
    }
    await sleep(1000 + ARRIVAL_MS);
    const times = await Promise.all(pages.map(page => page.evaluate(`arrived.${input}`)));
    data[name] = { inFreshTab: times.filter(times => times === 1).length, count: TABS_AT_A_TIME };
    for (const page of pages)
      await page.close();
  }
  return { ok: Object.values(data).every(whole), found: Object.entries(data).map(([name, got]) => tally(name, got)).join('; '), data };
}

async function playwrightInput(kit: Kit, { byElement = false, afterFrame = false } = {}): Promise<Found> {
  const { url } = await kit.serve(html(INPUT_PAGE));
  const session = await kit.session();
  const click = await arrivals(() => playwrightTab(session, byElement, afterFrame), url, 'click');
  const key = await arrivals(() => playwrightTab(session, byElement, afterFrame), url, 'key');
  return { ok: whole(click) && whole(key), found: `with the focus emulation Playwright always sends: ${tally('click', click)}; ${tally('key', key)}`, data: { click, key } };
}

const tally = (name: string, { inFreshTab, onNextPage, count }: Arrived) =>
  `${name} ${inFreshTab}/${count}${onNextPage === undefined ? '' : `, on its next page ${onNextPage}/${count}`}`;
const whole = ({ inFreshTab, onNextPage, count }: Arrived) => inFreshTab === count && (onNextPage ?? count) === count;

const FOCUS: Command = ['Emulation.setFocusEmulationEnabled', { enabled: true }];
const CAST: Command = ['Page.startScreencast', { format: 'jpeg', quality: 1, maxWidth: 16, maxHeight: 16, everyNthFrame: 1000 }];
const FRAME = `new Promise(drawn => { requestAnimationFrame(() => requestAnimationFrame(() => drawn(true))); setTimeout(drawn, 500, false); })`;

const REMEDIES: { [name: string]: { onBlankTab?: Command[], onPage?: (tab: RawTab) => Promise<unknown> } } = {
  'nothing': {},
  'focus emulation before the page': { onBlankTab: [FOCUS] },
  'focus emulation on the page': { onPage: tab => tab.call(...FOCUS) },
  'a screencast before the page': { onBlankTab: [CAST] },
  'a screencast on the page': { onPage: tab => tab.call(...CAST) },
  'waiting for a frame': { onPage: tab => tab.evaluate(FRAME) },
  'focus emulation before the page, waiting for a frame': { onBlankTab: [FOCUS], onPage: tab => tab.evaluate(FRAME) },
};

async function remedies(kit: Kit, input: Input): Promise<Found> {
  const { url } = await kit.serve(html(INPUT_PAGE));
  const data: { [name: string]: Arrived } = {};
  const raw = await Raw.open(kit);
  for (const [name, { onBlankTab, onPage }] of Object.entries(REMEDIES)) {
    data[name] = await arrivals(async () => {
      const tab = await raw.tab(onBlankTab);
      return { goto: page => tab.goto(page), send: async () => { await onPage?.(tab); await tab.send(input); }, evaluate: expression => tab.evaluate(expression), close: () => tab.close() };
    }, url, input, { again: false });
  }
  const works = Object.entries(data).filter(([, got]) => whole(got)).map(([name]) => name);
  return { ok: works.length > 0, found: Object.entries(data).map(([name, got]) => tally(name, got)).join('; '), data };
}

const SPEED_PAGE = `<title>speed</title><style>img { display: block; width: 20px; height: 20px } #far { margin-top: 9000px }</style>
<div id=near>${'<img loading=lazy src="image?near">'.repeat(5)}</div><div id=far>${'<img loading=lazy src="image?far">'.repeat(5)}</div><script>
const seen = element => new Promise(done => {
  const start = performance.now();
  new IntersectionObserver(([{ isIntersecting }], observer) => isIntersecting && (observer.disconnect(), done(Math.round(performance.now() - start)))).observe(element);
});
const loaded = element => [...element.children].filter(({ complete, naturalWidth }) => complete && naturalWidth).length;
const wait = ms => new Promise(done => setTimeout(done, ms));
async function measure() {
  const count = { timeouts: 0, intervals: 0, frames: 0, idles: 0 };
  let on = true;
  const loop = (name, next) => { const run = () => on && (count[name]++, next(run)); next(run); };
  const start = performance.now();
  loop('timeouts', setTimeout);
  loop('frames', requestAnimationFrame);
  loop('idles', requestIdleCallback);
  const every = setInterval(() => count.intervals++, 10);
  let observed = null, scrolled = null;
  seen(near).then(ms => observed = ms);
  await wait(3000);
  const seconds = (performance.now() - start) / 1000;
  on = false;
  clearInterval(every);
  for (const name in count) count[name] = Math.round(count[name] / seconds);
  far.scrollIntoView();
  seen(far).then(ms => scrolled = ms);
  await wait(1000);
  return { ...count, observed, scrolled, near: loaded(near), far: loaded(far), visible: document.visibilityState, focused: document.hasFocus() };
}
</script>`;
const speedSite: RequestListener = (request, response) => request.url!.startsWith('/image')
  ? response.writeHead(200, { 'content-type': 'image/svg+xml', 'cache-control': 'no-store' }).end('<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"/>')
  : html(SPEED_PAGE)(request, response);
type Speed = { timeouts: number, intervals: number, frames: number, idles: number, observed: number | null, scrolled: number | null, near: number, far: number, visible: string, focused: boolean };

const asFastAsShown = (speed: Speed) => speed.timeouts >= 120 && speed.intervals >= 80 && speed.frames >= 50 && speed.idles >= 10
  && speed.observed !== null && speed.observed <= 200 && speed.scrolled !== null && speed.scrolled <= 200 && speed.near === 5 && speed.far === 5;
const pace = (speed: Speed) => `a second: ${speed.timeouts} timeouts, ${speed.intervals} of 100 intervals, ${speed.frames} frames, ${speed.idles} idle calls; `
  + `an element seen after ${speed.observed ?? 'never'} ms, one scrolled to after ${speed.scrolled ?? 'never'} ms; lazy images ${speed.near}/5 and ${speed.far}/5; it calls itself ${speed.visible}`;

const NUMBER_PAGE = `<title>number</title><body style="margin:0;background:#888"><script>
const show = number => document.body.innerHTML = [...Array(8).keys()].map(bit =>
  '<div style="position:absolute;top:0;left:' + bit * 40 + 'px;width:40px;height:40px;background:' + (number >> bit & 1 ? '#fff' : '#000') + '"></div>').join('');
show(Number(location.search.slice(1)));
</script>`;
type Shots = { right: number, count: number, slowest: number, usual: number, wrong: string[] };

async function shots(session: Browser, url: string, count: number): Promise<Shots> {
  const reader = await session.contexts()[0].newPage();
  const read = (data: string, width: number) => reader.evaluate(async ([data, width]) => {
    const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${data}`)).blob());
    const canvas = new OffscreenCanvas(image.width, image.height).getContext('2d')!;
    canvas.drawImage(image, 0, 0);
    const scale = image.width / width;
    return [...Array(8).keys()].reduce((number, bit) => number + (canvas.getImageData((bit * 40 + 20) * scale, 20 * scale, 1, 1).data[0] > 128 ? 1 << bit : 0), 0);
  }, [data, width] as const);
  const times: number[] = [], wrong: string[] = [];
  for (let number = 1; number <= count; number++) {
    const page = await session.contexts()[0].newPage();
    await page.goto(`${url}?${number}`);
    const width = await page.evaluate(() => innerWidth);
    for (const shown of [number, 255 - number]) {
      if (shown !== number)
        await page.evaluate(`show(${shown})`);
      const start = performance.now();
      const png = await page.screenshot({ timeout: 5000 }).catch(() => undefined);
      times.push(performance.now() - start);
      const saw = png && await read(png.toString('base64'), width);
      if (saw !== shown)
        wrong.push(`${shown} read as ${saw ?? 'no screenshot'}`);
    }
    await page.close();
  }
  await reader.close();
  return { right: times.length - wrong.length, count: times.length, slowest: Math.round(Math.max(...times)), usual: median(times), wrong };
}
const sharp = ({ right, count, slowest }: Shots) => right === count && slowest < 1000;
const album = ({ right, count, slowest, usual, wrong }: Shots) => `${right}/${count} screenshots right, ${usual} ms each, the slowest ${slowest}${wrong.length ? ` (${wrong.slice(0, 3).join(', ')})` : ''}`;

async function inputSpeedAndShots(kit: Kit, session: Browser): Promise<Found> {
  const [input, speed, number] = [await kit.serve(html(INPUT_PAGE)), await kit.serve(speedSite), await kit.serve(html(NUMBER_PAGE))];
  const open = () => playwrightTab(session, false);
  const clicks = await arrivals(open, input.url, 'click', { again: false });
  const keys = await arrivals(open, input.url, 'key', { again: false });
  const tab = await open();
  await tab.goto(speed.url);
  const pages: Speed = await tab.evaluate('measure()');
  await tab.close();
  const taken = await shots(session, number.url, 10);
  return {
    ok: whole(clicks) && whole(keys) && asFastAsShown(pages) && sharp(taken),
    found: `${tally('clicks', clicks)}, ${tally('keys', keys)}; ${pace(pages)}; ${album(taken)}`,
    data: { clicks, keys, pages, taken },
  };
}

const PLACE_PAGE = (what: string) => `<title>browserd test</title><body style="font:18px system-ui;padding:24px"><p>${what}</p>
<button style="font:inherit" onclick="started = true; const end = Date.now() + 20000; setInterval(() => this.textContent = Math.max(0, Math.ceil((end - Date.now()) / 1000)) + ' s left', 200)">Start: you then have 20 seconds</button><script>started = false</script>`;

const inWindowTheUserPlaces = (where: string, what: string): Test => ({
  title: `tabs ${where}`,
  user: `A small window named "browserd test" opens. ${what} It closes by itself when the test ends, in about 2 minutes.`,
  needsExtension: true,
  longest: 300_000,
  async run(kit: Kit) {
    const raw = await Raw.open(kit);
    const { url } = await kit.serve(html(PLACE_PAGE(what)));
    const shown = await raw.tab();
    await shown.goto(url);
    const { id } = await kit.ask('bCall', { name: 'windows.create', args: [{ tabId: shown.tabId, focused: false, width: 640, height: 420 }] });
    for (const end = Date.now() + 90_000; !await shown.evaluate('started');) {
      if (Date.now() > end)
        return { ok: 'look', found: 'not run: nobody pressed Start in 90 s' };
      await sleep(500);
    }
    await sleep(20_000);
    // Read in a tab without focus emulation, which would call it visible anywhere.
    if (await shown.evaluate('document.visibilityState') !== 'hidden')
      return { ok: 'look', found: 'not run: 20 s after Start the window could still be seen' };
    const session = await sessionInWindow(kit, id);
    const front = await Front.watch(kit);
    let found: Found | undefined;
    await front.step('the work', async () => { found = await inputSpeedAndShots(kit, session); });
    await front.stop();
    if (!found)
      return { ok: false, found: front.report, data: front.moves };
    const still = await shown.evaluate('document.visibilityState') === 'hidden';
    return {
      ok: found.ok && !front.moves.length && still,
      found: `${found.found}; ${front.report}${still ? '' : '; but the window could be seen again before it ended'}`,
      data: { ...found.data as object, moves: front.moves },
    };
  },
});

// Of a session's own tab, so that it closes with the session however the test ends.
async function minimisedWindow(kit: Kit): Promise<number> {
  const { url } = await kit.serve(html('<title>minimised</title>'));
  await kit.tab(url);
  const { tabs: [{ id: tabId }] } = await kit.ask('bTabs', { url });
  return (await kit.ask('bCall', { name: 'windows.create', args: [{ tabId, state: 'minimized', focused: false }] })).id;
}

async function sessionInWindow(kit: Kit, windowId: number): Promise<Browser> {
  const { url } = await kit.serve(html('<title>first of its session</title>'));
  const session = await kit.session();
  await (await session.contexts()[0].newPage()).goto(url);
  const { tabs: [{ id }] } = await kit.ask('bTabs', { url });
  await kit.ask('bCall', { name: 'tabs.move', args: [id, { windowId, index: -1 }] });
  return session;
}

const USERS_PAGE = `<title>CLICK IN THE BOX</title><body style="font:20px system-ui;padding:24px">
<p>Click in this box, then leave the Mac alone for 15 seconds.</p><input id=text value=mine style="font:inherit"><script>
blurs = keys = 0;
text.addEventListener('blur', () => blurs++);
addEventListener('keydown', () => keys++);
setInterval(() => fetch('says', { method: 'POST', body: JSON.stringify({
  focused: document.hasFocus() && document.activeElement === text, value: text.value, blurs, keys }) }), 100)</script>`;
const AGENT_PAGE = `<title>agent</title><form onsubmit="event.preventDefault(); text.value += ' sent'"><input id=text></form>`;

const BESIDE: [step: string, act: (page: Page) => Promise<unknown>, fieldThenHolds: string][] = [
  ['fill', page => page.fill('#text', 'filled'), 'filled'],
  ['type without a click', async page => {
    await page.focus('#text');
    await page.keyboard.type('typed');
  }, 'typed'],
  ['click', page => page.click('#text'), ''],
  ['click and type', async page => {
    await page.click('#text');
    await page.keyboard.type('typed');
  }, 'typed'],
  ['press Enter', page => page.press('#text', 'Enter'), ' sent'],
];

export const tests: { [row: string]: Test } = {
  b1: everyStep('behind', 'another app in front and the browser in sight behind it', 'Put another app in front, with a window of this browser still in sight beside or behind it.'),
  b1a: everyStep('minimised', 'another app in front and the browser minimised', 'Minimise every window of this browser, and put another app in front.'),
  b1b: everyStep('front', 'the browser in front', 'Click a window of this browser, so it is in front.'),
  b1c: {
    title: 'the watch of b1 sees what does move',
    user: 'Wait 30 seconds. Then, within the next 30: click another tab in this browser, switch to another app and back with Cmd+Tab, then minimise this browser\'s window and bring it back.',
    needsExtension: true,
    async run(kit: Kit) {
      const front = await Front.watch(kit);
      const wanted = ['tab in front', 'window focused', 'app in front', 'window left', 'window appeared'];
      const missing = () => wanted.filter(what => !front.moves.some(move => move.what === what));
      await until(60_000, async () => (await front.step('the user', async () => {}), !missing().length));
      const gap = await front.stop();
      return { ok: !missing().length, found: missing().length ? `not seen: ${missing().join(', ')} (either it was not done or the watch is blind to it)` : `saw every one; looked at the windows at least every ${gap} ms`, data: front.moves };
    },
  },
  b2: {
    title: 'pages that come in front by themselves, left alone',
    user: 'Leave the Mac alone for a minute. Tabs, a small window and a print box may flash up and go again.',
    needsExtension: true,
    run: kit => openers(kit),
  },
  b2a: {
    title: 'the same pages, each put back at once',
    user: 'Leave the Mac alone for a minute. Things may flash up; what you had in front must be in front again each time.',
    needsExtension: true,
    run: kit => openers(kit, { putBack: true }),
  },
  b2b: {
    title: 'the same pages in a minimised window of the extension\'s, left alone',
    user: 'Leave the Mac alone for a minute. Things may flash up and go again.',
    needsExtension: true,
    run: kit => openers(kit, { minimised: true }),
  },
  b2c: {
    title: 'the same pages in a minimised window of the extension\'s, each put back at once',
    user: 'Leave the Mac alone for a minute. Things may flash up; what you had in front must be in front again each time.',
    needsExtension: true,
    run: kit => openers(kit, { putBack: true, minimised: true }),
  },
  b2d: {
    title: 'the same pages clicked with Command held, which asks Chrome for a background tab',
    user: 'Leave the Mac alone for a minute. Things may flash up and go again.',
    needsExtension: true,
    run: kit => openers(kit, { held: true }),
  },
  b2e: {
    title: 'a file chooser that nothing intercepts',
    user: 'A box to pick a file may open for 2 seconds. Leave it: it must close by itself.',
    needsExtension: true,
    async run(kit: Kit) {
      const { url } = await kit.serve(html('<title>chooser</title><input type=file>'));
      const front = await Front.watch(kit);
      const page = await kit.tab(url);
      await front.step('a file chooser', () => page.click('input'), { settle: 2000 });
      const opened = front.moves.length;
      await front.step('closing its tab', () => page.close(), { settle: 1000 });
      await front.stop();
      return { ok: 'look', found: `${opened ? told(front.moves.slice(0, opened)) : 'nothing came in front'}; after its tab closed: ${told(front.moves.slice(opened)) || 'nothing more'}${front.failures}. Is any box still open?`, data: front.moves };
    },
  },
  b2f: {
    title: 'links and buttons that open a tab, opened by the session in the page\'s place',
    user: 'Put another app in front of this browser, then leave the Mac alone for half a minute. Nothing should flash up.',
    needsExtension: true,
    run: openedHidden,
  },
  b3: {
    title: 'the first click and key press in 40 fresh background tabs, as Playwright sends them',
    run: kit => playwrightInput(kit),
  },
  b3a: {
    title: 'the same by Playwright\'s click and press on an element, which wait for it first',
    run: kit => playwrightInput(kit, { byElement: true }),
  },
  b3b: {
    title: 'the first click and key press without focus emulation',
    async run(kit: Kit) {
      const { url } = await kit.serve(html(INPUT_PAGE));
      const raw = await Raw.open(kit);
      const click = await arrivals(() => raw.tab(), url, 'click');
      const key = await arrivals(() => raw.tab(), url, 'key');
      const tab = await raw.tab();
      await tab.goto(url);
      const state = await tab.evaluate('[document.visibilityState, document.hasFocus()].join()');
      return { ok: whole(click) && whole(key) && state === 'hidden,false', found: `over a raw CDP socket, with nothing emulated (the page says ${state}): ${tally('click', click)}; ${tally('key', key)}`, data: { click, key, state } };
    },
  },
  b3c: { title: 'ways to make the first click arrive, over a raw CDP socket', longest: 600_000, run: kit => remedies(kit, 'click') },
  b3d: { title: 'ways to make the first key press arrive, over a raw CDP socket', longest: 600_000, run: kit => remedies(kit, 'key') },
  b3e: { title: 'input sent before a page is drawn, while its stylesheet is still loading', run: inputBeforeDrawn },
  b3f: {
    title: 'the same as b3, each once the page has drawn a frame',
    run: kit => playwrightInput(kit, { afterFrame: true }),
  },
  b4: {
    title: 'the speed of a background page under Playwright',
    async run(kit: Kit) {
      const { url } = await kit.serve(speedSite);
      const speed: Speed = await (await kit.tab(url)).evaluate('measure()');
      return { ok: asFastAsShown(speed), found: `with the focus emulation Playwright always sends, ${pace(speed)}`, data: speed };
    },
  },
  b4a: {
    title: 'the speed of a background page without focus emulation',
    async run(kit: Kit) {
      const { url } = await kit.serve(speedSite);
      const tab = await (await Raw.open(kit)).tab();
      await tab.goto(url);
      const speed: Speed = await tab.evaluate('measure()');
      return { ok: asFastAsShown(speed) && speed.visible === 'hidden', found: `over a raw CDP socket, with nothing emulated, ${pace(speed)}`, data: speed };
    },
  },
  b4b: {
    title: 'the speed after 6 minutes in the background, past the 5 at which Chrome slows timers to once a minute',
    longest: 480_000,
    async run(kit: Kit) {
      const { url } = await kit.serve(speedSite);
      const emulated = await kit.tab(url);
      const plain = await (await Raw.open(kit)).tab();
      await plain.goto(url);
      await sleep(360_000);
      const speed: Speed = await emulated.evaluate('measure()');
      const slowed = await Promise.race([plain.evaluate('measure()') as Promise<Speed>, sleep(70_000)]);
      return { ok: asFastAsShown(speed), found: `under Playwright, ${pace(speed)}. With nothing emulated, ${slowed ? pace(slowed) : 'not done in 70 s'}`, data: { speed, slowed } };
    },
  },
  b5: {
    title: 'tabs in a minimised window the extension makes',
    user: 'Leave the Mac alone for 2 minutes.',
    needsExtension: true,
    async run(kit: Kit) {
      const { url } = await kit.serve(speedSite);
      const session = await kit.session();
      const shown = await session.contexts()[0].newPage();
      await shown.goto(url);
      const { tabs: [{ id: tabId }] } = await kit.ask('bTabs', { url });
      const front = await Front.watch(kit);
      let windowId: number;
      await front.step('making the window', async () => {
        ({ id: windowId } = await kit.ask('bCall', { name: 'windows.create', args: [{ tabId, state: 'minimized', focused: false }] }));
        front.ownWindows.add(windowId);
      }, { settle: TAB_SETTLE });
      let found: Found | undefined, own: Speed | undefined;
      await front.step('the work', async () => {
        own = await shown.evaluate('measure()');
        found = await inputSpeedAndShots(kit, session);
      });
      const { windows } = (await kit.ask('screen'));
      const still = windows.find(({ id }: any) => id === windowId)?.state;
      await front.stop();
      if (!found)
        return { ok: false, found: front.report, data: front.moves };
      return {
        ok: judged(front, found.ok === true && asFastAsShown(own!) && !front.moves.length && !front.notRun.length && still === 'minimized'),
        found: `${front.report}; it stayed ${still}; behind its first tab: ${found.found}; its first tab: ${pace(own!)}`,
        data: { ...found.data as object, own, moves: front.moves },
      };
    },
  },
  b5a: inWindowTheUserPlaces('in a covered window', 'Press Start, then cover the "browserd test" window completely with a window of another app, and leave the Mac alone.'),
  b5b: inWindowTheUserPlaces('on another Space', 'Press Start, then open Mission Control, drag the "browserd test" window to another desktop, come back to this one, and leave the Mac alone.'),
  b5c: inWindowTheUserPlaces('with the screen locked', 'Press Start, then lock the screen (Control+Command+Q) and leave it locked for 2 minutes.'),
  b6: {
    title: 'screenshots of 20 background pages, each again once it has changed',
    async run(kit: Kit) {
      const { url } = await kit.serve(html(NUMBER_PAGE));
      const taken = await shots(await kit.session(), url, 20);
      return { ok: sharp(taken), found: album(taken), data: taken };
    },
  },
  b7: {
    title: 'where a new tab goes',
    user: 'Put another app in front of this browser, then leave the Mac alone for half a minute.',
    needsExtension: true,
    async run(kit: Kit) {
      const { url } = await kit.serve(html('<title>where</title>'));
      const front = await Front.watch(kit);
      const seen: string[] = [];
      let right = true;
      const open = async (windows: string) => {
        const { id: last } = await kit.ask('bCall', { name: 'windows.getLastFocused', args: [] });
        const session = await kit.session();
        await front.step(`opening two tabs with ${windows}`, async () => {
          for (const name of ['one', 'two'])
            await (await session.contexts()[0].newPage()).goto(url + windows.replace(/\W/g, '') + name);
        }, { settle: TAB_SETTLE });
        const { tabs } = await kit.ask('bTabs', { url: url + windows.replace(/\W/g, '') });
        const [one, two] = tabs.toSorted((a: any, b: any) => a.id - b.id);
        if (!two) {
          right = false;
          return await session.close();
        }
        const here = one.windowId === last && two.windowId === last;
        right &&= here && !one.active && !two.active;
        seen.push(`with ${windows}, in ${here ? 'the last focused window' : `window ${one.windowId} and ${two.windowId}, NOT the last focused, ${last}`} at places ${one.index} and ${two.index}`);
        await session.close();
      };
      const { windows } = (await kit.ask('screen'));
      await open(`the user's ${windows.length}`);
      const made: number[] = [];
      for (let window = 0; window < 2; window++) {
        await front.step('making a minimised window', async () => {
          made.push(await minimisedWindow(kit));
          front.ownWindows.add(made.at(-1)!);
        }, { settle: TAB_SETTLE });
      }
      await open('2 minimised ones more');
      for (const id of made)
        await kit.ask('bCall', { name: 'windows.remove', args: [id] });
      await front.stop();
      return { ok: judged(front, right && !front.moves.length && !front.notRun.length), found: `${seen.join('; ')}; ${front.report}`, data: front.moves };
    },
  },
  b7a: {
    title: 'new tabs while a window is full screen on its own Space',
    user: 'Make a window of this browser full screen (its green button), then swipe back to your desktop and leave the Mac alone for a minute. You have 60 seconds. The Mac must not switch Space.',
    needsExtension: true,
    async run(kit: Kit) {
      const ready = await until(60_000, async () => (await kit.ask('screen')).windows.some(({ state }: any) => state === 'fullscreen'));
      if (!ready)
        return { ok: 'look', found: 'not run: no window went full screen in 60 s' };
      await sleep(8000);
      if ((await kit.ask('screen')).windows.some(({ focused, state }: any) => focused && state === 'fullscreen'))
        return { ok: 'look', found: 'not run: the full-screen window was still in front' };
      const { url } = await kit.serve(html(INPUT_PAGE));
      const session = await kit.session();
      const front = await Front.watch(kit);
      for (let tab = 1; tab <= 3; tab++)
        await front.step(`tab ${tab}`, async () => {
          const page = await session.contexts()[0].newPage();
          await page.goto(url);
          await page.click('button');
          await page.screenshot();
        }, { settle: TAB_SETTLE });
      const { tabs } = await kit.ask('bTabs', { url });
      const { windows } = (await kit.ask('screen'));
      const where = windows.find(({ id }: any) => id === tabs[0].windowId).state;
      await front.stop();
      return { ok: !front.moves.length && !front.notRun.length, found: `they opened in a ${where} window; ${front.report}`, data: front.moves };
    },
  },
  b7b: {
    title: 'a new tab with no window open',
    user: 'Wait 30 seconds. Then, within the next 30, close every window of this browser with Shift+Command+W, but do not quit it, and leave the Mac alone. When the terminal shows the result of b7b, press Shift+Command+T until all your windows are back, before you run anything else; the first presses can bring back pages of this test, which you can close.',
    longest: 180_000,
    needsExtension: true,
    async run(kit: Kit) {
      const front = await Front.watch(kit);
      let gone = false;
      const closed = await until(60_000, async () => {
        const screen = await kit.ask('screen').catch(() => undefined);
        gone = !screen;
        return !screen || !screen.windows.length;
      });
      if (!closed) {
        await front.stop();
        return { ok: 'look', found: 'not run: a window was still open after 60 s' };
      }
      if (!gone)
        await sleep(20_000); // Chrome can unload the extension some time after its last window
      if (gone || !await kit.ask('screen').catch(() => undefined)) {
        await front.stop();
        return { ok: false, found: `the extension went ${gone ? 'as' : 'within 20 s of'} the last window closed, so no agent can open a tab until the user opens one` };
      }
      await kit.ask('bSeen');
      const { url } = await kit.serve(html('<title>no window</title>'));
      const said: string[] = [];
      const session = await kit.session();
      const plain = await front.step('chrome.tabs.create', async () => { await (await session.contexts()[0].newPage()).goto(url); }, { settle: 1000 });
      said.push(`a tab opened as now ${plain.moves.length ? `MOVED ${told(plain.moves)}` : 'moved nothing'}`);
      await session.close();
      await sleep(1000);
      const own = await front.step('a minimised window', async () => {
        const { id } = await kit.ask('bCall', { name: 'windows.create', args: [{ url, state: 'minimized', focused: false }] });
        front.ownWindows.add(id);
      }, { settle: 1000 });
      said.push(`one opened in a minimised window ${own.moves.length ? `MOVED ${told(own.moves)}` : 'moved nothing'}`);
      for (const { id } of (await kit.ask('bTabs', { url })).tabs)
        await kit.ask('bCall', { name: 'tabs.remove', args: [id] });
      await front.stop();
      return { ok: !plain.moves.length && !front.notRun.length, found: `${said.join('; ')}${front.failures}`, data: front.moves };
    },
  },
  b8: {
    title: 'the user types while an agent types in another tab',
    user: 'A tab named "TYPE HERE" opens in this browser. Go to it and do what it says: you type a paragraph there, then the same in the address bar, while an agent types digits in another tab.',
    needsExtension: true,
    longest: 300_000,
    async run(kit: Kit) {
      const text = 'The quick brown fox jumps over the lazy dog while the five boxing wizards jump quickly past a sleeping cat';
      const { url } = await kit.serve(html(`<title>TYPE HERE</title><body style="font:20px system-ui;padding:24px;max-width:700px"><p id=told>Type this at your usual speed, mistakes and all. There are no digits in it.</p>
<p><b>${text}</b></p><textarea id=typed rows=4 cols=60 autocomplete=off spellcheck=false style="font:inherit"></textarea><script>keys = 0; typed.addEventListener('keydown', ({ key }) => key.length === 1 && keys++)</script>`));
      const agentUrl = (await kit.serve(html(`<title>agent</title><input id=text><button>press</button>`))).url;
      const raw = await Raw.open(kit);
      const theirs = await raw.tab();
      await theirs.goto(url);
      const session = await kit.session();
      let [on, rounds, strays] = [true, 0, 0];
      const agent = (async () => {
        while (on) {
          const page = await session.contexts()[0].newPage();
          await page.goto(agentUrl);
          await page.click('#text');
          await page.keyboard.type('0123456789', { delay: 40 });
          await page.click('button');
          await page.screenshot();
          strays += await page.inputValue('#text') === '0123456789' ? 0 : 1;
          rounds++;
          await page.close();
        }
      })();
      agent.catch(() => {}); // awaited below
      const finished = await until(150_000, async () => await theirs.evaluate('typed.value.length') >= text.length - 5);
      await sleep(2000);
      const [value, keys] = await theirs.evaluate('[typed.value, keys]');
      await theirs.evaluate(`told.textContent = 'Now click in the address bar and type the same there. Do not press Return. As you type, look for digits, missing letters or a lost cursor: this tab closes in 40 seconds.'; typed.disabled = true`);
      if (finished)
        await sleep(40_000);
      on = false;
      await agent;
      const digits = value.replace(/\D/g, '').length;
      if (!finished)
        return { ok: 'look', found: `not finished: ${value.length} of ${text.length} characters typed in 150 s` };
      return {
        ok: digits || strays ? false : 'look',
        found: `${digits} of the agent's digits reached the user's box; ${strays} of the agent's ${rounds} fields were not exactly its digits; the user pressed ${keys} keys and has ${value.length} characters. In the address bar: any digit, a missing letter, or the cursor lost?`,
        data: { value, keys, rounds, strays },
      };
    },
  },
  b8a: {
    title: "an agent types and clicks while the cursor is in the user's own field",
    user: 'A tab named "CLICK IN THE BOX" opens in this browser. Go to it, click in the box, then leave the Mac alone for 15 seconds. You have 60 seconds.',
    needsExtension: true,
    async run(kit: Kit) {
      let theirs = { focused: false, value: 'mine', blurs: 0, keys: 0 };
      const { url } = await kit.serve((request, response) => {
        if (request.url !== '/says')
          return html(USERS_PAGE)(request, response);
        request.on('data', data => theirs = JSON.parse(String(data))).on('end', () => response.end());
      });
      const agentUrl = (await kit.serve(html(AGENT_PAGE))).url;
      // In no session, as focus emulation would say it is focused when it is not.
      const { id } = await kit.ask('bCall', { name: 'tabs.create', args: [{ url, active: false }] });
      kit['_closing'].push(() => kit.ask('bCall', { name: 'tabs.remove', args: [id] }));
      if (!await until(60_000, async () => theirs.focused))
        return { ok: 'look', found: 'not run: nobody clicked in the box in 60 s' };
      const wrong: string[] = [];
      let done = 0;
      const beside = async (name: string, act: () => Promise<unknown>) => {
        const before = theirs;
        await act().catch(error => wrong.push(`${name} failed (${error.message.split('\n')[0]})`));
        await sleep(500);
        if (theirs.value !== before.value || theirs.keys !== before.keys)
          wrong.push(`${name} REACHED THE USER'S FIELD, which now holds "${theirs.value}"`);
        if (theirs.blurs !== before.blurs)
          wrong.push(`${name} TOOK THE USER'S FOCUS`);
        done++;
      };
      let page: Page;
      await beside('opening a tab', async () => page = await kit.tab(agentUrl));
      for (const [name, act, holds] of BESIDE) {
        if (!theirs.focused)
          break;
        await page!.evaluate('text.value = ""; text.blur()');
        await beside(name, () => act(page));
        const value = await page!.inputValue('#text');
        if (value !== holds)
          wrong.push(`${name} left "${value}" in the agent's field, not "${holds}"`);
      }
      await sleep(1500); // a tab taken from the front tells of it late
      if (theirs.blurs && !wrong.length)
        wrong.push("the user's field LOST THE FOCUS, after which step is not known");
      return {
        ok: wrong.length ? false : done > BESIDE.length ? true : 'look',
        found: `${done} of ${BESIDE.length + 1} kinds of step done beside it: ${wrong.join('; ') || 'the user kept the focus and the value, and the agent\'s field got all its text'}`,
        data: { theirs, wrong },
      };
    },
  },
};
