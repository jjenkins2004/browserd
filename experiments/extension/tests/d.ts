// Group D of unknowns.md, whose head says what these tests may not do: what a page can see of an agent driving it, and
// whether real sites answer it differently.

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import type { BrowserContext } from 'playwright-core';
import { seen } from '../extension/src/probes-d.ts';
import { html, type Kit, type Test } from '../kit.ts';

const LOOK = readFileSync(join(import.meta.dirname, '../pages/d/look.js'));
const PLACES = ['page', 'frame', 'worker'];

type Report = {
  where: string, logged: { formatted: number, got: number }, webdriver: boolean, names: string[],
  extension?: boolean, size?: number[], focus?: [boolean, string], typed?: string,
  clicked?: { trusted: boolean, stack: string }, called?: string,
};
type Look = { [where: string]: Report };

// A page, a cross-site frame in it and a worker of it, each telling what it sees. look() waits until each has looked
// again from the start.
async function watched(kit: Kit): Promise<{ url: string, look(): Promise<Look> }> {
  const reports: Report[] = [];
  const extension = kit.target.brand === 'port' ? '' : (await kit.ask('dId')).id;
  const script = (where: string) => `/look.js?${new URLSearchParams({ where, extension })}`;
  const { url, other } = await kit.serve(async (request, response) => {
    const { pathname } = new URL(request.url!, 'http://127.0.0.1');
    if (pathname === '/report') {
      reports.push(JSON.parse(Buffer.concat(await request.toArray()).toString()));
      return response.end();
    }
    if (pathname === '/look.js')
      return response.writeHead(200, { 'content-type': 'text/javascript' }).end(LOOK);
    if (pathname === '/frame')
      return html(`<script src="${script('frame')}"></script>`)(request, response);
    html(`<title>looking</title><button>click me</button><input><iframe src="${other}frame"></iframe>
      <script src="${script('page')}"></script><script>new Worker('${script('worker')}')</script>`)(request, response);
  });
  return {
    url,
    async look() {
      const from = reports.length;
      const since = (where: string) => reports.slice(from).filter(report => report.where === where);
      for (const end = Date.now() + 15_000; !PLACES.every(where => since(where).length > 1); await sleep(100)) {
        if (Date.now() > end)
          throw new Error(`no word in 15 s from ${PLACES.filter(where => since(where).length < 2)}`);
      }
      return Object.fromEntries(PLACES.map(where => [where, since(where).at(-1)!]));
    },
  };
}

const logs = (look: Look) => PLACES.filter(where => look[where].logged.formatted || look[where].logged.got);

// Every sign in a look, in words; none is an empty list.
function signs(look: Look): string[] {
  const found = logs(look).length ? [`a logged Error is read in the ${logs(look).join(', ')}`] : [];
  for (const where of PLACES) {
    const { webdriver, names, extension, focus } = look[where];
    if (webdriver)
      found.push(`navigator.webdriver in the ${where}`);
    if (names.length)
      found.push(`${names.join(', ')} in the ${where}`);
    if (extension)
      found.push(`the extension's files open to the ${where}`);
    if (focus?.[0] && focus[1] === 'hidden')
      found.push(`the ${where} is hidden yet has the focus`);
  }
  const { called, clicked } = look.page;
  const marker = /playwright|puppeteer|UtilityScript|pptr:|__pw/i.exec(`${called}${clicked?.stack}`);
  if (marker)
    found.push(`${marker[0]} in a stack`);
  if (clicked?.trusted === false)
    found.push('an untrusted click');
  return found;
}
const say = (look: Look) => signs(look).join('; ') || 'none';

