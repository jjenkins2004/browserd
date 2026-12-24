// Group A of unknowns.md: attaching to tabs, and what makes Chrome take the debugger away again. The rows a3a to a3c need
// pages/a/frame-extension, a stand-in for a password manager, loaded in the browser under test too.

import { setTimeout as sleep } from 'node:timers/promises';
import { pathToFileURL } from 'node:url';
import type { BrowserContext, Page } from 'playwright-core';
import { html, type Kit, type Test } from '../kit.ts';

type Seen = { tab: number, at: number, what: string };

const firstLine = (error: Error) => error.message.split('\n')[0];
const ms = (from: number) => Math.round(performance.now() - from);

const errorOf = (step: Promise<unknown>) => step.then(() => undefined, firstLine);

async function currentPage(context: BrowserContext, within: number): Promise<Page | undefined> {
  const page = context.pages().at(-1) ?? await context.waitForEvent('page', { timeout: within }).catch(() => undefined);
  page?.setDefaultTimeout(3000);
  return page;
}

// Not title(), which gives '' when Chrome refuses every command.
const takesCommands = async (page: Page | undefined) =>
  !!page && !await Promise.race([errorOf(page.evaluate('1')), sleep(3000, 'no answer')]);

// By tab, as those of an earlier test can still come.
async function asked(kit: Kit, ...tabs: number[]): Promise<Seen[]> {
  return (await kit.ask('aNewEvents')).events.filter(({ tab }: Seen) => tabs.includes(tab));
}

async function undebuggedTab<T>(kit: Kit, url: string, use: (tab: number) => Promise<T>, longest = 180_000): Promise<T> {
  const { tab } = await kit.ask('aOpen', { url, longest });
  kit['_closing'].push(() => kit.ask('aClose', { tab }));
  try {
    return await use(tab);
  } finally {
    await kit.ask('aClose', { tab }).catch(() => {});
  }
}

type Sizes = { windowId: number, width: number, height: number }[];

const sizes = async (kit: Kit): Promise<Sizes> => (await kit.ask('aShownPageSizes')).windows;

const heightLost = (before: Sizes, now: Sizes) =>
  now.map(({ windowId, height }) => (before.find(window => window.windowId === windowId)?.height ?? height) - height);

const a1: Test = {
  title: 'the bar Chrome shows while a tab is debugged',
  needsExtension: true,
  user: 'do nothing for 25 s but look at your windows. A bar saying that "browserd (experiment)" started debugging this '
    + 'browser comes, stays about 10 s, goes, and comes back once. Say whether the page under it jumps, and whether you could work with it there all day.',
  async run(kit) {
    const { url } = await kit.serve(html('<title>A1</title>'));
    await sleep(6000); // Chrome leaves the bar of an earlier test up for 5 s
    const before = await sizes(kit);
    return await undebuggedTab(kit, url, async tab => {
      const heights = async () => (await kit.ask('aState', { tab })).height;
      const own = await heights();
      await kit.ask('aAttach', { tab });
      await sleep(1000);
      const attached = heightLost(before, await sizes(kit));
      const ownAttached = own - await heights();
      await sleep(4000);
      await kit.ask('aDetach', { tab });
      const start = performance.now();
      while (heightLost(before, await sizes(kit)).some(height => height) && ms(start) < 10_000)
        await sleep(100);
      const gone = ms(start);
      await sleep(1000);
      await kit.ask('aAttach', { tab });
      await sleep(1000);
      const again = heightLost(before, await sizes(kit));
      return {
        ok: 'look',
        found: `the shown page of each window got shorter by ${attached.join(', ')} px and the tab's own by ${ownAttached} px; `
          + `back to full height ${gone} ms after the last tab was let go; attached again: ${again.join(', ')} px`,
        data: { before, attached, ownAttached, gone, again },
      };
    });
  },
};

const COUNTER = '<button id=count onclick="this.textContent = +this.textContent + 1">0</button>';

