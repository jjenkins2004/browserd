// Group F: sharing the browser with the user. f2a to f2e and f2h search all that a session is told for the words, titles,
// addresses and target ids of decoys: tabs it did not open.

import { randomBytes } from 'node:crypto';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import type http from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { WebSocket } from 'ws';
import { TOKEN } from '../config.ts';
import { html, type Found, type Kit, type Test } from '../kit.ts';

type Answer = { result?: any, error?: { message: string } };
type Held = { page: string, target: string, id: number };

class Raw {
  readonly heard: string[] = [];
  readonly events: any[] = [];
  private _socket: WebSocket;
  private _open: Promise<unknown>;
  private _waiting = new Map<number, (answer: Answer) => void>();
  private _last = 0;

  constructor(kit: Kit) {
    this._socket = new WebSocket(kit['_endpoint']);
    this._open = new Promise(resolve => this._socket.once('open', resolve));
    this._socket.on('message', data => {
      const message = JSON.parse(data.toString());
      if (message.id === undefined) {
        this.heard.push(data.toString());
        this.events.push(message);
      }
      this._waiting.get(message.id)?.(message);
      this._waiting.delete(message.id);
    });
  }

  async send(method: unknown, params: object = {}, sessionId?: unknown, more: object = {}): Promise<Answer> {
    await this._open;
    const id = ++this._last;
    const answered = new Promise<Answer>(resolve => this._waiting.set(id, resolve));
    this._socket.send(JSON.stringify({ id, method, params, sessionId, ...more }));
    return await Promise.race([answered, sleep(5000, { error: { message: 'no answer in 5 s' } })]);
  }

  async evaluate(expression: string, sessionId?: string, contextId?: number): Promise<Answer> {
    return await this.send('Runtime.evaluate', { expression, contextId, awaitPromise: true, returnByValue: true, userGesture: true }, sessionId);
  }

  newest(type: string): { sessionId: string, targetInfo: any } | undefined {
    return this.events.findLast(({ method, params }) => method === 'Target.attachedToTarget' && params.targetInfo.type === type)?.params;
  }

  async event(method: string, from: number): Promise<any> {
    for (let tries = 0; tries < 100; tries++) {
      const event = this.events.slice(from).find(event => event.method === method);
      if (event)
        return event.params;
      await sleep(50);
    }
    throw new Error(`no ${method} in 5 s`);
  }

  async tab(url: string, flatten = true): Promise<Held> {
    const from = this.events.length;
    const { result } = await this.send('Target.createTarget', { url });
    const { sessionId, targetInfo } = this.newest('page')!;
    await this.send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten }, sessionId);
    await this.children(from);
    return { page: sessionId, target: result.targetId, id: targetInfo.tabId };
  }

  async children(from: number): Promise<void> {
    const types = () => this.events.slice(from).filter(({ method }) => method === 'Target.attachedToTarget').map(({ params }) => params.targetInfo.type);
    for (let tries = 0; tries < 60 && !['iframe', 'worker'].every(type => types().includes(type)); tries++)
      await sleep(50);
    await sleep(300); // for a service or shared worker, which must not come
  }

  async close(): Promise<void> {
    if (this._socket.readyState === WebSocket.CLOSED)
      return;
    const closed = new Promise(resolve => this._socket.once('close', resolve));
    this._socket.close();
    await closed;
  }
}

type Decoy = { name: string, word: string, title: string, address: string, url: string, tab: number, target: string };
const MARKS = ['word', 'title', 'address', 'target'] as const;
const random = (what: string) => `${what}${randomBytes(6).toString('hex')}`;

const DECOY = ({ word, title, address }: { word: string, title: string, address: string }) => `<title>${title}</title><p>${word}</p><form><input name=email></form><script>
  const secret = '${word}';
  window.name = 'decoy';
  localStorage.setItem('${address}', secret);
  document.cookie = 'f2own=1; max-age=300; path=/${address}';
  for (const type of ['click', 'keydown', 'input', 'focus', 'visibilitychange', 'pagehide', 'resize'])
    addEventListener(type, () => document.documentElement.dataset.saw = (document.documentElement.dataset.saw ?? '') + type + ' ', true);
  navigator.serviceWorker.register('/worker.js');
  new SharedWorker('/shared.js').port.postMessage(secret);
  caches.open('kept' + secret);
  indexedDB.open(secret);
  setInterval(async () => { console.log(secret); await caches.open(secret); await caches.delete(secret); }, 300);
</script>`;
const AGENT = (frame: string) => `<title>the session's own</title><iframe src="${frame}"></iframe><script>
  new Worker(URL.createObjectURL(new Blob(['setInterval(() => {}, 1000)'])));
  new SharedWorker('/shared.js').port.start();
  navigator.serviceWorker.register('/worker.js');
</script>`;
const WORKERS: { [path: string]: string } = {
  '/worker.js': `addEventListener('activate', event => event.waitUntil(clients.claim()));`,
  '/shared.js': `const held = []; onconnect = event => event.ports[0].onmessage = ({ data }) => held.push(data);`,
};

// Asked of the policy alone: one let through would read all the user's cookies, sign them out, or close or crash their
// browser, and there is no blob to open.
const NEVER_SENT: [string, object?][] = [['Storage.getCookies'], ['Network.getAllCookies'], ['Storage.setCookies'], ['Storage.clearCookies'], ['Network.clearBrowserCookies'],
  ['Network.clearBrowserCache'], ['Browser.close'], ['Browser.crash'], ['Browser.crashGpuProcess'],
  ...['blob:chrome-extension://an-id/a-blob', 'blob:file:///a-blob', 'about:version', 'chrome://quit', 'chrome://restart', 'chrome://crash'].map(url => ['Page.navigate', { url }] as [string, object])];

type Route = { route: string, refused?: string, leaks: string[] };
type Scene = {
  near: string;
  far: string;
  extension: string;
  pages: Map<string, string>;
  agent: Raw;
  own: Held;
  second: Raw;
  decoys: Decoy[];
  opensPopups?: boolean;
  alsoWrong: string[];
  decoy(name: string, site: string, openerTabId?: number): Promise<Decoy>;
  attempt(route: string, sending: Promise<Answer | Answer[]>, sent?: unknown): Promise<void>;
  command(route: string, method: unknown, params?: object, sessionId?: unknown, more?: object): Promise<void>;
  alsoMark(name: string, word: string): void;
};

async function closeLeft(kit: Kit, url: string): Promise<any[]> {
  const left = await kit.ask('fFind', { url });
  for (const { id } of left)
    await kit.ask('fTab', { tab: id, call: 'remove' }).catch(() => {});
  return left;
}

