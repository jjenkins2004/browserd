// C1, C2, C3, C9 and C10: what Playwright can do through the relay. C4 to C8 are in c4.ts, and C11 in c11.ts.

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import https from 'node:https';
import { createServer, type AddressInfo } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { Locator, Page } from 'playwright-core';
import { WebSocketServer } from 'ws';
import { html, type Found, type Kit, type Test } from '../kit.ts';

export const pageFile = (name: string) => readFileSync(join(import.meta.dirname, '../pages/c1', name), 'utf8');
export type Check = [name: string, run: () => Promise<unknown>];

export async function failures(checks: Check[], limitMs = 20_000): Promise<{ [name: string]: string }> {
  const failed: { [name: string]: string } = {};
  for (const [name, run] of checks) {
    let timer: NodeJS.Timeout;
    const late = new Promise((_, reject) => timer = setTimeout(reject, limitMs, new Error(`hung for ${limitMs / 1000} s`)));
    await Promise.race([run(), late]).catch(error => failed[name] = error.message.split('\n')[0]).finally(() => clearTimeout(timer));
  }
  return failed;
}

export function is(got: unknown, wanted: unknown): void {
  if (JSON.stringify(got) !== JSON.stringify(wanted))
    throw new Error(`${JSON.stringify(got)}, not ${JSON.stringify(wanted)}`);
}

export const told = (failed: { [name: string]: string }) => Object.entries(failed).map(([name, why]) => `${name} (${why})`).join('; ');
export const butNot = (failed: { [name: string]: string }) => told(failed) && `; not ${told(failed)}`;

type Action = { name: string, act(page: Page): Promise<unknown>, events?: string[], state?: [script: string, holds: unknown] };
const TEXT = 'one two';
const chosen = `[$('text').selectionStart, $('text').selectionEnd]`;
const actions: Action[] = [
  { name: 'fill', act: page => page.fill('#text', 'filled'), events: ['input text filled'], state: [`$('text').value`, 'filled'] },
  { name: 'fill rich text', act: page => page.fill('#rich', 'filled'), state: [`$('rich').textContent`, 'filled'] },
  { name: 'fill a date', act: page => page.fill('#date', '2026-12-22'),
    events: ['input date untrusted', 'change date untrusted'], state: [`$('date').value`, '2026-12-22'] },
  { name: 'fill a slider', act: page => page.fill('#slider', '7'), state: [`$('slider').value`, '7'] },
  { name: 'type', act: page => page.locator('#next').pressSequentially('Aé'),
    events: ['keydown next A', 'keypress next A', 'beforeinput next A', 'input next A', 'keyup next A', 'input next é'], state: [`$('next').value`, 'Aé'] },
  { name: 'click', act: page => page.click('#button'),
    events: ['pointermove button buttons=0', 'mousedown button button=0 count=1', 'mouseup button button=0 count=1', 'click button button=0 count=1'] },
  { name: 'double click', act: page => page.dblclick('#button'),
    events: ['click button button=0 count=1', 'click button button=0 count=2', 'dblclick button button=0 count=2'] },
  { name: 'triple click', act: page => page.click('#words', { clickCount: 3 }),
    events: ['click words button=0 count=3'], state: ['getSelection().toString().includes("three small words")', true] },
  { name: 'right click', act: page => page.click('#button', { button: 'right' }),
    events: ['mousedown button button=2 count=1', 'contextmenu button button=2 count=0'] },
  { name: 'middle click', act: page => page.click('#button', { button: 'middle' }), events: ['auxclick button button=1 count=1'] },
  { name: 'click with modifiers', act: page => page.click('#button', { modifiers: ['Shift', 'Alt', 'Meta'] }),
    events: ['mousedown button alt+shift+meta+button=0 count=1', 'click button alt+shift+meta+button=0 count=1'] },
  { name: 'hover', act: page => page.hover('#hover'),
    events: ['mouseover hover button=0 count=0'], state: [`getComputedStyle($('hover')).color`, 'rgb(1, 2, 3)'] },
  { name: 'press Enter in a form', act: page => page.press('#text', 'Enter'), events: ['keydown text Enter', 'submit form', 'keyup text Enter'] },
  { name: 'press Enter in a text area', act: page => page.press('#area', 'Enter'), state: [`$('area').value`, '\n'] },
  { name: 'press Tab', act: page => page.press('#text', 'Tab'), events: ['keydown text Tab', 'blur text', 'focus next'], state: ['document.activeElement.id', 'next'] },
  { name: 'press Backspace', act: page => page.press('#text', 'Backspace'), state: [`$('text').value`, 'one tw'] },
  { name: 'press ArrowLeft', act: page => page.press('#text', 'ArrowLeft'), state: [chosen, [6, 6]] },
  { name: 'press Shift+ArrowLeft', act: page => page.press('#text', 'Shift+ArrowLeft'), events: ['keydown text shift+ArrowLeft'], state: [chosen, [6, 7]] },
  { name: 'select all (Meta+A)', act: page => page.press('#text', 'Meta+a'), events: ['keydown text meta+a'], state: [chosen, [0, 7]] },
  { name: 'line start (Meta+ArrowLeft)', act: page => page.press('#text', 'Meta+ArrowLeft'), state: [chosen, [0, 0]] },
  { name: 'word left (Alt+ArrowLeft)', act: page => page.press('#text', 'Alt+ArrowLeft'), state: [chosen, [4, 4]] },
  { name: 'delete a word (Alt+Backspace)', act: page => page.press('#text', 'Alt+Backspace'), state: [`$('text').value`, 'one '] },
  { name: 'undo (Meta+Z)', act: async page => { await page.type('#text', '!'); await page.press('#text', 'Meta+z'); }, events: ['input text !'], state: [`$('text').value`, TEXT] },
  { name: 'pick from a list', act: page => page.selectOption('#list', { label: 'three' }),
    events: ['input list untrusted', 'change list untrusted'], state: [`$('list').value`, '3'] },
  { name: 'pick several', act: page => page.selectOption('#many', ['red', 'blue']), state: [`[...$('many').selectedOptions].map(o => o.text)`, ['red', 'blue']] },
  { name: 'check', act: page => page.check('#check'), events: ['click check button=0 count=1', 'change check'], state: [`$('check').checked`, true] },
  { name: 'uncheck', act: async page => { await page.check('#check'); await page.uncheck('#check'); }, state: [`$('check').checked`, false] },
  { name: 'pick a radio button', act: page => page.check('#radio'), state: [`$('radio').checked`, true] },
  { name: 'scroll the page', act: page => page.mouse.move(400, 10).then(() => page.mouse.wheel(0, 500)),
    state: ['new Promise(done => setTimeout(() => done(scrollY), 500))', 500] },
  { name: 'scroll a box', act: page => page.hover('#scroller').then(() => page.mouse.wheel(0, 100)),
    state: [`new Promise(done => setTimeout(() => done($('scroller').scrollTop), 500))`, 100] },
  { name: 'drag and drop', act: page => page.dragAndDrop('#box', '#dropped'),
    events: ['dragstart box', 'dragover dropped', 'drop dropped carried', 'dragend box'], state: [`$('dropped').textContent`, 'carried'] },
  { name: 'drag by pointer', act: async page => {
    const { x, y } = (await page.locator('#track').boundingBox())!;
    await page.mouse.move(x + 5, y + 5);
    await page.mouse.down();
    await page.mouse.move(x + 60, y + 20, { steps: 3 });
    await page.mouse.up();
  }, events: ['pointerdown track buttons=1', 'pointermove track buttons=1', 'pointermove track buttons=1', 'pointermove track buttons=1', 'pointerup track buttons=0'] },
];

