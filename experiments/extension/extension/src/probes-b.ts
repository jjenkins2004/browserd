// What the tests of group B ask of the extension (../../tests/b.ts), each name starting with b.

const ALLOWED_CALLS = ['windows.create', 'windows.update', 'windows.remove', 'windows.getLastFocused',
  'tabs.create', 'tabs.update', 'tabs.move', 'tabs.remove'];
const PRIVATE = ['url', 'pendingUrl', 'title', 'favIconUrl'];
const LOCAL = /^http:\/\/(127\.0\.0\.1|localhost):\d+\//;

const withoutContent = (value: unknown) => JSON.parse(JSON.stringify(value ?? {}, (key, inner) => PRIVATE.includes(key) ? undefined : inner));

type Seen = { at: number, what: string, tab?: number, window?: number, type?: string };
const NO_WINDOW = chrome.windows.WINDOW_ID_NONE;
let seen: Seen[] = [];
let stopping: ReturnType<typeof setTimeout> | undefined;
let putBackSite: string | undefined;
let staysMinimised: number[] = [];
let focusedBefore: number = NO_WINDOW;
let focusedNow: number = NO_WINDOW;
const shownTab = new Map<number, number>();
const tabItHid = new Map<number, number | undefined>();

const note = (what: string, more: object) => void seen.push({ at: Date.now(), what, ...more });

const LISTENERS: [event: chrome.events.Event<any>, listener: (...args: any[]) => void][] = [
  [chrome.tabs.onCreated, ({ id, windowId, active }) => active && note('tab opened in front', { tab: id, window: windowId })],
  [chrome.tabs.onActivated, ({ tabId, windowId }) => {
    note('tab in front', { tab: tabId, window: windowId });
    tabItHid.set(tabId, shownTab.get(windowId));
    shownTab.set(windowId, tabId);
  }],
  [chrome.windows.onCreated, ({ id, type }) => note('window opened', { window: id, type })],
  [chrome.windows.onFocusChanged, id => {
    note('window focused', { window: id });
    [focusedBefore, focusedNow] = [focusedNow, id];
  }],
  // tabs.onCreated names the tab in front as the opener, not the page that opened it.
  [chrome.webNavigation.onCreatedNavigationTarget, ({ tabId, url }) => putBackSite && url.startsWith(putBackSite) && void putBack(tabId)],
];

async function watch(): Promise<void> {
  stop();
  for (const { id, windowId } of await chrome.tabs.query({ active: true }))
    shownTab.set(windowId, id!);
  focusedBefore = NO_WINDOW;
  focusedNow = (await chrome.windows.getAll()).find(({ focused }) => focused)?.id ?? NO_WINDOW;
  for (const [event, listener] of LISTENERS)
    event.addListener(listener);
  stopping = setTimeout(stop, 300_000); // should its test end without stopping it
}

function stop(): void {
  clearTimeout(stopping);
  for (const [event, listener] of LISTENERS)
    event.removeListener(listener);
  seen = [];
  shownTab.clear();
  tabItHid.clear();
}

async function putBack(tabId: number): Promise<void> {
  const { windowId } = await chrome.tabs.get(tabId);
  const { type, state } = await chrome.windows.get(windowId);
  const was = tabItHid.get(tabId);
  const before = focusedNow === windowId ? focusedBefore : focusedNow;
  // The state is checked because minimising a minimised window shows it.
  if (type === 'popup' || (staysMinimised.includes(windowId) && state !== 'minimized')) {
    await chrome.windows.update(windowId, { state: 'minimized' });
    if (before !== NO_WINDOW)
      await chrome.windows.update(before, { focused: true });
  } else if (was !== undefined && !staysMinimised.includes(windowId)) {
    await chrome.tabs.update(was, { active: true });
  }
}

export const probes: { [name: string]: (request: any) => Promise<unknown> } = {
  bWatch: async request => {
    await watch();
    ({ putBackSite, staysMinimised = [] } = request);
  },
  bStop: async () => stop(),
  bSeen: async () => {
    const taken = seen;
    seen = [];
    return { seen: taken };
  },
  bCall: async ({ name, args }) => {
    if (!ALLOWED_CALLS.includes(name))
      throw new Error(`${name} is not one of the calls a test may make`);
    const [api, method] = name.split('.');
    return withoutContent(await (chrome as any)[api][method](...args));
  },
  bTabs: async ({ url }) => {
    if (!LOCAL.test(url))
      throw new Error('only a test\'s own site');
    return { tabs: withoutContent(await chrome.tabs.query({ url: `${url}*` })) };
  },
};
