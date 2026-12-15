// Playwright MCP's wait after each action (playwright-core 1.64, tools/backend/utils.ts, waitForCompletion): collect
// the requests the page starts during the action and a 500 ms settle after it (a setTimeout in the page); if any is
// a navigation request, wait for the main frame's load (10 s), which returns at once while the old document is still
// current; otherwise wait for each request (document, stylesheet, script, xhr, fetch: until it finishes; others:
// until its response), at most 5 s, then settle 500 ms more if there were any. A dialog opening ends it at once.
import { commitAfter, mainEvents, pageTimer, requests, sleep, type LiveTab, type Recording, type Req, type Rule, type Verdict } from '../recording.ts';
import type { Request } from 'playwright-core';

const SETTLE = 500;
const LOAD_TIMEOUT = 10000;
const REQUEST_TIMEOUT = 5000;
const FINISHED = ['document', 'stylesheet', 'script', 'xhr', 'fetch'];

/** A settle: the page's setTimeout, cut short when a new document replaces the one it runs in. */
function settle(rec: Recording, t: number): number | null {
  const end = Math.min(pageTimer(rec, t, SETTLE) ?? Infinity, commitAfter(rec, t)?.t ?? Infinity);
  return end === Infinity ? null : end;
}

function replay(rec: Recording): Verdict {
  const a0 = rec.actionStart, a1 = rec.actionEnd;
  const dialog = rec.events.find((e) => e.type === 'dialog' && e.t >= a0);
  const result = (v: Verdict): Verdict =>
    dialog && (v.end === null || dialog.t < v.end) ? { end: Math.max(a1, dialog.t), saw: 'dialog' } : v;
  const s = settle(rec, a1);
  if (s === null) return result({ end: null, saw: 'settle never fired' });
  const reqs = requests(rec).filter((r) => r.page !== 'popup' && r.start >= a0 && r.start <= s);
  if (reqs.some((r) => r.nav)) {
    // The main frame's load state is that of the document current at s.
    const commits = mainEvents(rec, 'nav').filter((e) => e.phase === 'committed' && e.t >= a0 && e.t <= s);
    const current = commits.at(-1);
    const loads = mainEvents(rec, 'nav').filter((e) => e.phase === 'load');
    if (!current || loads.some((e) => e.loaderId === current.loaderId && e.t <= s)) return result({ end: s, saw: 'navigation request; document already loaded' });
    const load = loads.find((e) => e.t > s);
    if (load && load.t <= s + LOAD_TIMEOUT) return result({ end: load.t, saw: `navigation; load +${load.t - a1}` });
    if (s + LOAD_TIMEOUT > rec.end) return result({ end: null, saw: 'navigation; no load' });
    return result({ end: s + LOAD_TIMEOUT, capped: true, saw: 'navigation; load timed out' });
  }
  if (!reqs.length) return result({ end: s, saw: 'no requests' });
  const doneAt = (r: Req) => (FINISHED.includes(r.rtype) ? r.done ?? r.failed : r.response ?? r.failed ?? r.done);
  const last = Math.max(...reqs.map((r) => doneAt(r) ?? Infinity));
  const capped = last > s + REQUEST_TIMEOUT;
  const waited = Math.min(last, s + REQUEST_TIMEOUT);
  if (waited > rec.end) return result({ end: null, saw: `${reqs.length} requests, not done` });
  const end = settle(rec, Math.max(waited, s));
  return result({ end, capped, saw: `${reqs.length} requests${capped ? ', timed out' : ''}` });
}

async function live(tab: LiveTab, act: () => Promise<void>) {
  const { page } = tab;
  const settleNow = () => page.evaluate((ms) => new Promise((f) => setTimeout(f, ms)), SETTLE).catch(() => undefined);
  const reqs: Request[] = [];
  const onRequest = (r: Request) => reqs.push(r);
  let onDialog!: () => void;
  const dialog = new Promise<{ saw: string }>((r) => (onDialog = () => r({ saw: 'dialog' })));
  page.on('dialog', onDialog);
  page.on('request', onRequest);
  const run = async (): Promise<{ capped?: boolean; saw: string }> => {
    try {
      await act();
      await settleNow();
    } finally {
      page.off('request', onRequest);
    }
    if (reqs.some((r) => r.isNavigationRequest())) {
      const ok = await page.mainFrame().waitForLoadState('load', { timeout: LOAD_TIMEOUT }).then(() => true, () => false);
      return { capped: !ok, saw: ok ? 'navigation; loaded' : 'navigation; load timed out' };
    }
    const waits = reqs.map((r) => (FINISHED.includes(r.resourceType())
      ? r.response().then((res) => res?.finished()).catch(() => undefined)
      : r.response().catch(() => undefined)));
    const capped = await Promise.race([Promise.all(waits).then(() => false), sleep(REQUEST_TIMEOUT).then(() => true)]);
    if (reqs.length) await settleNow();
    return { capped, saw: reqs.length ? `${reqs.length} requests${capped ? ', timed out' : ''}` : 'no requests' };
  };
  try {
    return await Promise.race([run(), dialog]);
  } finally {
    page.off('dialog', onDialog);
  }
}

export const rule: Rule = { name: 'playwright-mcp', replay, live };
