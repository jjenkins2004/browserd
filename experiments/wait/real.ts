// Real-site cases and their report. A real site sets no mark, so each case names the area its action changes and
// what that area shows once the action has worked; the runner reads the area every 100 ms from the action's end on,
// and the moment the live rule ends.
import { createHash } from 'node:crypto';
import type { Page } from 'playwright-core';
import { median, sleep, type Action, type AreaRead, type Ev, type Recording, type Rule } from './recording.ts';

export type RealCase = {
  id: string;
  /** The local case it stands for. */
  like: string;
  url: string;
  action: Action;
  /**
   * Steps after the page loads and before the action, such as choosing a file to upload; act does an action the
   * way the runner does (Playwright's own clicks wait for animation frames, which a background tab never draws).
   */
  setup?: (page: Page, act: (a: Action) => Promise<void>) => Promise<void>;
  /** CSS selector of the part of the page the action changes; its text is every match's innerText. */
  area: string;
  /**
   * Whether the result shows, given the area's text (null when nothing matches), its text just before the action,
   * the page's URL and the run's events so far.
   */
  ok: (s: { text: string | null; before: string | null; url: string; events: Ev[] }) => boolean;
};

const has = (...words: string[]) => (s: { text: string | null }) => words.every((w) => s.text?.includes(w));
const grew = (s: { text: string | null; before: string | null }) => (s.text?.length ?? 0) > (s.before?.length ?? 0);
const click = (sel: string): Action => ({ kind: 'click', sel });
const type = (sel: string, text: string): Action => ({ kind: 'type', sel, text });
const goto = (url: string): Action => ({ kind: 'goto', url });
/** How long a real-site run watches past the live rule's end for late changes to the area. */
export const LATE_WATCH = 5000;
const HEROKU = 'https://the-internet.herokuapp.com';

// Only actions that change nothing on the site: search, filters, autocomplete, navigation, and the practice sites'
// own demos. No sign-in, no real form sent, no purchase, no terms accepted, cookie banners left alone, no bot check
// answered. Left out, as they block this headless browser or showed nothing to act on: studentaid.gov (an HTTP/2
// protocol error on every page), Indeed (Cloudflare's "Blocked" 403), Google search (its "unusual traffic" CAPTCHA
// page), KBB (Akamai's "Access Denied"), a Cloudflare "Just a moment" page (none reachable: Indeed blocks outright,
// and nowsecure.nl no longer challenges), and Wikipedia's suggestions (they never render in a background tab).
export const REAL: RealCase[] = [
  { id: 'amtrak-from', like: 'c11', url: 'https://www.amtrak.com/home.html',
    // The field opens its own suggestions panel when clicked; the typing goes there.
    setup: async (page, act) => { await act(click('input[aria-label="From"]')); await sleep(1000); },
    action: type('input[aria-label="From"]', 'Bost'), area: '[role=listbox]', ok: has('Back Bay Station') },
  { id: 'lever-location', like: 'c11', url: 'https://jobs.lever.co/palantir',
    // The first posting's application page: typing a location only asks for suggestions; nothing is sent.
    setup: async (page) => {
      const href = await page.locator('a.posting-title').first().getAttribute('href', { timeout: 10000 });
      await page.goto(`${href}/apply`, { waitUntil: 'load', timeout: 30000 });
      await sleep(2000);
    },
    action: type('#location-input', 'Boston'), area: '.dropdown-container', ok: has('Boston,') },
  { id: 'github-issues', like: 'c15', url: 'https://github.com/search?q=playwright&type=repositories',
    action: click('a[data-testid="nav-item-issues"]'), area: '[data-testid="results-list"]',
    ok: (s) => s.url.includes('type=issues') && s.text !== null && s.text !== s.before },
  { id: 'builtin-filter', like: 'c06', url: 'https://builtin.com/jobs/remote',
    setup: async (page, act) => { await act(click('#postedDateDropdownButton')); await sleep(1000); },
    action: click('.dropdown-menu.show label:has-text("Past week")'), area: 'main',
    ok: (s) => s.text !== null && s.text !== s.before },
  { id: 'irs-form', like: 'c13', url: 'https://www.irs.gov/forms-instructions',
    action: goto('https://www.irs.gov/forms-pubs/about-form-1040'), area: 'h1', ok: has('About Form 1040') },
  { id: 'allrecipes-recipe', like: 'c22', url: 'https://www.allrecipes.com/',
    action: goto('https://www.allrecipes.com/recipe/10813/best-chocolate-chip-cookies/'), area: 'h1', ok: has('Chocolate Chip Cookies') },
  { id: 'cbs-section', like: 'c22', url: 'https://www.cbsnews.com/',
    action: click('a.site-nav__item-title[href="/us/"]'), area: 'head > title', ok: (s) => s.url.endsWith('/us/') && has('U.S.')(s) },
  { id: 'verizon-plans', like: 'c22', url: 'https://www.verizon.com/',
    action: goto('https://www.verizon.com/plans/unlimited/'), area: 'h1', ok: (s) => s.url.includes('/plans/unlimited') && !!s.text?.trim() },
  { id: 'heroku-loading', like: 'c06', url: `${HEROKU}/dynamic_loading/2`,
    action: click('#start button'), area: '#finish', ok: has('Hello World!') },
  { id: 'heroku-controls', like: 'c07', url: `${HEROKU}/dynamic_controls`,
    action: click('#checkbox-example button'), area: '#message', ok: has("It's gone!") },
  { id: 'heroku-alert', like: 'c19', url: `${HEROKU}/javascript_alerts`,
    action: click('button[onclick="jsAlert()"]'), area: '#result', ok: has('You successfully clicked an alert') },
  { id: 'heroku-confirm', like: 'c19', url: `${HEROKU}/javascript_alerts`,
    action: click('button[onclick="jsConfirm()"]'), area: '#result', ok: has('You clicked: Cancel') },
  { id: 'heroku-hover', like: 'c04', url: `${HEROKU}/hovers`,
    action: { kind: 'hover', sel: '.figure >> nth=0' }, area: '.example', ok: has('name: user1') },
  { id: 'heroku-scroll', like: 'c09', url: `${HEROKU}/infinite_scroll`,
    action: { kind: 'scroll', sel: '#page-footer' }, area: '.jscroll-added', ok: grew },
  { id: 'heroku-upload', like: 'c21', url: `${HEROKU}/upload`,
    // The practice site's own upload demo, with a small text file of the bench's.
    setup: (page) => page.locator('#file-upload').setInputFiles({ name: 'wait-bench.txt', mimeType: 'text/plain', buffer: Buffer.from('a test file\n') }),
    action: click('#file-submit'), area: 'h3', ok: has('File Uploaded!') },
  { id: 'heroku-redirect', like: 'c16', url: `${HEROKU}/redirector`,
    action: click('#redirect'), area: 'h3', ok: has('Status Codes') },
  { id: 'demoqa-timer-alert', like: 'c19', url: 'https://demoqa.com/alerts',
    action: click('#timerAlertButton'), area: '#timerAlertButton', ok: (s) => s.events.some((e) => e.type === 'dialog') },
  { id: 'demoqa-visible-after', like: 'c14', url: 'https://demoqa.com/',
    action: goto('https://demoqa.com/dynamic-properties'), area: '#visibleAfter', ok: has('Visible After 5 Seconds') },
];

