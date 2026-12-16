// The bench's command line.
//   node run.ts live [--rule today] [--cases c06,c11] [--tabs fg,bg] [--jobs 6] [--tol 100] [--check] [--out DIR]
//       every local case and variation in a foreground and a background tab, with --rule running for real; saves
//       the recordings, then scores the live rule and every rule's replay of them
//   node run.ts replay [--dir DIR] [--rule NAME] [--tol 100] [--check]
//       scores every rule (or --rule) against saved recordings, with no browser; DIR defaults to the latest live run
//   node run.ts real [--rule today] [--cases amtrak-from,github-issues] [--repeat 3] [--tabs bg] [--check] [--out DIR]
//       the real-site cases (real.ts), each run --repeat times, 3 at a time
//   node run.ts bgcheck
//       proves a background tab is hidden and measures its timers and frames beside a foreground tab
// --check exits 1 if the chosen rule (the live rule, or replay's --rule) ended any run early or hung; on real sites,
// if the live rule ended before the expected result showed or hit its cap.
import { mkdirSync, readdirSync, readFileSync, writeFileSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { Chrome, type TabMode } from './browser.ts';
import { CASES, type Variation } from './cases.ts';
import { Recorder, snapshotText } from './recorder.ts';
import { act, prepare } from './actions.ts';
import { RULES } from './rules/index.ts';
import { classify, lines, summary, wrong, type Row } from './score.ts';
import { start as startSite, type Origins, type Site } from './server.ts';
import { sleep, type Action, type AreaRead, type Ev, type LiveTab, type Recording, type Rule, type Verdict } from './recording.ts';
import { LATE_WATCH, REAL, areaReader, liveOutcome, realReport, type RealCase } from './real.ts';

export const DATA = process.env.BROWSERD_BENCH_DATA
  ? join(process.env.BROWSERD_BENCH_DATA, 'wait')
  : resolve(import.meta.dirname, '../../../browserd-bench/wait');

// A recording runs at least AFTER_GT ms past the ground truth, and on until every rule's replay has ended (or has
// said it will end at its cap), but no further than LATEST ms past it: a rule still waiting then counts as hung.
// With no ground truth by HARD ms after the action it stops, the effect never having finished: the slowest case
// (a 10 s upload's server work, then polls throttled in a background tab) finishes by about 13 s.
const AFTER_GT = 2000;
const LATEST = 6000;
const HARD = 14000;
const REAL_HARD = 30000;

const { values: opts, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    rule: { type: 'string' }, cases: { type: 'string' }, tabs: { type: 'string' },
    jobs: { type: 'string', default: '6' }, tol: { type: 'string', default: '100' }, check: { type: 'boolean' },
    out: { type: 'string' }, dir: { type: 'string' }, repeat: { type: 'string', default: '3' }, port: { type: 'string', default: '4470' },
  },
});
const mode = positionals[0];
const tol = Number(opts.tol);

function ruleNamed(name: string): Rule {
  const rule = RULES.find((r) => r.name === name);
  if (!rule) throw new Error(`no rule ${name}; the rules are ${RULES.map((r) => r.name).join(', ')}`);
  return rule;
}

/** The ground truth of a run so far: when its effect finished, and how that is known. */
function groundTruth(v: Pick<Variation, 'mark' | 'gt'>, a0: number, a1: number, mark: number | null,
  server: Record<string, unknown>, events: Ev[]): { gt: number | null; source: string } {
  if (v.gt === 'download') {
    const t = server.download;
    return typeof t === 'number' ? { gt: Math.max(a1, t), source: 'the server sent the download' } : { gt: null, source: 'no download' };
  }
  if (v.gt === 'errorpage') {
    const load = events.find((e) => e.type === 'nav' && e.frame === 'main' && !e.page && e.phase === 'load' && e.t >= a0);
    return load ? { gt: Math.max(a1, load.t), source: "Chrome's error page loaded" } : { gt: null, source: 'no error page' };
  }
  if (v.mark === false) return { gt: a1, source: 'the action itself (it changes nothing)' };
  if (mark !== null && mark >= a0) return { gt: Math.max(a1, mark), source: 'page mark' };
  return { gt: null, source: 'no mark' };
}