const a2: Test = {
  title: 'closing that bar while a queue runs',
  needsExtension: true,
  user: 'within 2 minutes, press Cancel (or the X) on the bar saying that "browserd (experiment)" started debugging this browser. '
    + 'Then watch whether the bar comes back.',
  async run(kit) {
    const { url } = await kit.serve(html(`<title>A2</title>${COUNTER}`));
    const page = await kit.tab(url);
    const { tab } = await kit.ask('aTab', { url });
    let error: string | undefined;
    let clicks = 0;
    const start = performance.now();
    while (!error && ms(start) < 120_000) {
      error = await errorOf(page.click('#count'));
      clicks += error ? 0 : 1;
      await sleep(300);
    }
    if (!error)
      return { ok: 'look', found: 'nobody closed the bar in 2 minutes' };
    const events = await asked(kit, tab);
    const alone = await currentPage(page.context(), 2000);
    const samePageNewAddress = `${url}#again`;
    const again = performance.now();
    await kit.ask('aGoto', { tab, url: samePageNewAddress });
    const back = await currentPage(page.context(), 5000);
    const after = back && await errorOf(back.click('#count'));
    const count = await back?.textContent('#count').catch(firstLine);
    return {
      ok: events.some(({ what }) => what === 'detached: canceled_by_user') && !!back && !after && Number(count) > clicks,
      found: `the step failed with "${error}"; the extension heard "${events.map(({ what }) => what).join(', ')}"; `
        + `attached by itself: ${!!alone}; asked to: ${back ? `in ${ms(again)} ms, page kept at ${count} clicks of ${clicks} before` : 'NO'}`,
      data: { events, error },
    };
  },
};

const DEVTOOLS = `<title>A4: click this tab</title><h1 id=say>Press Cmd+Option+I to open DevTools on this tab, then click Done.</h1>
<button id=user style="font-size: 2em">Done</button><p>${COUNTER}`;

const a4: Test = {
  title: 'DevTools open on a tab the extension debugs',
  needsExtension: true,
  user: 'click the tab named "A4: click this tab" and do what it says: open DevTools, close it, and open it again, clicking Done after each. You have 50 s for each.',
  async run(kit) {
    const { url } = await kit.serve(html(DEVTOOLS));
    const page = await kit.tab(url);
    const { tab } = await kit.ask('aTab', { url });
    const done = () => page.evaluate(() => new Promise<void>(clicked =>
      document.querySelector('#user')!.addEventListener('click', () => clicked(), { once: true })));
    const waited = (step: Promise<unknown>) => Promise.race([step.then(() => true), sleep(50_000, false)]);
    const works = async () => await errorOf(page.click('#count')) ?? await errorOf(page.screenshot()) ?? 'works';
    const before = await page.evaluate(() => [innerWidth, innerHeight]);
    if (!await waited(done()))
      return { ok: 'look', found: 'nobody opened DevTools in 50 s' };
    const during = await works();
    const inside = await page.evaluate(() => [innerWidth, innerHeight]);
    await page.evaluate(() => document.querySelector('#say')!.textContent = 'Now close DevTools, then click Done.');
    const closed = await waited(done());
    const after = await works();
    await page.evaluate(() => document.querySelector('#say')!.textContent = 'Last: open DevTools again, then click Done. The tab then closes by itself.');
    const reopened = await waited(done());
    await kit.ask('aDetach', { tab });
    const attach = await errorOf(kit.ask('aAttach', { tab })) ?? 'works';
    const events = await asked(kit, tab);
    return {
      ok: closed && reopened ? during === 'works' && after === 'works' && attach === 'works' && !events.length : 'look',
      found: `with DevTools opened on it: ${during} (page ${before.join('x')}, then ${inside.join('x')}); after closing it${closed ? '' : ' (nobody did)'}: ${after}; `
        + `attaching while it is open${reopened ? '' : ' (nobody opened it)'}: ${attach}; detached ${events.length} times`,
      data: { events, before, inside },
    };
  },
};

const LOGIN_ASKING_FOR_FRAME = `<title>login</title><form onsubmit="return false"><input id=user><input id=password type=password>
<button onclick="this.textContent = 'signed in'">sign in</button></form><script>
const asks = new URLSearchParams(location.search);
const put = () => window.dispatchEvent(new CustomEvent('put-frame'));
if (asks.get('when') === 'load') addEventListener('load', put);
if (asks.get('when') === 'focus') for (const field of document.querySelectorAll('input')) field.addEventListener('focus', put);
</script>`;

const EXTENSION_GIVES_UP = 12_000;