/**
 * A rule's end against a real-site run: EARLY when it ended before a read that still saw the result missing, else
 * its ms past the first read that saw the result (pass within tol); HUNG at its cap; no-gt when the result never showed.
 */
function judge(rec: Recording, end: number | null, capped: boolean | undefined, tol: number): Judged {
  const reads = rec.real!.reads;
  const first = reads.find((r) => r.ok);
  if (!first) return { kind: 'no-gt' };
  if (end === null || capped || end > rec.end) return { kind: 'HUNG' };
  const missing = reads.filter((r) => !r.ok && r.t < first.t).at(-1)?.t ?? rec.actionEnd;
  if (end < missing) return { kind: 'EARLY', ms: first.t - end };
  const over = Math.max(0, end - first.t);
  return { kind: over <= tol ? 'pass' : 'slow', ms: over };
}

type Judged = { kind: 'pass' | 'slow' | 'EARLY' | 'HUNG' | 'no-gt'; ms?: number };

/**
 * Reads a real-site case's area (its elements' text, or null when none matches): before, its text before the
 * action; read(), one AreaRead with whether the expected result shows, the first 200 characters and a hash.
 */
export async function areaReader(page: Page, c: Pick<RealCase, 'area' | 'ok'>, events: Ev[]):
  Promise<{ before: string | null; read: () => Promise<AreaRead> }> {
  const areaText = () => page.evaluate((sel) => {
    const els = [...document.querySelectorAll(sel)] as HTMLElement[];
    return els.length ? els.map((e) => e.innerText).join('\n') : null;
  }, c.area).catch(() => null);
  const before = await areaText();
  const read = async (): Promise<AreaRead> => {
    const text = await areaText();
    return { t: Date.now(), ok: c.ok({ text, before, url: page.url(), events }), text: text?.slice(0, 200) ?? null,
      hash: text === null ? null : createHash('md5').update(text).digest('hex').slice(0, 12) };
  };
  return { before, read };
}

