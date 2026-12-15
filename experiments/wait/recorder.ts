// Records everything a wait rule could use while a run's action plays out, without the page being able to tell:
// nothing in the page's own world is replaced or added. DOM, input, animation and visibility events and the timer,
// idle and frame probes come from a script in an isolated world (WORLD), which reports through a CDP binding only
// that world can see. Navigations come from CDP Page events, requests from Playwright's, and accessibility snapshots
// are polled from Node, as browserd's still wait polls take_snapshot.
import { createHash } from 'node:crypto';
import type { CDPSession, Frame, Page, Request } from 'playwright-core';
import type { Chrome } from './browser.ts';
import { MUT_ELS, sleep, type Ev } from './recording.ts';

const WORLD = 'waitrec';
const BINDING = '__waitrec';

// Runs at the start of every document, in WORLD.
const PROBE = `(() => {
  const send = globalThis.${BINDING};
  if (typeof send !== 'function' || globalThis.__waitrecOn) return;
  globalThis.__waitrecOn = true;
  const where = window === top ? 'main' : 'child';
  const emit = (e) => { e.frame = where; send(JSON.stringify(e)); };
  const desc = (n) => {
    if (n && n.nodeType !== 1) n = n.parentElement;
    if (!n) return '?';
    return n.localName + (n.id ? '#' + n.id : n.classList.length ? '.' + [...n.classList].slice(0, 2).join('.') : '');
  };
  new MutationObserver((records) => {
    const els = new Map();
    let body = false, text = false;
    for (const r of records) {
      const kind = r.type === 'attributes' ? 'a:' + r.attributeName : r.type === 'childList' ? 'c' : 't';
      const d = desc(r.target);
      if (!els.has(d)) els.set(d, new Set());
      els.get(d).add(kind);
      if (r.type === 'characterData') text = true;
      else if (!body && document.body && document.body.contains(r.target)) body = true;
    }
    emit({ type: 'mut', t: Date.now(), n: records.length, body, text,
      els: [...els].slice(0, ${MUT_ELS}).map(([d, k]) => d + ' ' + [...k].join(',')) });
  }).observe(document, { subtree: true, childList: true, attributes: true, characterData: true });
  for (const name of ['input', 'change'])
    addEventListener(name, (e) => emit({ type: 'field', t: Date.now(), ev: name, el: desc(e.target) }), true);
  for (const name of ['transitionrun', 'transitionend', 'transitioncancel', 'animationstart', 'animationend', 'animationcancel'])
    addEventListener(name, (e) => emit({ type: 'anim', t: Date.now(), ev: name, el: desc(e.target), prop: e.propertyName || e.animationName }), true);
  document.addEventListener('visibilitychange', () => emit({ type: 'vis', t: Date.now(), state: document.visibilityState }));
  emit({ type: 'vis', t: Date.now(), state: document.visibilityState });
  if (where !== 'main') return;
  (function tick() { emit({ type: 'tick', t: Date.now() }); setTimeout(tick, 50); })();
  (function idle() { requestIdleCallback(() => { emit({ type: 'idle', t: Date.now() }); idle(); }); })();
  (function frame() { requestAnimationFrame(() => { emit({ type: 'frame', t: Date.now() }); frame(); }); })();
})()`;

// Roles take_snapshot's "interesting only" tree drops unless they carry a name.
const PLAIN = new Set(['generic', 'none', 'presentation', 'InlineTextBox', 'LineBreak', 'StaticText', 'RootWebArea']);

function axText(nodes: any[]): string {
  const lines: string[] = [];
  for (const n of nodes) {
    if (n.ignored) continue;
    const role = n.role?.value ?? '';
    const name = n.name?.value ?? '';
    if (PLAIN.has(role) && !name) continue;
    const props = (n.properties ?? []).filter((p: any) => p.value?.value !== false && p.value?.value !== undefined)
      .map((p: any) => `${p.name}=${p.value.value}`).join(' ');
    // The node's id, as take_snapshot's uids are per DOM node: a node replaced by a twin is a change.
    lines.push(`${n.backendDOMNodeId} ${role} "${name}" ${n.value?.value ?? ''} ${props}`);
  }
  return lines.join('\n');
}

