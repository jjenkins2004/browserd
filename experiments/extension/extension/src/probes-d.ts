// What the tests of group D ask of the extension (../../tests/d.ts), each name starting with d.

const LONGEST = 60_000; // ms a tab stays, should its test stop before closing it
const opened = new Set<number>(); // the tabs dOpen made; the probes that take a tab reach no other

function own(tab: number): { tabId: number } {
  if (!opened.has(tab))
    throw new Error(`dOpen did not open tab ${tab}`);
  return { tabId: tab };
}

async function close(tab: number): Promise<void> {
  if (!opened.has(tab))
    return;
  await chrome.tabs.remove(tab);
  opened.delete(tab);
}

// Runs in a page, from dSee or from Playwright's evaluate: what the page answered with, which of the phrases (given in
// lower case) it shows, and the addresses of its larger frames.
export function seen(phrases: string[]) {
  const text = `${document.title}\n${document.body?.innerText ?? ''}`;
  const [navigation] = performance.getEntriesByType('navigation') as any[];
  return {
    status: navigation?.responseStatus as number | undefined,
    title: document.title,
    address: location.href,
    length: text.length,
    phrases: phrases.filter(phrase => text.toLowerCase().includes(phrase)),
    // Leaves out reCAPTCHA's badge, 256 by 60, which sits on pages that challenge no one, and its challenge until it opens.
    frames: [...document.querySelectorAll('iframe')].filter(frame => frame.offsetWidth > 200 && frame.offsetHeight > 60
        && getComputedStyle(frame).visibility === 'visible')
        .map(({ src }) => src.split('?')[0]),
  };
}

export const probes: { [name: string]: (request: any) => Promise<unknown> } = {
  dId: async () => ({ id: chrome.runtime.id }),
  // A background tab outside any session: no debugger is on it until dAttach.
  dOpen: async ({ url }) => {
    const { id } = await chrome.tabs.create({ url, active: false });
    opened.add(id!);
    setTimeout(() => close(id!).catch(() => {}), LONGEST);
    return { tab: id };
  },
  dClose: ({ tab }) => close(tab),
  dAttach: ({ tab }) => chrome.debugger.attach(own(tab), '1.3'),
  dEnable: ({ tab }) => chrome.debugger.sendCommand(own(tab), 'Runtime.enable'),
  dSee: async ({ tab, phrases }) => (await chrome.scripting.executeScript({ target: own(tab), func: seen, args: [phrases] }))[0].result,
  // Takes the debugger off a session's tab and leaves the tab open. The tab is found by its address on the test's site.
  dLetGo: async ({ url }) => {
    if (!url.startsWith('http://127.0.0.1:'))
      throw new Error(`${url} is not a test's own page`);
    const [tab] = await chrome.tabs.query({ url: `${url}*` });
    await chrome.debugger.detach({ tabId: tab.id });
  },
};
