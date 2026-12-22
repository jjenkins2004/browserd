// C4 to C8: uploads, downloads, dialogs, the browser's own boxes, and what connecting changes in a page.

import { createHash, randomBytes } from 'node:crypto';
import { createReadStream, mkdtempSync, readFileSync, rmdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import type http from 'node:http';
import { tmpdir } from 'node:os';
import { basename, dirname, join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import type { ElementHandle, JSHandle, Locator, Page } from 'playwright-core';
import { type Kit, type Test } from '../kit.ts';

declare global {
  interface Window {
    sent?: boolean;
    showOpenFilePicker(): Promise<FileSystemFileHandle[]>;
  }
  interface Uint8ArrayConstructor {
    fromBase64(text: string): Uint8Array<ArrayBuffer>;
  }
}

const KB = 1024, MB = 1024 * KB;
const PIECE = 8 * MB;
const SIZES = { 'small.bin': KB, 'middle.bin': 40 * MB, 'large.bin': 200 * MB };

const sha = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex');
const firstLine = (error: Error) => error.message.split('\n')[0];
const since = (start: number) => Math.round(performance.now() - start);
const page = (response: http.ServerResponse, body: string): void =>
  void response.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }).end(`<!doctype html>${body}`);

const tabOf = async (kit: Kit, site: string): Promise<number> => (await kit.ask('cTabs', { site }))[0].id;

async function withFiles<T>(sizes: { [name: string]: number }, use: (paths: string[]) => Promise<T>): Promise<T> {
  const folder = mkdtempSync(join(tmpdir(), 'browserd-c4-'));
  try {
    return await use(Object.entries(sizes).map(([name, size]) => {
      writeFileSync(join(folder, name), randomBytes(size));
      return join(folder, name);
    }));
  } finally {
    rmSync(folder, { recursive: true });
  }
}

const UPLOAD = `<title>uploads</title>
<input id=one type=file><input id=many type=file multiple>
<button id=chooser>choose</button><button id=picker>pick</button>
<div id=zone style="width:200px;height:100px;border:1px solid">drop here</div><pre id=got></pre>
<script>
const send = async files => {
  for (const file of files)
    got.textContent += await (await fetch('/got?name=' + encodeURIComponent(file.name), { method: 'POST', body: file })).text() + '\\n';
};
onchange = event => send(event.target.files);
chooser.onclick = () => { const made = document.createElement('input'); made.type = 'file'; made.onchange = () => send(made.files); made.click(); };
picker.onclick = async () => {
  try { send([await (await showOpenFilePicker())[0].getFile()]); } catch (error) { got.textContent += error.message + '\\n'; }
};
zone.ondragover = event => event.preventDefault();
zone.ondrop = event => { event.preventDefault(); send(event.dataTransfer.files); };
</script>`;

function uploads(request: http.IncomingMessage, response: http.ServerResponse): void {
  const { pathname, searchParams } = new URL(request.url!, 'http://site');
  if (pathname !== '/got')
    return page(response, pathname === '/framed' ? `<iframe src="http://localhost:${request.socket.localPort}/" width=600 height=400></iframe>` : UPLOAD);
  const hash = createHash('sha256');
  let size = 0;
  request.on('data', data => { hash.update(data); size += data.length; });
  request.on('end', () => response.end(`${searchParams.get('name')} ${size} ${hash.digest('hex')}`));
}

const lineFor = (path: string) => `${basename(path)} ${statSync(path).size} ${sha(readFileSync(path))}`;

async function filesIn(target: ElementHandle, paths: string[]): Promise<JSHandle<File[]>> {
  const files = await target.evaluateHandle(() => [] as File[]);
  for (const path of paths) {
    const pieces = await files.evaluateHandle(() => [] as Blob[]);
    for await (const piece of createReadStream(path, { highWaterMark: PIECE }))
      await pieces.evaluate((pieces, data) => void pieces.push(new Blob([Uint8Array.fromBase64(data)])), piece.toString('base64'));
    await files.evaluate((files, [pieces, name, lastModified]) => void files.push(new File(pieces, name, { lastModified })),
        [pieces, basename(path), statSync(path).mtimeMs] as const);
  }
  return files;
}

async function give(target: ElementHandle, paths: string[]): Promise<void> {
  await target.evaluate((target, files) => {
    const dataTransfer = new DataTransfer();
    for (const file of files)
      dataTransfer.items.add(file);
    if (target instanceof HTMLInputElement) {
      target.files = dataTransfer.files;
      for (const name of ['input', 'change'])
        target.dispatchEvent(new Event(name, { bubbles: true, composed: true }));
    } else {
      for (const name of ['dragenter', 'dragover', 'drop'])
        target.dispatchEvent(new DragEvent(name, { bubbles: true, cancelable: true, composed: true, dataTransfer }));
    }
  }, await filesIn(target, paths));
}

type Arrival = { right: boolean, ms: number, said: string };

async function arrives(tab: Page, paths: string[], act: () => Promise<unknown>, got = tab.locator('#got')): Promise<Arrival> {
  await got.evaluate(got => got.textContent = '');
  const start = performance.now();
  await act();
  let said = '';
  while (said.split('\n').length <= paths.length && performance.now() - start < 60_000) {
    await sleep(20);
    said = await got.textContent() ?? '';
  }
  return { right: said.trim() === paths.map(lineFor).join('\n'), ms: since(start), said: said.trim().slice(0, 200) };
}

