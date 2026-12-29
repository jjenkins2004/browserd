// What a browserd agent waited before design1: chrome-devtools-mcp's wait (./cdp-mcp-only.ts), then a wait step with
// still 2000 (_still in browser/steps/checked.py at 9227162): take_snapshot, sleep 0.4 s, again, until a snapshot has
// matched the one before it for 2000 ms; it gives up after 30 s, past any recording here.
import { liveCdpMcp, replayCdpMcp } from './cdp-mcp-only.ts';
import { median, sleep, type LiveTab, type Recording, type Rule, type Verdict } from '../recording.ts';

const STILL = 2000;
const POLL = 400;
const TIMEOUT = 30000;

function replay(rec: Recording): Verdict {
  const first = replayCdpMcp(rec);
  if (first.end === null) return { end: null, saw: first.saw };
  const e0 = first.end;
  const snaps = rec.events.filter((e) => e.type === 'snap');
  const changes = rec.events.filter((e) => e.type === 'mut' || e.type === 'field' || (e.type === 'nav' && e.phase === 'committed'));
  // A snapshot takes as long as the recorder's took; it reads the page as it was when it began. The recorder's
  // snapshots come every ~100 ms, so when the page changed after the last of them, the next one shows the change.
  const took = Math.round(median(snaps.map((s) => s.took))) || 20;
  const stateAt = (t: number) => {
    const i = snaps.findLastIndex((s) => s.t <= t);
    const moved = changes.some((c) => c.t > (snaps[i]?.t ?? -Infinity) && c.t <= t);
    return moved ? snaps[i + 1]?.hash ?? `changed at ${t}` : snaps[i]?.hash;
  };
  // A snapshot taken while a navigation is pending blocks until the navigation commits, then reads the new page. The
  // recorder's own snapshot that was running then shows both: it took far longer than the rest.
  const blockedAt = (t: number) => snaps.find((s) => s.t <= t && t < s.t + s.took && s.took > took + 100);
  let last: string | undefined, changed = 0;
  for (let began = e0; began <= e0 + TIMEOUT;) {
    const blocked = blockedAt(began);
    const done = blocked ? blocked.t + blocked.took : began + took;
    if (done > rec.end) break;
    const state = blocked ? blocked.hash : stateAt(began);
    if (state !== last) { last = state; changed = done - e0; }
    else if (done - e0 - changed >= STILL) return { end: done, saw: `${first.saw}; still after +${done - rec.actionEnd}` };
    began = done + POLL;
  }
  return { end: null, saw: `${first.saw}; never still` };
}

async function live(tab: LiveTab, act: () => Promise<void>) {
  const first = await liveCdpMcp(tab, act);
  const e0 = Date.now();
  let last: string | undefined, changed = 0;
  while (!tab.signal.aborted) {
    const text = await tab.snapshot().catch(() => undefined);
    const took = Date.now() - e0;
    if (text !== last) { last = text; changed = took; }
    else if (took - changed >= STILL) return { saw: `${first.saw}; still` };
    if (took > TIMEOUT) return { capped: true, saw: `${first.saw}; never still` };
    await sleep(POLL);
  }
  return { capped: true, saw: `${first.saw}; stopped` };
}

export const rule: Rule = { name: 'today', replay, live };