type RunSpec = {
  id: string; case: string; variation: string; tab: TabMode;
  /** The page to set up and the action, given the run's job slot's origins (none for a real site). */
  make: (o: Origins | null) => { url: string; action: Action };
  truth: Pick<Variation, 'mark' | 'gt'>;
  /** For a real-site run: the action's area and its expected result. */
  real?: Pick<RealCase, 'area' | 'ok' | 'setup'>;
  settleMs?: number;
};

/**
 * One run: set the page up, record, act with the live rule wrapped round the action, and record on until the
 * ground truth is in and every rule's replay has ended (or the caps), then close everything the run opened.
 */
async function runOne(chrome: Chrome, site: Site | null, slot: number, spec: RunSpec, live: Rule): Promise<Recording> {
  const { url, action } = spec.make(site ? site.slots[slot] : null);
  const { page, close } = await chrome.open(spec.tab);
  const rec = new Recorder(page, chrome);
  const liveCdp = await page.context().newCDPSession(page);
  const abort = new AbortController();
  try {
    await rec.attach();
    await page.goto(url, { waitUntil: 'load', timeout: 30000 });
    if (site) {
      for (const began = Date.now(); !(await page.evaluate(() => (window as any).__waitReady === true).catch(() => false));) {
        if (Date.now() - began > 10000) throw new Error('the page never said it was ready');
        await sleep(50);
      }
    }
    await spec.real?.setup?.(page, (a) => act(page, rec.cdp, a));
    await rec.attachFrames();
    await prepare(page, action);
    const visibility = await page.evaluate(() => document.visibilityState);
    if ((spec.tab === 'bg') !== (visibility === 'hidden')) throw new Error(`a ${spec.tab} tab is ${visibility}`);
    void rec.pollSnapshots();
    await sleep(spec.settleMs ?? 200); // the setup's own requests and renders end before the action
    await liveCdp.send('Page.enable');
    await liveCdp.send('Page.setLifecycleEventsEnabled', { enabled: true });
    const tab: LiveTab = {
      page, cdp: liveCdp, mainFrameId: rec.mainFrameId, signal: abort.signal, goto: action.kind === 'goto',
      snapshot: () => snapshotText(liveCdp, rec.oopifs),
    };
    let a0 = 0, a1 = 0;
    const doAct = async () => {
      a0 = Date.now();
      await act(page, rec.cdp, action);
      a1 = Date.now();
    };
    let liveResult: Verdict | null = null;
    let liveError = '';
    // A real site has no mark. Its action's area is read every 100 ms from the action's end on, and the moment the
    // live rule ends: when the expected result first shows stands in for the ground truth.
    const area: AreaRead[] = [];
    let atEnd: AreaRead | null = null;
    const reader = spec.real ? await areaReader(page, spec.real, rec.events) : null;
    void live.live!(tab, doAct).then(async (v) => {
      liveResult = { ...v, end: Date.now() };
      if (reader) atEnd = await reader.read();
    }, (e) => { liveError = String(e); });
    let mark: number | null = null;
    for (;;) {
      await sleep(100);
      const now = Date.now();
      if (!a1) {
        if (liveError) throw new Error(liveError);
        if (a0 && now - a0 > 20000) throw new Error('the action never finished');
        continue;
      }
      if (reader) {
        area.push(await reader.read());
        // A real-site run watches LATE_WATCH ms past the live rule's end, for late changes to the area.
        const liveEnd = liveResult?.end ?? (liveError ? a1 : null);
        if ((liveEnd !== null && now >= liveEnd + LATE_WATCH) || now - a1 >= REAL_HARD) break;
        continue;
      }
      mark = await rec.readMark();
      const { gt } = groundTruth(spec.truth, a0, a1, mark, site?.marks(spec.id) ?? {}, rec.events);
      const partial = { ...partialRec(spec, url, action, a0, a1, now), events: rec.events.slice() };
      const ended = RULES.every((r) => { const v = r.replay(partial); return v.end !== null && (v.capped || v.end <= now - 300); })
        && (liveResult !== null || liveError !== '');
      if (gt === null && now - a1 >= HARD) break;
      const past = now - Math.max(a1, gt ?? 0);
      if (gt !== null && past >= AFTER_GT && (ended || past >= LATEST)) break;
    }
    abort.abort();
    rec.stop();
    const end = Date.now();
    const firstOk = area.find((r) => r.ok)?.t ?? null;
    const { gt, source } = spec.real
      ? { gt: firstOk && Math.max(a1, firstOk), source: 'the expected result first seen (read every 100 ms)' }
      : groundTruth(spec.truth, a0, a1, mark, site?.marks(spec.id) ?? {}, rec.events);
    const recording: Recording = { ...partialRec(spec, url, action, a0, a1, end), gt, gtSource: source, events: rec.events };
    if (spec.real) recording.real = { area: spec.real.area, before: reader!.before?.slice(0, 200) ?? null, atEnd, reads: area };
    const r = liveResult as typeof liveResult;
    recording.live = r ? { rule: live.name, ...r, end: r.end === null ? null : Math.max(r.end, a1) }
      : { rule: live.name, end: null, capped: true, saw: liveError || 'still waiting when the recording stopped' };
    if (site) Object.assign(recording, { server: site.marks(spec.id), oopifs: rec.oopifs.length, visibility });
    return recording;
  } finally {
    abort.abort();
    rec.stop();
    await liveCdp.detach().catch(() => undefined);
    for (const p of rec.popups) await p.close().catch(() => undefined);
    await close();
  }
}

