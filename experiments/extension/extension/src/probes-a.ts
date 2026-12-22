// What the tests of group A ask of the extension (../../tests/a.ts), each name starting with a. They touch only the
// test's own tabs, but for aShownPageSizes, which reads the size of the tab each window shows.

type Seen = { tab: number, at: number, what: string };
const idNow = new Map<number, number>(); // by the id the test knows, as a discarded tab can get a new one
let seen: Seen[] = [];

const LOCAL = /^http:\/\/(127\.0\.0\.1|localhost|[\w-]+\.localhost):\d+\/$/;

const knownAs = (tab: number | undefined) => [...idNow].find(([, now]) => now === tab)?.[0];

function note(tab: number | undefined, what: string): void {
  const known = knownAs(tab);
  if (known !== undefined)
    seen.push({ tab: known, at: Date.now(), what });
}

const onDetach = ({ tabId }: chrome.debugger.Debuggee, reason: string) => note(tabId, `detached: ${reason}`);
const onUpdated = (tabId: number, { discarded, frozen }: any) => {
  if (discarded !== undefined)
    note(tabId, `discarded: ${discarded}`);
  if (frozen !== undefined)
    note(tabId, `frozen: ${frozen}`);
};
const onReplaced = (added: number, removed: number) => {
  note(removed, `replaced by ${added}`);
  const known = knownAs(removed);
  if (known !== undefined)
    idNow.set(known, added);
};
const onRemoved = (tabId: number) => {
  idNow.delete(knownAs(tabId)!);
  if (!idNow.size)
    listen(false);
};

// A listener that stays on would start a stopped service worker.
function listen(on: boolean): void {
  const how = on ? 'addListener' : 'removeListener';
  chrome.debugger.onDetach[how](onDetach);
  chrome.tabs.onUpdated[how](onUpdated);
  chrome.tabs.onReplaced[how](onReplaced);
  chrome.tabs.onRemoved[how](onRemoved);
}

function take(tab: number): void {
  if (!idNow.size)
    listen(true);
  idNow.set(tab, tab);
}

function mine(tab: number): number {
  const now = idNow.get(tab);
  if (now === undefined)
    throw new Error(`tab ${tab} is not one of the test's`);
  return now;
}

export const probes: { [name: string]: (request: any) => Promise<unknown> } = {
  aTab: async ({ url }) => {
    if (!LOCAL.test(url))
      throw new Error(`${url} is not a test's own site`);
    const [tab] = await chrome.tabs.query({ url: `${url}*` });
    if (!tab)
      throw new Error(`no tab shows ${url}`);
    take(tab.id!);
    return { tab: tab.id };
  },
  aOpen: async ({ url, longest }) => {
    const { id } = await chrome.tabs.create({ url, active: false });
    take(id!);
    setTimeout(() => chrome.tabs.remove(idNow.get(id!) ?? id!).catch(() => {}), longest); // should its run stop before closing it
    return { tab: id };
  },
  aClose: async ({ tab }) => chrome.tabs.remove(mine(tab)),
  aState: async ({ tab }) => {
    const { url, status, active, discarded, frozen, autoDiscardable, width, height } = await chrome.tabs.get(mine(tab)) as any;
    return { url, status, active, discarded, frozen, autoDiscardable, width, height };
  },
  aGoto: async ({ tab, url }) => void await chrome.tabs.update(mine(tab), { url }),
  aReload: async ({ tab }) => chrome.tabs.reload(mine(tab)),
  aDiscard: async ({ tab }) => void await chrome.tabs.discard(mine(tab)),
  aNewEvents: async () => {
    const events = seen;
    seen = [];
    return { events };
  },
  aAttach: async ({ tab }) => chrome.debugger.attach({ tabId: mine(tab) }, '1.3'),
  aDetach: async ({ tab }) => chrome.debugger.detach({ tabId: mine(tab) }),
  aCommand: async ({ tab, method, params }) => chrome.debugger.sendCommand({ tabId: mine(tab) }, method, params),
  aShownPageSizes: async () => {
    const active = await chrome.tabs.query({ active: true });
    return { windows: active.map(({ windowId, width, height }) => ({ windowId, width, height })) };
  },
};