const told = (results: { [name: string]: Arrival }) =>
  Object.entries(results).map(([name, { right, ms, said }]) => `${name} ${right ? `${ms} ms` : `WRONG (${said || 'nothing came'})`}`).join(', ');

const c4: { [row: string]: Test } = {
  c4a: {
    title: 'uploads sent as bytes in pieces, which need no file access',
    async run(kit) {
      const { url } = await kit.serve(uploads);
      const tab = await kit.tab(url);
      return await withFiles(SIZES, async ([small, middle, large]) => {
        const one = await tab.$('#one'), many = await tab.$('#many'), results: { [name: string]: Arrival } = {};
        results['1 KB'] = await arrives(tab, [small], () => give(one!, [small]));
        results['40 MB'] = await arrives(tab, [middle], () => give(one!, [middle]));
        results['200 MB'] = await arrives(tab, [large], () => give(one!, [large]));
        results['two at once'] = await arrives(tab, [small, middle], () => give(many!, [small, middle]));
        return { ok: Object.values(results).every(({ right }) => right), found: told(results), data: results };
      });
    },
  },

  c4b: {
    title: "Playwright's own uploads",
    async run(kit) {
      const { url } = await kit.serve(uploads);
      const tab = await kit.tab(url);
      return await withFiles(SIZES, async ([small, middle, large]) => {
        const results = {
          '1 KB': await arrives(tab, [small], () => tab.setInputFiles('#one', small)),
          '40 MB': await arrives(tab, [middle], () => tab.setInputFiles('#one', middle, { timeout: 60_000 })),
        };
        const refused = await tab.setInputFiles('#one', large).then(() => 'taken', firstLine);
        return { ok: refused.includes('larger than 50Mb') && Object.values(results).every(({ right }) => right), found: `${told(results)}, 200 MB: ${refused}`, data: results };
      });
    },
  },

  c4c: {
    title: 'files into a chooser and a picker opened by script, a drop zone, and a frame from another site, as bytes',
    async run(kit) {
      const { url } = await kit.serve(uploads);
      const tab = await kit.tab();
      const choosers: string[] = [];
      tab.on('filechooser', () => choosers.push('opened')); // while something listens, Chrome opens no window for one
      await tab.goto(url);
      const before = await kit.screen();
      return await withFiles({ 'file.bin': 20 * MB }, async ([path]) => {
        const results: { [name: string]: Arrival } = {};
        results.chooser = await arrives(tab, [path], async () => {
          const [chooser] = await Promise.all([tab.waitForEvent('filechooser'), tab.click('#chooser')]);
          await give(chooser.element(), [path]);
        });
        results['drop zone'] = await arrives(tab, [path], async () => give((await tab.$('#zone'))!, [path]));
        results["Playwright's drop"] = await arrives(tab, [path], () => tab.locator('#zone').drop({ files: path }));

        await tab.click('#picker');
        await tab.waitForFunction(() => document.querySelector('#got')!.textContent!.includes('Intercepted'), null, { timeout: 3000 }).catch(() => {});
        const refusal = (await tab.textContent('#got'))!.trim().split('\n').at(-1);
        // A picker must return a file handle, and a script can make one only for a file in the site's private storage.
        try {
          results.picker = await arrives(tab, [path], async () => {
            await (await filesIn((await tab.$('#got'))!, [path])).evaluate(async ([file]) => {
              const root = await navigator.storage.getDirectory();
              const handle = await root.getFileHandle(file.name, { create: true });
              const writer = await handle.createWritable();
              await writer.write(file);
              await writer.close();
              window.showOpenFilePicker = async () => [handle];
            });
            await tab.click('#picker');
          });
        } finally {
          await tab.evaluate(async name => (await navigator.storage.getDirectory()).removeEntry(name), basename(path));
        }

        await tab.goto(`${url}framed`);
        const frame = tab.frameLocator('iframe');
        results.frame = await arrives(tab, [path], async () => give((await frame.locator('#one').elementHandle())!, [path]), frame.locator('#got'));
        const still = before === await kit.screen();
        return { ok: still && !!refusal?.includes('Intercepted') && Object.values(results).every(({ right }) => right),
          found: `${told(results)}; the picker untouched says "${refusal}"${still ? '' : '; the screen MOVED'}`, data: { ...results, choosers } };
      });
    },
  },

  c4d: {
    title: 'uploads as a Blob the extension fetches and hands to the page, which need no file access either',
    needsExtension: true,
    async run(kit) {
      const { url } = await kit.serve(uploads);
      const tab = await kit.tab(url);
      const id = await tabOf(kit, url);
      return await withFiles(SIZES, async made => {
        const [small, middle, large] = made;
        const files = await kit.serve((request, response) => void createReadStream(made.find(path => request.url === `/${basename(path)}`)!).pipe(response));
        const send = async (target: string | Locator, paths: string[]) => {
          const element = typeof target === 'string' ? tab.locator(target) : target;
          await element.evaluate(element => element.setAttribute('data-c4', ''));
          await kit.ask('cGive', { tab: id, mark: 'data-c4', files: paths.map(path => ({ url: files.url + basename(path), name: basename(path), lastModified: statSync(path).mtimeMs })) });
          await element.evaluate(element => element.removeAttribute('data-c4'));
        };
        const results: { [name: string]: Arrival } = {
          '1 KB': await arrives(tab, [small], () => send('#one', [small])),
          '40 MB': await arrives(tab, [middle], () => send('#one', [middle])),
          '200 MB': await arrives(tab, [large], () => send('#one', [large])),
          'two at once': await arrives(tab, [small, middle], () => send('#many', [small, middle])),
          'drop zone': await arrives(tab, [middle], () => send('#zone', [middle])),
        };
        await tab.goto(`${url}framed`);
        const frame = tab.frameLocator('iframe');
        results.frame = await arrives(tab, [middle], () => send(frame.locator('#one'), [middle]), frame.locator('#got'));
        return { ok: Object.values(results).every(({ right }) => right), found: told(results), data: results };
      });
    },
  },

  c4e: {
    title: 'uploads by path, with the file access switch as it is',
    needsExtension: true,
    user: 'Once only, to see uploads without file access: on chrome://extensions open Details on "browserd (experiment)", turn off "Allow access to file URLs", run c4 again, then turn it back on.',
    async run(kit) {
      const { url } = await kit.serve(uploads);
      const tab = await kit.tab(url), id = await tabOf(kit, url);
      const { on } = await kit.ask('cFileAccess');
      return await withFiles({ 'large.bin': 200 * MB }, async ([large]) => {
        const { result: { objectId } } = await kit.ask('cCdp', { tab: id, method: 'Runtime.evaluate', params: { expression: 'one' } });
        const set = () => kit.ask('cCdp', { tab: id, method: 'DOM.setFileInputFiles', params: { objectId, files: [large] } });
        if (on) {
          const taken = await arrives(tab, [large], set);
          return { ok: taken.right, found: `the switch is on: ${told({ '200 MB': taken })}` };
        }
        const answer = await set().then(() => 'taken', error => error.message);
        return { ok: answer.includes('Not allowed'), found: `the switch is off: answered "${answer}"` };
      });
    },
  },
};