function partialRec(spec: RunSpec, url: string, action: Action, a0: number, a1: number, end: number): Recording {
  return { id: spec.id, case: spec.case, variation: spec.variation, tab: spec.tab, url, action,
    actionStart: a0, actionEnd: a1, gt: null, gtSource: '', end, events: [] };
}

/** Runs fn over items, jobs at a time; slot says which of the jobs runs an item. */
async function pool<T, R>(items: T[], jobs: number, fn: (item: T, slot: number) => Promise<R>): Promise<R[]> {
  const out: R[] = new Array(items.length);
  let next = 0;
  await Promise.all(Array.from({ length: Math.min(jobs, items.length) }, async (_, slot) => {
    while (next < items.length) {
      const i = next++;
      out[i] = await fn(items[i], slot);
    }
  }));
  return out;
}

function localSpecs(): RunSpec[] {
  const want = opts.cases?.split(',');
  const tabs = (opts.tabs ?? 'fg,bg').split(',') as TabMode[];
  const specs: RunSpec[] = [];
  for (const c of CASES) {
    if (want && !want.includes(c.id)) continue;
    for (const v of c.variations) {
      for (const tab of tabs) {
        const id = `${c.id}-${v.name}-${tab}`;
        const make = (o: Origins | null) => {
          const fill = (s: string) => s.replaceAll('{a}', o!.a).replaceAll('{b}', o!.b).replaceAll('{refused}', o!.refused).replaceAll('{run}', id);
          const q = new URLSearchParams(Object.entries({ ...v.q, run: id }).map(([k, x]) => [k, fill(String(x))]));
          return { url: `${o!.a}/pages/${v.page}?${q}`, action: { ...v.action, url: v.action.url && fill(v.action.url) } };
        };
        specs.push({ id, case: c.id, variation: v.name, tab, make, truth: { mark: v.mark, gt: v.gt } });
      }
    }
  }
  return specs;
}

/**
 * Scores rules against recordings, prints and saves the reports (with the live rule's own lines and its agreement
 * with its replay when the recordings have them). check: 'live' checks the live rule, a rule's name its replay.
 */
function report(recs: Recording[], dir: string, rules: Rule[], check?: string): boolean {
  const rows: Row[] = [];
  for (const rec of recs) for (const rule of rules) rows.push(classify(rec, rule.name, rule.replay(rec), tol));
  const names = rules.map((r) => r.name);
  const parts = [lines(rows, names), summary(rows, names, tol), wrong(rows, names)];
  const liveRows = recs.filter((r) => r.live).map((r) => classify(r, r.live!.rule + ' (live)', r.live!, tol));
  if (liveRows.length) {
    const name = liveRows[0].rule;
    parts.unshift(lines(liveRows, [name]), summary(liveRows, [name], tol), agreement(recs), '');
  }
  const text = parts.join('\n');
  console.log(text);
  writeFileSync(join(dir, 'results.txt'), text + '\n');
  writeFileSync(join(dir, 'results.json'), JSON.stringify(rows.map((r) => ({ id: r.rec.id, rule: r.rule, outcome: r.outcome, over: r.over, saw: r.verdict.saw }))));
  if (!check) return true;
  const mine = check === 'live' ? liveRows : rows.filter((r) => r.rule === check);
  const bad = mine.filter((r) => r.outcome === 'early' || r.outcome === 'hung');
  for (const r of bad) console.log(`check: ${r.rec.id} ${r.outcome} (${r.verdict.saw})`);
  return bad.length === 0;
}