/** The page's accessibility tree as text, every frame in it: what take_snapshot (includeIframes) reads. */
export async function snapshotText(main: CDPSession, oopifs: CDPSession[]): Promise<string> {
  const parts: string[] = [];
  const ids: string[] = [];
  const walk = (t: any) => { ids.push(t.frame.id); for (const c of t.childFrames ?? []) walk(c); };
  walk((await main.send('Page.getFrameTree')).frameTree);
  for (const frameId of ids) {
    // A frame in another process is not this session's to read; its own session reads it below.
    const tree = await main.send('Accessibility.getFullAXTree', { frameId }).catch(() => null);
    if (tree) parts.push(axText(tree.nodes));
  }
  for (const s of oopifs) {
    const tree = await s.send('Accessibility.getFullAXTree').catch(() => null);
    if (tree) parts.push(axText(tree.nodes));
  }
  return parts.join('\n');
}

export class Recorder {
  events: Ev[] = [];
  mainFrameId = '';
  cdp!: CDPSession;
  oopifs: CDPSession[] = [];
  popups: Page[] = [];
  private stopped = false;
  private reqIds = new WeakMap<Request, number>();
  private nextReq = 1;
  private attached = new WeakSet<Frame>();
  private cleanups: (() => void)[] = [];

  private page: Page;
  private chrome: Chrome;

  constructor(page: Page, chrome: Chrome) {
    this.page = page;
    this.chrome = chrome;
  }

  private push(e: Ev) {
    if (!this.stopped) this.events.push(e);
  }

  /** Sets recording up on a blank tab, before its page loads. */
  async attach() {
    this.cdp = await this.page.context().newCDPSession(this.page);
    this.mainFrameId = (await this.cdp.send('Page.getFrameTree')).frameTree.frame.id;
    await this.instrument(this.cdp, 'main');
    this.watchPage(this.page, undefined);
    const dialog = (d: any) => {
      this.push({ t: Date.now(), type: 'dialog', kind: d.type(), message: d.message() });
      // Dismissed at once, so the page is not left blocked; a beforeunload dismissed keeps the page where it is.
      d.dismiss().catch(() => undefined);
    };
    const popup = (p: Page) => {
      this.push({ t: Date.now(), type: 'popup', url: p.url() });
      this.popups.push(p);
      this.watchPage(p, 'popup');
      p.on('domcontentloaded', () => this.push({ t: Date.now(), type: 'nav', page: 'popup', frame: 'main', phase: 'dcl', url: p.url() }));
      p.on('load', () => this.push({ t: Date.now(), type: 'nav', page: 'popup', frame: 'main', phase: 'load', url: p.url() }));
    };
    const framenavigated = (f: Frame) => { if (f !== this.page.mainFrame()) void this.attachFrame(f); };
    this.page.on('dialog', dialog);
    this.page.on('popup', popup);
    this.page.on('framenavigated', framenavigated);
    const guids = new Set<string>();
    const begin = (e: any) => {
      if (e.frameId !== this.mainFrameId) return;
      guids.add(e.guid);
      this.push({ t: Date.now(), type: 'download', phase: 'begin', url: e.url });
    };
    const progress = (e: any) => {
      if (guids.has(e.guid) && e.state !== 'inProgress') this.push({ t: Date.now(), type: 'download', phase: 'done', state: e.state });
    };
    this.chrome.cdp.on('Browser.downloadWillBegin', begin);
    this.chrome.cdp.on('Browser.downloadProgress', progress);
    this.cleanups.push(() => {
      this.page.off('dialog', dialog);
      this.page.off('popup', popup);
      this.page.off('framenavigated', framenavigated);
      this.chrome.cdp.off('Browser.downloadWillBegin', begin);
      this.chrome.cdp.off('Browser.downloadProgress', progress);
    });
  }

  /** Records frames of other processes (cross-site iframes) the page has now; call once the page is set up. */
  async attachFrames() {
    for (const f of this.page.frames()) if (f !== this.page.mainFrame()) await this.attachFrame(f);
  }

  private async attachFrame(f: Frame) {
    if (this.attached.has(f) || this.stopped) return;
    // Only a frame in a process of its own has a session; one in the page's process is recorded with the page. A
    // frame may move to a process of its own when it navigates, so a refusal is asked again next time.
    const session = await this.page.context().newCDPSession(f).catch(() => null);
    if (!session || this.attached.has(f)) return;
    this.attached.add(f);
    this.oopifs.push(session);
    await this.instrument(session, 'oopif').catch(() => undefined);
  }

