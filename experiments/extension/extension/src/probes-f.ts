// What the tests of group F ask of the extension (../../tests/f.ts), each name starting with f.

import { checkCdpMethod } from './cdpPolicy';

// Keeps a wrong id from touching the user's tabs, except one on a local server.
function checked(tab: chrome.tabs.Tab): chrome.tabs.Tab {
  const { hostname } = new URL(tab.pendingUrl || tab.url!);
  if (hostname !== '127.0.0.1' && hostname !== 'localhost' && !hostname.endsWith('.localhost'))
    throw new Error(`tab ${tab.id} is not a test's`);
  return tab;
}

const ours = async (id: number) => checked(await chrome.tabs.get(id));

const about = ({ id, windowId, index, active, pinned, discarded, groupId, openerTabId, url, title }: chrome.tabs.Tab) =>
  ({ id, windowId, index, active, pinned, discarded, groupId, openerTabId, url, title });

const MARK = '🙋';
const marked = new Set<number>();
const attention: { tab: number, event: string, at: number }[] = [];

// Runs in the page, so it can use nothing outside itself.
function markTitle(mark: string | undefined): void {
  const world = globalThis as { unmark?: () => void };
  world.unmark?.();
  world.unmark = undefined;
  if (!mark)
    return;
  const bare = () => document.title.replaceAll(mark, '').trim();
  const titled = !!document.querySelector('title');
  let times = 0;
  const put = () => {
    if (!document.title.startsWith(mark) && ++times <= 50) // a page may keep putting its own back
      document.title = `${mark} ${bare()}`;
  };
  const observer = new MutationObserver(put);
  observer.observe(document.documentElement, { childList: true, characterData: true, subtree: true });
  put();
  world.unmark = () => {
    observer.disconnect();
    document.title = bare();
    if (!titled && !document.title)
      document.querySelector('title')?.remove();
  };
}

const setMark = (tabId: number, mark?: string) =>
  chrome.scripting.executeScript({ target: { tabId }, func: markTitle, args: [mark ?? null] as any, injectImmediately: true });

// Listened for only while a tab is marked, as each event wakes the service worker, whose life e1 measures.
const markAgain = (tab: number, { status }: { status?: string }) => {
  if (status && marked.has(tab))
    void setMark(tab, MARK).catch(() => {});
};

chrome.notifications.onClicked.addListener(async id => {
  if (!id.startsWith('f'))
    return;
  const tab = await ours(Number(id.slice(1)));
  const { state } = await chrome.windows.get(tab.windowId);
  await chrome.tabs.update(tab.id!, { active: true });
  await chrome.windows.update(tab.windowId, { focused: true, ...state === 'minimized' && { state: 'normal' } });
  attention.push({ tab: tab.id!, event: 'clicked', at: Date.now() });
});
chrome.notifications.onClosed.addListener((id, byUser) => {
  if (id.startsWith('f'))
    attention.push({ tab: Number(id.slice(1)), event: byUser ? 'closed by the user' : 'closed', at: Date.now() });
});

export const probes: { [name: string]: (request: any) => Promise<unknown> } = {
  fOpen: async ({ url, openerTabId }) => {
    const { id } = await chrome.tabs.create({ url, active: false, openerTabId });
    while ((await ours(id!)).status !== 'complete')
      await new Promise(resolve => setTimeout(resolve, 50));
    const target = (await chrome.debugger.getTargets()).find(({ tabId }) => tabId === id);
    return { tab: id, target: target!.id, extension: chrome.runtime.id };
  },
  fAllows: async ({ method, params }) => {
    try {
      checkCdpMethod(method, params);
      return { allowed: true };
    } catch {
      return { allowed: false };
    }
  },
  fFind: async ({ url }) => (await chrome.tabs.query({ url: `${url}*` })).map(checked).map(about),
  fTab: async ({ tab, call, args = [] }) => {
    await ours(tab);
    const done = await (call === 'group' ? chrome.tabs.group({ tabIds: tab }) : (chrome.tabs as any)[call](tab, ...args));
    return done?.id ? about(done) : {};
  },
  fNewWindow: async ({ tab }) => {
    await ours(tab);
    return { window: (await chrome.windows.create({ tabId: tab, focused: false }))!.id };
  },
  fRead: async ({ tab }) => {
    const found = await ours(tab);
    const [{ result }] = await chrome.scripting.executeScript({ target: { tabId: tab }, func: () => ({
      text: document.body.innerText,
      // The user's local servers share the host, and so its cookies.
      cookies: document.cookie.split('; ').filter(cookie => cookie.startsWith('f2')),
      stored: Object.keys(localStorage),
      saw: document.documentElement.dataset.saw ?? '',
    }) });
    return { ...about(found), ...result };
  },

  fBadge: async ({ tab }) => {
    await ours(tab);
    await chrome.action.setBadgeText({ tabId: tab, text: '!' });
    await chrome.action.setBadgeBackgroundColor({ tabId: tab, color: '#D93025' });
    // A tab's own badge shows only while that tab does.
    await chrome.action.setBadgeText({ text: '1' });
    await chrome.action.setBadgeBackgroundColor({ color: '#D93025' });
    return await chrome.action.getUserSettings();
  },
  fMark: async ({ tab }) => {
    await ours(tab);
    marked.add(tab);
    chrome.tabs.onUpdated.addListener(markAgain);
    await setMark(tab, MARK);
  },
  fNotify: async ({ tab, message }) => {
    await ours(tab);
    const canvas = new OffscreenCanvas(128, 128);
    const context = canvas.getContext('2d')!;
    context.fillStyle = '#D93025';
    context.fillRect(0, 0, 128, 128);
    const bytes = new Uint8Array(await (await canvas.convertToBlob()).arrayBuffer());
    await chrome.notifications.create(`f${tab}`, { type: 'basic', title: 'An agent needs you', message, requireInteraction: true,
      iconUrl: `data:image/png;base64,${btoa(String.fromCharCode(...bytes))}` });
    return { allowed: await chrome.notifications.getPermissionLevel() };
  },
  fClear: async ({ tab }) => {
    marked.delete(tab);
    if (!marked.size)
      chrome.tabs.onUpdated.removeListener(markAgain);
    await chrome.action.setBadgeText({ text: '' });
    await chrome.notifications.clear(`f${tab}`);
    await ours(tab); // last, as the user may have closed it
    await setMark(tab);
    await chrome.action.setBadgeText({ tabId: tab, text: '' });
  },
  fRaised: async ({ tab }) => ({
    title: (await ours(tab)).title,
    badge: [await chrome.action.getBadgeText({ tabId: tab }), await chrome.action.getBadgeText({})],
    notification: `f${tab}` in await chrome.notifications.getAll(),
    events: attention.filter(event => event.tab === tab),
  }),
};