async function acts(page: Page, { act, events = [], state }: Action): Promise<void> {
  await page.evaluate(`reset(${JSON.stringify(TEXT)})`);
  await act(page);
  const log: string[] = await page.evaluate('log');
  let at = 0;
  for (const event of events) {
    at = log.indexOf(event, at) + 1;
    if (!at)
      throw new Error(`no "${event}" in: ${log.join(', ') || 'no events'}`);
  }
  if (state)
    is(await page.evaluate(state[0]), state[1]);
}

const pasteboard = (): { types: string[], changes: number } => JSON.parse(execFileSync('osascript', ['-l', 'JavaScript', '-e',
  `ObjC.import('AppKit'); const board = $.NSPasteboard.generalPasteboard;
   JSON.stringify({ types: ObjC.deepUnwrap(board.types) ?? [], changes: board.changeCount })`], { encoding: 'utf8' }));
const PLAIN = ['public.utf8-plain-text', 'NSStringPboardType'];
const utf8 = { encoding: 'utf8', env: { ...process.env, LC_ALL: 'en_US.UTF-8' } } as const;

async function clipboard(kit: Kit): Promise<Found> {
  const { url } = await kit.serve(html(pageFile('actions.html')));
  const tab = await kit.tab(url);
  const before = pasteboard();
  const shared = !(await tab.evaluate(() => navigator.userAgent)).includes('Headless');
  if (shared && before.types.some(type => !PLAIN.includes(type)))
    return { ok: 'look', found: 'not run: the clipboard holds more than plain text, which it could not put back; run `printf x | pbcopy`, then this again' };
  const OURS = 'copied by the browserd test';
  const held = shared ? execFileSync('pbpaste', utf8) : '';
  let copied = 0;
  const putBack = () => {
    if (shared && pasteboard().changes !== before.changes && execFileSync('pbpaste', utf8) === OURS)
      execFileSync('pbcopy', { input: held, env: utf8.env });
  };
  process.once('exit', putBack); // run.ts exits on Ctrl-C, which skips finally
  try {
    const failed = await failures([
      ['copy and paste', async () => {
        await tab.evaluate(`reset(${JSON.stringify(OURS)})`);
        await tab.press('#text', 'Meta+a');
        await tab.press('#text', 'Meta+c');
        copied = pasteboard().changes - before.changes;
        await tab.press('#next', 'Meta+v');
        // Never say what was pasted: if the copy failed, it is the user's.
        is(await tab.evaluate(`$('next').value === ${JSON.stringify(OURS)}`), true);
      }],
      ['paste into rich text', async () => {
        await tab.fill('#rich', '');
        await tab.press('#rich', 'Meta+v');
        is(await tab.evaluate(`$('rich').textContent === ${JSON.stringify(OURS)}`), true);
      }],
      ['cut', async () => { await tab.press('#text', 'Meta+a'); await tab.press('#text', 'Meta+x'); is(await tab.inputValue('#text'), ''); }],
    ]);
    const system = copied ? 'the copy went to the Mac\'s clipboard, since put back' : 'the Mac\'s clipboard never changed';
    return { ok: !Object.keys(failed).length, found: `${told(failed) || 'copy, paste and cut work'}; ${system}`, data: { failed, copied } };
  } finally {
    process.off('exit', putBack);
    putBack();
  }
}

