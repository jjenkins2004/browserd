// The local cases: each a page of pages/ and the settings its variations pass it. In q values and a goto's url,
// {a} and {b} are the two sites' origins (127.0.0.1 and localhost), {refused} an origin nothing listens on, {run}
// the run's id; the runner fills them in.
//
// grid() builds most variations, each changing one setting from the case's defaults, never every combination, so the
// run stays short; most timings come from the grids below.
import type { Action } from './recording.ts';

type Q = Record<string, string | number>;

export type Variation = {
  name: string;
  page: string;
  q?: Q;
  action: Action;
  /** Whether the page marks the effect; without a mark the action changes nothing and its own end is the truth. */
  mark?: boolean;
  /** Ground truth from elsewhere than a mark: the server's download start, or Chrome's error page loading. */
  gt?: 'download' | 'errorpage';
};

export type Case = { id: string; title: string; variations: Variation[] };

/** ms between changes one action causes (0: a 0 ms timer, so the next task; at once in chain.html and anim.html). */
const GAPS = [0, 30, 50, 100, 500];
/** ms a request, or the page's own wait, takes. */
const DURATIONS = [200, 1000, 2000, 5000, 10000];
/** ms between changes of noise. */
const CHURN = [16, 30, 50, 100, 500, 1000, 3000];
/**
 * Many slow changes staggered into fast ones: n cells each changing every ms ms from a random offset (cells<n>x<ms>
 * in common.js), from its default of 30 cells every 300 ms one setting at a time.
 */
const CELLS = ['cells30x300', 'cells10x300', 'cells100x300', 'cells30x1000'];

const click = (sel: string, frame = false): Action => ({ kind: 'click', sel, frame });
const type = (sel: string, text: string, frame = false): Action => ({ kind: 'type', sel, text, frame });
const goto = (url: string): Action => ({ kind: 'goto', url });
const enter: Action = { kind: 'press', sel: '#q', key: 'Enter' };
const link = (href: string, extra: Record<string, string> = {}) => ({ href, ...extra });

/**
 * A page's variations: its defaults, named prefix (or "default"), then one per other value of each setting in vary
 * with the rest at their defaults, named "<prefix>-<setting>-<value>".
 */
function grid(prefix: string, page: string, action: Action, defaults: Q, vary: Record<string, (string | number)[]>): Variation[] {
  const name = (...parts: string[]) => [prefix, ...parts].filter(Boolean).join('-') || 'default';
  const out: Variation[] = [{ name: name(), page, q: defaults, action }];
  for (const [key, values] of Object.entries(vary)) {
    for (const v of values) if (v !== defaults[key]) out.push({ name: name(key, String(v)), page, q: { ...defaults, [key]: v }, action });
  }
  return out;
}

