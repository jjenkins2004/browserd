// Design 1, the wait browserd's next build is to have, as locked: replay only, with its numbers untuned. Watching
// starts at the action. A main-frame navigation is waited to DOMContentLoaded. Fetch, xhr, document, script and
// stylesheet requests started after the action are waited to finish, but not a repeat of a url already requested
// since the action (polling; a navigation's never is), and not past 5 s while one has no response. Then the page must
// go 50 ms without a counted change: a mutation, but not of an element that changed 3 times, each under 50 ms apart,
// while no counted request was open (churn, ignored from then on). Finite CSS animations and transitions are waited
// to their scheduled end; infinite ones are not. Frames from other sites count only when the action was in a frame. A
// dialog ends the wait, as the page is blocked until it is answered; a new tab or download is only reported. It gives
// up 10 s after the action.
//
// A request event says only whether it came from the main frame, so frames' requests count only when the action was
// in a frame; an animation's says nothing of its frame, so every frame's count.
import { MUT_ELS, mainEvents, requests, settled, type Ev, type Recording, type Req, type Rule, type Verdict }
  from '../recording.ts';

const COUNTED = ['fetch', 'xhr', 'document', 'script', 'stylesheet'];
const NO_RESPONSE = 5000;
const QUIET = 50;
const CHURN_COUNT = 3;
const CHURN_GAP = 50;
// A request's time is Chrome's own and a navigation event's is when Node heard it, so a navigation's document request
// can seem a few ms older than the navigation.
const SKEW = 5;
const CAP = 10000;

function replay(rec: Recording): Verdict {
  const a0 = rec.actionStart, a1 = rec.actionEnd, cap = a1 + CAP;
  const own = (e: Ev) => e.page !== 'popup';
  const watchedFrame = (frame?: string) => frame !== 'oopif' || !!rec.action.frame;
  const seen = new Set<string>();
  const reqs: Req[] = [];
  for (const r of requests(rec).filter((r) => r.page !== 'popup' && r.start >= a0)) {
    const repeat = seen.has(r.url) && !r.nav;
    seen.add(r.url);
    if (!repeat && COUNTED.includes(r.rtype) && (r.main || rec.action.frame)) reqs.push(r);
  }
  // A request holds the wait until it finishes, or until 5 s pass without a response.
  const responded = (r: Req) => r.response !== undefined && r.response < r.start + NO_RESPONSE;
  const openUntil = (r: Req) => Math.min(settled(r) ?? Infinity, responded(r) ? Infinity : r.start + NO_RESPONSE);

  // Each main-frame navigation from the action on, from when the page requested it (a form's submit can start
  // later), pending until DOMContentLoaded of the document it committed, or until it stopped without committing; one
  // whose document request has no response is given up with it.
  const navEvents = mainEvents(rec, 'nav');
  const begun = navEvents.filter((e) => e.t >= a0
    && (e.phase === 'started' || (e.phase === 'requested' && e.disposition === 'currentTab')));
  const navs = begun.map((start) => {
    const commit = navEvents.find((e) => e.phase === 'committed' && e.t >= start.t);
    const stop = navEvents.find((e) => e.phase === 'stopped' && e.t >= start.t);
    const dcl = commit && navEvents.find((e) => e.phase === 'dcl' && e.t >= commit.t);
    const doc = reqs.find((r) => r.nav && r.rtype === 'document' && r.start >= start.t - SKEW);
    let end = dcl ? dcl.t : stop && (!commit || stop.t < commit.t) ? stop.t : Infinity;
    if (doc && !responded(doc)) end = Math.min(end, doc.start + NO_RESPONSE);
    return { start: start.t, end };
  });

  // Changes: mutation batches in watched frames, each with the elements it touched.
  const muts = rec.events.filter((e) => e.type === 'mut' && own(e) && watchedFrame(e.frame) && e.t >= a0);
  const churnFrom = new Map<string, number>();
  const times = new Map<string, number[]>();
  for (const m of muts) {
    for (const el of m.els as string[]) {
      const ts = [...(times.get(el) ?? []), m.t].slice(-CHURN_COUNT);
      times.set(el, ts);
      const fast = ts.length === CHURN_COUNT && ts.every((t, i) => i === 0 || t - ts[i - 1] < CHURN_GAP);
      const quiet = !reqs.some((r) => ts.some((t) => r.start <= t && openUntil(r) > t));
      if (fast && quiet && !churnFrom.has(el)) churnFrom.set(el, m.t);
    }
  }
  // A batch counts unless every element it names is churn by then; one naming MUT_ELS, the most a batch names, may
  // have touched more, so it counts.
  const changes = muts.filter((m) => m.els.length >= MUT_ELS
    || !(m.els as string[]).every((el) => (churnFrom.get(el) ?? Infinity) <= m.t)).map((m) => m.t);

  const anims = rec.events.filter((e) => e.type === 'anim' && e.ev === 'cdp-start' && e.t >= a0 && own(e)
    && (e.kind === 'CSSTransition' || e.kind === 'CSSAnimation') && Number.isFinite(e.iterations)
    && typeof e.dur === 'number')
    .map((e) => ({ start: e.t, end: e.t + (e.delay ?? 0) + e.dur * e.iterations }));
  const dialog = rec.events.find((e) => e.type === 'dialog' && e.t >= a0);

  // The wait ends at the first t, from 50 ms after the action, whose last 50 ms held no counted change and nothing
  // the wait waits on: so the page gets 50 ms to react to each of them letting go.
  let t = a1 + QUIET;
  for (;;) {
    if (dialog && dialog.t <= Math.min(t, cap)) return { end: Math.max(a1, dialog.t), saw: 'dialog' };
    // Past the recording's end the rule's fate is unknown, unless it was still waiting at its cap.
    if (t > Math.min(cap, rec.end)) {
      return cap <= rec.end ? { end: cap, capped: true, saw: report(cap) } : { end: null, saw: report(rec.end) };
    }
    const from = t - QUIET;
    const held = [
      ...navs.filter((n) => n.start <= t && n.end > from).map((n) => n.end),
      ...reqs.filter((r) => r.start <= t && openUntil(r) > from).map(openUntil),
      ...anims.filter((a) => a.start <= t && a.end > from).map((a) => a.end),
      ...changes.filter((c) => c > from && c <= t),
    ];
    if (!held.length) return { end: t, saw: report(t) };
    t = Math.max(...held) + QUIET;
  }

  // What the wait's reply names at t: what it still waited on, what it gave up on, and what it only reports.
  function report(t: number) {
    const given = reqs.filter((r) => !responded(r) && r.start + NO_RESPONSE <= Math.min(t, settled(r) ?? Infinity))
      .length;
    const open = reqs.filter((r) => r.start <= t && openUntil(r) > t).length;
    const nav = navs.some((n) => n.start <= t && n.end > t);
    const noise = [...churnFrom.values()].filter((at) => at <= t).length;
    const tab = rec.events.some((e) => e.type === 'popup' && e.t >= a0 && e.t <= t);
    const download = rec.events.some((e) => e.type === 'download' && e.phase === 'begin' && e.t >= a0 && e.t <= t);
    return [nav && 'navigation pending', open && `${open} requests open`, given && `${given} requests given up`,
      noise && `${noise} churning elements`, tab && 'new tab', download && 'download']
      .filter(Boolean).join(', ') || 'quiet';
  }
}

export const rule: Rule = { name: 'design1', replay };