const REPORT = randomBytes(3 * MB);
const PDF = Buffer.from('%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj 2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj '
    + '3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n');
const DOWNLOADS = `<title>downloads</title><a id=link href=/browserd-c5.bin>link</a> <a id=named href=/browserd-c5.pdf download>saved PDF</a>
<a id=pdf href=/browserd-c5.pdf>PDF</a> <a id=cut href=/cut.bin>cut off</a> <button id=blob>blob</button> <button id=three>three</button>
<script>
const save = (href, name) => Object.assign(document.createElement('a'), { href, download: name }).click();
blob.onclick = () => save(URL.createObjectURL(new Blob(['made in the page'])), 'browserd-c5.txt');
three.onclick = async () => { for (const name of 'abc') { save('/browserd-c5.bin?' + name, ''); await new Promise(next => setTimeout(next, 500)); } };
</script>`;

function downloads(request: http.IncomingMessage, response: http.ServerResponse): void {
  const path = request.url!.split('?')[0];
  if (path === '/browserd-c5.bin')
    response.writeHead(200, { 'content-type': 'application/octet-stream', 'content-disposition': 'attachment; filename="browserd-c5.bin"', 'content-length': REPORT.length }).end(REPORT);
  else if (path === '/browserd-c5.pdf')
    response.writeHead(200, { 'content-type': 'application/pdf', 'content-length': PDF.length }).end(PDF);
  else if (path === '/cut.bin')
    response.writeHead(200, { 'content-type': 'application/octet-stream', 'content-length': REPORT.length }).write(REPORT.subarray(0, MB), () => response.destroy());
  else
    page(response, DOWNLOADS);
}

type Download = { name: string, state: string, error?: string, path?: string, sha?: string, pathAt?: number, endedAt?: number };
type Heard = { downloads: Download[], page: string[], waited: number };

async function heardOf(kit: Kit, tab: number, site: string, act: () => Promise<unknown>, { count = 1, wait = 8000, folder = '' } = {}): Promise<Heard> {
  await kit.ask('cListen', { tab, site, folder, events: ['Page.download'] });
  const start = Date.now();
  const found = new Map<number, Download>();
  let heard: any[] = [];
  try {
    await act();
    while ([...found.values()].filter(({ endedAt }) => endedAt).length < count && Date.now() - start < wait) {
      await sleep(100);
      heard = await kit.ask('cHeard');
      for (const { at, what, item, delta } of heard) {
        if (what === 'created')
          found.set(item.id, { name: item.url.split('/').at(-1), state: item.state });
        if (what === 'changed' && delta.filename)
          found.get(delta.id)!.pathAt = at - start;
        if (what === 'changed' && delta.state)
          Object.assign(found.get(delta.id)!, { state: delta.state.current, endedAt: at - start });
      }
    }
    for (const { id, filename, error, state } of await kit.ask('cDownloads'))
      Object.assign(found.get(id) ?? {}, { path: filename, error, sha: state === 'complete' ? sha(readFileSync(filename)) : undefined });
  } finally {
    await kit.ask('cStopListening');
    await kit.ask('cForget');
  }
  return { downloads: [...found.values()], waited: Date.now() - start,
    page: heard.filter(({ what }) => what.startsWith('Page.')).map(({ what, params }) => `${what.slice(5)} ${params.state ?? params.suggestedFilename}`) };
}

const describe = ({ downloads, page }: Heard) => (downloads.length ? downloads.map(({ state, error, pathAt, endedAt }) =>
  `${state}${error ? ` (${error})` : ''}, ${pathAt === undefined ? 'no path' : `path at ${pathAt} ms`}, ${endedAt === undefined ? 'not ended' : `end at ${endedAt} ms`}`).join(' + ') : 'nothing downloaded')
  + `, the debugger said ${page.length ? [...new Set(page)].join(', ') : 'nothing'}`;

