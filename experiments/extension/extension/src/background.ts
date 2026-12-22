// The extension's service worker. It keeps one control socket open to the relay (../../relay.ts) and, when the relay
// asks for a session, opens a second socket that carries that session's CDP. Playwright's classes do the rest: a
// ClientSession can reach only the tabs it opened, and the tabs those opened.

import { Channel } from './channel';
import { ChromeListeners } from './chromeListeners';
import { ClientSession } from './clientSession';
import { TabRegistry } from './tabRegistry';
import { ADDRESS, TOKEN } from './config';
import { probes as a } from './probes-a';
import { probes as b } from './probes-b';
import { probes as c } from './probes-c';
import { probes as d } from './probes-d';
import { probes as e } from './probes-e';
import { probes as f } from './probes-f';
import { probes as h } from './probes-h';

const listeners = new ChromeListeners();
const registry = new TabRegistry(listeners);
const sessions = new Set<ClientSession>();
let control: WebSocket | undefined;
let retries = 0;
let retry: ReturnType<typeof setTimeout> | undefined;

// Each profile is its own browser to the relay, by a random id it keeps.
async function identity(): Promise<{ id: string }> {
  let { id } = await chrome.storage.local.get<{ id?: string }>('id');
  if (!id)
    await chrome.storage.local.set({ id: id = crypto.randomUUID().slice(0, 8) });
  return { id };
}

async function startSession(path: string): Promise<void> {
  await registry.ready;
  const session = new ClientSession(await Channel.open(`${ADDRESS}${path}?token=${TOKEN}`), registry, { background: true });
  sessions.add(session);
  listeners.setEnabled(true);
  session.onClose = () => {
    sessions.delete(session);
    const tabs = registry.tabIdsOf(session);
    void registry.releaseAll(session).then(() => tabs.map(async tab => {
      // Or a page with unsaved text asks "Leave site?" and stays. A discarded tab can have a new id.
      const discarded = await chrome.tabs.discard(tab).catch(() => undefined);
      await chrome.tabs.remove(discarded?.id ?? tab).catch(() => {});
    }));
    listeners.setEnabled(sessions.size > 0);
  };
  session.didInitialize();
}

// Which window has the focus and which tab each window shows, by id alone: nothing about the user's own pages.
async function screen(): Promise<object> {
  const windows = await chrome.windows.getAll();
  const active = await chrome.tabs.query({ active: true });
  return {
    windows: windows.map(({ id, focused, state }) => ({ id, focused, state })),
    active: active.map(({ id, windowId }) => ({ id, windowId })),
  };
}

const answers: { [name: string]: (request: any) => Promise<unknown> } = {
  ping: async () => ({}),
  session: ({ path }) => startSession(path),
  screen,
  // Loads the extension again from its folder, so a rebuilt one needs no click on chrome://extensions.
  reload: async () => void setTimeout(() => chrome.runtime.reload(), 100),
  ...a, ...b, ...c, ...d, ...e, ...f, ...h,
};

function connect(): void {
  clearTimeout(retry); // or an alarm during the retries starts a second chain of them
  if (control)
    return;
  const socket = control = new WebSocket(`${ADDRESS}/control?token=${TOKEN}`);
  socket.onopen = async () => {
    retries = 25;
    socket.send(JSON.stringify({ hello: await identity() }));
  };
  socket.onclose = () => {
    control = undefined;
    if (retries-- > 0)
      retry = setTimeout(connect, 1000); // a relay that restarts is found at once; one that stays away is left to the alarm
  };
  socket.onmessage = async event => {
    const request = JSON.parse(event.data);
    try {
      socket.send(JSON.stringify({ id: request.id, result: await answers[request.do](request) ?? {} }));
    } catch (error: any) {
      socket.send(JSON.stringify({ id: request.id, error: error.message }));
    }
  };
}

// Chrome stops an idle service worker and wakes it for an alarm, so this also finds a relay that started later.
chrome.alarms.onAlarm.addListener(connect);
// Chrome starts the worker with the browser only if something listens for this.
chrome.runtime.onStartup.addListener(connect);
void chrome.alarms.create('connect', { periodInMinutes: 0.5 });
connect();