const part = (name: string, inner = '') =>
  `<p>words of ${name}</p><button onclick="this.textContent = 'pressed ${name}'">press ${name}</button> <input aria-label="box ${name}">${inner}`;
const frame = (src: string) => `<iframe src="${src}" width=500 height=300></iframe>`;
const FRAMES = ['the page', 'same site', 'other site', 'nested 1', 'nested 2', 'nested 3', 'below the fold', 'srcdoc', 'sandboxed', 'late', 'moved', 'open shadow', 'in shadow'];

async function serveFrames(kit: Kit): Promise<string> {
  let url = '', other = '';
  ({ url, other } = await kit.serve((request, response) => {
    const far = (name: string) => other + encodeURIComponent(name);
    const near = (name: string) => url + encodeURIComponent(name);
    const pages: { [name: string]: string } = {
      '': part('the page', frame(near('same site')) + frame(far('other site')) + frame(far('nested 1')) + frame(far('below the fold'))
        + `<iframe srcdoc='${part('srcdoc').replaceAll("'", '&#39;')}'></iframe><iframe sandbox=allow-scripts src="${far('sandboxed')}"></iframe>`
        + `<iframe id=moved src="${near('first')}"></iframe><div id=host></div><div id=late></div><script>
          host.attachShadow({ mode: 'open' }).innerHTML = ${JSON.stringify(part('open shadow', frame(far('in shadow'))))};
          setTimeout(() => { moved.src = ${JSON.stringify(far('moved'))}; late.innerHTML = ${JSON.stringify(frame(far('late')))}; }, 500);
        </script>`),
      'nested 1': part('nested 1', frame(near('nested 2'))),
      'nested 2': part('nested 2', frame(far('nested 3'))),
      'below the fold': `<div style="height: 2000px"></div>${part('below the fold')}`,
    };
    const name = decodeURIComponent(request.url!.slice(1));
    html(pages[name] ?? part(name))(request, response);
  }));
  return url;
}

async function useEachFrame(tab: Page, url: string, scrollFirst: boolean): Promise<{ failed: { [name: string]: string }, snapshot: string }> {
  await tab.goto(url, { timeout: 15_000 });
  await tab.frameLocator('#moved').getByText('words of moved').waitFor();
  await tab.frameLocator('#late iframe').getByText('words of late').waitFor();
  const snapshot = await tab.ariaSnapshot({ mode: 'ai' });
  const byRef = (kind: string, name: string) => {
    const found = new RegExp(`${kind} "${name}".*?\\[ref=(\\w+)\\]`).exec(snapshot);
    if (!found)
      throw new Error(`no ref for its ${kind}`);
    return tab.locator(`aria-ref=${found[1]}`);
  };
  const failed = await failures(FRAMES.map(name => [name, async () => {
    if (!snapshot.includes(`words of ${name}`))
      throw new Error('its words are not in the snapshot');
    const button = byRef('button', `press ${name}`), box = byRef('textbox', `box ${name}`);
    if (scrollFirst)
      await scrollAndWait(button);
    await button.click();
    if (await button.textContent() !== `pressed ${name}`)
      throw new Error(LOST);
    await box.pressSequentially('typed');
    is(await box.inputValue(), 'typed');
  }]));
  return { failed, snapshot };
}

const LOST = 'click() returned and nothing was pressed';

// Not scrollIntoViewIfNeeded, which times out in an off-screen frame of another site.
async function scrollAndWait(element: Locator): Promise<void> {
  await element.evaluate((one: any) => one.scrollIntoView({ block: 'center' }));
  await element.page().waitForTimeout(150);
}