const c5: { [row: string]: Test } = {
  c5a: {
    title: 'what browserd can hear of a download, and its path',
    needsExtension: true,
    async run(kit) {
      const { url } = await kit.serve(downloads);
      const tab = await kit.tab(url), id = await tabOf(kit, url);
      let playwright = 0;
      tab.on('download', () => playwright++);
      const before = await kit.screen();
      const heard: { [name: string]: Heard } = {};
      for (const name of ['link', 'named', 'blob', 'cut'])
        heard[name] = await heardOf(kit, id, url, () => tab.click(`#${name}`));
      const still = before === await kit.screen();
      const want: { [name: string]: string } = { link: sha(REPORT), named: sha(PDF), blob: sha(Buffer.from('made in the page')) };
      const right = Object.entries(want).every(([name, sha]) => heard[name].downloads[0]?.sha === sha) && heard.cut.downloads[0]?.state === 'interrupted';
      return { ok: right && still, data: heard,
        found: `${Object.entries(heard).map(([name, each]) => `${name}: ${describe(each)}`).join('; ')}; Playwright's download event came ${playwright} times${still ? '' : '; the screen MOVED'}` };
    },
  },

  c5b: {
    title: 'a PDF that opens in the viewer, saved by the extension',
    needsExtension: true,
    async run(kit) {
      const { url } = await kit.serve(downloads);
      const tab = await kit.tab(url), id = await tabOf(kit, url);
      const clicked = await heardOf(kit, id, url, () => tab.click('#pdf'), { wait: 3000 });
      const saved = await heardOf(kit, id, url, () => kit.ask('cDownload', { url: `${url}browserd-c5.pdf` }));
      return { ok: saved.downloads[0]?.sha === sha(PDF), data: { clicked, saved },
        found: `a click: ${describe(clicked)}; the extension: ${describe(saved)}` };
    },
  },

  c5c: {
    title: "a folder of browserd's own, named as the download starts",
    needsExtension: true,
    async run(kit) {
      const { url } = await kit.serve(downloads);
      const tab = await kit.tab(url), id = await tabOf(kit, url);
      const folder = `browserd-c5-${randomBytes(4).toString('hex')}`;
      const heard = await heardOf(kit, id, url, () => tab.click('#link'), { folder });
      const [{ path = '', sha: got } = {} as Download] = heard.downloads;
      const placed = basename(dirname(path)) === folder;
      if (placed)
        rmdirSync(dirname(path));
      return { ok: placed && got === sha(REPORT), found: `${describe(heard)}; ${placed ? `it went to ${folder}/${basename(path)} in the download folder` : `it went to ${path || 'nowhere'}`}`, data: heard };
    },
  },

  c5d: {
    title: 'three downloads from one click',
    needsExtension: true,
    async run(kit) {
      const { url } = await kit.serve(downloads);
      const tab = await kit.tab(url), id = await tabOf(kit, url);
      const heard = await heardOf(kit, id, url, () => tab.click('#three'), { count: 3, wait: 6000 });
      const arrived = heard.downloads.filter(({ state }) => state === 'complete').length;
      return { ok: arrived === 3, found: `${arrived} of 3 arrived`, data: heard };
    },
  },

  c5e: {
    title: "a download's bytes read over the debugger in place of downloading it",
    needsExtension: true,
    async run(kit) {
      const { url } = await kit.serve(downloads);
      const { tab } = await kit.ask('cOpen', { url });
      const cdp = (method: string, params = {}) => kit.ask('cCdp', { tab, method, params });
      try {
        await sleep(1000);
        await kit.ask('cAttach', { tab });
        const results: { [name: string]: string } = {};
        await cdp('Fetch.enable', { patterns: [{ urlPattern: '*', requestStage: 'Response' }] });
        for (const [name, bytes] of [['link', REPORT], ['named', PDF]] as const) {
          await kit.ask('cListen', { tab, site: url, events: ['Fetch.requestPaused'] });
          const start = performance.now();
          await cdp('Runtime.evaluate', { expression: `document.querySelector('#${name}').click()`, userGesture: true });
          let heard: any[] = [];
          while (!heard.length && since(start) < 3000) {
            await sleep(50);
            heard = await kit.ask('cHeard');
          }
          const requestId = heard.find(({ what }) => what === 'Fetch.requestPaused')?.params.requestId;
          if (requestId) {
            const { stream } = await cdp('Fetch.takeResponseBodyAsStream', { requestId });
            const pieces: Buffer[] = [];
            for (let piece: any = {}; !piece.eof;) {
              piece = await cdp('IO.read', { handle: stream, size: MB });
              pieces.push(Buffer.from(piece.data, piece.base64Encoded ? 'base64' : 'utf8'));
            }
            await cdp('Fetch.failRequest', { requestId, errorReason: 'Aborted' });
            results[name] = Buffer.concat(pieces).equals(bytes) ? `read in ${since(start)} ms` : 'read WRONG';
          }
          await sleep(300);
          const [download] = await kit.ask('cDownloads');
          if (download)
            results[name] = `${results[name] ?? 'never held'}, and in the user's downloads as ${download.state} ${download.error ?? ''}`;
          await kit.ask('cForget');
          results[name] ??= 'nothing came';
        }
        const { result: { value: at } } = await cdp('Runtime.evaluate', { expression: 'location.href' });
        return { ok: results.link.endsWith(' ms') && results.named.startsWith('read in') && at === url, found: `a plain link: ${results.link}; a link with a download attribute: ${results.named}; the page ${at === url ? 'stayed' : `went to ${at}`}`, data: results };
      } finally {
        await kit.ask('cStopListening');
        await kit.ask('cForget');
        await kit.ask('cClose', { tab });
      }
    },
  },

  c5f: {
    title: '"Ask where to save each file"',
    needsExtension: true,
    longest: 60_000,
    user: 'Before you run this, turn on "Ask where to save each file before downloading" in the browser\'s download settings; if it was off, turn it on now and run c5f again. For 15 s from the start, stay in another window and see whether a save box opens and whether it comes to the front; do not answer it until the result of c5f is printed, then press Cancel in it. Then turn the setting back.',
    async run(kit) {
      const { url } = await kit.serve(downloads);
      const tab = await kit.tab(url), id = await tabOf(kit, url);
      const before = await kit.screen();
      let during = '';
      const heard = await heardOf(kit, id, url, async () => { await tab.click('#link'); await sleep(2000); during = await kit.screen(); }, { wait: 15_000 });
      return { ok: 'look', found: `${describe(heard)}; while it ran the screen ${during === before ? 'did not move' : 'MOVED'}`, data: heard };
    },
  },
};

