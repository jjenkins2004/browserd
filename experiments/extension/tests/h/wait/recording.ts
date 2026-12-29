// What a run records, the shape every rule reads, and the questions rules ask of a recording. Every time is epoch
// ms (Date.now() in the page and in Node, the same clock).
import type { CDPSession, Page } from 'playwright-core';

/**
 * One thing that happened. type is one of:
 *   nav       a navigation step of a frame: phase requested | started | committed | samedoc | dcl | load | stopped
 *   req       a request: phase start | response | done | failed, with id, rtype (Playwright's resourceType), url,
 *             nav (a navigation request), main (from the main frame)
 *   ws        a websocket: phase open | frame | close
 *   mut       one MutationObserver batch: n records, els ("tag#id kinds" per element), body (a change in <body>
 *             other than text), text (a text change)
 *   field     an input or change event; anim: a CSS transition or animation event (ev), or a CDP animation start
 *   snap      an accessibility snapshot polled from Node: hash of its text, took ms
 *   tick, idle, frame   the main frame's probes: a 50 ms setTimeout chain, requestIdleCallback, requestAnimationFrame
 *   vis       document.visibilityState; dialog; popup; download (phase begin | done)
 * frame is 'main', 'child' (a frame in the page's process) or 'oopif'; page is 'popup' for a new tab's events.
 */
export type Ev = { t: number; type: string; frame?: string; page?: string; [key: string]: any };

/** The most elements one mut event names; a batch that touched more names only the first of them. */
export const MUT_ELS = 20;

export type Action = {
  kind: 'click' | 'type' | 'press' | 'hover' | 'scroll' | 'goto' | 'upload';
  sel?: string;
  text?: string;
  key?: string;
  url?: string;
  frame?: boolean; // the target is in the page's iframe
};

export type Recording = {
  id: string;
  case: string;
  variation: string;
  tab: 'fg' | 'bg';
  url: string;
  action: Action;
  actionStart: number;
  actionEnd: number;
  /** When the action's effect finished, or null if it never did within the recording. */
  gt: number | null;
  gtSource: string;
  end: number;
  events: Ev[];
  live?: { rule: string } & Verdict;
  /** For a real-site run: its area's selector, its text before the action, and its reads: at the live rule's end, and
   * every 100 ms from the action's end on. */
  real?: { area: string; before: string | null; atEnd: AreaRead | null; reads: AreaRead[] };
};

/**
 * A real-site case's area read at t: whether it showed the expected result, the start of its text and a hash of all
 * of it (both null when it is missing).
 */
export type AreaRead = { t: number; ok: boolean; text: string | null; hash: string | null };

/** When a rule ends: end null means it never would within the recording; capped means it gave up at its own cap. */
export type Verdict = { end: number | null; capped?: boolean; saw: string };

/** What a live rule gets: the page, a CDP session with Page events on, a snapshot like take_snapshot's, and a stop. */
export type LiveTab = {
  page: Page;
  cdp: CDPSession;
  mainFrameId: string;
  snapshot: () => Promise<string>;
  signal: AbortSignal;
  goto: boolean;
};

/**
 * A wait rule. replay reads a recording and says when the rule would have ended. live, if given, wraps the action
 * itself (as chrome-devtools-mcp and Playwright MCP do, to listen from before it), calls act() exactly once, and
 * resolves when it judges the page ready; the runner times it.
 */
export type Rule = {
  name: string;
  replay: (rec: Recording) => Verdict;
  live?: (tab: LiveTab, act: () => Promise<void>) => Promise<Omit<Verdict, 'end'>>;
};

export type Req = {
  id: number; rtype: string; url: string; nav: boolean; main: boolean; page?: string;
  start: number; response?: number; done?: number; failed?: number;
};

/** Each request's life, from its req events, in start order. */
export function requests(rec: Recording): Req[] {
  const byId = new Map<number, Req>();
  for (const e of rec.events) {
    if (e.type !== 'req') continue;
    if (e.phase === 'start') byId.set(e.id, { id: e.id, rtype: e.rtype, url: e.url, nav: e.nav, main: e.main, page: e.page, start: e.t });
    const r = byId.get(e.id);
    if (!r) continue;
    if (e.phase === 'response') r.response = e.t;
    if (e.phase === 'done') r.done = e.t;
    if (e.phase === 'failed') r.failed = e.t;
  }
  return [...byId.values()].sort((a, b) => a.start - b.start);
}

/** When a request stopped loading, finished or failed; undefined while it is still open. */
export const settled = (r: Req) => r.done ?? r.failed;

export const mainEvents = (rec: Recording, type: string) =>
  rec.events.filter((e) => e.type === type && e.frame === 'main' && e.page !== 'popup');

/** Whether the tab was hidden at time t, from the main frame's visibility reports. */
export function hiddenAt(rec: Recording, t: number): boolean {
  let state = rec.tab === 'bg' ? 'hidden' : 'visible';
  for (const e of mainEvents(rec, 'vis')) if (e.t <= t) state = e.state;
  return state === 'hidden';
}

/**
 * When a page setTimeout(ms) set at t would fire. A visible tab runs it on time; a hidden one, where Chrome runs
 * timers only at its once-a-second wake-ups, at the first wake-up the probe saw from t + ms on. null: none was seen.
 */
export function pageTimer(rec: Recording, t: number, ms: number): number | null {
  if (!hiddenAt(rec, t)) return t + ms;
  const tick = mainEvents(rec, 'tick').find((e) => e.t >= t + ms - 1);
  return tick ? tick.t : null;
}

/** The main frame's first commit of a new document after t, if any. */
export const commitAfter = (rec: Recording, t: number) =>
  mainEvents(rec, 'nav').find((e) => e.phase === 'committed' && e.t > t);

export const median = (xs: number[]) => percentile(xs, 50);

export function percentile(xs: number[], p: number): number {
  if (!xs.length) return NaN;
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.min(s.length - 1, Math.max(0, Math.ceil((p / 100) * s.length) - 1))];
}

export const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));