export const CASES: Case[] = [
  { id: 'c01', title: 'the action does nothing', variations: [
    { name: 'text', page: 'inert.html', action: click('#text'), mark: false },
    { name: 'dead-button', page: 'inert.html', action: click('#dead'), mark: false },
    { name: 'under-overlay', page: 'inert.html', q: { overlay: 1 }, action: click('#under'), mark: false },
  ] },
  { id: 'c02', title: 'only the field changes', variations: [
    { name: 'fill', page: 'field.html', action: type('#name', 'hello') },
    { name: 'checkbox', page: 'field.html', action: click('#agree') },
    ...grid('counter', 'field.html', type('#bio', 'hello'), { gap: 0 }, { gap: GAPS }),
  ] },
  { id: 'c03', title: 'a menu or modal animates open', variations: [
    ...grid('menu', 'anim.html', click('#open'), { type: 'menu', dur: 200 }, { dur: [...GAPS, 2000] }),
    { name: 'modal', page: 'anim.html', q: { type: 'modal', dur: 200 }, action: click('#open') },
    { name: 'waapi', page: 'anim.html', q: { type: 'waapi', dur: 200 }, action: click('#open') },
  ] },
  { id: 'c04', title: 'a change after a delay timer', variations: [
    { name: 'css-hover', page: 'hover.html', action: { kind: 'hover', sel: '#css' }, mark: false },
    ...grid('', 'hover.html', { kind: 'hover', sel: '#js' }, { delay: 200 }, { delay: [...GAPS, 2000] }),
  ] },
  { id: 'c05', title: 'a local filter as you type', variations: [
    ...grid('', 'filter.html', type('#filter', 'ap'), { n: 50, gap: 0 }, { gap: GAPS, n: [2000] }),
  ] },
  { id: 'c06', title: 'a click fetches, then re-renders', variations: [
    // render: after the next frame, or a timer of each nonzero GAPS value; split: a re-render in two parts that far apart.
    ...grid('', 'fetch.html', click('#load'), { ms: 200 }, { ms: DURATIONS, render: ['frame', ...GAPS.slice(1)], split: GAPS.slice(1) }),
    { name: 'ms-2000-noise', page: 'fetch.html', q: { ms: 2000, noise: 1 }, action: click('#load') },
    { name: 'ms-2000-poll', page: 'fetch.html', q: { ms: 2000, poll: 1 }, action: click('#load') },
    ...CELLS.map((kind) => ({ name: `ms-2000-${kind}`, page: 'fetch.html', q: { ms: 2000, churn: kind, from: 'ready' }, action: click('#load') })),
  ] },
  { id: 'c07', title: 'each answer unlocks the next question', variations: [
    ...grid('', 'unlock.html', click('#yes'), { ms: 200 }, { ms: DURATIONS }),
  ] },
  { id: 'c08', title: 'chains of requests', variations: [
    // Hops of 5 or 10 s are left out: three of them would take 15-30 s.
    ...grid('', 'chain.html', click('#go'), { n: 3, gap: 0, ms: 200 }, { gap: [...GAPS, 300, 1000], n: [2, 4], ms: [2000], progress: [1] }),
  ] },
  { id: 'c09', title: 'scrolling loads more', variations: [
    ...grid('', 'scroll.html', { kind: 'scroll', sel: '#sentinel' }, { ms: 200, img: 2000 }, { ms: DURATIONS, img: [200, 5000, 10000] }),
  ] },
  { id: 'c10', title: 'a streamed answer', variations: [
    // churn-ticker: a ticker the click starts, changing every 16-30 ms while the answer streams in.
    ...grid('', 'stream.html', click('#ask'), { ms: 2000 }, { ms: DURATIONS, churn: ['ticker'] }),
    ...CELLS.map((kind) => ({ name: kind, page: 'stream.html', q: { ms: 2000, churn: kind, from: 'ready' }, action: click('#ask') })),
  ] },
  { id: 'c11', title: 'autocomplete with a debounce', variations: [
    ...grid('', 'auto.html', type('#city', 'new'), { debounce: 300, ms: 200 }, { debounce: [...GAPS, 800], ms: DURATIONS, noise: [1], poll: [1] }),
  ] },
  { id: 'c12', title: 'Enter submits a search', variations: [
    ...grid('navigation', 'search.html', enter, { mode: 'nav', ms: 200 }, { ms: DURATIONS }),
    ...grid('fetch', 'search.html', enter, { mode: 'fetch', ms: 200 }, { ms: DURATIONS }),
    { name: 'nothing', page: 'search.html', q: { mode: 'none' }, action: enter, mark: false },
  ] },
  { id: 'c13', title: 'navigation to a server-rendered page', variations: [
    ...DURATIONS.map((ms) => ({ name: `click-${ms}`, page: 'links.html', q: link(`/pages/result.html?delay=${ms}`), action: click('#go') })),
    { name: 'goto-2000', page: 'start.html', action: goto('{a}/pages/result.html?delay=2000') },
  ] },
  { id: 'c14', title: 'app shell, then data', variations: [
    ...DURATIONS.map((ms) => ({ name: `ms-${ms}`, page: 'start.html', action: goto(`{a}/pages/shell.html?ms=${ms}`) })),
    { name: 'ms-200-noise', page: 'start.html', action: goto('{a}/pages/shell.html?ms=200&noise=1') },
    { name: 'ms-2000-poll', page: 'start.html', action: goto('{a}/pages/shell.html?ms=2000&poll=1') },
    // The ad shows at load and turns at +3 s, before the data lands at +3.5 s.
    { name: 'ms-3500-ad-from-load', page: 'start.html', action: goto('{a}/pages/shell.html?ms=3500&churn=ad3000&from=load') },
  ] },
  { id: 'c15', title: 'a route change without a reload', variations: [
    ...grid('', 'route.html', click('#orders'), { ms: 200 }, { ms: DURATIONS, skeleton: [1] }),
  ] },
  { id: 'c16', title: 'redirects', variations: [
    ...[{ hops: 2, ms: 100 }, { hops: 4, ms: 100 }, { hops: 2, ms: 2000 }, { hops: 2, ms: 5000 }].map(({ hops, ms }) => ({
      name: `302x${hops}-${ms}`, page: 'links.html', q: link(`/redirect?hops=${hops}&ms=${ms}&to=/pages/result.html`), action: click('#go'),
    })),
    // Like Cloudflare's "Just a moment": a page that sends the browser on after a timer.
    ...DURATIONS.map((ms) => ({ name: `timer-${ms}`, page: 'links.html', q: link(`/pages/challenge.html?after=${ms}`), action: click('#go') })),
  ] },
  { id: 'c17', title: 'a navigation that fails or hangs', variations: [
    ...DURATIONS.map((ms) => ({ name: `404-${ms}`, page: 'links.html', q: link(`/status?code=404&ms=${ms}`), action: click('#go') })),
    { name: '500', page: 'links.html', q: link('/status?code=500&ms=200'), action: click('#go') },
    { name: 'refused', page: 'links.html', q: link('{refused}/'), action: click('#go'), gt: 'errorpage' },
    { name: 'hang', page: 'links.html', q: link('/hang'), action: click('#go') },
  ] },
  { id: 'c18', title: 'a new tab opens', variations: [
    { name: 'blank-link', page: 'links.html', q: link('/pages/result.html?delay=300&title=Report', { target: '_blank' }), action: click('#go') },
    ...grid('after-fetch', 'popup.html', click('#open'), { ms: 200 }, { ms: DURATIONS }),
  ] },
  { id: 'c19', title: 'a dialog opens', variations: [
    { name: 'alert', page: 'dialog.html', q: { mode: 'alert' }, action: click('#act') },
    ...grid('confirm-after-fetch', 'dialog.html', click('#act'), { mode: 'confirm', ms: 200 }, { ms: DURATIONS }),
    { name: 'beforeunload', page: 'dialog.html', q: { mode: 'beforeunload' }, action: click('#away') },
  ] },
  { id: 'c20', title: 'a download starts', variations: [
    ...DURATIONS.map((ms) => ({ name: `ms-${ms}`, page: 'links.html', q: link(`/download?ms=${ms}&run={run}`), action: click('#go'), gt: 'download' as const })),
  ] },
  { id: 'c21', title: 'an upload, then server work', variations: [
    ...grid('', 'upload.html', { kind: 'upload', sel: '#file' }, { ms: 200, every: 500, polls: 2 }, { ms: DURATIONS, every: [...GAPS.slice(1), 2000], polls: [3] }),
  ] },
  { id: 'c22', title: 'noise that never stops', variations: [
    { name: 'nothing', page: 'inert.html', q: { noise: 1 }, action: click('#dead'), mark: false },
    { name: 'fetch-500', page: 'fetch.html', q: { ms: 500, noise: 1 }, action: click('#load') },
    ...CHURN.map((ms) => ({ name: `fetch-500-tick${ms}`, page: 'fetch.html', q: { ms: 500, churn: `tick${ms}`, from: 'ready' }, action: click('#load') })),
  ] },
  { id: 'c23', title: 'background polling and a websocket', variations: [
    { name: 'nothing', page: 'inert.html', q: { poll: 1 }, action: click('#dead'), mark: false },
    { name: 'fetch-500', page: 'fetch.html', q: { ms: 500, poll: 1 }, action: click('#load') },
  ] },
  { id: 'c24', title: 'the effect inside a cross-site frame', variations: [
    ...DURATIONS.map((ms) => ({ name: `fetch-${ms}`, page: 'framehost.html', q: { frame: `{b}/pages/frame.html?mode=fetch&ms=${ms}&run={run}` }, action: click('#act', true) })),
    { name: 'instant', page: 'framehost.html', q: { frame: '{b}/pages/frame.html?mode=instant&run={run}' }, action: click('#act', true) },
    { name: 'autocomplete', page: 'framehost.html', q: { frame: '{b}/pages/frame.html?mode=auto&run={run}' }, action: type('#city', 'new', true) },
  ] },
  // Noise that starts with the action (c25) or when a navigated-to page loads (c26), so a rule cannot tell it from
  // the effect by its having been there before; c10 and c14 have it beside real late work too.
  { id: 'c25', title: 'noise that starts with the action', variations: [
    { name: 'modal-carousel-500', page: 'anim.html', q: { type: 'modal', dur: 150, churn: 'carousel500' }, action: click('#open') },
    { name: 'modal-carousel-3000', page: 'anim.html', q: { type: 'modal', dur: 150, churn: 'carousel3000' }, action: click('#open') },
    { name: 'checkbox-poll', page: 'field.html', q: { churn: 'poll' }, action: click('#agree') },
    { name: 'checkbox-longpoll', page: 'field.html', q: { churn: 'longpoll' }, action: click('#agree') },
    { name: 'checkbox-socket', page: 'field.html', q: { churn: 'socket' }, action: click('#agree') },
    { name: 'fetch-500-poll', page: 'fetch.html', q: { ms: 500, churn: 'poll' }, action: click('#load') },
    { name: 'fetch-2000-longpoll', page: 'fetch.html', q: { ms: 2000, churn: 'longpoll' }, action: click('#load') },
    ...CHURN.map((ms) => ({ name: `fetch-500-tick${ms}`, page: 'fetch.html', q: { ms: 500, churn: `tick${ms}` }, action: click('#load') })),
  ] },
  { id: 'c26', title: 'noise that starts after a navigation loads', variations: [
    { name: 'ad-3000', page: 'links.html', q: link('/pages/result.html?churn=ad3000&from=load'), action: click('#go') },
    { name: 'ticker', page: 'links.html', q: link('/pages/result.html?churn=ticker&from=load'), action: click('#go') },
    { name: 'frame-ad-1000', page: 'links.html', q: link('/pages/result.html?churn=framead&from=load&adframe={b}'), action: click('#go') },
    { name: 'poll', page: 'links.html', q: link('/pages/result.html?churn=poll&from=load'), action: click('#go') },
    ...CHURN.map((ms) => ({ name: `tick${ms}`, page: 'links.html', q: link(`/pages/result.html?churn=tick${ms}&from=load`), action: click('#go') })),
    ...CELLS.map((kind) => ({ name: kind, page: 'links.html', q: link(`/pages/result.html?churn=${kind}&from=load`), action: click('#go') })),
  ] },
  // One case per kind of request or change a rule might count or ignore, so the results show whether ignoring it
  // is right.
  { id: 'c27', title: 'a late image shifts the layout', variations: grid('', 'shift.html', click('#show'), { ms: 200 }, { ms: DURATIONS }) },
  { id: 'c28', title: 'a late stylesheet changes the layout', variations: grid('', 'style.html', click('#theme'), { ms: 200 }, { ms: DURATIONS }) },
  { id: 'c29', title: 'a web font swaps in', variations: grid('', 'font.html', click('#icons'), { ms: 200 }, { ms: DURATIONS }) },
  { id: 'c30', title: 'an analytics ping after the action', variations: [
    ...grid('', 'ping.html', click('#like'), { kind: 'beacon', delay: 0, ms: 200 }, { delay: GAPS, ms: DURATIONS, kind: ['pixel', 'fetch'] }),
  ] },
  { id: 'c31', title: 'media starts playing', variations: grid('', 'media.html', click('#play'), { ms: 200 }, { ms: DURATIONS }) },
  { id: 'c32', title: 'the effect inside a same-site frame', variations: [
    ...DURATIONS.map((ms) => ({ name: `fetch-${ms}`, page: 'framehost.html', q: { frame: `{a}/pages/frame.html?mode=fetch&ms=${ms}&run={run}` }, action: click('#act', true) })),
    { name: 'instant', page: 'framehost.html', q: { frame: '{a}/pages/frame.html?mode=instant&run={run}' }, action: click('#act', true) },
    { name: 'autocomplete', page: 'framehost.html', q: { frame: '{a}/pages/frame.html?mode=auto&run={run}' }, action: type('#city', 'new', true) },
  ] },
  { id: 'c33', title: 'the effect arrives by websocket message', variations: grid('', 'socket.html', click('#ask'), { ms: 200 }, { ms: DURATIONS }) },
  { id: 'c34', title: 'an answer streamed over an event stream', variations: grid('', 'sse.html', click('#ask'), { ms: 200 }, { ms: DURATIONS }) },
];