const DIALOGS = `<title>dialogs</title><button id=alert onclick="alert('read me'); out.textContent = 'went on'">alert</button>
<button id=confirm onclick="out.textContent = confirm('sure?')">confirm</button>
<button id=prompt onclick="out.textContent = String(prompt('name?', 'nobody'))">prompt</button>
<button id=late onclick="setTimeout(() => out.textContent = confirm('still there?'), 500)">late</button><pre id=out></pre>`;
const ARMED = `<title>unsaved</title><input id=text><script>onbeforeunload = event => event.preventDefault()</script>`;

const unsaved: http.RequestListener = (request, response) => page(response, request.url === '/armed' ? ARMED : '<title>next</title>');

async function arm(tab: Page, url: string): Promise<void> {
  await tab.goto(`${url}armed`);
  await tab.click('#text'); // Chrome asks only on a page the user has used
  await tab.keyboard.type('unsaved');
}

const c6: { [row: string]: Test } = {
  c6a: {
    title: 'alert, confirm and prompt answered in the background',
    async run(kit) {
      const { url } = await kit.serve((_, response) => page(response, DIALOGS));
      const tab = await kit.tab(url);
      const before = await kit.screen();
      const wrong: string[] = [], took: number[] = [], shots = new Set<string>();
      let moved = false;
      for (const [kind, accept, want] of [['alert', true, 'went on'], ['confirm', true, 'true'], ['confirm', false, 'false'],
        ['prompt', true, 'typed'], ['prompt', false, 'null'], ['late', true, 'true']] as const) {
        await tab.locator('#out').evaluate(out => out.textContent = '');
        const start = performance.now();
        const answered = tab.waitForEvent('dialog').then(async dialog => {
          took.push(since(start));
          await sleep(300);
          moved ||= before !== await kit.screen();
          shots.add(await tab.screenshot({ timeout: 1000 }).then(() => 'works', () => 'hangs'));
          await (accept ? dialog.accept(kind === 'prompt' ? 'typed' : undefined) : dialog.dismiss());
        });
        await tab.click(`#${kind}`);
        await answered;
        await tab.waitForFunction(() => document.querySelector('#out')!.textContent, null, { timeout: 3000 }).catch(() => {});
        const got = await tab.textContent('#out');
        if (got !== want)
          wrong.push(`${kind} ${accept ? 'accepted' : 'dismissed'} gave "${got}"`);
      }
      return { ok: !wrong.length && !moved, data: { took },
        found: `${6 - wrong.length} of 6 right${wrong.length ? `: ${wrong.join(', ')}` : ''}; heard within ${Math.max(...took)} ms; a screenshot while one is open ${[...shots].join(' or ')}${moved ? '; the screen MOVED' : ''}` };
    },
  },

  c6b: {
    title: '"Leave site?" on leaving and on closing a tab',
    user: 'A tab opens behind yours. Stay in yours and watch for 10 s: whether a "Leave site?" box opens over it, and whether you are taken to another tab. Do not press anything in the box. If you were moved, go back to your tab.',
    async run(kit) {
      const { url } = await kit.serve(unsaved);
      const tab = await kit.tab(url);
      const before = await kit.screen();
      let accept = false, during = before;
      const asked: string[] = [], errors: string[] = [];
      const leave = () => tab.goto(`${url}next`).catch(error => errors.push(firstLine(error)));
      tab.on('dialog', async dialog => {
        asked.push(dialog.type());
        await sleep(1000);
        during = during === before ? await kit.screen() : during;
        await (accept ? dialog.accept() : dialog.dismiss()).catch(error => errors.push(firstLine(error)));
      });
      await arm(tab, url);
      await leave();
      const stayed = tab.url() === `${url}armed`;
      accept = true;
      await sleep(500); // the dismissed navigation is still being cancelled, and would take the next one with it
      await leave();
      const left = tab.url() === `${url}next`;
      await arm(tab, url);
      const start = performance.now();
      const closed = await Promise.race([tab.close().then(() => true, () => false), sleep(8000, false)]);
      return { ok: stayed && left && closed && during === before, data: { asked, errors, before, during },
        found: `dismissed, the page ${stayed ? 'stayed' : 'LEFT'}; accepted, it ${left ? 'left' : 'STAYED'}; closing the tab ${closed ? `took ${since(start)} ms` : 'did NOT end in 8 s'}; asked ${asked.length} times${during === before ? '' : '; the screen MOVED'}` };
    },
  },

  c6c: {
    title: '"Leave site?" kept from opening by a listener in place before the page\'s own',
    async run(kit) {
      const { url } = await kit.serve(unsaved);
      const tab = await kit.tab();
      const before = await kit.screen();
      let asked = 0;
      tab.on('dialog', async dialog => { asked++; await dialog.accept().catch(() => {}); });
      await tab.addInitScript(() => addEventListener('beforeunload', event => event.stopImmediatePropagation()));
      await arm(tab, url);
      await tab.goto(`${url}next`);
      const left = tab.url() === `${url}next`;
      await arm(tab, url);
      await tab.close();
      const still = before === await kit.screen();
      return { ok: left && !asked && still, found: `the page ${left ? 'left' : 'STAYED'} and the tab closed, asked ${asked} times${still ? '' : '; the screen MOVED'}` };
    },
  },

  c6d: {
    title: 'a session that ends with unsaved text in a tab',
    needsExtension: true,
    user: 'A tab opens behind yours. Stay in yours and watch for 5 s: no "Leave site?" box should open, and you should not be taken to another tab. If you are, go back to yours.',
    async run(kit) {
      const { url } = await kit.serve(unsaved);
      const session = await kit.session();
      const tab = await session.contexts()[0].newPage();
      const before = await kit.screen();
      await arm(tab, url);
      await session.close();
      await sleep(3000);
      const still = before === await kit.screen();
      const [left] = await kit.ask('cTabs', { site: url });
      if (left)
        await kit.ask('cClose', { tab: left.id }); // Chrome asks once, and closes when told again
      return { ok: !left && still, found: `3 s later the tab is ${left ? 'STILL OPEN, asking' : 'closed'}${still ? '' : '; the screen MOVED'}` };
    },
  },

  c6e: {
    title: 'HTTP sign-in',
    async run(kit) {
      const asks: http.RequestListener = (request, response) => {
        if (request.headers.authorization === `Basic ${btoa('someone:made-up')}`)
          return page(response, '<title>in</title>');
        response.writeHead(401, { 'www-authenticate': `Basic realm="${request.url}"`, 'content-type': 'text/html' }).end('<title>refused</title>');
      };
      const { url } = await kit.serve(asks);
      const tab = await kit.tab();
      const before = await kit.screen();
      const open = async (path: string) => {
        const start = performance.now();
        const said = await tab.goto(url + path, { timeout: 5000 }).then(async answer => `${answer!.status()} "${await tab.title()}"`, firstLine);
        return `${said} in ${since(start)} ms`;
      };
      const none = await open('none');
      const still = before === await kit.screen();
      const next = await tab.context().newPage(); // the first may be held by the box
      await tab.close();
      await next.context().setHTTPCredentials({ username: 'someone', password: 'made-up' });
      const start = performance.now();
      const status = await next.goto(`${url}given`, { timeout: 5000 }).then(answer => answer!.status(), firstLine);
      const took = since(start);
      const fetched = await next.evaluate(() => fetch('/fetched').then(answer => answer.status, error => error.message)).catch(firstLine);
      await next.context().setHTTPCredentials(null);
      await next.close();
      return { ok: status === 200 && fetched === 200 && still,
        found: `with no password: ${none}${still ? '' : ' and the screen MOVED'}; with one: ${status} in ${took} ms, and ${fetched} for a request of the page's` };
    },
  },
};