// Playwright throws, uncaught, if it attaches while a frame changes process.
async function hearThrown<T>(run: () => Promise<T>): Promise<[T, thrown: string[]]> {
  const thrown: string[] = [];
  const heed = (error: Error) => thrown.push(firstLine(error));
  process.on('uncaughtException', heed);
  try {
    return [await run(), thrown];
  } finally {
    process.off('uncaughtException', heed);
  }
}

async function signIn(kit: Kit, when: 'load' | 'focus', inFrame: boolean) {
  const { url, other } = await kit.serve((request, response) =>
    html(request.url === '/in-frame' ? `<title>login</title><iframe src="${other}?when=${when}"></iframe>` : LOGIN_ASKING_FOR_FRAME)(request, response));
  let page = await kit.tab(url);
  if (!await page.evaluate(() => { dispatchEvent(new CustomEvent('frame-extension')); return document.documentElement.dataset.frameExtension; }))
    throw new Error('load pages/a/frame-extension in this browser first');
  const context = page.context();
  const { tab } = await kit.ask('aTab', { url });
  const address = inFrame ? `${url}in-frame` : `${url}?when=${when}`;
  const form = (page: Page) => inFrame ? page.frameLocator('iframe').locator('form') : page.locator('form');
  const setWithoutFocus = (field: string, value: string) => (page: Page) => form(page).locator(field).evaluate((input: HTMLInputElement, value) => {
    input.value = value;
    input.dispatchEvent(new InputEvent('input', { bubbles: true }));
  }, value);
  const steps: [string, (page: Page) => Promise<unknown>, (page: Page) => Promise<unknown>][] = [
    ['open', page => page.goto(address), async page => page.url().startsWith(address) || await page.goto(address)],
    ['user', page => form(page).locator('#user').fill('someone'), setWithoutFocus('#user', 'someone')],
    ['password', page => form(page).locator('#password').fill('hunter22'), setWithoutFocus('#password', 'hunter22')],
    ['button', page => form(page).locator('button').click(), page => form(page).locator('button').click()],
  ];
  const losses: { step: string, error: string, back?: number }[] = [];
  for (const [step, run, again] of steps) {
    for (let tries = 0; ; tries++) {
      const error = await Promise.race([errorOf(tries ? again(page) : run(page)), sleep(12_000, 'no answer in 12 s')]);
      if (!error)
        break;
      const start = performance.now();
      const next = await currentPage(context, EXTENSION_GIVES_UP);
      const works = await takesCommands(next);
      losses.push({ step, error, back: works ? ms(start) : undefined });
      if (!next || !works || tries === 2)
        return { done: false, losses, events: await asked(kit, tab) };
      page = next;
    }
  }
  // Not what the fields hold: a password manager can fill in the user's own.
  const asTyped = await form(page).evaluate(form => [...form.querySelectorAll('input')].map(({ value }) => value).join() === 'someone,hunter22'
    && form.querySelector('button')!.textContent === 'signed in');
  return { done: asTyped, losses, events: await asked(kit, tab) };
}

function told({ done, losses }: Awaited<ReturnType<typeof signIn>>, thrown: string[]): string {
  const each = losses.map(({ step, back }) => `${step} (${back === undefined ? 'the tab NEVER came back' : `the tab back in ${back} ms`})`).join(', ');
  return `the login was ${done ? '' : 'NOT '}filled in as typed; steps that failed, done again by script without focus: ${each || 'none'}`
    + (thrown.length ? `; Playwright THREW "${thrown[0]}", which nothing can catch` : '');
}

function frame(title: string, when: 'load' | 'focus', inFrame = false): Test {
  return {
    title,
    needsExtension: true,
    async run(kit) {
      const [data, thrown] = await hearThrown(() => signIn(kit, when, inFrame));
      return { ok: data.done && !thrown.length, found: told(data, thrown), data: { ...data, thrown } };
    },
  };
}

const PUBLIC_LOGINS = ['https://github.com/login', 'https://news.ycombinator.com/login', 'https://stackoverflow.com/users/login',
  'https://en.wikipedia.org/w/index.php?title=Special:UserLogin', 'https://www.dropbox.com/login', 'https://wordpress.com/log-in',
  'https://archive.org/account/login', 'https://discord.com/login'];
const PASSWORD_MANAGER_DELAY = 700;
const BOT_CHECK = /captcha|challenges\.cloudflare|arkoselabs|funcaptcha/;

