// What the tests of group E ask of the extension (../../tests/e.ts), each name starting with e.

type Worker = { id: string, started: number, woke?: string };

const thisWorker: Worker = { id: crypto.randomUUID().slice(0, 8), started: Date.now() };
const workersSinceBrowserStart: Promise<Worker[]> = chrome.storage.session.get<{ eWorkers?: Worker[] }>('eWorkers').then(async ({ eWorkers = [] }) => {
  const workers = [...eWorkers, thisWorker];
  await chrome.storage.session.set({ eWorkers: workers });
  return workers;
});

chrome.runtime.onStartup.addListener(() => void (thisWorker.woke ??= 'the browser starting'));
chrome.runtime.onInstalled.addListener(({ reason }) => void (thisWorker.woke ??= `onInstalled, ${reason}`));
chrome.alarms.onAlarm.addListener(() => void (thisWorker.woke ??= 'the alarm'));

function tabsOfTestSite(url: string): Promise<chrome.tabs.Tab[]> {
  if (!/^http:\/\/127\.0\.0\.1:\d+\/$/.test(url))
    throw new Error(`${url} is not a test's own site`);
  return chrome.tabs.query({ url: `${url}*` });
}

const closeTabs = async (url: string) => chrome.tabs.remove((await tabsOfTestSite(url)).map(({ id }) => id!));
// An alarm outlives the worker, and the run too when it is stopped halfway.
chrome.alarms.onAlarm.addListener(({ name }) => void (name.startsWith('http://127.0.0.1:') && closeTabs(name)));

async function timeEcho(url: string, size: number): Promise<object> {
  if (!/^ws:\/\/(127\.0\.0\.1|localhost|\[::1\]):\d+\/$/.test(url))
    throw new Error(`${url} is not on this Mac`);
  const start = performance.now();
  const ms = () => Math.round(performance.now() - start);
  const ws = new WebSocket(url);
  const found: { openedMs?: number, echoedSize?: number, endedMs?: number, closeCode?: number } = {};
  await new Promise<void>(resolve => {
    setTimeout(resolve, 60_000);
    ws.onopen = () => {
      found.openedMs = ms();
      ws.send('x'.repeat(size));
    };
    ws.onmessage = ({ data }) => {
      Object.assign(found, { echoedSize: data.length, endedMs: ms() });
      resolve();
    };
    ws.onclose = ({ code }) => {
      Object.assign(found, { closeCode: code, endedMs: ms() });
      resolve();
    };
  });
  ws.onclose = null;
  ws.close();
  return found;
}

export const probes: { [name: string]: (request: any) => Promise<unknown> } = {
  eWorker: async () => ({ ...thisWorker, workers: await workersSinceBrowserStart }),
  eHang: async ({ ms }) => {
    // Chrome kills a worker that answers nothing for 30 s, and an extension has no other way to have its own killed.
    for (const end = Date.now() + ms; Date.now() < end;);
  },
  eHoldAlarm: ({ minutes }) => chrome.alarms.create('connect', { delayInMinutes: minutes, periodInMinutes: 0.5 }),
  eTabs: async ({ url }) => {
    const tabs = await tabsOfTestSite(url);
    const debugged = new Set((await chrome.debugger.getTargets()).filter(({ attached }) => attached).map(({ tabId }) => tabId));
    return tabs.map(({ id, url, discarded }) => ({ id, url, discarded, attached: debugged.has(id) }));
  },
  eCloseTabs: ({ url }) => closeTabs(url),
  eCloseTabsIn: ({ url, minutes }) => chrome.alarms.create(url, { delayInMinutes: minutes }),
  eTimeEcho: ({ url, size = 1 }) => timeEcho(url, size),
  eLocalNetwork: async ({ names }) => Object.fromEntries(await Promise.all(names.map(async (name: string) =>
    [name, await navigator.permissions.query({ name: name as PermissionName }).then(({ state }) => state, () => 'unknown')]))),
  eProfile: async () => ({
    id: (await chrome.storage.local.get('id')).id,
    agent: navigator.userAgent,
    hasIdentityApi: 'identity' in chrome,
  }),
};