// Pages from ../../wait/use/flows, with Target's and YouTube's searches shortened. Each opens without an account, but in the user's profile it may be signed in.
const SITES = [
  'https://www.reddit.com/r/webdev/new/',
  'https://github.com/microsoft/vscode/issues',
  'https://www.amazon.com/s?k=usb+c+cable',
  'https://www.walmart.com/search?q=air+fryer',
  'https://www.bestbuy.com/site/searchpage.jsp?st=4k+monitor',
  'https://www.target.com/s?searchTerm=dyson',
  'https://www.yelp.com/search?find_desc=ramen&find_loc=Pasadena%2C+CA',
  'https://www.indeed.com/jobs?q=data+analyst&l=Remote&fromage=1',
  'https://job-boards.greenhouse.io/anthropic',
  'https://www.youtube.com/results?search_query=stanford',
  'https://www.ebay.com/sch/i.html?_nkw=mechanical+keyboard',
  'https://www.etsy.com/search?q=ceramic+mug',
];
const PHRASES = ['verify you are human', 'are you a human', 'are you a robot', 'not a robot', 'robot or human', 'just a moment',
  'press & hold', 'unusual traffic', 'pardon our interruption', 'access denied', 'you have been blocked', 'security check',
  'enable javascript and cookies'];
const CHALLENGES = /captcha|challenges\.cloudflare\.com|arkoselabs/;
const SHORT = 3000; // characters: a longer page that shows a phrase is an ordinary page that talks of it
const SETTLE = 6000; // ms from opening a page to looking at it

type Visit = ReturnType<typeof seen> | { error: string };
type Visits = { [site: string]: { plain: Visit[], driven: Visit[] } };

function challenged(visit: Visit): boolean {
  return 'status' in visit && (visit.status === 403 || visit.status === 429 || visit.frames.some(frame => CHALLENGES.test(frame))
    || (visit.length < SHORT && visit.phrases.length > 0));
}

async function plain(kit: Kit, url: string): Promise<Visit> {
  const { tab } = await kit.ask('dOpen', { url });
  try {
    await sleep(SETTLE);
    return await kit.ask('dSee', { tab, phrases: PHRASES });
  } catch (error: any) {
    return { error: error.message };
  } finally {
    await kit.ask('dClose', { tab }).catch(() => {}); // dOpen's timer tries again
  }
}

async function driven(context: BrowserContext, url: string): Promise<Visit> {
  const page = await context.newPage();
  try {
    const settled = sleep(SETTLE);
    await page.goto(url, { waitUntil: 'domcontentloaded' });
    await page.locator('body').ariaSnapshot();
    await settled;
    return await page.evaluate(seen, PHRASES);
  } catch (error: any) {
    return { error: error.message.split('\n')[0] };
  } finally {
    await page.close();
  }
}

// Each site opened plainly and driven, a round at a time: every site one way and then every site the other, so that no
// site is loaded twice in a row.
async function visit(kit: Kit, sites: string[], rounds: number): Promise<Visits> {
  const visits: Visits = Object.fromEntries(sites.map(site => [site, { plain: [], driven: [] }]));
  const context = (await kit.session()).contexts()[0];
  for (let round = 0; round < rounds; round++) {
    for (const way of round % 2 ? ['driven', 'plain'] as const : ['plain', 'driven'] as const) {
      for (const site of sites)
        visits[site][way].push(way === 'plain' ? await plain(kit, site) : await driven(context, site));
    }
  }
  return visits;
}

// The sites that did not answer driven as they did plain, in words: they challenged or failed another number of times,
// showed another address, or more often showed less than half the text.
function differences(visits: Visits): string[] {
  return Object.entries(visits).flatMap(([site, { plain, driven }]) => {
    const words = (all: Visit[]) => {
      const failed = all.filter(visit => 'error' in visit).length;
      return `${all.filter(challenged).length} of ${all.length}${failed ? ` (${failed} failed)` : ''}`;
    };
    if (words(plain) !== words(driven))
      return [`${new URL(site).host} challenged ${words(driven)} driven, ${words(plain)} plain`];
    const pages = (all: Visit[]) => all.flatMap(visit => 'error' in visit ? [] : [visit]);
    const paths = (all: Visit[]) => [...new Set(pages(all).map(({ address }) => new URL(address).pathname))].sort().join(' ');
    const longest = Math.max(0, ...pages(plain).map(({ length }) => length));
    const short = (all: Visit[]) => pages(all).filter(({ length }) => length * 2 < longest).length;
    return paths(plain) === paths(driven) && short(driven) <= short(plain) ? []
      : [`${new URL(site).host} showed under half of ${longest} characters ${short(driven)} times at ${paths(driven)} driven, ${short(plain)} at ${paths(plain)} plain`];
  });
}