/**
 * How the live rule did on a real-site run: ok if the expected result was there when it ended, EARLY if not yet,
 * HUNG if it hit its cap, no-gt if the result never showed.
 */
export function liveOutcome(rec: Recording): 'ok' | 'EARLY' | 'HUNG' | 'no-gt' {
  if (rec.live!.capped) return 'HUNG';
  if (!rec.real!.reads.some((r) => r.ok)) return 'no-gt';
  return rec.real!.atEnd?.ok ? 'ok' : 'EARLY';
}

/**
 * Per run: when the result first showed, the live rule's end and whether the result was there then, the area's
 * changes in the LATE_WATCH ms after it, and every rule's replay judged against the first read that saw the result.
 * Per case: those times across its repeats, the noise between runs. Then per rule: counts of each outcome.
 */
export function realReport(recs: Recording[], rules: Rule[], tol: number): string {
  const rel = (t: number | null | undefined, rec: Recording) => (t == null ? '-' : `+${t - rec.actionEnd}`);
  const out = ['run                         first-ok  live-end  at-end  late changes (ms after the live end)     ' +
    rules.map((r) => r.name.padEnd(15)).join(' ')];
  const counts = new Map(rules.map((r) => [r.name, new Map<string, number>()]));
  let lateRuns = 0;
  for (const rec of recs) {
    const firstOk = rec.real!.reads.find((r) => r.ok)?.t;
    const liveEnd = rec.live!.end;
    const atEnd = rec.real!.atEnd;
    const late: string[] = [];
    if (liveEnd !== null && atEnd) {
      let prev = atEnd.hash;
      for (const r of rec.real!.reads.filter((x) => x.t > liveEnd && x.t <= liveEnd + LATE_WATCH)) {
        if (r.hash !== prev) late.push(`+${r.t - liveEnd}`);
        prev = r.hash;
      }
    }
    if (late.length) lateRuns++;
    const cells = rules.map((rule) => {
      const v = rule.replay(rec);
      const j = judge(rec, v.end, v.capped, tol);
      const m = counts.get(rule.name)!;
      m.set(j.kind, (m.get(j.kind) ?? 0) + 1);
      return (j.ms === undefined ? j.kind : `${j.kind} ${j.kind === 'EARLY' ? '-' : '+'}${j.ms}`).padEnd(15);
    });
    const end = rec.live!.capped ? 'cap' : rel(liveEnd, rec);
    out.push([rec.id.padEnd(27), rel(firstOk, rec).padEnd(9), end.padEnd(9), liveOutcome(rec).padEnd(7),
      (late.slice(0, 6).join(' ') + (late.length > 6 ? ` (${late.length})` : '')).padEnd(40), ...cells].join(' '));
  }
  out.push('', '== noise between runs: first ok and live end, ms after the action, per repeat');
  for (const id of [...new Set(recs.map((r) => r.case))]) {
    const mine = recs.filter((r) => r.case === id);
    const firsts = mine.map((r) => r.real!.reads.find((x) => x.ok)?.t).map((t, i) => (t == null ? null : t - mine[i].actionEnd));
    const ends = mine.map((r) => (r.live!.end === null ? null : r.live!.end - r.actionEnd));
    const spread = (xs: (number | null)[]) => {
      const n = xs.filter((x): x is number => x !== null);
      return n.length > 1 ? `spread ${Math.max(...n) - Math.min(...n)}` : '';
    };
    out.push(`${id.padEnd(20)} first ok ${firsts.map((x) => x ?? '-').join('/').padEnd(22)} ${spread(firsts).padEnd(12)} ` +
      `live end ${ends.map((x) => x ?? '-').join('/').padEnd(22)} ${spread(ends)}`);
  }
  const outcomes = recs.map(liveOutcome);
  const ends = recs.map((r) => r.live!.end).map((e, i) => (e === null ? NaN : e - recs[i].actionEnd)).filter((x) => !Number.isNaN(x));
  out.push('', `== live ${recs[0]?.live?.rule} in ${recs.length} runs: ` +
    ['ok', 'EARLY', 'HUNG', 'no-gt'].map((k) => `${k} ${outcomes.filter((o) => o === k).length}`).join('  ') +
    `; late changes to the area in ${lateRuns}; median end +${Math.round(median(ends))} ms`);
  out.push(`== replays (tolerance ${tol} ms)`);
  for (const [rule, m] of counts) out.push(`${rule.padEnd(16)} ${['pass', 'slow', 'EARLY', 'HUNG', 'no-gt'].map((k) => `${k} ${m.get(k) ?? 0}`).join('  ')}`);
  return out.join('\n');
}