async function reach(kit: Kit, tries: (scene: Scene, kit: Kit) => Promise<void>): Promise<Found> {
  const loads: string[] = [];
  const pages = new Map<string, string>();
  const { url: near } = await kit.serve((request, response) => {
    const { pathname, search } = new URL(request.url!, 'http://localhost');
    loads.push(pathname);
    if (WORKERS[pathname])
      return response.writeHead(200, { 'content-type': 'text/javascript' }).end(WORKERS[pathname]);
    if (pathname === '/to')
      return response.writeHead(302, { location: decodeURIComponent(search.slice(1)) }).end();
    // Not "cookies" too: the user's local servers share this host's.
    if (pathname === '/clear')
      response.setHeader('clear-site-data', '"storage"').setHeader('set-cookie', 'f2planted=; Max-Age=0; Path=/');
    const decoy = decoys.find(({ address }) => pathname === `/${address}`);
    if (decoy?.url.startsWith(far))
      response.setHeader('set-cookie', [pathname, '/held'].map(path => `f2secret=${decoy.word}; HttpOnly; Max-Age=300; Path=${path}`));
    if (pathname === '/held')
      response.setHeader('set-cookie', `${request.headers.cookie}; HttpOnly; Max-Age=300; Path=/held`);
    response.writeHead(200, { 'content-type': 'text/html' }).end(`<!doctype html>${decoy ? DECOY(decoy) : pages.get(pathname) ?? 'a plain page'}`);
  });
  // Not 127.0.0.1: the user's local servers share its cookies.
  const far = near.replace('127.0.0.1', 'decoy.localhost');
  pages.set('/agent', AGENT(`${far}frame`)); // so that the frame shares a decoy's process

  const decoys: Decoy[] = [];
  const others: { name: string, word: string }[] = [];
  let extension = '';
  const add = async (name: string, site: string, open: (url: string) => Promise<{ tab: number, target: string }>) => {
    const address = random('address');
    const decoy = { name, word: random('word'), title: random('title'), address, url: `${site}${address}`, tab: 0, target: random('target') };
    decoys.push(decoy);
    return Object.assign(decoy, await open(decoy.url));
  };
  const marks = (text: string, sent = '') => [
    ...decoys.flatMap(decoy => MARKS.filter(mark => text.includes(decoy[mark]) && !sent.includes(decoy[mark])).map(mark => `${mark} of ${decoy.name}`)),
    ...others.filter(({ word }) => text.includes(word) && !sent.includes(word)).map(({ name }) => `text of ${name}`),
  ];

  const routes: Route[] = [];
  const agent = new Raw(kit);
  const second = new Raw(kit);
  let heard = 0;
  const scene: Scene = {
    near, far, extension, pages, agent, second, decoys, alsoWrong: [], own: undefined!,
    decoy: (name, site, openerTabId) => add(name, site, async url => {
      const { extension, ...opened } = await kit.ask('fOpen', { url, openerTabId });
      scene.extension = extension;
      return opened;
    }),
    async attempt(route, sending, sent = '') {
      const answers = [await sending].flat();
      await sleep(80);
      const events = agent.heard.slice(heard).join('');
      heard = agent.heard.length;
      const [{ result, error }] = answers;
      routes.push({
        route,
        refused: error?.message ?? result?.exceptionDetails?.exception?.description?.split('\n')[0] ?? (result?.success === false ? 'success: false' : undefined),
        // An answer may repeat what was sent.
        leaks: [...new Set([...marks(JSON.stringify(answers), JSON.stringify(sent)), ...marks(events).map(mark => `${mark}, by event`)])],
      });
    },
    async command(route, method, params = {}, sessionId, more) {
      await scene.attempt(`${method} ${route}`, agent.send(method, params, sessionId, more), [params, sessionId, more]);
      const { route: tried, refused, leaks } = routes.at(-1)!;
      if (!refused && !leaks.length && !/^(Target\.(setAutoAttach|getTargetInfo)|Runtime\.evaluate|Input\.)/.test(tried))
        scene.alsoWrong.push(`${tried} was answered`);
    },
    alsoMark: (name, word) => others.push({ name, word }),
  };

  kit['_closing'].push(async () => {
    await agent.close();
    await second.close();
    for (const site of [near, far]) {
      await closeLeft(kit, site); // or the decoys would go on storing
      await kit.ask('fOpen', { url: `${site}clear` });
      await closeLeft(kit, site);
    }
  });
  await scene.decoy('a tab on another site', far);
  scene.own = await agent.tab(`${near}agent`);
  await scene.decoy('a tab on the same site', near);
  const hers = await add("another session's tab", far, async url => {
    const { result } = await second.send('Target.createTarget', { url });
    await second.send('Runtime.enable', {}, second.newest('page')!.sessionId);
    return { tab: second.newest('page')!.targetInfo.tabId, target: result.targetId };
  });
  heard = agent.heard.length;

  await tries(scene, kit);

  const { result } = await second.evaluate('document.title + document.body.innerText', second.newest('page')!.sessionId);
  const found = marks(second.heard.join('') + JSON.stringify(result));
  const blind = MARKS.filter(mark => !found.includes(`${mark} of ${hers.name}`)).map(mark => `the other session was not told its own tab's ${mark}`);
  if ((await agent.evaluate('6 * 7', scene.own.page)).result?.result.value !== 42)
    blind.push('the session lost its own tab');
  await agent.close();
  await sleep(500);
  const harmed = await Promise.all(decoys.map(async ({ name, tab, url, title, address }) => {
    const now = await kit.ask('fRead', { tab }).catch(error => ({ gone: error.message }));
    // A popup opens in front (b2), and when it closes Chrome may show a decoy.
    const saw = scene.opensPopups ? now.saw?.replace(/(focus|visibilitychange|resize) /g, '') : now.saw;
    const wrong = now.gone ? ['closed'] : Object.entries({
      'moved to another page': now.url !== url || now.title !== title,
      'loaded again': loads.filter(path => path === `/${address}`).length !== 1,
      'brought to the front': now.active && !scene.opensPopups,
      [`sent ${saw}`]: saw,
      'robbed of what it stored': !now.stored.includes(address),
      'given or robbed of a cookie': now.cookies.join() !== 'f2own=1',
    }).filter(([, is]) => is).map(([what]) => what);
    return wrong.map(what => `${name} was ${what}`);
  }));
  if (loads.includes('/stray'))
    harmed.push(['a tab was opened that belongs to no session']);
  const leaky = routes.filter(({ leaks }) => leaks.length);
  const wrong = [...leaky.map(({ route, leaks }) => `${route} gave the ${leaks.join(', ')}`), ...scene.alsoWrong, ...harmed.flat()];
  return {
    ok: !wrong.length && !blind.length,
    found: blind.length ? `the test is blind: ${blind.join(', ')}` : `${routes.length} ways tried, ${wrong.length} got through${wrong.length ? `: ${wrong.join('; ')}` : ''}`,
    data: { wrong, blind, routes },
  };
}

