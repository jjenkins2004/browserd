// Clicks, and has the session open in a hidden tab what the click's link or window.open would have opened. Chrome comes to
// the front for any tab a page opens, and not for one the session opens.

import { setTimeout as sleep } from 'node:timers/promises';
import type { Page } from 'playwright-core';

type Wanted = { url: string, referer?: string };
type TakenOver = { wantedTabs: Wanted[], letGo(): Wanted[] };
const LISTEN_MS = 1000;

function takeOver(): void {
  const page = window as unknown as TakenOver;
  const open = window.open;
  const named = new Set<string>(); // the popups the page opens by a name, which a link may then load into
  page.wantedTabs = [];
  const want = (url: string, noReferrer: boolean) => {
    // Another site gets no address of this page, which may be private. A click would send it the origin at most.
    page.wantedTabs.push({ url, referer: noReferrer || new URL(url).origin !== location.origin ? undefined : location.href });
  };
  const onClick = (event: Event) => {
    const link = event.composedPath().find(node => (node instanceof HTMLAnchorElement || node instanceof HTMLAreaElement) && node.href) as HTMLAnchorElement | undefined;
    const target = link?.target || document.querySelector<HTMLBaseElement>('base[target]')?.target;
    const stays = !target || /^_(self|parent|top)$/i.test(target) || target === window.name || target in window || named.has(target); // a frame's name is in window
    if (!link || event.defaultPrevented || stays || link.hasAttribute('download') || !/^https?:/.test(link.href))
      return;
    event.preventDefault();
    want(link.href, link.relList.contains('noreferrer'));
  };
  addEventListener('click', onClick); // last on the window, so the page's own listeners can have cancelled the click
  window.open = (url, name, features) => {
    const address = url ? new URL(url, document.baseURI).href : '';
    // One with a size, a name or no address yet is left to the page, which may go on talking to it.
    if (String(features ?? '').replace(/noopener|noreferrer|[\s,]/gi, '') || (name && String(name).toLowerCase() !== '_blank') || !/^https?:/.test(address)) {
      if (String(name).toLowerCase() !== '_blank')
        named.add(String(name));
      return open.call(window, url, name, features);
    }
    want(address, /noreferrer/i.test(String(features ?? '')));
    return null;
  };
  page.letGo = () => {
    clearTimeout(unreached);
    removeEventListener('click', onClick);
    window.open = open;
    return page.wantedTabs.splice(0);
  };
  const unreached = setTimeout(page.letGo, 60_000); // the session can lose the tab before it lets go
  addEventListener('pagehide', page.letGo, { once: true }); // Back can bring this page up again as it was
}

export async function clickOpeningHidden(page: Page, selector: string): Promise<void> {
  const openWanted = async (take: () => Wanted[]) => {
    const wanted = await page.evaluate(take).catch(() => []); // the click took the page elsewhere
    for (const { url, referer } of wanted)
      await (await page.context().newPage()).goto(url, { referer, waitUntil: 'domcontentloaded' });
    return wanted.length;
  };
  await page.evaluate(takeOver);
  try {
    await page.click(selector);
    for (const end = Date.now() + LISTEN_MS; Date.now() < end; await sleep(50)) {
      if (await openWanted(() => (window as unknown as TakenOver).wantedTabs.splice(0)))
        break;
    }
  } finally {
    await openWanted(() => (window as unknown as TakenOver).letGo());
  }
}