type Box = {
  html?: string;
  go?: string;
  act?: (tab: Page) => Promise<unknown>;
  permission?: string;
};
const FRENCH = 'Le petit déjeuner est servi dans la grande salle à manger tous les matins de sept heures à dix heures et demie. ';

const QUIET: { [name: string]: Box } = {
  notifications: { go: "Notification.requestPermission().then(answer => { if (answer !== 'granted') throw { name: answer }; })", permission: 'notifications' },
  location: { go: 'new Promise((yes, no) => navigator.geolocation.getCurrentPosition(yes, no))', permission: 'geolocation' },
  'camera and microphone': { go: 'navigator.mediaDevices.getUserMedia({ video: true, audio: true })', permission: 'camera' },
  // The page tells only whether the read was allowed, never what it read.
  'reading the clipboard': { go: 'navigator.clipboard.readText()', permission: 'clipboard-read' },
  'save password': {
    html: '<form action=/in method=post><input name=user autocomplete=off><input name=pass type=password autocomplete=current-password><button id=enter>sign in</button></form>',
    act: async tab => { await tab.fill('[name=user]', 'someone'); await tab.fill('[name=pass]', 'made-up-1'); await tab.click('#enter'); await tab.waitForURL('**/in'); },
  },
  // What the browser would fill in is the user's own, so the page tells only whether it did.
  autofill: {
    html: '<form onsubmit="event.preventDefault(); sent = true"><input id=mail name=email type=email autocomplete=email><input name=tel autocomplete=tel><input name=street autocomplete=street-address><button>send</button></form><script>sent = false</script>',
    act: async tab => {
      await tab.click('#mail');
      await tab.keyboard.type('a@b');
      await sleep(700);
      await tab.keyboard.press('ArrowDown');
      await tab.keyboard.press('Enter');
      await tab.evaluate(() => {
        const [mail, ...rest] = [...document.forms[0].querySelectorAll('input')];
        if (mail.value !== 'a@b' || rest.some(({ value }) => value))
          throw new Error('the browser FILLED it in');
        if (!window.sent)
          throw new Error('Enter was SWALLOWED');
        document.querySelector('#out')!.textContent = 'Enter reached the page';
      });
    },
  },
  translate: {
    html: `<script>document.documentElement.lang = 'fr'</script><p id=french>${FRENCH.repeat(20)}</p>`,
    act: async tab => {
      await sleep(2000);
      if (!(await tab.textContent('#french'))!.startsWith(FRENCH))
        throw new Error('TRANSLATED');
      await tab.locator('#out').evaluate(out => out.textContent = 'not translated');
    },
  },
  'sending a form again': {
    html: '<form action=/in method=post autocomplete=off><input name=what value=order><button id=enter>order</button></form>',
    act: async tab => { await tab.click('#enter'); await tab.waitForURL('**/in'); await tab.reload(); },
  },
};