async function visitLogin(kit: Kit, url: string, site: string) {
  const first = await kit.tab(url);
  const context = first.context();
  const { tab } = await kit.ask('aTab', { url });
  const error = await errorOf(first.goto(site, { waitUntil: 'domcontentloaded', timeout: 8000 }));
  let page = await currentPage(context, 2000);
  const signedIn = !/log-?in/i.test(page?.url() ?? '');
  const inputs = signedIn ? undefined : page?.locator('input:is([type=text], [type=email], [type=password], :not([type])):visible');
  await errorOf(inputs?.first().waitFor({ timeout: 5000 }) ?? Promise.resolve());
  const fields = Math.min(await inputs?.count().catch(() => 0) ?? 0, 2);
  for (let field = 0; field < fields; field++) {
    await errorOf(inputs!.nth(field).click());
    await sleep(PASSWORD_MANAGER_DELAY);
  }
  page = await currentPage(context, EXTENSION_GIVES_UP);
  const visit = {
    site: new URL(site).host, error, fields,
    detached: (await asked(kit, tab)).filter(({ what }) => what.startsWith('detached')).length,
    botCheck: page?.frames().some(frame => BOT_CHECK.test(frame.url())) ?? false,
    works: await takesCommands(page),
  };
  await kit.ask('aClose', { tab });
  return visit;
}

const a3d: Test = {
  title: "real sign-in pages, with the profile's own extensions",
  needsExtension: true,
  async run(kit) {
    const { url } = await kit.serve(html('<title>A3</title>'));
    const [data, thrown] = await hearThrown(async () => {
      const visits: Awaited<ReturnType<typeof visitLogin>>[] = [];
      for (const site of PUBLIC_LOGINS)
        visits.push(await visitLogin(kit, url, site));
      return visits;
    });
    const list = (chosen: typeof data) => chosen.map(({ site }) => site).join(', ') || 'none';
    return {
      ok: data.every(({ works }) => works) && data.some(({ fields }) => fields) && !thrown.length,
      found: `${data.filter(({ fields }) => fields).length} of ${data.length} showed a field to click; the debugger was lost on: ${list(data.filter(({ detached }) => detached))}; `
        + `lost for good: ${list(data.filter(({ works }) => !works))}; bot check: ${list(data.filter(({ botCheck }) => botCheck))}`
        + (thrown.length ? `; Playwright THREW "${thrown[0]}", which nothing can catch` : ''),
      data: { visits: data, thrown },
    };
  },
};

const PDF = `%PDF-1.4
1 0 obj <</Type /Catalog /Pages 2 0 R>> endobj
2 0 obj <</Type /Pages /Kids [3 0 R] /Count 1>> endobj
3 0 obj <</Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents 4 0 R /Resources <</Font <</F <</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>>>>>>> endobj
4 0 obj <</Length 42>> stream
BT /F 24 Tf 40 90 Td (browserd A5) Tj ET
endstream endobj
trailer <</Root 1 0 R>>
`;

const CHROMES_PDF_VIEWER = 'chrome-extension://mhjfbmdgcfjbbpaeojofohoefgiehjai/index.html';

async function serveKinds(kit: Kit): Promise<string> {
  const { url } = await kit.serve((request, response) => {
    if (request.url === '/a5.pdf')
      return response.writeHead(200, { 'content-type': 'application/pdf' }).end(PDF);
    const body = { '/embeds-pdf': '<iframe src=/a5.pdf></iframe>', '/app-frame': '<iframe src="browserd-no-such-app:x"></iframe>' }[request.url!] ?? '';
    html(`<title>A5</title>${COUNTER}<a href="browserd-no-such-app:x">open in the app</a>${body}`)(request, response);
  });
  return url;
}

const kinds = (url: string): [string, string][] => [
  ['chrome://', 'chrome://version/'],
  ['the Web Store', 'https://chromewebstore.google.com/'],
  ["another extension's page", CHROMES_PDF_VIEWER],
  ['file://', pathToFileURL(import.meta.filename).href],
  ['a PDF', `${url}a5.pdf`],
  ['a page with a PDF in it', `${url}embeds-pdf`],
  ['view-source:', `view-source:${url}`],
];

