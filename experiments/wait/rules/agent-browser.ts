// agent-browser's wait (vercel-labs/agent-browser), modelled from a summary of its source, not the code itself: if
// the action started requests that can change the page (fetches, XHRs, scripts, documents; not images, fonts, CSS,
// media or analytics pings), wait for them to finish, then 100 ms, at most 1.5 s in all; if it started none, end at
// once.
import { requests, settled, sleep, type LiveTab, type Recording, type Req, type Rule, type Verdict } from '../recording.ts';
import type { Request } from 'playwright-core';

const AFTER = 100;
const CAP = 1500;
const CHANGING = ['fetch', 'xhr', 'script', 'document'];
const ANALYTICS = /google-analytics|googletagmanager|doubleclick|\/collect\b|\/beacon|segment\.io|hotjar|analytics/i;

const changing = (rtype: string, url: string) => CHANGING.includes(rtype) && !ANALYTICS.test(url);

function replay(rec: Recording): Verdict {
  const a0 = rec.actionStart, a1 = rec.actionEnd;
  const reqs = requests(rec).filter((r: Req) => r.page !== 'popup' && r.start >= a0 && r.start <= a1 && changing(r.rtype, r.url));
  if (!reqs.length) return { end: a1, saw: 'no requests' };
  const last = Math.max(...reqs.map((r) => settled(r) ?? Infinity));
  if (last + AFTER > a1 + CAP) return a1 + CAP > rec.end ? { end: null, saw: 'requests open' } : { end: a1 + CAP, capped: true, saw: `${reqs.length} requests, capped` };
  return { end: Math.max(a1, last + AFTER), saw: `${reqs.length} requests done +${last - a1}` };
}

async function live(tab: LiveTab, act: () => Promise<void>) {
  const { page } = tab;
  const open = new Set<Request>();
  let count = 0;
  const onRequest = (r: Request) => { if (changing(r.resourceType(), r.url())) { open.add(r); count++; } };
  const onEnd = (r: Request) => open.delete(r);
  page.on('request', onRequest);
  page.on('requestfinished', onEnd);
  page.on('requestfailed', onEnd);
  try {
    await act();
    page.off('request', onRequest);
    if (!count) return { saw: 'no requests' };
    const capAt = Date.now() + CAP;
    while (open.size && Date.now() < capAt) await sleep(10);
    if (open.size) return { capped: true, saw: `${count} requests, capped` };
    await sleep(Math.min(AFTER, capAt - Date.now()));
    return { saw: `${count} requests done` };
  } finally {
    page.off('request', onRequest);
    page.off('requestfinished', onEnd);
    page.off('requestfailed', onEnd);
  }
}

export const rule: Rule = { name: 'agent-browser', replay, live };