export const tests: { [row: string]: Test } = {
  d1a: {
    title: 'what a page sees of the extension, loaded and then attached',
    needsExtension: true,
    async run(kit: Kit) {
      const { url, look } = await watched(kit);
      const { tab } = await kit.ask('dOpen', { url });
      try {
        const loaded = await look();
        await kit.ask('dAttach', { tab });
        const attached = await look();
        // The control: the sign must show once the command that causes it is sent.
        await kit.ask('dEnable', { tab });
        const enabled = await look();
        const sizes = [loaded, attached].map(({ page }) => page.size!.join('x'));
        return {
          ok: !signs(loaded).length && !signs(attached).length && sizes[0] === sizes[1] && logs(enabled).includes('page'),
          found: `loaded: ${say(loaded)}; attached: ${say(attached)}; size ${sizes[0] === sizes[1] ? 'unchanged' : `${sizes.join(' to ')}`}; `
            + `Runtime.enable sent by hand: ${say(enabled)}`,
          data: { loaded, attached, enabled },
        };
      } finally {
        await kit.ask('dClose', { tab });
      }
    },
  },
  d1b: {
    title: 'what a page sees of Playwright, driving it and after a click and an evaluate',
    async run(kit: Kit) {
      const { url, look } = await watched(kit);
      const page = await kit.tab(url);
      const driving = await look();
      await page.click('button');
      await page.evaluate('mark()');
      const used = await look();
      return {
        ok: !!used.page.clicked && !signs(driving).length && !signs(used).length,
        found: `driving: ${say(driving)}; used: ${say(used)}${used.page.clicked ? '' : '; the click never arrived'}`,
        data: { driving, used },
      };
    },
  },
  d1c: {
    title: 'what a page sees once the debugger lets go of a tab that was driven, for the user to finish in',
    needsExtension: true,
    async run(kit: Kit) {
      const { url, look } = await watched(kit);
      const page = await kit.tab(url);
      await page.fill('input', 'kept');
      const before = await look();
      await kit.ask('dLetGo', { url });
      const after = await look();
      const { typed } = after.page;
      return {
        ok: !signs(after).length && typed === 'kept',
        found: `driven: ${say(before)}; let go: ${say(after)}; the field ${typed === 'kept' ? 'keeps its text' : `holds "${typed}"`}`,
        data: { before, after },
      };
    },
  },
  d3a: {
    title: 'the comparison of d3b notices a page that refuses a driven tab',
    needsExtension: true,
    async run(kit: Kit) {
      const shop = html('<title>shop</title>shoes');
      const refusing = html(`<title>shop</title><p>shoes</p>
        <script>let read = 0; Error.prepareStackTrace = () => { read++; return ''; }; console.debug(new Error());
        setTimeout(() => { if (read) document.querySelector('p').textContent = 'Verify you are human'; }, 500)</script>`);
      const { url, other } = await kit.serve((request, response) =>
        (request.headers.host!.startsWith('localhost') ? shop : refusing)(request, response));
      const visits = await visit(kit, [url, other], 1);
      const differ = differences(visits);
      return { ok: differ.length === 1 && differ[0].startsWith('127.0.0.1'), found: differ.join('; ') || 'it noticed nothing', data: visits };
    },
  },
  d3b: {
    title: 'whether public pages answer a driven tab as they do a plain one',
    needsExtension: true,
    longest: 25 * 60_000,
    async run(kit: Kit) {
      const only = process.env.D3_SITES?.split(','); // hosts as in SITES, www. included, to try fewer
      const visits = await visit(kit, SITES.filter(site => !only || only.includes(new URL(site).host)), 3);
      const differ = differences(visits);
      const both = Object.values(visits).filter(({ plain, driven }) => plain.some(challenged) && driven.some(challenged)).length;
      const silent = Object.values(visits).filter(({ plain, driven }) =>
        [plain, driven].some(all => all.every(visit => 'error' in visit))).length;
      return {
        ok: Object.keys(visits).length > 0 && !silent && !differ.length,
        found: `${Object.keys(visits).length} sites, ${differ.length} differ${differ.length ? `: ${differ.join('; ')}` : ''}; ${both} challenged both ways, ${silent} never loaded one way or both`,
        data: visits,
      };
    },
  },
};