const a5a: Test = {
  title: 'going to a page that cannot be debugged, and back',
  needsExtension: true,
  async run(kit) {
    const url = await serveKinds(kit);
    const data = [];
    for (const [kind, address] of kinds(url)) {
      const page = await kit.tab(url);
      const context = page.context();
      const { tab } = await kit.ask('aTab', { url });
      const start = performance.now();
      const error = await errorOf(page.goto(address, { timeout: 8000 }));
      const took = ms(start);
      await sleep(500);
      const now = await currentPage(context, 500);
      const driven = await takesCommands(now);
      const { url: shown } = await kit.ask('aState', { tab });
      if (driven)
        await errorOf(now!.goto(url));
      else
        await kit.ask('aGoto', { tab, url });
      const back = await currentPage(context, 3000);
      const after = back ? await errorOf(back.click('#count')) ?? 'works' : 'never attached again';
      data.push({ kind, error, took, driven, went: shown === address, after, events: (await asked(kit, tab)).map(({ what }) => what) });
      await kit.ask('aClose', { tab });
    }
    return {
      ok: data.every(({ took, after }) => took < 8000 && after === 'works'),
      found: data.map(({ kind, error, took, driven, went, after, events }) =>
        `${kind}: ${error ? `"${error}"` : 'opened'} in ${took} ms, ${went ? 'shown' : 'not shown'}, debugger ${events.length ? driven ? 'lost and back' : 'lost' : driven ? 'kept' : 'kept but every command refused'}, then on a page: ${after}`).join('; '),
      data,
    };
  },
};

async function loaded(kit: Kit, tab: number): Promise<void> {
  for (let tries = 0; tries < 80 && (await kit.ask('aState', { tab })).status !== 'complete'; tries++)
    await sleep(100);
}

const a5b: Test = {
  title: 'attaching to a tab that shows such a page already',
  needsExtension: true,
  async run(kit) {
    const url = await serveKinds(kit);
    const data = [];
    for (const [kind, address] of kinds(url)) {
      data.push(await undebuggedTab(kit, address, async tab => {
        await loaded(kit, tab);
        const error = await errorOf(kit.ask('aAttach', { tab }));
        if (!error)
          await kit.ask('aDetach', { tab });
        await kit.ask('aGoto', { tab, url });
        await sleep(300);
        await loaded(kit, tab);
        return { kind, error, after: await errorOf(kit.ask('aAttach', { tab })) ?? 'works' };
      }));
    }
    return {
      ok: data.every(({ after }) => after === 'works'),
      found: data.map(({ kind, error, after }) => `${kind}: ${error ? `refused, "${error}"` : 'attached'}, then on a page: ${after}`).join('; '),
      data,
    };
  },
};

const a5c: Test = {
  title: 'a link or a frame that only another app can open (as mailto: or zoommtg:)',
  needsExtension: true,
  async run(kit) {
    const url = await serveKinds(kit);
    const data = [];
    for (const how of ['link', 'frame']) {
      const page = await kit.tab(url);
      const { tab } = await kit.ask('aTab', { url });
      const error = await errorOf(how === 'link' ? page.click('a') : page.goto(`${url}app-frame`));
      await sleep(1000);
      const back = await currentPage(page.context(), 1000);
      const after = back ? await errorOf(back.click('#count')) ?? 'works' : 'never attached again';
      data.push({ how, error, same: back === page, after, events: (await asked(kit, tab)).map(({ what }) => what) });
      await kit.ask('aClose', { tab });
    }
    return {
      ok: data.every(({ after }) => after === 'works'),
      found: data.map(({ how, error, same, after }) => `a ${how}: ${error ? `the step failed with "${error}"` : 'the step worked'}, `
        + `the debugger was ${same ? 'kept' : 'lost'}, the next step: ${after}`).join('; '),
      data,
    };
  },
};