async function frames(kit: Kit): Promise<Found> {
  const tab = await kit.tab();
  tab.setDefaultTimeout(3000);
  const { failed, snapshot } = await useEachFrame(tab, await serveFrames(kit), true);
  const apart: string[] = [];
  for (const one of tab.frames().slice(1)) {
    const shared = await tab.context().newCDPSession(one).then(session => session.detach(), error => error.message);
    if (!String(shared).includes('does not have a separate CDP session'))
      apart.push(decodeURIComponent(one.url().split('/').at(-1)!));
  }
  const works = FRAMES.length - Object.keys(failed).length;
  return {
    ok: works === FRAMES.length && apart.includes('other site') && apart.includes('nested 3'),
    found: `${works} of ${FRAMES.length} read, clicked and typed in, ${apart.length} frames with a session of their own${butNot(failed)}`,
    data: { failed, apart, snapshot },
  };
}

async function lostClicks(kit: Kit): Promise<Found> {
  const LOADS = 8;
  const url = await serveFrames(kit);
  const tab = await kit.tab();
  tab.setDefaultTimeout(3000);
  const lost: { [way: string]: string[] } = { alone: [], scrolled: [] };
  const other: string[] = [];
  for (let load = 0; load < LOADS; load++) {
    for (const way of ['alone', 'scrolled']) {
      const { failed } = await useEachFrame(tab, url, way === 'scrolled');
      lost[way].push(...Object.keys(failed).filter(name => failed[name] === LOST));
      other.push(...Object.keys(failed).filter(name => failed[name] !== LOST).map(name => `${way}, ${name}: ${failed[name]}`));
    }
  }
  await tab.goto(url);
  const button = tab.frameLocator('iframe[src$=fold]').getByRole('button');
  const pictures = await failures([
    ['a screenshot of an element in such a frame', () => button.screenshot()],
    ['one after the scroll', () => scrollAndWait(button).then(() => button.screenshot())],
  ]);
  return {
    ok: !lost.alone.length && !lost.scrolled.length && !other.length && !told(pictures),
    found: `of ${FRAMES.length * LOADS} clicks each way, click() alone lost ${lost.alone.length} without an error, and ${lost.scrolled.length} after a scroll and 150 ms`
      + (other.length ? `; ${other.length} failed with one, first ${other[0]}` : '') + butNot(pictures),
    data: { lost, other, pictures },
  };
}

async function closedRoot(kit: Kit): Promise<Found> {
  const { url } = await kit.serve(html(`<div id=host></div><script>
    const root = host.attachShadow({ mode: 'closed' });
    root.innerHTML = ${JSON.stringify(part('closed shadow'))};
    root.querySelector('button').addEventListener('click', event => window.clicked = event.isTrusted);
  </script>`));
  const tab = await kit.tab(url);
  const failed = await failures([
    ['read by a snapshot', async () => is((await tab.ariaSnapshot({ mode: 'ai' })).includes('words of closed shadow'), true)],
    ['found by a locator', async () => is(await tab.getByRole('button').count(), 1)],
    ['clicked at its pixels', async () => {
      const { x, y, height } = (await tab.locator('#host').boundingBox())!;
      await tab.mouse.click(x + 20, y + height - 10);
      is(await tab.evaluate('window.clicked'), true);
    }],
  ]);
  return { ok: !Object.keys(failed).length, found: told(failed) ? `not ${told(failed)}` : 'read, found and clicked', data: failed };
}

const PUBLIC_PAGES = [
  'https://en.wikipedia.org/wiki/United_States',
  'https://en.wikipedia.org/wiki/List_of_S%26P_500_companies',
  'https://news.ycombinator.com/',
  'https://github.com/microsoft/playwright',
  'https://developer.mozilla.org/en-US/docs/Web/API',
  'https://html.spec.whatwg.org/multipage/input.html',
  'https://docs.python.org/3/library/stdtypes.html',
  'https://www.gutenberg.org/cache/epub/1342/pg1342-images.html',
  'https://www.theguardian.com/international',
  'https://www.apple.com/iphone/compare/',
];
const words = (text: string) => new Set(text.toLowerCase().match(/[\p{L}\p{N}]+/gu));

async function timed<T>(run: () => Promise<T>): Promise<[result: T, ms: number]> {
  const times: number[] = [];
  let result: T;
  for (let round = 0; round < 3; round++) {
    const start = performance.now();
    result = await run();
    times.push(performance.now() - start);
  }
  return [result!, Math.round(times.sort((a, b) => a - b)[1])];
}

