// The wait branch's recorder and wait (its browser/records/) in Node, over a Wire. The rule is experiments/wait's
// design1.ts; what that branch's settle.py changed of it, its cap included, is done here as the events come in.

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import type { Action, Ev, Recording, Verdict } from '../../../wait/recording.ts';
import { rule } from '../../../wait/rules/design1.ts';
import type { CdpEvent, Wire } from './wire.ts';

const SOURCE = readFileSync(join(import.meta.dirname, '../../../../browser/records/world.js'), 'utf8');
const WORLD = 'browserd-recorder';
const READ_EVERY = 20;
const LOOPS = 3;
const CAP = 5_000;
// world.js's own numbers for these kinds of change.
const ADDED = 0, REMOVED = 1, UNSHOWN = 1 << 16;

type Frame = { session: string, context?: number, token: string, next: number };
type Heard = { name: string, at: number, lag?: number };

type Settled = { recording: Recording, verdict: Verdict, known: number };

export class Recorder {
  log: Heard[] = [];
  events: Ev[] = [];
  reads: number[] = [];
  private _wire: Wire;
  private _session: string;
  private _target: string;
  private _sessions = new Set<string>();
  private _mains = new Set<string>();
  private _frames = new Map<string, Frame>();
  private _navigating = new Set<string>();
  private _dialogs = new Set<string>();
  private _requests = new Map<string, number>();
  private _asked = 0;
  private _animated = new Set<string>();
  private _began = 0;
  private _offset = 0;

  static async on(wire: Wire, session: string, target: string): Promise<Recorder> {
    const recorder = new Recorder(wire, session, target);
    wire.heard.add(recorder._hear);
    await recorder._follow(session);
    return recorder;
  }

  private constructor(wire: Wire, session: string, target: string) {
    this._wire = wire;
    this._session = session;
    this._target = target;
    this._mains.add(target);
  }

  stop(): void {
    this._wire.heard.delete(this._hear);
  }

  async settle(action: Action, act: () => Promise<unknown>): Promise<Settled> {
    this.begin();
    await act();
    const acted = Date.now();
    const recording: Recording = { id: '', case: '', variation: '', tab: 'bg', url: '', action, actionStart: this._began,
      actionEnd: acted, gt: null, gtSource: '', end: 0, events: this.events };
    for (;;) {
      const from = Date.now();
      await Promise.race([this.read(), sleep(Math.max(0, acted + CAP - from))]);
      if (Date.now() >= acted + CAP)
        return { recording, verdict: { end: acted + CAP, capped: true, saw: 'cap' }, known: Date.now() };
      // All before `from` has been heard and read, so the rule can judge up to there.
      recording.end = from;
      const verdict = rule.replay(recording);
      if (verdict.end !== null)
        return { recording, verdict, known: Date.now() };
      await sleep(Math.max(0, from + READ_EVERY - Date.now()));
    }
  }

  begin(): void {
    this._began = Date.now();
    this.events = [];
    this.log = [];
  }

  // A frame whose document is being replaced, or whose page has a dialog open, is left out: Chrome holds that read.
  async read(): Promise<void> {
    const start = performance.now();
    await Promise.all([...this._frames].filter(([id, { session }]) => !this._navigating.has(id) && !this._dialogs.has(session)).map(([id, frame]) =>
      // A frame gone since has nothing to hold the wait for.
      this._readFrame(id, frame).catch(() => frame.context = undefined)));
    // Chrome answers after the events it sent before. The reads' answers do too, but there may have been no read.
    await this._wire.call('Target.getTargetInfo', {}, this._session);
    this.reads.push(performance.now() - start);
  }

  private async _readFrame(frameId: string, frame: Frame): Promise<void> {
    const { session } = frame;
    frame.context ??= (await this._wire.call('Page.createIsolatedWorld', { frameId, worldName: WORLD }, session)).executionContextId as number;
    const evaluate = (expression: string) =>
      this._wire.call('Runtime.evaluate', { expression, contextId: frame.context, returnByValue: true }, session);
    const read = `browserdRecorder.read(${this._began}, ${JSON.stringify(frame.token)}, ${frame.next})`;
    let answer = await evaluate(read);
    if (answer.exceptionDetails) // a frame's first, empty document runs no script of ours
      answer = await evaluate(`${SOURCE};${read}`);
    const { token, next, events, animations } = answer.result.value;
    Object.assign(frame, { token, next });
    this._changed(token, events, this._crossSite(session) ? 'oopif' : 'main');
    for (const [t, , kind, duration, delay, iterations] of animations) {
      const seen = JSON.stringify([token, t, kind, duration, delay, iterations]);
      if (this._animated.has(seen) || iterations > LOOPS)
        continue;
      this._animated.add(seen);
      // A transition is told of as it is made, an animation once its delay has passed.
      this.events.push({ type: 'anim', ev: 'cdp-start', t, kind: kind === 'transition' ? 'CSSTransition' : 'CSSAnimation',
        dur: duration, delay: kind === 'transition' ? delay : Math.min(delay, 0), iterations });
    }
  }

  private _changed(token: string, changes: number[], frame: string): void {
    const batches = new Map<number, Map<number, Set<number>>>();
    for (let i = 0; i < changes.length; i += 3) {
      const [t, element, kind] = changes.slice(i, i + 3);
      if (kind === ADDED || kind === REMOVED || kind >= UNSHOWN)
        continue;
      const batch = batches.get(t) ?? new Map<number, Set<number>>();
      batches.set(t, batch.set(element, (batch.get(element) ?? new Set()).add(kind)));
    }
    if (batches.size)
      this.log.push({ name: `changed ${frame}`, at: Date.now() - this._began });
    for (const [t, batch] of batches)
      this.events.push({ type: 'mut', t, frame, els: [...batch].map(([element, kinds]) => `${token}:${element} ${[...kinds].sort()}`) });
  }

