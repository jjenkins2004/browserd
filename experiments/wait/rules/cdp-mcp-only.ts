// chrome-devtools-mcp's wait after each action (1.9.0, build/src/utils/WaitForHelper.js, waitForEventsAfterAction):
// listen from before the action for the main frame to start a navigation; give it 100 ms after the action to
// start; if it did, wait for the new document's load (3 s; navigate_page's goto waits up to 10 s itself); a
// dialog ends the wait there; then wait for document.body to have no mutation (childList, subtree, attributes,
// not text) for 100 ms, by a setTimeout in the page, for at most 3 s.
import { commitAfter, mainEvents, pageTimer, sleep, type LiveTab, type Recording, type Rule, type Verdict } from '../recording.ts';

const EXPECT_NAV = 100;
const NAV_TIMEOUT = 3000;
const GOTO_TIMEOUT = 10000;
const STABLE_FOR = 100;
const STABLE_TIMEOUT = 3000;
const SAME_DOC = ['sameDocument', 'historySameDocument'];
// ms from the wait's start until its observer and timer are in the page: the evaluate's round trip.
const INSTALL = 5;

export function replayCdpMcp(rec: Recording): Verdict {
  const a0 = rec.actionStart, a1 = rec.actionEnd;
  const nav = mainEvents(rec, 'nav').filter((e) => e.t >= a0);
  const loads = nav.filter((e) => e.phase === 'load');
  // waitForNavigation's own end: the load of a document committed after the action began.
  const committed = new Set(nav.filter((e) => e.phase === 'committed').map((e) => e.loaderId));
  const load = loads.find((e) => committed.has(e.loaderId));
  const startsNav = (e: any) => (e.phase === 'started' && !SAME_DOC.includes(e.navigationType)) || e.phase === 'requested';
  const started = nav.find((e) => e.t <= a1 + EXPECT_NAV && (startsNav(e) || e === load));
  const saw: string[] = [];
  let t = started ? Math.max(a1, started.t) : a1 + EXPECT_NAV;
  if (started) {
    const cap = a0 + (rec.action.kind === 'goto' ? GOTO_TIMEOUT : NAV_TIMEOUT);
    if (load && load.t <= cap) saw.push(`load +${load.t - a1}`);
    else saw.push('load timed out');
    t = Math.max(t, Math.min(load?.t ?? Infinity, cap));
    if (t > rec.end) return { end: null, saw: saw.join(', ') };
  }
  if (rec.events.some((e) => e.type === 'dialog' && e.t >= a0 && e.t <= t)) return { end: t, saw: [...saw, 'dialog'].join(', ') };
  // The stable-DOM wait, in whichever document is current at t; a new document committing ends it (the evaluate
  // fails, and the error is swallowed).
  const commit = commitAfter(rec, t);
  const cap = t + STABLE_TIMEOUT;
  let deadline = pageTimer(rec, t + INSTALL, STABLE_FOR);
  for (const m of mainEvents(rec, 'mut')) {
    if (m.t <= t + INSTALL || !m.body) continue;
    if (deadline === null || m.t >= deadline) break;
    deadline = pageTimer(rec, m.t, STABLE_FOR);
  }
  const end = Math.min(deadline ?? Infinity, commit?.t ?? Infinity, cap);
  if (end === Infinity || end > rec.end) return { end: null, saw: [...saw, 'dom never quiet'].join(', ') };
  if (end === commit?.t) saw.push('a new document ended the dom wait');
  else if (end === cap) saw.push('dom wait timed out');
  else saw.push(`dom quiet +${end - a1}`);
  return { end, capped: end === cap, saw: saw.join(', ') };
}

/** The live form: the same steps against the page. */
export async function liveCdpMcp(tab: LiveTab, act: () => Promise<void>): Promise<Omit<Verdict, 'end'>> {
  const { cdp, page, mainFrameId } = tab;
  const saw: string[] = [];
  let navStarted = false, dialog = false, newLoader = '';
  let onStart!: () => void, onLoad!: () => void;
  const started = new Promise<void>((r) => (onStart = r));
  const loaded = new Promise<void>((r) => (onLoad = r));
  const begin = () => { navStarted = true; onStart(); };
  const startedNavigating = (e: any) => { if (e.frameId === mainFrameId && !SAME_DOC.includes(e.navigationType)) begin(); };
  const requested = (e: any) => { if (e.frameId === mainFrameId) begin(); };
  const navigated = (e: any) => { if (e.frame.id === mainFrameId) newLoader = e.frame.loaderId; };
  const lifecycle = (e: any) => { if (e.frameId === mainFrameId && e.name === 'load' && e.loaderId === newLoader) { begin(); onLoad(); } };
  const opened = () => { dialog = true; };
  cdp.on('Page.frameStartedNavigating', startedNavigating);
  cdp.on('Page.frameRequestedNavigation', requested);
  cdp.on('Page.frameNavigated', navigated);
  cdp.on('Page.lifecycleEvent', lifecycle);
  page.on('dialog', opened);
  const t0 = Date.now();
  try {
    await act();
    await Promise.race([started, sleep(EXPECT_NAV)]);
    if (navStarted) {
      const left = t0 + (tab.goto ? GOTO_TIMEOUT : NAV_TIMEOUT) - Date.now();
      saw.push(await Promise.race([loaded.then(() => 'load'), sleep(left).then(() => 'load timed out')]));
    }
    if (dialog) return { saw: [...saw, 'dialog'].join(', ') };
    const quiet = await Promise.race([
      page.evaluate((ms) => new Promise<void>((resolve) => {
        let id: any;
        const observer = new MutationObserver(callback);
        function callback() {
          clearTimeout(id);
          id = setTimeout(() => { observer.disconnect(); resolve(); }, ms);
        }
        callback();
        observer.observe(document.body, { childList: true, subtree: true, attributes: true });
      }), STABLE_FOR).then(() => 'dom quiet', () => 'a new document ended the dom wait'),
      sleep(STABLE_TIMEOUT).then(() => 'dom wait timed out'),
    ]);
    return { capped: quiet === 'dom wait timed out', saw: [...saw, quiet].join(', ') };
  } finally {
    cdp.off('Page.frameStartedNavigating', startedNavigating);
    cdp.off('Page.frameRequestedNavigation', requested);
    cdp.off('Page.frameNavigated', navigated);
    cdp.off('Page.lifecycleEvent', lifecycle);
    page.off('dialog', opened);
  }
}

export const rule: Rule = { name: 'cdp-mcp-only', replay: replayCdpMcp, live: liveCdpMcp };