/**
 * How far the live rule's end and its own replay's end are apart, the test of the replay's model of it. A rule that
 * polls (today's still, every 400 ms) can differ by one poll: which poll first sees a change depends on where its
 * polls fall, and the replay's fall elsewhere.
 */
function agreement(recs: Recording[]): string {
  const diffs: string[] = [];
  let close = 0, onePoll = 0;
  for (const rec of recs) {
    const rule = ruleNamed(rec.live!.rule);
    const v = rule.replay(rec);
    const a = rec.live!.capped ? null : rec.live!.end, b = v.capped || v.end === null || v.end > rec.end ? null : v.end;
    const gap = a === null && b === null ? 0 : a === null || b === null ? Infinity : Math.abs(a - b);
    if (gap <= 150) close++;
    if (gap <= 450) onePoll++;
    if (gap > 150) diffs.push(`  ${rec.id}: live ${a === null ? 'hung' : '+' + (a - rec.actionEnd)}, replay ${b === null ? 'hung' : '+' + (b - rec.actionEnd)}`);
  }
  return [`\n== live against replay of ${recs[0]?.live?.rule}: of ${recs.length}, ${close} within 150 ms, ${onePoll} within 450 ms`, ...diffs].join('\n');
}

/** Runs fn with a fresh Chrome and closes it after; with dir, a run's folder, first writes Chrome's version there. */
async function withChrome<T>(fn: (chrome: Chrome) => Promise<T>, dir?: string): Promise<T> {
  const chrome = await Chrome.start();
  const stop = () => { void chrome.close().then(() => process.exit(130)); };
  process.once('SIGINT', stop);
  process.once('SIGTERM', stop);
  try {
    if (dir) writeFileSync(join(dir, 'chrome.txt'), chrome.browser.version() + '\n');
    return await fn(chrome);
  } finally {
    await chrome.close();
    process.off('SIGINT', stop);
    process.off('SIGTERM', stop);
  }
}

function outDir(kind: string): string {
  const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
  const dir = opts.out ?? join(DATA, `${stamp}-${kind}`);
  mkdirSync(join(dir, 'recordings'), { recursive: true });
  return dir;
}

async function live() {
  const rule = ruleNamed(opts.rule ?? 'today');
  if (!rule.live) throw new Error(`${rule.name} has no live form`);
  const site = await startSite(Number(opts.port), Number(opts.jobs));
  const dir = outDir(`live-${rule.name}`);
  const began = Date.now();
  try {
    const specs = localSpecs();
    console.error(`${specs.length} runs, ${opts.jobs} at a time, live rule ${rule.name}, into ${dir}`);
    const recs = await withChrome((chrome) => pool(specs, Number(opts.jobs), async (spec, slot) => {
      const rec = await runOne(chrome, site, slot, spec, rule).catch((e) => { console.error(`${spec.id}: ${e.message}`); return null; });
      if (rec) writeFileSync(join(dir, 'recordings', `${rec.id}.json`), JSON.stringify(rec));
      return rec;
    }), dir);
    console.error(`recorded ${recs.filter(Boolean).length} runs in ${((Date.now() - began) / 1000).toFixed(1)} s`);
    const ok = report(recs.filter((r): r is Recording => r !== null), dir, RULES, opts.check ? 'live' : undefined);
    if (!ok) process.exitCode = 1;
  } finally {
    await site.close();
  }
}

function replay() {
  const began = performance.now();
  const dir = opts.dir ?? join(DATA, readdirSync(DATA).filter((d) => /^[\dT-]{19}-live-/.test(d) && existsSync(join(DATA, d, 'recordings'))).sort().at(-1)!);
  const recs: Recording[] = readdirSync(join(dir, 'recordings')).filter((f) => f.endsWith('.json')).sort()
    .map((f) => JSON.parse(readFileSync(join(dir, 'recordings', f), 'utf8')));
  const rules = opts.rule ? [ruleNamed(opts.rule)] : RULES;
  const ok = report(recs, dir, rules, opts.rule && opts.check ? opts.rule : undefined);
  console.error(`replayed ${recs.length} recordings with ${rules.length} rules in ${Math.round(performance.now() - began)} ms (${dir})`);
  if (!ok) process.exitCode = 1;
}