  private async instrument(s: CDPSession, label: string) {
    const frameOf = (id: string) => (label === 'main' && id === this.mainFrameId ? 'main' : label === 'main' ? 'child' : 'oopif');
    s.on('Runtime.bindingCalled', (e) => {
      if (e.name !== BINDING) return;
      const ev = JSON.parse(e.payload);
      if (label === 'oopif') ev.frame = 'oopif';
      this.push(ev);
    });
    const nav = (phase: string, frameId: string, extra: object) => this.push({ t: Date.now(), type: 'nav', phase, frame: frameOf(frameId), ...extra });
    s.on('Page.frameRequestedNavigation', (e) => nav('requested', e.frameId, { url: e.url, reason: e.reason, disposition: e.disposition }));
    s.on('Page.frameStartedNavigating', (e) => nav('started', e.frameId, { url: e.url, navigationType: e.navigationType, loaderId: e.loaderId }));
    s.on('Page.frameNavigated', (e) => nav('committed', e.frame.id, { url: e.frame.url, loaderId: e.frame.loaderId }));
    s.on('Page.navigatedWithinDocument', (e) => nav('samedoc', e.frameId, { url: e.url, navigationType: e.navigationType }));
    s.on('Page.frameStoppedLoading', (e) => nav('stopped', e.frameId, {}));
    s.on('Page.lifecycleEvent', (e) => {
      if (e.name === 'DOMContentLoaded' || e.name === 'load') nav(e.name === 'load' ? 'load' : 'dcl', e.frameId, { loaderId: e.loaderId });
    });
    s.on('Animation.animationStarted', (e) => this.push({
      t: Date.now(), type: 'anim', ev: 'cdp-start', kind: e.animation.type, name: e.animation.name,
      dur: e.animation.source?.duration, delay: e.animation.source?.delay, iterations: e.animation.source?.iterations,
    }));
    await s.send('Page.enable');
    await s.send('Page.setLifecycleEventsEnabled', { enabled: true });
    await s.send('Runtime.enable');
    await s.send('Animation.enable');
    await s.send('Runtime.addBinding', { name: BINDING, executionContextName: WORLD });
    await s.send('Page.addScriptToEvaluateOnNewDocument', { source: PROBE, worldName: WORLD, runImmediately: true });
  }

  private watchPage(p: Page, page: string | undefined) {
    const id = (r: Request) => {
      let n = this.reqIds.get(r);
      if (!n) this.reqIds.set(r, (n = this.nextReq++));
      return n;
    };
    // Request times come from Chrome's own clock where Playwright has them; Node's receipt time otherwise.
    const at = (r: Request, offset: number) => (offset >= 0 ? Math.round(r.timing().startTime + offset) : Date.now());
    p.on('request', (r) => {
      let main = false;
      try { main = r.frame() === p.mainFrame(); } catch { /* a service worker's request has no frame */ }
      this.push({
        t: Math.round(r.timing().startTime) || Date.now(), type: 'req', phase: 'start', id: id(r), page,
        rtype: r.resourceType(), url: r.url().slice(0, 300), nav: r.isNavigationRequest(), main,
        from: r.redirectedFrom() ? id(r.redirectedFrom()!) : undefined,
      });
    });
    p.on('response', (res) => {
      const r = res.request();
      this.push({ t: at(r, r.timing().responseStart), type: 'req', phase: 'response', id: id(r), page, status: res.status() });
    });
    p.on('requestfinished', (r) => this.push({ t: at(r, r.timing().responseEnd), type: 'req', phase: 'done', id: id(r), page }));
    p.on('requestfailed', (r) => this.push({ t: Date.now(), type: 'req', phase: 'failed', id: id(r), page, error: r.failure()?.errorText }));
    p.on('websocket', (ws) => {
      this.push({ t: Date.now(), type: 'ws', phase: 'open', url: ws.url(), page });
      ws.on('framereceived', () => this.push({ t: Date.now(), type: 'ws', phase: 'frame', url: ws.url(), page }));
      ws.on('close', () => this.push({ t: Date.now(), type: 'ws', phase: 'close', url: ws.url(), page }));
    });
  }

  /** Polls the accessibility snapshot until stop(), each as a snap event. */
  async pollSnapshots() {
    while (!this.stopped) {
      const t = Date.now();
      const text = await snapshotText(this.cdp, this.oopifs).catch(() => null);
      if (text !== null) this.push({ t, type: 'snap', hash: createHash('md5').update(text).digest('hex').slice(0, 12), took: Date.now() - t });
      await sleep(100);
    }
  }

  /** The latest ground-truth mark any frame of the page or its new tabs holds, or null. */
  async readMark(): Promise<number | null> {
    let best: number | null = null;
    for (const p of [this.page, ...this.popups]) {
      for (const f of p.frames()) {
        const v = await Promise.race([f.evaluate(() => (window as any).__waitDone ?? null).catch(() => null), sleep(1000).then(() => null)]);
        if (typeof v === 'number') best = Math.max(best ?? 0, v);
      }
    }
    return best;
  }

  stop() {
    this.stopped = true;
    for (const c of this.cleanups) c();
    this.cleanups = [];
  }
}
