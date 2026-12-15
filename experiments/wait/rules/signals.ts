// A rule from the page's own signals: wait until no request started since the action is open (ignoring websockets,
// event streams, media and pings, and any request open 5 s, as a long poll would be), then for the page to report an
// idle period (requestIdleCallback) and one animation frame after it. It gives up 10 s after the action.
import { hiddenAt, mainEvents, requests, settled, sleep, type LiveTab, type Recording, type Req, type Rule, type Verdict } from '../recording.ts';
import type { Request } from 'playwright-core';

const LONG_OPEN = 5000;
const CAP = 10000;
const IGNORED = ['websocket', 'eventsource', 'media', 'ping'];

function replay(rec: Recording): Verdict {
  const a0 = rec.actionStart, a1 = rec.actionEnd;
  const reqs = requests(rec).filter((r: Req) => r.page !== 'popup' && r.start >= a0 && !IGNORED.includes(r.rtype));
  // Step to each moment an open request ends, until none is open.
  let t = a1;
  for (;;) {
    const open = reqs.filter((r) => r.start <= t && (settled(r) ?? Infinity) > t && r.start + LONG_OPEN > t);
    if (!open.length) break;
    t = Math.min(...open.map((r) => Math.min(settled(r) ?? Infinity, r.start + LONG_OPEN)));
  }
  const idle = mainEvents(rec, 'idle').find((e) => e.t > t);
  const frame = idle && mainEvents(rec, 'frame').find((e) => e.t > idle.t);
  if (frame && frame.t <= a1 + CAP) return { end: frame.t, saw: `requests done +${t - a1}, idle, frame` };
  // A hidden tab draws no frames at all, so the rule will sit until its cap.
  if (idle && hiddenAt(rec, idle.t)) return { end: a1 + CAP, capped: true, saw: `requests done +${t - a1}, idle; no frame in a hidden tab` };
  if (a1 + CAP > rec.end) return { end: null, saw: `requests done +${t - a1}; ${idle ? 'no frame' : 'no idle'}` };
  return { end: a1 + CAP, capped: true, saw: `requests done +${t - a1}; ${idle ? 'no frame' : 'no idle'} in 10 s` };
}

async function live(tab: LiveTab, act: () => Promise<void>) {
  const { page, cdp, mainFrameId } = tab;
  const started = new Map<Request, number>();
  const ended = new Set<Request>();
  const onRequest = (r: Request) => { if (!IGNORED.includes(r.resourceType())) started.set(r, Date.now()); };
  const onEnd = (r: Request) => ended.add(r);
  page.on('request', onRequest);
  page.on('requestfinished', onEnd);
  page.on('requestfailed', onEnd);
  try {
    await act();
    const capAt = Date.now() + CAP;
    const open = () => [...started].filter(([r, t]) => !ended.has(r) && Date.now() - t < LONG_OPEN);
    while (open().length && Date.now() < capAt) await sleep(10);
    const { executionContextId } = await cdp.send('Page.createIsolatedWorld', { frameId: mainFrameId, worldName: 'signals-rule' });
    const signalled = cdp.send('Runtime.evaluate', {
      contextId: executionContextId, awaitPromise: true,
      expression: 'new Promise((r) => requestIdleCallback(() => requestAnimationFrame(() => r(1))))',
    }).then(() => true, () => true);
    const ok = await Promise.race([signalled, sleep(Math.max(0, capAt - Date.now())).then(() => false)]);
    return ok ? { saw: 'requests done, idle, frame' } : { capped: true, saw: 'no idle and frame in 10 s' };
  } finally {
    page.off('request', onRequest);
    page.off('requestfinished', onEnd);
    page.off('requestfailed', onEnd);
  }
}

export const rule: Rule = { name: 'signals', replay, live };