async function real() {
  const rule = ruleNamed(opts.rule ?? 'today');
  if (!rule.live) throw new Error(`${rule.name} has no live form`);
  const dir = outDir(`real-${rule.name}`);
  const want = opts.cases?.split(',');
  const tabs = (opts.tabs ?? 'bg').split(',') as TabMode[];
  const specs: RunSpec[] = [];
  for (const c of REAL) {
    if (want && !want.includes(c.id)) continue;
    for (const tab of tabs) for (let i = 1; i <= Number(opts.repeat); i++) {
      specs.push({ id: `${c.id}-${tab}-r${i}`, case: c.id, variation: `r${i}`, tab, make: () => ({ url: c.url, action: c.action }),
        truth: {}, real: c, settleMs: 2000 });
    }
  }
  const recs = await withChrome((chrome) => pool(specs, Math.min(Number(opts.jobs), 3), async (spec, slot) => {
    const rec = await runOne(chrome, null, slot, spec, rule).catch((e) => { console.error(`${spec.id}: ${e.message}`); return null; });
    if (rec) writeFileSync(join(dir, 'recordings', `${rec.id}.json`), JSON.stringify(rec));
    return rec;
  }), dir);
  const done = recs.filter((r): r is Recording => r !== null);
  const text = realReport(done, RULES, Number(opts.tol));
  console.log(text);
  writeFileSync(join(dir, 'results.txt'), text + '\n');
  if (opts.check && done.some((r) => liveOutcome(r) === 'EARLY' || liveOutcome(r) === 'HUNG')) process.exitCode = 1;
}

async function bgcheck() {
  await withChrome(async (chrome) => {
    const fg = await chrome.open('fg');
    const bg = await chrome.open('bg');
    const page = 'data:text/html,<p>probe</p>';
    await Promise.all([fg.page.goto(page), bg.page.goto(page)]);
    // Other runs' windows open and close around a background tab; it must stay hidden through that.
    const churn = (async () => {
      for (let i = 0; i < 5; i++) {
        const other = await chrome.open('fg');
        await sleep(300);
        await other.close();
      }
    })();
    const measure = () => new Promise((resolve) => {
      const T = 5000, t0 = performance.now(), wakes: number[] = [];
      let chain = 0, interval = 0, raf = 0, ric = 0;
      const vis = new Set([document.visibilityState]);
      document.addEventListener('visibilitychange', () => vis.add(document.visibilityState));
      (function step() { chain++; wakes.push(Math.round(performance.now() - t0)); if (performance.now() - t0 < T) setTimeout(step, 10); })();
      const id = setInterval(() => interval++, 100);
      (function f() { raf++; if (performance.now() - t0 < T) requestAnimationFrame(f); })();
      (function g() { ric++; if (performance.now() - t0 < T) requestIdleCallback(g); })();
      setTimeout(() => {
        clearInterval(id);
        resolve({ visibility: [...vis].join('>'), hasFocus: document.hasFocus(), 'setTimeout(10) chain /s': (chain / T * 1000).toFixed(1),
          'first wake-ups ms': wakes.slice(0, 6).join(' '), 'setInterval(100) /s': (interval / T * 1000).toFixed(1),
          'rAF /s': (raf / T * 1000).toFixed(1), 'rIC /s': (ric / T * 1000).toFixed(1), 'setTimeout(5000) fired at ms': Math.round(performance.now() - t0) });
      }, T);
    });
    const [f, b] = await Promise.all([fg.page.evaluate(measure), bg.page.evaluate(measure)]);
    await churn;
    console.table({ foreground: f, background: b });
    await fg.close();
    await bg.close();
  });
}

const modes: Record<string, () => unknown> = { live, replay, real, bgcheck };
if (!modes[mode]) {
  console.error('usage: node run.ts live|replay|real|bgcheck [options]; the head of run.ts lists them');
  process.exit(2);
}
await modes[mode]();