async function snapshots(kit: Kit): Promise<Found> {
  const tab = await kit.tab();
  const data: { [measure: string]: any }[] = [];
  for (const url of PUBLIC_PAGES) {
    const failed = await failures([[url, async () => {
      await tab.goto(url, { waitUntil: 'domcontentloaded' });
      await tab.waitForLoadState('load', { timeout: 4000 }).catch(() => {});
      await tab.waitForTimeout(1000);
      const [elements, shown] = await tab.evaluate(() => [document.querySelectorAll('*').length, document.body.innerText] as const);
      const [plain, plainMs] = await timed(() => tab.ariaSnapshot());
      const [ai, aiMs] = await timed(() => tab.ariaSnapshot({ mode: 'ai' }));
      const missing = [...words(shown).difference(words(ai.replace(/^ *- \/url: .*$/gm, '')))];
      const row = { url, title: await tab.title(), elements, plainMs, aiMs, plainSize: plain.length, aiSize: ai.length,
        refs: ai.match(/\[ref=/g)?.length ?? 0, words: words(shown).size, missing: missing.length, some: missing.slice(0, 20) };
      if (kit.target.brand === 'port') {
        const session = await tab.context().newCDPSession(tab);
        const [{ nodes }, todayMs] = await timed(() => session.send('Accessibility.getFullAXTree'));
        const today = words(nodes.filter(node => !node.ignored).map(node => node.name?.value ?? '').join(' '));
        Object.assign(row, { todayMs, todayMissing: words(shown).difference(today).size });
      }
      data.push(row);
    }]]);
    if (failed[url])
      data.push({ url, failed: failed[url] });
  }
  const read = data.filter(({ failed }) => !failed);
  if (!read.length)
    return { ok: false, found: 'no page could be read', data };
  const sum = (measure: string) => read.reduce((total, row) => total + row[measure], 0);
  const slowest = read.toSorted((a, b) => b.aiMs - a.aiMs)[0];
  const share = 100 * (1 - sum('missing') / sum('words'));
  const today = kit.target.brand === 'port' ? `; today's tree takes ${sum('todayMs')} ms, ${slowest.todayMs} on that page, and holds ${(100 * (1 - sum('todayMissing') / sum('words'))).toFixed(1)}%` : '';
  return {
    ok: data.every(({ failed }) => !failed) && share > 98 && 'look', // no slower than today's tree, which --compare prints
    found: `${read.length} of ${PUBLIC_PAGES.length} pages, ${sum('elements')} elements: with refs ${sum('aiMs')} ms in all, at most ${slowest.aiMs} ms (${slowest.elements} elements); `
      + `plain ${sum('plainMs')} ms; ${share.toFixed(1)}% of the words shown are in it${today}`,
    data,
  };
}

// Made for each run, since a key in the repo would look like a secret.
async function selfSigned(): Promise<{ url: string, close(): void }> {
  const folder = mkdtempSync(join(tmpdir(), 'browserd-c9-'));
  const [key, cert] = ['key', 'cert'].map(name => join(folder, name));
  execFileSync('openssl', ['req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1', '-subj', '/CN=localhost', '-keyout', key, '-out', cert], { stdio: 'ignore' });
  const server = https.createServer({ key: readFileSync(key), cert: readFileSync(cert) }, html('past the warning'));
  rmSync(folder, { recursive: true });
  await new Promise<void>(listening => server.listen(0, '127.0.0.1', listening));
  return { url: `https://127.0.0.1:${(server.address() as AddressInfo).port}/`, close: () => { server.closeAllConnections(); server.close(); } };
}

async function unusedPort(): Promise<number> {
  const server = createServer();
  await new Promise<void>(listening => server.listen(0, '127.0.0.1', listening));
  const { port } = server.address() as AddressInfo;
  await new Promise(closed => server.close(closed));
  return port;
}

async function navigation(kit: Kit): Promise<Found> {
  const { url } = await kit.serve((request, response) => {
    const path = request.url!.slice(1);
    if (path === 'hangs')
      return;
    if (path === 'drops')
      return void request.socket.destroy();
    if (path === 'loops' || /^hop\d$/.test(path))
      return void response.writeHead(302, { location: path === 'loops' ? '/loops' : path === 'hop1' ? '/200' : `/hop${Number(path[3]) - 1}` }).end();
    const script = { script: `<script>location.replace('/200')</script>`, refresh: '<meta http-equiv=refresh content="0; url=/200">' }[path] ?? '';
    response.writeHead(Number(path) || 200, { 'content-type': 'text/html' }).end(`<!doctype html><title>${path}</title>${script}<a href="/linked">${path}</a>
      <script>addEventListener('pageshow', event => window.kept = event.persisted)</script>`);
  });
  const tab = await kit.tab(url);
  tab.setDefaultTimeout(5000);
  const status = (path: string) => async () => is((await tab.goto(url + path))?.status(), Number(path));
  const failsThenRecovers = (to: string, code: string) => async () => {
    const said = await tab.goto(to, { timeout: 2000 }).then(() => 'loaded', error => error.message.split('\n')[0]);
    if (!said.includes(code))
      throw new Error(`"${said}", not ${code}`);
    // Chrome's error page arrives after the error, and would interrupt the next goto.
    if (code.startsWith('ERR_') && code !== 'ERR_ABORTED')
      await tab.waitForURL('chrome-error://chromewebdata/', { waitUntil: 'commit' });
    is((await tab.goto(url + '200'))?.status(), 200);
  };
  const usable = async (title: string) => {
    is(await tab.title(), title);
    is((await tab.ariaSnapshot({ mode: 'ai' })).includes(`link "${title}"`), true);
  };
  let kept: unknown;
  const checks: Check[] = [
    ...['200', '404', '500'].map((code): Check => [code, status(code)]),
    ['three redirects', async () => {
      const response = (await tab.goto(url + 'hop3'))!;
      const from: string[] = [];
      for (let request = response.request().redirectedFrom(); request; request = request.redirectedFrom())
        from.push(new URL(request.url()).pathname);
      is([response.status(), tab.url(), from], [200, url + '200', ['/hop1', '/hop2', '/hop3']]);
    }],
    ['a script that moves on', async () => { await tab.goto(url + 'script'); await tab.waitForURL(url + '200'); await usable('200'); }],
    ['a meta refresh', async () => { await tab.goto(url + 'refresh'); await tab.waitForURL(url + '200'); await usable('200'); }],
    ['204', failsThenRecovers(url + '204', 'ERR_ABORTED')],
    ['a redirect loop', failsThenRecovers(url + 'loops', 'ERR_TOO_MANY_REDIRECTS')],
    ['a refused connection', failsThenRecovers(`http://127.0.0.1:${await unusedPort()}/`, 'ERR_CONNECTION_REFUSED')],
    ['a dropped connection', failsThenRecovers(url + 'drops', 'ERR_EMPTY_RESPONSE')],
    ['a name that does not exist', failsThenRecovers('http://browserd.invalid/', 'ERR_NAME_NOT_RESOLVED')],
    ['a response that hangs', failsThenRecovers(url + 'hangs', 'Timeout 2000ms exceeded')],
    ['a link', async () => { await tab.goto(url + 'from'); await tab.click('a'); await tab.waitForURL(url + 'linked'); await usable('linked'); }],
    // Not until load, which a page out of the back and forward cache never fires again.
    ['back', async () => { await tab.goBack({ waitUntil: 'commit' }); is(tab.url(), url + 'from'); await usable('from'); kept = await tab.evaluate('window.kept'); }],
    ['forward', async () => { await tab.goForward({ waitUntil: 'commit' }); is(tab.url(), url + 'linked'); await usable('linked'); }],
    ['reload', async () => is((await tab.reload())?.status(), 200)],
    ['a move within the page', async () => {
      is(await tab.goto(url + 'linked#part'), null);
      await tab.evaluate(`history.pushState(null, '', '/pushed')`);
      is(tab.url(), url + 'pushed');
      await tab.goBack({ waitUntil: 'commit' });
      is(tab.url(), url + 'linked#part');
    }],
  ];
  const failed = await failures(checks);
  const works = checks.length - Object.keys(failed).length;
  const cache = `going back ${kept ? 'took the page from' : 'did not use'} the back and forward cache`;
  return { ok: works === checks.length, found: `${works} of ${checks.length} reported as they are; ${cache}${butNot(failed)}`, data: { failed, kept } };
}

async function certificate(kit: Kit): Promise<Found> {
  const { url } = await kit.serve(html('safe'));
  const secure = await selfSigned();
  try {
    const tab = await kit.tab(url);
    tab.setDefaultTimeout(5000);
    const port = kit.target.brand === 'port';
    const id = port ? undefined : (await kit.ask('aTab', { url })).tab;
    const said = await tab.goto(secure.url).then(() => 'loaded', error => error.message.split('\n')[0]);
    await tab.waitForTimeout(500);
    const stuck = await failures([
      ['a screenshot of it', () => tab.screenshot()],
      ['a goto from it', () => tab.goto(url)],
    ]);
    // Chrome keeps an extension's debugger off its warning pages, so only chrome.tabs can leave one.
    if (!port)
      await kit.ask('aGoto', { tab: id, url });
    const after = await failures([['the tab after it', async () => {
      await tab.waitForURL(url);
      is([await tab.textContent('body'), (await tab.goto(url + 'more'))?.status()], ['safe', 200]);
    }]]);
    const reported = said.includes('ERR_CERT_AUTHORITY_INVALID');
    return {
      ok: reported && !told(after),
      found: `${reported ? 'reported' : `NOT reported (${said})`}; ${told(stuck) ? `Playwright fails at ${told(stuck)}` : 'Playwright leaves it itself'}`
        + `${butNot(after) || `; the tab works again after${port ? '' : ' chrome.tabs.update'}`}`,
      data: { said, stuck, after },
    };
  } finally {
    secure.close();
  }
}

type Feature = { name: string, loses?: string, run(): Promise<unknown> };

async function gaps(kit: Kit): Promise<Found> {
  const { url } = await kit.serve((request, response) => {
    const [type, body] = {
      '/worker.js': ['text/javascript', 'self.name = "a worker"'],
      '/service.js': ['text/javascript', 'addEventListener("install", () => {})'],
      '/json': ['application/json', JSON.stringify({ method: request.method, extra: request.headers['x-extra'] })],
      '/seen': ['application/json', JSON.stringify({ site: request.headers['sec-fetch-site'], strict: /c10=1/.test(request.headers.cookie ?? '') })],
    }[request.url!] ?? ['text/html', `<!doctype html><title>${request.url}</title><body style="height: 3000px"><a href="/opened">open</a>
      <script>window.first = window.early ?? 'nothing'</script>`];
    response.writeHead(200, { 'content-type': type }).end(body);
  });
  const sockets = new WebSocketServer({ port: 0, host: '127.0.0.1' }).on('connection', socket => socket.send('hello'));
  const tab = await kit.tab(url);
  tab.setDefaultTimeout(3000);
  const context = tab.context(), browser = context.browser()!;
  await context.addInitScript('window.early = "the init script"');
  const get = (options = {}): Promise<any> => tab.evaluate(options => fetch('/json', options).then(response => response.json()), options);
  const heard = async <T>(event: Promise<T>, act: string): Promise<T> => (await Promise.all([event, tab.evaluate(act)]))[0];
  const opened: string[] = [];
  context.on('request', request => opened.push(request.url()));
  let next: Page | undefined;

  // No context call for cookies, storage or permissions belongs here: each would act on the user's own.
  const features: Feature[] = [
    { name: 'the browser\'s version', run: async () => is(/^\d+\./.test(browser.version()), true) },
    { name: 'a CDP session on a tab', loses: 'any command Playwright has no call for has to go in beside it, at the relay',
      run: async () => (await context.newCDPSession(tab)).detach() },
    { name: 'a second client on the tab', loses: 'the recorder, the pointer steps and the screenshots each open a connection of their own today',
      run: async () => is((await kit.session()).contexts()[0].pages().some(page => page.url() === tab.url()), true) },
    { name: 'a context of its own', loses: 'nothing today: a tab without the profile\'s logins',
      run: async () => (await browser.newContext()).close() },
    { name: 'a tab the page opens', run: async () => {
      [next] = await Promise.all([context.waitForEvent('page', { timeout: 3000 }), tab.click('a', { modifiers: ['Meta'] })]);
      await next.waitForURL(url + 'opened');
    } },
    { name: 'its first request', loses: 'the recorder misses the request that opened such a tab, over a debugging port too',
      run: async () => is(opened.includes(url + 'opened'), true) },
    { name: 'an init script before its first script', loses: 'a script meant for every page does not reach the first one of such a tab',
      run: async () => is(await next!.evaluate('window.first'), 'the init script') },
    { name: 'an init script', run: async () => { await tab.reload(); is(await tab.evaluate('window.first'), 'the init script'); } },
    { name: 'service workers', loses: 'nothing today: their requests and console', run: async () => {
      try {
        await Promise.all([context.waitForEvent('serviceworker', { timeout: 3000 }), tab.evaluate(`navigator.serviceWorker.register('/service.js').then(() => {})`)]);
      } finally {
        await tab.evaluate(`navigator.serviceWorker.getRegistrations().then(all => Promise.all(all.map(one => one.unregister())))`);
      }
    } },
    { name: 'web workers', run: async () => is(await (await heard(tab.waitForEvent('worker'), `void new Worker('/worker.js')`)).evaluate('self.name'), 'a worker') },
    { name: 'console messages', run: async () => is((await heard(tab.waitForEvent('console'), `console.log('said', 1)`)).text(), 'said 1') },
    { name: 'uncaught errors', run: async () => is((await heard(tab.waitForEvent('pageerror'), `setTimeout(() => { throw new Error('thrown') })`)).message, 'thrown') },
    { name: 'web sockets', run: async () => {
      const socket = await heard(tab.waitForEvent('websocket'), `void new WebSocket('ws://127.0.0.1:${(sockets.address() as AddressInfo).port}')`);
      is((await socket.waitForEvent('framereceived', { timeout: 3000 })).payload, 'hello');
    } },
    { name: 'a response\'s body, address and timing', run: async () => {
      const response = await heard(tab.waitForEvent('response'), `void fetch('/json', { method: 'POST', body: 'sent' })`);
      is([(await response.json()).method, response.request().postData(), (await response.serverAddr())?.ipAddress], ['POST', 'sent', '127.0.0.1']);
      is(response.request().timing().responseStart >= 0, true);
    } },
    { name: 'answering a request', run: async () => {
      await tab.route('**/json', route => route.fulfill({ json: { method: 'made up' } }));
      const { method } = await get();
      await tab.unroute('**/json');
      is([method, (await get()).method], ['made up', 'GET']);
    } },
    { name: 'extra headers', run: async () => { await tab.setExtraHTTPHeaders({ 'x-extra': 'sent' }); is((await get()).extra, 'sent'); await tab.setExtraHTTPHeaders({}); } },
    { name: 'offline', run: async () => {
      await context.setOffline(true);
      const failed = await get().catch(() => 'offline');
      await context.setOffline(false);
      is([failed, (await get()).method], ['offline', 'GET']);
    } },
    { name: 'a function the page can call', run: async () => { await tab.exposeFunction('double', (n: number) => n * 2); is(await tab.evaluate('double(21)'), 42); } },
    { name: 'window size', run: async () => { await tab.setViewportSize({ width: 501, height: 402 }); is(await tab.evaluate('[innerWidth, innerHeight]'), [501, 402]); } },
    { name: 'dark mode', run: async () => { await tab.emulateMedia({ colorScheme: 'dark' }); is(await tab.evaluate(`matchMedia('(prefers-color-scheme: dark)').matches`), true); } },
    { name: 'screenshots', run: async () => {
      const height = (png: Buffer) => png.readUInt32BE(20);
      is([height(await tab.screenshot({ scale: 'css' })), height(await tab.screenshot({ scale: 'css', fullPage: true })) >= 3000], [402, true]);
      is(height(await tab.locator('a').screenshot({ scale: 'css' })) < 50, true);
    } },
    { name: 'a screencast', run: async () => {
      const frame = Promise.withResolvers<void>();
      await tab.screencast.start({ onFrame: () => frame.resolve() });
      await frame.promise;
      await tab.screencast.stop();
    } },
    { name: 'a trace', run: async () => { await context.tracing.start({ screenshots: true, snapshots: true }); await tab.click('a', { trial: true }); await context.tracing.stop(); } },
    { name: 'a PDF of the page', run: async () => is((await tab.pdf()).length > 1000, true) },
    { name: 'script coverage', loses: 'nothing today: V8 gives an extension no profiler', run: async () => { await tab.coverage.startJSCoverage(); await tab.reload(); is((await tab.coverage.stopJSCoverage()).length > 0, true); } },
    { name: 'SameSite=Strict cookies on a goto', run: async () => {
      await tab.evaluate(`document.cookie = 'c10=1; SameSite=Strict; Max-Age=10'`);
      const { strict } = await (await tab.goto(url + 'seen'))!.json();
      await tab.evaluate(`document.cookie = 'c10=; Max-Age=0'`);
      is(strict, true);
    } },
    { name: 'a goto like a typed address', loses: 'a site is told Sec-Fetch-Site: cross-site, not none, for each page browserd opens, since Chrome counts it as opened by the extension',
      run: async () => is((await (await tab.goto(url + 'seen'))!.json()).site, 'none') },
    { name: 'a data: page', loses: 'Chrome blocks it for the same reason; page.setContent shows the same text', run: async () => { await tab.goto('data:text/html,<p>inline'); is(await tab.textContent('p'), 'inline'); } },
    { name: 'a page set as text', run: async () => { await tab.setContent('<p>set'); is(await tab.textContent('p'), 'set'); } },
    { name: 'back, until load', loses: 'nothing with waitUntil: "commit"; without it goBack and goForward run out their timeout when Chrome kept the page, over a debugging port too',
      run: async () => { await tab.goto(url); await tab.goto(url + 'second'); await tab.goBack(); } },
  ];
  const failed = await failures(features.map(({ name, run }) => [name, run]), 5000);
  await next?.close();
  sockets.close();
  const known = features.filter(({ name, loses }) => loses && name in failed);
  const unknown = Object.entries(failed).filter(([name]) => !known.some(feature => feature.name === name));
  return {
    ok: !unknown.length,
    found: `${features.length - Object.keys(failed).length} of ${features.length} work; known gaps: ${known.map(({ name }) => `${name} (${failed[name]})`).join('; ') || 'none'}`
      + (unknown.length ? `; UNEXPLAINED: ${told(Object.fromEntries(unknown))}` : ''),
    data: known.map(({ name, loses }) => ({ name, loses, failed: failed[name] })),
  };
}

export const tests: { [row: string]: Test } = {
  c1: {
    title: 'each action reaches the page as a hand\'s would',
    async run(kit) {
      const { url } = await kit.serve(html(pageFile('actions.html')));
      const tab = await kit.tab(url);
      tab.setDefaultTimeout(3000);
      const failed = await failures(actions.map(action => [action.name, () => acts(tab, action)]));
      const count = Object.keys(failed).length;
      return { ok: !count, found: `${actions.length - count} of ${actions.length} work${butNot(failed)}`, data: failed };
    },
  },
  c1b: { title: 'copy, paste and cut', run: clipboard },
  c2: { title: 'frames and open shadow roots, by a snapshot\'s refs', run: frames },
  c2b: { title: 'a closed shadow root', run: closedRoot },
  c2c: { title: 'clicks and screenshots that scroll to a frame of another site', run: lostClicks },
  c3: { title: 'snapshots of long public pages', user: 'Ten public pages open in the background and join your history.', run: snapshots },
  c9: { title: 'navigation, and the errors it ends in', run: navigation },
  c9b: { title: 'a certificate warning', run: certificate },
  c10: { title: 'what else Playwright can do over a debugging port', run: gaps },
};