const a6a: Test = {
  title: 'Chrome discarding an attached tab',
  needsExtension: true,
  async run(kit) {
    const { url } = await kit.serve(html(`<title>A6</title>${COUNTER}`));
    const page = await kit.tab(url);
    const { tab } = await kit.ask('aTab', { url });
    await page.click('#count');
    const refused = await errorOf(kit.ask('aDiscard', { tab }));
    await sleep(1000);
    const state = await kit.ask('aState', { tab });
    const start = performance.now();
    const during = await Promise.race([errorOf(page.click('#count', { timeout: 3000 })), sleep(5000, 'no answer in 5 s')]) ?? 'works';
    const took = ms(start);
    const kept = during === 'works' ? await page.textContent('#count') : undefined;
    await kit.ask('aReload', { tab });
    await loaded(kit, tab);
    const back = await currentPage(page.context(), 3000);
    const after = back ? await errorOf(back.click('#count')) ?? 'works' : 'never attached again';
    const events = (await asked(kit, tab)).map(({ what }) => what);
    await kit.ask('aClose', { tab }); // the session's own closing can miss its new id
    return {
      ok: after === 'works' && (!!refused || events.includes('discarded: true')),
      found: `${refused ? `refused, "${refused}"` : `discarded: ${state.discarded}`}; the extension heard "${events.join(', ') || 'nothing'}"; `
        + `the next step: ${during} in ${took} ms${kept ? `, count ${kept} (2 if the page was kept)` : ''}; after a reload: ${after}`,
      data: { refused, state, events, during },
    };
  },
};

const MINUTES = Number(process.env.A6_MINUTES ?? 120);
const A6B_LONGEST = (MINUTES + 5) * 60_000;
const BEAT = `<title>A6</title>${COUNTER}<script>
let beats = 0, freezes = 0;
setInterval(() => beats++, 1000);
document.addEventListener('freeze', () => freezes++);
</script>`;

const a6b: Test = {
  title: `attached tabs left in the background for ${MINUTES} minutes`,
  needsExtension: true,
  longest: A6B_LONGEST,
  user: `for ${MINUTES} minutes, use the browser as you normally would, on battery for some of the time if you can, and leave the three tabs named A6 alone. Chrome unloads or freezes tabs only when it has a reason to.`,
  async run(kit) {
    const site = async () => (await kit.serve(html(BEAT))).url;
    const attached = async (name: string, focused: boolean) => {
      const url = await site();
      const page = await kit.tab(url);
      const { tab } = await kit.ask('aTab', { url });
      await kit.ask('aCommand', { tab, method: 'Emulation.setFocusEmulationEnabled', params: { enabled: focused } });
      return { name, tab, page };
    };
    return await undebuggedTab(kit, await site(), async bare => {
      const tabs: { name: string, tab: number, page?: Page }[] = [
        await attached('as an agent has it', true),
        await attached('attached, not taken for focused', false),
        { name: 'not attached', tab: bare },
      ];
      const samples: { minute: number, name: string, closed?: boolean, discarded?: boolean, frozen?: boolean, beats?: number, freezes?: number }[] = [];
      const start = performance.now();
      for (let minute = 1; minute <= MINUTES; minute++) {
        await sleep(minute * 60_000 - ms(start)); // a look can take 10 s
        for (const { name, tab, page } of tabs) {
          const { closed, discarded, frozen } = await kit.ask('aState', { tab }).catch(() => ({ closed: true }));
          const answer = page && await Promise.race([page.evaluate('[beats, freezes]').catch(() => undefined), sleep(5000)]) as number[] | undefined;
          samples.push({ minute, name, closed, discarded, frozen, beats: answer?.[0], freezes: answer?.[1] });
        }
      }
      const events = await asked(kit, ...tabs.map(({ tab }) => tab));
      const each = tabs.map(({ name, page }) => {
        const own = samples.filter(sample => sample.name === name);
        const count = (put: (sample: typeof own[0]) => unknown) => own.filter(put).length;
        return { name, attached: !!page, discarded: count(({ discarded }) => discarded), frozen: count(({ frozen }) => frozen), freezes: own.findLast(({ freezes }) => freezes !== undefined)?.freezes,
          silent: page ? count(({ beats }) => beats === undefined) : 0, beats: own.at(-1)?.beats };
      });
      const kept = each.every(({ attached, discarded, frozen, freezes, silent }) => !attached || !(discarded || frozen || freezes || silent)) && !events.some(({ what }) => what.startsWith('detached'));
      const putAway = each.at(-1)!.discarded || each.at(-1)!.frozen;
      return {
        ok: kept && !putAway ? 'look' : kept,
        found: `of ${MINUTES} looks, ` + each.map(({ name, discarded, frozen, freezes, silent, beats }) =>
          `${name}: discarded in ${discarded}, frozen in ${frozen}${freezes ? ` (${freezes} times in all)` : ''}, no answer in ${silent}${beats === undefined ? '' : `, ${beats} timer beats of ${MINUTES * 60}`}`).join('; ')
          + (putAway ? '' : '. Chrome never put away the tab with no debugger either, so this shows little'),
        data: { samples, events },
      };
    }, A6B_LONGEST);
  },
};