  private async _follow(session: string): Promise<void> {
    this._sessions.add(session);
    const [{ frameTree }] = await Promise.all([
      this._wire.call('Page.getFrameTree', {}, session),
      this._wire.call('Page.addScriptToEvaluateOnNewDocument', { source: SOURCE, worldName: WORLD, runImmediately: true }, session),
    ]);
    const learn = ({ frame, childFrames = [] }: any) => {
      this._frames.set(frame.id, { session, token: '', next: 0 });
      childFrames.forEach(learn);
    };
    learn(frameTree);
  }

  private _crossSite(session: string): boolean {
    return ![...this._mains].some(main => this._frames.get(main)?.session === session);
  }

  private _navigated(frameId: string, phase: string, disposition?: string): void {
    if (this._mains.has(frameId))
      this.events.push({ type: 'nav', t: Date.now(), frame: 'main', phase, disposition });
  }

  private _hear = ({ method, params, sessionId = '' }: CdpEvent): void => {
    if (method === 'Target.attachedToTarget' && params.targetInfo.type === 'page' && params.targetInfo.openerId === this._target)
      void this._opened(params.sessionId, params.targetInfo.targetId).catch(() => {}); // it can close before it is heard
    if (!this._sessions.has(sessionId))
      return;
    this._log(method, params);
    Recorder.HEARD[method]?.call(this, params, sessionId);
  };

  private _log(method: string, params: any): void {
    if (method === 'Network.requestWillBeSent')
      this._offset = (params.wallTime - params.timestamp) * 1000;
    const lag = method.startsWith('Network.') && params.timestamp ? Date.now() - this._wall(params) : undefined;
    const kind = { Network: params.type, Page: params.name }[method.split('.')[0]];
    this.log.push({ name: kind ? `${method} ${kind}` : method, at: Date.now() - this._began, lag });
  }

  private _wall({ timestamp }: { timestamp: number }): number {
    return timestamp * 1000 + this._offset;
  }

  private _request(params: any, phase: string, t: number): void {
    const id = this._requests.get(params.requestId);
    if (id)
      this.events.push({ type: 'req', id, phase, t });
  }

  private async _opened(session: string, target: string): Promise<void> {
    this._mains.add(target);
    this.log.push({ name: 'opened tab attached', at: Date.now() - this._began });
    await this._follow(session);
    // It can have loaded before it was attached to.
    const { result } = await this._wire.call('Runtime.evaluate', { expression: '[location.href, document.readyState]', returnByValue: true }, session);
    const [url, state] = result.value;
    if (url !== 'about:blank' && state !== 'loading') {
      this._navigated(target, 'committed');
      this._navigated(target, 'dcl');
    }
  }

  private static readonly HEARD: { [method: string]: (this: Recorder, params: any, session: string) => void } = {
    'Network.requestWillBeSent'(params) {
      const at = params.wallTime * 1000;
      if (params.redirectResponse)
        this._request(params, 'done', at);
      this._requests.set(params.requestId, ++this._asked);
      this.events.push({ type: 'req', id: this._asked, phase: 'start', t: at, rtype: params.type.toLowerCase(), url: params.request.url,
        nav: params.type === 'Document' && params.requestId === params.loaderId, main: this._mains.has(params.frameId) });
    },
    'Network.responseReceived'(params) {
      this._request(params, 'response', this._wall(params));
      this._request(params, 'done', this._wall(params));
    },
    'Network.loadingFailed'(params) {
      this._request(params, 'failed', this._wall(params));
    },
    'Page.frameAttached'({ frameId }, session) {
      this._frames.set(frameId, { session, token: '', next: 0 });
    },
    'Page.frameDetached'({ frameId }, session) {
      if (this._frames.get(frameId)?.session === session) // else it went on in a session of its own
        this._frames.delete(frameId);
    },
    'Page.frameRequestedNavigation'({ frameId, disposition }) {
      this._navigated(frameId, 'requested', disposition);
    },
    'Page.frameStartedNavigating'({ frameId, navigationType }) {
      this._navigated(frameId, 'started');
      if (navigationType !== 'sameDocument')
        this._navigating.add(frameId);
    },
    'Page.frameNavigated'({ frame }, session) {
      this._navigating.delete(frame.id);
      this._frames.set(frame.id, { session, token: '', next: 0 });
      this._navigated(frame.id, 'committed');
    },
    'Page.frameStoppedLoading'({ frameId }) {
      this._navigating.delete(frameId);
      this._navigated(frameId, 'stopped');
    },
    'Page.lifecycleEvent'({ name, frameId }) {
      if (name === 'DOMContentLoaded')
        this._navigated(frameId, 'dcl');
    },
    'Page.windowOpen'() {
      this.events.push({ type: 'popup', t: Date.now() });
      this._navigated(this._target, 'started');
    },
    'Page.javascriptDialogClosed'(_, session) {
      this._dialogs.delete(session);
    },
    'Page.javascriptDialogOpening'(_, session) {
      this._dialogs.add(session);
      this.events.push({ type: 'dialog', t: Date.now() });
    },
    'Page.downloadWillBegin'() {
      this.events.push({ type: 'download', phase: 'begin', t: Date.now() });
    },
    'Target.attachedToTarget'({ sessionId, targetInfo }) {
      if (targetInfo.type === 'iframe')
        void this._follow(sessionId).catch(() => {}); // it can go before it is heard
    },
  };
}