const LOUD: { [name: string]: Box } = {
  passkey: { go: "navigator.credentials.get({ publicKey: { challenge: new Uint8Array(32), rpId: 'localhost' } })" },
  'new passkey': { go: `navigator.credentials.create({ publicKey: { challenge: new Uint8Array(32), rp: { id: 'localhost', name: 'made up' },
    user: { id: new Uint8Array(8), name: 'someone', displayName: 'someone' }, pubKeyCredParams: [{ type: 'public-key', alg: -7 }] } })` },
  'screen sharing': { go: 'navigator.mediaDevices.getDisplayMedia({ video: true })' },
  'full screen': { go: 'document.documentElement.requestFullscreen()' },
  'opening another app': { go: "location.href = 'dict://browser'" },
};

const boxPage = ({ html = '', go = '0' }: Box, sent: number) => `<title>box</title>${html}<button id=go>go</button><button id=count>0</button><input id=text><pre id=out>${sent ? `sent ${sent} times` : ''}</pre>
<script>
count.onclick = () => count.textContent++;
go.onclick = async () => { out.textContent = 'waiting'; try { await (${go}); out.textContent = 'given'; } catch (error) { out.textContent = error.name ?? 'refused'; } };
</script>`;

type Met = { said: string, wrong: boolean, click?: string, typing?: string, shot?: string, reloaded?: string, moved?: [string, string], permission?: string };

async function meet(kit: Kit, box: Box, before?: (tab: Page, site: string) => Promise<unknown>): Promise<Met> {
  let sent = 0;
  const { other } = await kit.serve((request, response) => page(response, boxPage(box, request.method === 'POST' ? ++sent : 0)));
  const tab = await kit.tab(other);
  await before?.(tab, other);
  const permission = (tab: Page) => tab.evaluate(async name => name && (await navigator.permissions.query({ name: name as PermissionName })).state, box.permission);
  const allowed = await permission(tab);
  if (allowed === 'granted') // then the box never opens, and what it guards would be read
    return { said: 'already allowed, so not tried', wrong: false };
  const screen = await kit.screen();
  let failed = await (box.act ? box.act(tab) : tab.click('#go')).then(() => '', firstLine);
  await sleep(1500);
  const during = await kit.screen();
  const [now = tab] = tab.isClosed() ? tab.context().pages() : [];
  if (tab.isClosed())
    failed = `LOST the page${now === tab ? '' : ', which came back as a new one'}`;
  const said = failed || (await now.textContent('#out', { timeout: 3000 }).catch(() => failed = 'the page does NOT ANSWER'))!;
  const press = () => now.click('#count', { timeout: 4000 }).then(async () => await now.textContent('#count') === '1' ? 'work' : 'are SWALLOWED', () => 'are BLOCKED');
  const click = await press();
  const typing = await now.locator('#text').pressSequentially('abc', { timeout: 4000 }).then(async () => await now.inputValue('#text') === 'abc' ? 'works' : 'is SWALLOWED', () => 'is BLOCKED');
  const shot = await now.screenshot({ timeout: 5000 }).then(() => 'work', () => 'are BLOCKED');
  const after = await permission(now).catch(() => allowed);
  const reloaded = click === 'work' ? undefined : await now.reload({ timeout: 4000 }).then(press, () => 'are BLOCKED');
  await now.close();
  return { said, wrong: failed !== '', click, typing, shot, reloaded, moved: during === screen ? undefined : [screen, during], permission: after === allowed ? undefined : `${allowed} became ${after}` };
}

async function meetAll(kit: Kit, boxes: { [name: string]: Box }) {
  const met: { [name: string]: Met } = {};
  for (const [name, box] of Object.entries(boxes))
    met[name] = await meet(kit, box);
  const trouble = ({ click, typing, shot, reloaded, moved, permission }: Met) => [click && click !== 'work' && `clicks ${click}, and after a reload ${reloaded}`, typing && typing !== 'works' && `typing ${typing}`,
    shot && shot !== 'work' && `screenshots ${shot}`, moved && 'the screen MOVED', permission && `the permission CHANGED, ${permission}`].filter(Boolean);
  return {
    ok: !Object.values(met).some(each => each.wrong || trouble(each).length),
    found: Object.entries(met).map(([name, each]) => `${name}: ${[each.said, ...trouble(each)].join(', ')}`).join('; '),
    data: met,
  };
}