const a7a: Test = {
  title: 'the page of one tab crashing',
  needsExtension: true,
  async run(kit) {
    const { url } = await kit.serve(html(`<title>A7</title>${COUNTER}`));
    // On a site of its own, or the process it crashes could hold one of the user's pages too.
    const site = url.replace('127.0.0.1', 'browserd-a7.localhost');
    const page = await kit.tab(site);
    const { tab } = await kit.ask('aTab', { url: site });
    const beside = await page.context().newPage();
    await beside.goto(url);
    const start = performance.now();
    let heard: number | undefined;
    page.on('crash', () => heard = ms(start));
    const step = errorOf(page.waitForSelector('#never', { timeout: 8000 }));
    void kit.ask('aCommand', { tab, method: 'Page.crash' }).catch(() => {});
    const error = await step;
    const took = ms(start);
    const other = await errorOf(beside.click('#count')) ?? 'works';
    const again = await errorOf(page.goto(site, { timeout: 5000 })) ?? 'works';
    const next = await page.context().newPage();
    const fresh = await errorOf(next.goto(site)) ?? await errorOf(next.click('#count')) ?? 'works';
    const events = (await asked(kit, tab)).map(({ what }) => what);
    await beside.close();
    await next.close();
    return {
      ok: heard !== undefined && took < 5000 && other === 'works' && fresh === 'works',
      found: `heard of in ${heard ?? 'NEVER'} ms, the step under way failed in ${took} ms with "${error}"; the session's other tab: ${other}; `
        + `the crashed tab opening a page again: ${again}; a new tab: ${fresh}`,
      data: { heard, took, error, events },
    };
  },
};

const a7b: Test = {
  title: 'pages that move the tab to another process',
  async run(kit) {
    const { url, other } = await kit.serve((request, response) => {
      if (request.url === '/alone')
        response.setHeader('cross-origin-opener-policy', 'same-origin');
      html(`<title>A7</title>${COUNTER}<a href="http://localhost:${request.socket.localPort}/">other site</a>`)(request, response);
    });
    const page = await kit.tab(url);
    let closed = 0;
    page.on('close', () => closed++);
    const moves: [string, () => Promise<unknown>, boolean][] = [
      ['a link to another site', async () => { await page.click('a'); await page.waitForURL(other); }, true],
      ['a page alone in its process', () => page.goto(`${url}alone`), true],
      ['about:blank', () => page.goto('about:blank'), false],
      ['a data: page', () => page.goto('data:text/html,<title>A7</title>'), false],
      ['example.com', () => page.goto('https://example.com/'), false],
      ['the first site', () => page.goto(url), true],
    ];
    const data = [];
    for (const [move, go, counts] of moves) {
      const start = performance.now();
      const error = await errorOf(go()) ?? await errorOf(counts ? page.click('#count') : page.title());
      data.push({ move, error, took: ms(start) });
    }
    const failed = data.filter(({ error }) => error);
    const neverEnded = failed.filter(({ error }) => error!.includes('Timeout'));
    return {
      ok: !closed && !neverEnded.length && !data.at(-1)!.error,
      found: `${data.length - failed.length} of ${data.length} moves worked on one page object, with a step after each, the slowest in ${Math.max(...data.map(({ took }) => took))} ms; `
        + `the page closed ${closed} times; failed: ${failed.map(({ move, error, took }) => `${move} in ${took} ms, "${error}"`).join('; ') || 'none'}`,
      data,
    };
  },
};

export const tests: { [row: string]: Test } = {
  a1,
  a2,
  a3a: frame('another extension puts a frame in the page as it loads', 'load'),
  a3b: frame('another extension puts a frame in at each field the agent fills', 'focus'),
  a3c: frame('the same in a sign-in form that is in a frame from another site', 'focus', true),
  a3d,
  a4,
  a5a,
  a5b,
  a5c,
  a6a,
  a6b,
  a7a,
  a7b,
};