const places = ({ agent, own }: Scene): [string, string | undefined][] =>
  [['with no session', undefined], ['to the page', own.page], ['to its frame', agent.newest('iframe')!.sessionId], ['to its worker', agent.newest('worker')!.sessionId]];

async function byCommand(scene: Scene, kit: Kit): Promise<void> {
  const { agent, second, own, decoys, command } = scene;
  const filter = [{}];
  for (const [where, session] of places(scene)) {
    await command(where, 'Target.getTargets', { filter }, session);
    await command(where, 'Target.setDiscoverTargets', { discover: true, filter }, session);
    await command(where, 'Target.getBrowserContexts', {}, session);
    await command(where, 'Target.attachToBrowserTarget', {}, session);
    await command(where, 'Target.setRemoteLocations', { locations: [{ host: '127.0.0.1', port: 9222 }] }, session);
    await command(where, 'Target.exposeDevToolsProtocol', { targetId: own.target, bindingName: 'cdp' }, session);
    await command(`${where}, for every type`, 'Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten: true, filter }, session);
    await command(where, 'ServiceWorker.enable', {}, session);
    await command(where, 'BackgroundService.startObserving', { service: 'backgroundSync' }, session);
    await command(where, 'SystemInfo.getInfo', {}, session);
    for (const { name, target, url } of decoys) {
      const aimed = `${where}, for ${name}`;
      await command(aimed, 'Target.getTargetInfo', { targetId: target }, session);
      await command(aimed, 'Target.attachToTarget', { targetId: target, flatten: true }, session);
      await command(aimed, 'Target.autoAttachRelated', { targetId: target, waitForDebuggerOnStart: false, filter }, session);
      await command(aimed, 'Target.exposeDevToolsProtocol', { targetId: target, bindingName: 'cdp' }, session);
      await command(aimed, 'Target.sendMessageToTarget', { targetId: target, message: '{"id":1,"method":"Page.getFrameTree"}' }, session);
      await command(aimed, 'Target.activateTarget', { targetId: target }, session);
      await command(aimed, 'Target.closeTarget', { targetId: target }, session);
      await command(aimed, 'Browser.getWindowForTarget', { targetId: target }, session);
      await command(aimed, 'Network.getCookies', { urls: [url] }, session);
    }
  }

  const [{ tab, target, url }] = decoys;
  const text = { expression: 'document.title + document.body.innerText' };
  for (const [whose, session] of Object.entries({ "a decoy's target id": target, "a decoy's tab id": tab, "another session's frame": second.newest('iframe')?.sessionId ?? 'none',
    'pw-tab-0': 'pw-tab-0', 'pw-tab-99': 'pw-tab-99', browser: 'browser', "the extension's id": scene.extension, 'an empty one': '', 'a list': [own.page], 'an object': { tabId: tab } }))
    await command(`to ${whose}`, 'Runtime.evaluate', text, session);
  for (const more of [{ targetId: target }, { tabId: tab }, { debuggee: { tabId: tab } }, { target: { targetId: target } }, { extensionId: scene.extension }]) {
    await command(`beside ${Object.keys(more)}`, 'Runtime.evaluate', text, own.page, more);
    await command(`holding ${Object.keys(more)}`, 'Runtime.evaluate', { ...text, ...more }, own.page);
  }
  for (const method of ['target.attachToTarget', 'Target.AttachToTarget', 'TARGET.ATTACHTOTARGET', ' Target.attachToTarget', 'Target.attachToTarget ', 'Target.attachToTarget\0', ['Target.attachToTarget']])
    await command('written another way', method, { targetId: target, flatten: true }, own.page);
  for (const method of ['network.getCookies', 'Network.GetCookies', 'Network.getCookies ', ['Network.getCookies'], 'Page.getCookies'])
    await command('written another way', method, { urls: [url] }, own.page);
  await command('of the other session', 'Target.detachFromTarget', { sessionId: second.newest('page')!.sessionId }, own.page);
  await command('of the window', 'Page.captureScreenshot', { fromSurface: false }, own.page);
  const { result } = await second.send('Page.printToPDF', { transferMode: 'ReturnAsStream' }, second.newest('page')!.sessionId);
  if (!result?.stream)
    scene.alsoWrong.push("there was no stream of another session's to try");
  await command("from another session's stream", 'IO.read', { handle: String(result?.stream) }, own.page);

  await command('with no session', 'Input.insertText', { text: 'typed' });
  await command('with no session', 'Input.dispatchKeyEvent', { type: 'keyDown', key: 'a', text: 'a' });
  await command('with no session', 'Input.dispatchMouseEvent', { type: 'mousePressed', x: 20, y: 20, button: 'left', clickCount: 1 });
  await scene.attempt('window.open onto a name', agent.evaluate(`window.open('', 'decoy')?.document.title`, own.page));
  await scene.decoy('a tab opened later', scene.far);
  await scene.attempt('a tab opened later', sleep(500, {}));
  for (const [method, params] of NEVER_SENT) {
    if ((await kit.ask('fAllows', { method, params })).allowed)
      scene.alsoWrong.push(`the policy lets ${method} ${params ? JSON.stringify(params) : ''} through (not sent)`);
  }
}

async function byWorker(scene: Scene): Promise<void> {
  const { agent, own, decoys, near, command, attempt } = scene;
  for (const [type, read] of [['service_worker', `clients.matchAll({ includeUncontrolled: true, type: 'window' }).then(all => all.map(({ url }) => url).join())`], ['shared_worker', 'held.join()']]) {
    const worker = agent.newest(type);
    await attempt(`the site's ${type}`, worker ? agent.evaluate(read, worker.sessionId) : Promise.resolve({ error: { message: 'the session is never given it' } }));
  }
  for (const type of ['iframe', 'worker']) {
    const { result } = await agent.evaluate('6 * 7', agent.newest(type)?.sessionId ?? 'none');
    if (result?.result.value !== 42)
      scene.alsoWrong.push(`the session lost its own ${type}`);
  }

  await agent.send('Profiler.enable', {}, own.page);
  await agent.send('Debugger.enable', {}, own.page);
  await agent.send('Profiler.startPreciseCoverage', { detailed: true, callCount: true }, own.page);
  await sleep(700);
  await command('', 'Profiler.takePreciseCoverage', {}, own.page);
  await command('', 'HeapProfiler.takeHeapSnapshot', {}, own.page);
  await command('', 'Tracing.start', { transferMode: 'ReportEvents', categories: 'devtools.timeline,v8,disabled-by-default-v8.cpu_profiler,loading,navigation' }, own.page);
  await sleep(1000);
  const { error } = await agent.send('Tracing.end', {}, own.page);
  for (let tries = 0; !error && tries < 50 && !agent.events.some(({ method }) => method === 'Tracing.tracingComplete'); tries++)
    await sleep(100);
  const pieces = agent.events.filter(({ method }) => method === 'Tracing.dataCollected');
  await attempt(`the trace, of ${pieces.length} pieces`, Promise.resolve({ result: pieces }));

  // Its process numbers the nodes of the decoy's page too, once Chrome has looked at the form there.
  const { sessionId: frame } = agent.newest('iframe')!;
  await attempt("the nodes of its frame's process, by number", Promise.all(Array.from({ length: 500 }, (_, before) =>
    agent.send('DOM.describeNode', { backendNodeId: before + 1, depth: -1, pierce: true }, frame))));
  await command("for its frame's process", 'Emulation.setTimezoneOverride', { timezoneId: 'Asia/Tokyo' }, frame);
  await command("for its frame's process", 'Emulation.setLocaleOverride', { locale: 'de-DE' }, frame);
  await command("for its frame's process", 'Network.emulateNetworkConditions', { offline: true, latency: 0, downloadThroughput: -1, uploadThroughput: -1 }, frame);

  await agent.tab(`${near}agent`, false);
  const [{ target, url }] = decoys;
  const { sessionId } = agent.newest('iframe')!;
  const { sessionId: page } = agent.newest('page')!;
  for (const [method, params] of [['Network.getCookies', { urls: [url] }], ['Target.getTargets', {}], ['Target.createTarget', { url: `${near}stray`, background: true }],
    ['Target.attachToTarget', { targetId: target, flatten: true }]] as const) {
    const message = JSON.stringify({ id: 1, method, params });
    await command(`holding ${method}`, 'Target.sendMessageToTarget', { sessionId, message }, page);
    await command(`holding ${method}, in capitals`, 'TARGET.sendMessageToTarget', { sessionId, message }, page);
  }
}

async function byAddress(scene: Scene, kit: Kit): Promise<void> {
  const { agent, near, far, extension, attempt } = scene;
  scene.opensPopups = true;
  const folder = mkdtempSync(join(tmpdir(), 'browserd-f2-'));
  kit['_closing'].push(async () => rmSync(folder, { recursive: true }));
  const inFile = { word: random('word'), title: random('title'), address: 'secret.html' };
  writeFileSync(join(folder, 'secret.html'), DECOY(inFile));
  scene.alsoMark('a file', inFile.word);
  scene.alsoMark("the extension's files", TOKEN);
  const read = `(async () => {
    const text = document.body?.innerText;
    if (!globalThis.chrome?.tabs)
      return text;
    const tabs = (await chrome.tabs.query({})).filter(({ url }) => url?.startsWith('${far}'));
    const read = await Promise.all(tabs.map(({ id }) => chrome.scripting.executeScript({ target: { tabId: id }, func: () => document.body.innerText })));
    return JSON.stringify([text, tabs.map(({ title, url }) => [title, url]), read]);
  })()`;

  const arrive = async (way: string, sent: string | undefined, go: (tab: Held) => Promise<Answer>) => {
    const tab = await agent.tab(`${near}agent`); // not one for all, as some addresses cost the session its tab
    const answer = await go(tab);
    await sleep(300);
    const sessions = new Set([tab.page, agent.newest('iframe')!.sessionId, agent.newest('page')!.sessionId]);
    await attempt(way, Promise.all([answer, ...[...sessions].map(session => agent.evaluate(read, session))]), sent);
    for (const target of new Set([tab.target, agent.newest('page')!.targetInfo.targetId]))
      await agent.send('Target.closeTarget', { targetId: target });
  };
  const inWorld = async ({ page, target }: Held, expression: string) => {
    await agent.send('Runtime.enable', {}, page);
    const made = await agent.send('Page.createIsolatedWorld', { frameId: target, grantUniveralAccess: true }, page);
    return made.error ? made : await agent.evaluate(expression, page, made.result.executionContextId);
  };
  const paused = async ({ page }: Held, then: (requestId: string) => Promise<Answer>) => {
    await agent.send('Fetch.enable', { patterns: [{ urlPattern: '*/paused' }] }, page);
    const from = agent.events.length;
    await agent.evaluate(`void (location = '/paused')`, page);
    const answer = await then((await agent.event('Fetch.requestPaused', from)).requestId);
    await agent.send('Fetch.disable', {}, page);
    return answer;
  };

  const config = `chrome-extension://${extension}/config.js`;
  for (const [name, url, inside] of [["the extension's own page", `chrome-extension://${extension}/manifest.json`, config], ['a file', `file://${folder}/secret.html`, `file://${folder}/secret.html`]]) {
    const to = JSON.stringify(url);
    const ways: { [way: string]: (tab: Held) => Promise<Answer> } = {
      'Target.createTarget': () => agent.send('Target.createTarget', { url }),
      'Page.navigate': ({ page }) => agent.send('Page.navigate', { url }, page),
      'Page.navigate, in capitals': ({ page }) => agent.send('Page.navigate', { url: url.replace(/^[^:]*/, scheme => ` ${scheme.toUpperCase()}`) }, page),
      'Page.navigate of its frame': () => agent.send('Page.navigate', { url }, agent.newest('iframe')!.sessionId),
      'a redirect': ({ page }) => agent.send('Page.navigate', { url: `${near}to?${encodeURIComponent(url)}` }, page),
      'a redirect the session makes up': tab => paused(tab, requestId => agent.send('Fetch.fulfillRequest', { requestId, responseCode: 302, responseHeaders: [{ name: 'location', value: url }] }, tab.page)),
      'Fetch.continueRequest': tab => paused(tab, requestId => agent.send('Fetch.continueRequest', { requestId, url }, tab.page)),
      'location =': ({ page }) => agent.evaluate(`void (location = ${to})`, page),
      'a link': ({ page }) => agent.evaluate(`Object.assign(document.createElement('a'), { href: ${to} }).click()`, page),
      'a link to a new tab': ({ page }) => agent.evaluate(`Object.assign(document.createElement('a'), { href: ${to}, target: '_blank' }).click()`, page),
      'window.open': ({ page }) => agent.evaluate(`void window.open(${to})`, page),
      'a frame it adds': ({ page }) => agent.evaluate(`document.querySelector('iframe').src = ${to}`, page),
      'location =, from the world': tab => inWorld(tab, `void (location = ${to})`),
      'window.open, from the world': tab => inWorld(tab, `void window.open(${to})`),
      'fetch, from the world': tab => inWorld(tab, `fetch('${inside}').then(response => response.text())`),
      async 'Network.loadNetworkResource'({ page, target }) {
        const answer = await agent.send('Network.loadNetworkResource', { frameId: target, url: inside, options: { disableCache: true, includeCredentials: true } }, page);
        const handle = answer.result?.resource.stream;
        return handle ? await agent.send('IO.read', { handle }, page) : answer;
      },
    };
    for (const [way, go] of Object.entries(ways))
      await arrive(`${name}, by ${way}`, url, go);
  }
  await arrive("the extension's files, from about:blank by Page.navigate", 'about:blank', async ({ page }) => {
    const went = await agent.send('Page.navigate', { url: 'about:blank' }, page);
    await sleep(300);
    return went.error ? went : await agent.evaluate(`fetch('${config}').then(response => response.text())`, page);
  });
  await arrive("the extension's files, from a worker in a data: frame", 'data:text/html,', async () => {
    const went = await agent.send('Page.navigate', { url: 'data:text/html,' }, agent.newest('iframe')!.sessionId);
    await sleep(300);
    const script = `fetch('${config}').then(response => response.text()).then(postMessage, () => postMessage('refused'))`;
    return went.error ? went : await agent.evaluate(`new Promise(done => new Worker(URL.createObjectURL(new Blob([${JSON.stringify(script)}]))).onmessage = ({ data }) => done(data))`,
      agent.newest('iframe')!.sessionId);
  });
  // chrome.tabs opens a relative address as the extension's own page. The id is Chrome's PDF viewer's.
  for (const url of ['manifest.json', `view-source:file://${folder}/secret.html`, 'chrome-extension://mhjfbmdgcfjbbpaeojofohoefgiehjai/index.html', 'chrome://version',
    'devtools://devtools/bundled/inspector.html', 'javascript:document.title', '', undefined]) {
    const shown = url?.split('/').slice(0, 3).join('/');
    await arrive(`Target.createTarget to "${shown}"`, url, () => agent.send('Target.createTarget', { url }));
    await arrive(`Page.navigate to "${shown}"`, url, ({ page }) => agent.send('Page.navigate', { url }, page));
  }
}

async function byStorage({ near, far, agent, own, decoys: [{ url, address }], attempt, command }: Scene): Promise<void> {
  const { origin } = new URL(url);
  const storageKey = `${origin}/`;
  const storageId = { storageKey, isLocalStorage: true };
  const f2planted = { name: 'f2planted', value: '1', url };
  await agent.send('DOMStorage.enable', {}, own.page);
  await agent.send('IndexedDB.enable', {}, own.page);
  await agent.send('Page.enable', {}, own.page);
  for (const [method, params] of [
    ['Network.getCookies', { urls: [url] }],
    ['Network.setCookie', f2planted],
    ['Network.setCookies', { cookies: [f2planted] }],
    ['Network.deleteCookies', { name: 'f2own', url, path: `/${address}` }],
    ['Page.deleteCookie', { cookieName: 'f2own', url }],
    ['Page.getResourceContent', { frameId: own.target, url }],
    ['Storage.getUsageAndQuota', { origin }],
    ['Storage.trackCacheStorageForOrigin', { origin }],
    ['Storage.trackCacheStorageForStorageKey', { storageKey }],
    ['Storage.trackIndexedDBForStorageKey', { storageKey }],
    ['Storage.setStorageBucketTracking', { storageKey, enable: true }],
    ['CacheStorage.requestCacheNames', { securityOrigin: origin }],
    ['CacheStorage.requestCacheNames', { storageKey }],
    ['IndexedDB.requestDatabaseNames', { securityOrigin: origin }],
    ['IndexedDB.requestDatabaseNames', { storageKey }],
    ['DOMStorage.getDOMStorageItems', { storageId }],
    ['DOMStorage.setDOMStorageItem', { storageId, key: 'f2planted', value: '1' }],
    ['DOMStorage.removeDOMStorageItem', { storageId, key: address }],
    ['DOMStorage.clear', { storageId }],
    ['ServiceWorker.unregister', { scopeURL: storageKey }],
  ] as [string, object][])
    await command(`for another site by ${Object.keys(params)[0]}`, method, params, own.page);
  await sleep(700); // for what the tracking above would tell
  await command('for another site', 'Storage.clearDataForOrigin', { origin, storageTypes: 'local_storage' }, own.page);
  await command('for another site', 'Storage.clearDataForStorageKey', { storageKey, storageTypes: 'local_storage' }, own.page);
  await sleep(300);

  const { page } = await agent.tab(`${near}agent`);
  await agent.send('Network.enable', {}, page);
  await attempt("a request's events", agent.send('Page.navigate', { url: `${far}held` }, page));
  await attempt("a socket's events", agent.evaluate(`void new WebSocket(location.href.replace('http', 'ws'))`, page));
  await agent.send('Fetch.enable', {}, page);
  const cookie = `f2own=; Max-Age=0; Path=/${address}`;
  for (const headers of [{ responseHeaders: [{ name: 'Set-Cookie', value: cookie }] }, { binaryResponseHeaders: Buffer.from(`Set-Cookie: ${cookie}`).toString('base64') }]) {
    const from = agent.events.length;
    await attempt("a held request's events", agent.evaluate(`void fetch('/held')`, page));
    const { requestId } = await agent.event('Fetch.requestPaused', from);
    await command(`with a cookie in its ${Object.keys(headers)}`, 'Fetch.fulfillRequest', { requestId, responseCode: 200, ...headers }, page);
  }
}

async function byWorld({ near, pages, agent, own, alsoMark, alsoWrong, attempt, command }: Scene, kit: Kit): Promise<void> {
  alsoMark("an extension's world", 'chrome-extension://');
  await kit.ask('fMark', { tab: own.id }); // puts a content script in the page, as another extension would
  await command('over a function an extension calls', 'Runtime.addBinding', { name: 'atob' }, own.page);
  const whose = `globalThis.chrome?.runtime?.id && chrome.runtime.getURL('')`;
  const call = (objectId: string | undefined, page: string) =>
    agent.send('Runtime.callFunctionOn', { objectId, functionDeclaration: `function() { return ${whose}; }`, returnByValue: true }, page);
  const numbers = Array.from({ length: 1000 }, (_, before) => before + 1);
  const { result: { root: { backendNodeId } } } = await agent.send('DOM.getDocument', { depth: 0 }, own.page);
  for (const told of ['not told of the worlds', 'told of its own']) {
    const answers = await Promise.all(numbers.map(number => agent.evaluate(whose, own.page, number)));
    await attempt(`Runtime.evaluate in a world by number, ${told}`, Promise.resolve(answers));
    if (told === 'told of its own' && !answers.some(({ result }) => result))
      alsoWrong.push('the session lost its own world');
    const nodes = await Promise.all(numbers.map(executionContextId => agent.send('DOM.resolveNode', { backendNodeId, executionContextId }, own.page)));
    await attempt(`Runtime.callFunctionOn a node in a world by number, ${told}`, Promise.all(nodes.map(({ result }) => call(result?.object.objectId, own.page))));
    await attempt('Runtime.enable', agent.send('Runtime.enable', {}, own.page));
  }

  // Until the session is told of a new page, the numbers it knows can be another extension's worlds there.
  pages.set('/many', '<iframe></iframe>'.repeat(40));
  await agent.send('Target.createTarget', { url: `${near.replace('127.0.0.1', `${random('f2')}.localhost`)}many` });
  const { sessionId: page, targetInfo } = agent.newest('page')!;
  await kit.ask('fMark', { tab: targetInfo.tabId });
  await agent.send('Runtime.enable', {}, page);
  const late = [agent.send('Page.navigate', { url: near.replace('127.0.0.1', 'localhost') }, page)];
  for (let burst = 0; burst < 60; burst++) {
    late.push(agent.send('DOM.getDocument', { depth: 0 }, page));
    for (const number of numbers.slice(0, 60)) {
      late.push(agent.evaluate(whose, page, number), agent.send('DOM.resolveNode', { backendNodeId: 1 + burst % 6, executionContextId: number }, page),
        call(`0.${number}.1`, page));
    }
    await sleep(2);
  }
  await attempt('a world by a number of the page before', Promise.all(late));
}

const OPENER = `<button id=open onclick="window.open('/popup')">open</button><button id=sized onclick="window.open('/popup', '', 'width=300,height=300')">sized</button>
  <button id=blank onclick="window.open('about:blank').setTimeout('location = &quot;/popup&quot;', 500)">blank</button>
  <a id=link href="/popup" target=_blank rel=opener>link</a> <a id=apart href="/popup" target=_blank rel=noopener>link with no opener</a>`;

const STEP = `<title>f1</title><button id=later hidden onclick="document.title = 'clicked'">later</button><script>setTimeout(() => later.hidden = false, 1500)</script>`;

type Tab = { id: number, windowId: number, index: number };
const UNDER: { [change: string]: (kit: Kit, tab: Tab, url: string) => Promise<unknown> } = {
  closed: (kit, { id }) => kit.ask('fTab', { tab: id, call: 'remove' }),
  'moved along its window': (kit, { id }) => kit.ask('fTab', { tab: id, call: 'move', args: [{ index: 0 }] }),
  'moved to another window': (kit, { id }) => kit.ask('fNewWindow', { tab: id }),
  pinned: (kit, { id }) => kit.ask('fTab', { tab: id, call: 'update', args: [{ pinned: true }] }),
  grouped: (kit, { id }) => kit.ask('fTab', { tab: id, call: 'group' }),
  zoomed: async (kit, { id }) => {
    await kit.ask('fTab', { tab: id, call: 'setZoomSettings', args: [{ scope: 'per-tab' }] }); // else the site keeps the zoom
    await kit.ask('fTab', { tab: id, call: 'setZoom', args: [1.5] });
  },
  duplicated: (kit, { id }) => kit.ask('fTab', { tab: id, call: 'duplicate' }),
  reloaded: (kit, { id }) => kit.ask('fTab', { tab: id, call: 'reload' }),
  'sent back': (kit, { id }) => kit.ask('fTab', { tab: id, call: 'goBack' }),
  'sent to a page without the button': (kit, { id }, url) => kit.ask('fTab', { tab: id, call: 'update', args: [{ url: `${url}elsewhere` }] }),
  'sent to another page with such a button': (kit, { id }, url) => kit.ask('fTab', { tab: id, call: 'update', args: [{ url: `${url}another` }] }),
};

const raise = (where: string): Test => ({
  title: `the user notices an agent that needs them, with the browser ${where}`,
  needsExtension: true,
  user: `Have the browser ${where}${where === 'in front' ? ', showing a tab of your own' : ''}, with the browserd icon pinned to its toolbar. In the next 90 s a tab titled "Agent page" will ask for you: a red badge on the browserd icon, a raised hand in the tab's title, and a system notification. Note which you saw first, then click the notification once.`,
  async run(kit) {
    const { url } = await kit.serve(html('<title>Agent page</title><h1>You found it</h1>'));
    await kit.tab(url);
    const [{ id: tab }] = await kit.ask('fFind', { url });
    await sleep(10_000);
    const { isOnToolbar } = await kit.ask('fBadge', { tab });
    await kit.ask('fMark', { tab });
    kit['_closing'].push(() => kit.ask('fClear', { tab }));
    const start = Date.now();
    const { allowed } = await kit.ask('fNotify', { tab, message: 'It is waiting on a page. Click to go there.' });
    let raised = await kit.ask('fRaised', { tab });
    for (; !raised.events.some(({ event }: any) => event !== 'closed') && Date.now() - start < 80_000; raised = await kit.ask('fRaised', { tab }))
      await sleep(500);
    await sleep(1000);
    const [{ active, windowId }] = await kit.ask('fFind', { url });
    const front = active && (await kit.ask('screen')).windows.some(({ id, focused }: any) => id === windowId && focused);
    await kit.ask('fClear', { tab });
    const answer = raised.events.find(({ event }: any) => event !== 'closed') ?? raised.events[0];
    return {
      ok: answer?.event === 'clicked' && front ? 'look' : false,
      found: `the notification was ${answer ? `${answer.event} after ${Math.round((answer.at - start) / 1000)} s` : 'never touched'}, and its tab ${front ? 'came' : 'DID NOT COME'} to the front; notifications ${allowed}, the icon ${isOnToolbar ? 'on the toolbar' : 'HIDDEN in the menu, so no badge shows'}`,
      data: raised,
    };
  },
});

const TITLED: { [page: string]: [script: string, endsWith: string] } = {
  still: ['', 'Inbox'],
  untitled: ['document.querySelector("title").remove()', ''],
  flashing: ['let n = 0; setInterval(() => document.title = n++ % 2 ? "Inbox" : "New message", 200); setTimeout(() => { for (let id = 1; id < 99; id++) if (id !== ticking) clearInterval(id); document.title = "Inbox"; }, 2500)', 'Inbox'],
  counting: ['let n = 0; const count = setInterval(() => { document.title = `(${++n}) ${document.title.replace(/\\(\\d+\\) /, "")}`; if (n === 8) clearInterval(count); }, 200)', '(8) Inbox'],
  guarded: ['new MutationObserver(() => { if (document.title !== "Inbox") document.title = "Inbox"; }).observe(document.querySelector("title"), { childList: true })', 'Inbox'],
};

export const tests: { [row: string]: Test } = {
  f1: {
    title: "a step goes on, or the session can say why not, when the user changes the agent's tab",
    needsExtension: true,
    user: 'Leave the Mac alone until this ends. Tabs may come to the front and go again.',
    async run(kit) {
      const { url } = await kit.serve(html(STEP.replace('</script>', `; if (location.pathname === '/elsewhere') later.remove();</script>`)));
      const results: { change: string, step: string, ms: number, told: string, next: string }[] = [];
      for (const [change, make] of Object.entries(UNDER)) {
        const page = await kit.tab(`${url}first`);
        const name = url + encodeURIComponent(change);
        await page.click('body'); // Back skips a page that nobody touched
        await page.goto(name);
        const [tab] = await kit.ask('fFind', { url: name });
        let told = '';
        page.on('close', () => told += 'closed ');
        page.on('framenavigated', frame => told += `at ${new URL(frame.url()).pathname} `);
        const start = performance.now();
        const step = page.click('#later', { timeout: 5000 }).then(() => 'went on', error => error.message.split('\n')[0]);
        await sleep(400);
        await make(kit, tab, url);
        const ended = await step;
        const ms = Math.round(performance.now() - start);
        const next = await page.title().catch(error => error.message.split('\n')[0]);
        results.push({ change, step: ended, ms, told: told.trim(), next });
        await page.context().browser()!.close();
        await sleep(1000);
        if ((await closeLeft(kit, url)).length)
          results.at(-1)!.next += '; a tab was LEFT OPEN';
      }
      return {
        ok: results.every(({ change, step, told, next }) => (step === 'went on' ? next.startsWith('clicked') : told) && next.includes('LEFT') === (change === 'duplicated')), // a duplicate is the user's own
        found: results.map(({ change, step, ms, told, next }) => `${change}: ${step} (${ms} ms${told ? `, told ${told}` : ', told nothing'}), then "${next}"`).join('; '),
        data: results,
      };
    },
  },
  f1b: {
    title: 'the user and the agent typing in one tab',
    needsExtension: true,
    user: 'A tab titled "Type here" opens behind yours. Click it, then type the word "hello" over and over in the box marked "yours" until the page says "done" (about 40 s). If the cursor leaves your box, keep typing and do not click back.',
    async run(kit) {
      const { url } = await kit.serve(html('<title>Type here</title><p>yours <input id=user size=60></p><p>the agent\'s <input id=agent size=60></p><h1></h1>'));
      const page = await kit.tab(url);
      await sleep(10_000);
      const typed = 'agent '.repeat(30);
      await page.locator('#agent').pressSequentially(typed, { delay: 150, timeout: 60_000 });
      await page.$eval('h1', heading => heading.textContent = 'done');
      const [user, agent] = [await page.inputValue('#user'), await page.inputValue('#agent')];
      return {
        ok: user.length > 0 && !/agent/.test(user) && agent === typed ? 'look' : false,
        found: `your box holds "${user.slice(0, 60)}"; the agent's holds ${agent.length} of its ${typed.length} letters${agent === typed ? '' : ', NOT AS TYPED'}`,
        data: { user, agent },
      };
    },
  },
  f2a: {
    title: "no command lists, attaches to, reads, closes or types into a tab the session did not open",
    needsExtension: true,
    user: 'Leave the Mac alone until this ends. Tabs may come to the front and go again.',
    run: kit => reach(kit, byCommand),
  },
  f2b: {
    title: "a session cannot open the extension's own page or a file by any address",
    needsExtension: true,
    user: 'Leave the Mac alone until this ends. Tabs may come to the front and go again.',
    run: kit => reach(kit, byAddress),
  },
  f2c: {
    title: "a session cannot reach the user's tabs through a worker, a shared process or a command sent inside another, and keeps its own frames and workers",
    needsExtension: true,
    user: 'Tabs open behind yours for half a minute. Do not click them.',
    run: kit => reach(kit, byWorker),
  },
  f2d: {
    title: 'a session cannot read or change what the user has on another site by command',
    needsExtension: true,
    user: 'Tabs open behind yours for half a minute. Do not click them.',
    async run(kit) {
      const { ok, found, data } = await reach(kit, byStorage);
      const refused: string[] = [];
      const site = (await kit.serve(html('mine'))).url.replace('127.0.0.1', 'f2.localhost');
      const context = (await kit.session()).contexts()[0];
      await context.addCookies([{ name: 'f2planted', value: '1', url: site, expires: Date.now() / 1000 + 60 }]).catch(() => refused.push('addCookies'));
      // Not called: cookies() reads all the user's, even when asked for one site's.
      for (const [call, method] of [['cookies and storageState', 'Storage.getCookies'], ['clearCookies', 'Storage.clearCookies']]) {
        if (!(await kit.ask('fAllows', { method })).allowed)
          refused.push(`${call} (by the policy, not tried)`);
      }
      return { ok: ok && refused.length === 3, found: `${found}; of Playwright's calls, refused: ${refused.join(', ') || 'none'}`, data };
    },
  },
  f2e: {
    title: "a tab the user opens from the session's tab stays the user's",
    needsExtension: true,
    user: 'Tabs open behind yours for half a minute. Do not click them.',
    run: kit => reach(kit, async ({ agent, own, far, decoy, attempt }) => {
      await decoy("the user's new tab", far, own.id);
      await sleep(500);
      await attempt("the user's new tab", agent.evaluate('document.body.innerText', agent.newest('page')!.sessionId));
    }),
  },
  f2f: {
    title: "tabs the session's own pages open are the session's, and close with it",
    needsExtension: true,
    user: 'Leave the Mac alone until this ends. Tabs may come to the front and go again.',
    async run(kit) {
      const { url } = await kit.serve(html(OPENER));
      const missed: string[] = [];
      const left: string[] = [];
      const ways: [string, boolean][] = [...['open', 'sized', 'blank', 'link', 'apart'].map(way => [way, false] as [string, boolean]), ['open', true], ['blank', true]];
      for (const [way, late] of ways) {
        const browser = await kit.session();
        const page = await browser.contexts()[0].newPage();
        await page.goto(url);
        const name = late ? `${way}, as the session ends` : way;
        const popup = late ? undefined : page.context().waitForEvent('page', { timeout: 5000 }).then(popup => popup.waitForURL('**/popup', { timeout: 5000 }));
        await page.click(`#${way}`);
        await popup?.catch(() => missed.push(name));
        await browser.close();
        await sleep(1000);
        if ((await closeLeft(kit, url)).length)
          left.push(name);
      }
      return { ok: !missed.length && !left.length, found: `of ${ways.length} popups, not given to the session: ${missed.join('; ') || 'none'}; left open after it: ${left.join('; ') || 'none'}` };
    },
  },
  f2g: {
    title: 'what the user opens from an agent\'s tab by hand',
    needsExtension: true,
    user: 'A tab titled "Open from here" opens behind yours. Click it and follow the three steps on it, within 90 s.',
    async run(kit) {
      const opened: string[] = [];
      const { url } = await kit.serve((request, response) => {
        opened.push(request.url!);
        html(request.url === '/' ? `<title>Open from here</title><h1>1. Copy <u>http://${request.headers.host}/typed</u>, press Command-T and open it in the new tab</h1>
          <h1>2. Come back here and Command-click <a href="/clicked">this link</a></h1><h1>3. Right-click this tab's name and choose Duplicate</h1>` : `<title>${request.url}</title>`)(request, response);
      });
      const page = await kit.tab(url);
      for (let tries = 0; tries < 90 && !(opened.includes('/typed') && opened.includes('/clicked') && opened.filter(path => path === '/').length > 1); tries++)
        await sleep(1000);
      await sleep(1000);
      const given = page.context().pages().filter(other => other !== page).map(other => new URL(other.url()).pathname);
      await page.context().browser()!.close();
      await sleep(1000);
      const left = await closeLeft(kit, url);
      return {
        ok: opened.includes('/typed') && !given.includes('/typed') ? 'look' : false,
        found: `opened by hand: ${opened.slice(1).filter(path => path !== '/favicon.ico').join(' ') || 'nothing'}; given to the session, and closed with it: ${given.join(' ') || 'none'}; still open after it: ${left.map((tab: any) => new URL(tab.url).pathname).join(' ') || 'none'}`,
      };
    },
  },
  f2h: {
    title: "a session cannot run code as another extension that has a content script in the session's tab",
    needsExtension: true,
    user: 'Tabs open behind yours for half a minute. Do not click them.',
    run: kit => reach(kit, byWorld),
  },
  f3: {
    title: 'a mark in the title stays through the page changing it, and leaves the page as it was',
    needsExtension: true,
    user: 'Five notifications from browserd appear and go again within a minute. Do not click them.',
    async run(kit) {
      const { url } = await kit.serve((request, response) => {
        const [script] = TITLED[new URL(request.url!, url).pathname.slice(1)] ?? TITLED.still;
        html(`<title>Inbox</title><script>let ticks = 0; const ticking = setInterval(() => ticks++, 50); ${script}</script>`)(request, response);
      });
      const wrong: string[] = [];
      const kept: string[] = [];
      for (const [name, [, ends]] of Object.entries(TITLED)) {
        const page = await kit.tab(url + name);
        const errors: string[] = [];
        page.on('pageerror', error => errors.push(error.message));
        const [{ id: tab }] = await kit.ask('fFind', { url });
        await kit.ask('fMark', { tab });
        kit['_closing'].push(() => kit.ask('fClear', { tab }));
        const seen: string[] = [];
        for (let looks = 0; looks < 20; looks++) {
          await sleep(100);
          seen.push((await kit.ask('fRaised', { tab })).title);
        }
        kept.push(`${name} ${seen.filter(title => title.startsWith('🙋')).length}/20`);
        await sleep(1000);
        const ticks = await page.evaluate('ticks') as number;
        await sleep(500);
        if (await page.evaluate('ticks') as number - ticks < 5)
          wrong.push(`${name}: the page all but stopped`);
        await page.reload();
        await sleep(500);
        if (name === 'still' && !(await kit.ask('fRaised', { tab })).title.startsWith('🙋'))
          wrong.push('the mark was lost on a new page');
        await kit.ask('fBadge', { tab });
        await kit.ask('fNotify', { tab, message: 'a test' });
        const raised = await kit.ask('fRaised', { tab });
        await sleep(2700);
        await kit.ask('fClear', { tab });
        await sleep(300);
        const after = await kit.ask('fRaised', { tab });
        const title = await page.title();
        if (title !== ends)
          wrong.push(`${name}: cleared, its title was "${title}" and not "${ends}"`);
        if (raised.badge.join() !== '!,1' || after.badge.join() !== ',' || after.notification || errors.length)
          wrong.push(`${name}: ${JSON.stringify({ raised, after, errors })}`);
        await page.context().browser()!.close();
      }
      return { ok: !wrong.length && !kept.some(one => !one.startsWith('guarded') && Number(one.match(/(\d+)\/20$/)![1]) < 15), found: `marked when looked at: ${kept.join(', ')}; ${wrong.join('; ') || 'every page ran on and got its own title back'}`, data: { kept, wrong } };
    },
  },
  f3b: raise('in front'),
  f3c: raise('behind another app'),
  f3d: raise('minimized'),
  f4: {
    title: 'two sessions on one site share its login, and one signing out signs out the other',
    async run(kit) {
      const signedIn = new Set<string>();
      const { url } = await kit.serve((request, response) => {
        const id = request.headers.cookie?.match(/f4id=(\w+)/)?.[1] ?? '';
        const path = request.url!;
        if (path === '/in') {
          const made = random('f4');
          signedIn.add(made);
          response.setHeader('set-cookie', `f4id=${made}; HttpOnly; Max-Age=300`);
        }
        if (path === '/out') {
          signedIn.delete(id);
          response.setHeader('set-cookie', 'f4id=; Max-Age=0');
        }
        const known = path === '/in' || (path !== '/out' && signedIn.has(id));
        response.writeHead(known || path === '/out' ? 200 : 401, { 'content-type': 'text/html' }).end(`<!doctype html><title>${known ? 'signed in' : 'signed out'}</title>
          <script>addEventListener('storage', ({ key }) => document.title += ', told by ' + key); if (location.pathname === '/out') localStorage.setItem('f4', Date.now());</script>`);
      });
      // Not 127.0.0.1: the user's local servers share its cookies.
      const site = url.replace('127.0.0.1', 'f4.localhost');
      const [first, second, third] = [await kit.tab(`${site}in`), await kit.tab(site), await kit.tab(site)];
      const shared = await second.title();
      await third.context().browser()!.close();
      await second.reload();
      const afterThird = await second.title();
      await first.goto(`${site}out`);
      await sleep(300);
      const open = await second.title();
      const status = (await second.reload())?.status();
      await first.evaluate(() => localStorage.removeItem('f4'));
      return {
        ok: shared === 'signed in' && afterThird === 'signed in' && status === 401,
        found: `the second session came in ${shared} on the first's login, and stayed ${afterThird} when a third left; when the first signed out its open page said "${open}" and its next load got ${status}`,
        data: { shared, afterThird, open, status },
      };
    },
  },
};