const c7: { [row: string]: Test } = {
  c7a: {
    title: "the browser's boxes a page opens in its own tab: what the page is told, and whether steps go through",
    run: kit => meetAll(kit, QUIET),
  },

  c7b: {
    title: "the browser's boxes that may open over everything",
    user: 'Stay in your own tab until five tabs titled "box" have opened and closed behind it: note any box that opens over your window and which it was (passkey, screen sharing, full screen, "Open Dictionary?"). Do not press anything in one; each closes by itself.',
    run: kit => meetAll(kit, LOUD),
  },

  c7c: {
    title: 'a passkey request with the debugger answering in place of the browser',
    needsExtension: true,
    user: 'Watch for 5 s: no passkey box should open.',
    async run(kit) {
      const met = await meet(kit, LOUD.passkey, async (_, site) => kit.ask('cCdp', { tab: await tabOf(kit, site), method: 'WebAuthn.enable', params: {} }));
      return { ok: met.moved || met.click !== 'work' ? false : 'look', found: `the page is told: ${met.said}; clicks ${met.click}, typing ${met.typing}, screenshots ${met.shot}`, data: met };
    },
  },
};

const LOOK = `<title>look</title><span id=words>The quick brown fox</span><script>
const look = async () => {
  const media = query => matchMedia(query).matches;
  const fonts = ['initial', 'serif', 'sans-serif', 'monospace', 'system-ui'].map(font => { words.style.fontFamily = font; return words.getBoundingClientRect().width; });
  return {
    inner: [innerWidth, innerHeight], outer: [outerWidth, outerHeight], at: [screenX, screenY],
    screen: [screen.width, screen.height, screen.availWidth, screen.availHeight, screen.colorDepth], ratio: devicePixelRatio, scale: visualViewport.scale,
    dark: media('(prefers-color-scheme: dark)'), reducedMotion: media('(prefers-reduced-motion: reduce)'), contrast: media('(prefers-contrast: more)'),
    forcedColors: media('(forced-colors: active)'), print: media('print'), coarse: media('(pointer: coarse)'), hover: media('(hover: hover)'),
    touch: [navigator.maxTouchPoints, 'ontouchstart' in window], languages: navigator.languages, zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    locale: new Date(0).toLocaleString(), agent: navigator.userAgent, platform: navigator.platform, fonts,
    hints: await navigator.userAgentData.getHighEntropyValues(['architecture', 'bitness', 'fullVersionList', 'model', 'platformVersion', 'wow64', 'formFactors']).then(JSON.stringify),
    focus: document.hasFocus(), visibility: document.visibilityState,
  };
};
const tell = async () => fetch('/told', { method: 'POST', body: JSON.stringify(await look()) });
onresize = tell; tell();
</script>`;
type Look = { [name: string]: unknown };

const changes = (from: Look, to: Look) => Object.keys({ ...from, ...to }).filter(name => JSON.stringify(from[name]) !== JSON.stringify(to[name]))
    .map(name => `${name} ${JSON.stringify(from[name])} to ${JSON.stringify(to[name])}`);
const FOCUS = /^(focus|visibility) /; // Playwright makes every page think it has the focus, noDefaults or not

const c8: { [row: string]: Test } = {
  c8: {
    title: 'what a page sees before a debugger attaches, after, and with Playwright on it',
    needsExtension: true,
    async run(kit) {
      let told: Look = {}, headers: Look = {};
      const { url } = await kit.serve(async (request, response) => {
        if (request.url === '/told') {
          told = JSON.parse(Buffer.concat(await request.toArray()).toString());
          return response.end();
        }
        if (request.url === '/')
          headers = Object.fromEntries(Object.entries(request.headers).filter(([name]) => /^(user-agent|accept|sec-ch|sec-gpc|dnt|cache|pragma)/.test(name)));
        page(response, LOOK);
      });
      const zoom = async () => (await kit.ask('cTabs', { site: url }))[0].zoom;
      const looks: { [when: string]: Look } = {};

      await sleep(7000); // Chrome takes its debugging bar away 5 s after the last test's tab closes, and a hidden page is not told of its new size
      const { tab } = await kit.ask('cOpen', { url });
      try {
        await sleep(1500);
        looks.before = { ...told, headers, zoom: await zoom() };
        await kit.ask('cAttach', { tab });
        await sleep(1500);
        await kit.ask('cCdp', { tab, method: 'Page.navigate', params: { url } }); // for new headers
        await sleep(1500);
        const { result } = await kit.ask('cCdp', { tab, method: 'Runtime.evaluate', params: { expression: 'look()', awaitPromise: true, returnByValue: true } });
        looks.attached = { ...result.value, headers, zoom: await zoom() };
      } finally {
        await kit.ask('cClose', { tab });
      }
      for (const [when, noDefaults] of [['noDefaults', true], ['defaults', false]] as const) {
        const page = await kit.tab(url, { noDefaults });
        await sleep(1500);
        looks[when] = { ...await page.evaluate('look()') as Look, headers, zoom: await zoom() };
        await page.close();
      }
      const changed = Object.entries(looks).slice(1).map(([when, look]) => [when, changes(looks.before, look)] as const);
      return {
        ok: Object.keys(looks.before).length > 20 && changed.every(([when, names]) => names.every(name => when !== 'attached' && FOCUS.test(name))),
        found: `before: ${looks.before.visibility}, ${looks.before.focus ? 'focused' : 'no focus'}, ${(looks.before.inner as number[])?.join(' by ')}; `
          + changed.map(([when, names]) => `${when}: ${names.join(', ') || 'the same'}`).join('; '),
        data: looks,
      };
    },
  },
};

export const tests: { [row: string]: Test } = { ...c4, ...c5, ...c6, ...c7, ...c8 };
