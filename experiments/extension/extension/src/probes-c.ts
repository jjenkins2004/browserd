// What the tests of group C ask of the extension (../../tests/c4.ts), each name starting with c. `site` is always
// the address of a test's own local site, on a port no page of the user's has, so no other tab or download is looked at.

import { checkCdpMethod } from './cdpPolicy';

const downloads = new Set<number>(); // the test's own, by id; no request names one, so none can name another
const tabs = new Set<number>(); // the tests' own: opened here, or on a test's site
let heard: { at: number, what: string, [more: string]: any }[] = [];
let stopListening = () => {};
let forgetting: ReturnType<typeof setTimeout> | undefined;

function receiveFiles(): void {
  const receive = ({ mark, sent }: any, _: unknown, answer: () => void) => {
    chrome.runtime.onMessage.removeListener(receive);
    const target = document.querySelector(`[${mark}]`);
    if (!target)
      return;
    const dataTransfer = new DataTransfer();
    for (const { blob, name, lastModified } of sent)
      dataTransfer.items.add(new File([blob], name, { lastModified }));
    if (target instanceof HTMLInputElement) {
      target.files = dataTransfer.files;
      for (const name of ['input', 'change'])
        target.dispatchEvent(new Event(name, { bubbles: true, composed: true }));
    } else {
      for (const name of ['dragenter', 'dragover', 'drop'])
        target.dispatchEvent(new DragEvent(name, { bubbles: true, cancelable: true, composed: true, dataTransfer }));
    }
    answer();
  };
  chrome.runtime.onMessage.addListener(receive);
}

function own(tab: number): { tabId: number } {
  if (!tabs.has(tab))
    throw new Error(`tab ${tab} is not a test's`);
  return { tabId: tab };
}

function checkLocal(site: string): void {
  if (!/^http:\/\/(127\.0\.0\.1|localhost):\d+\//.test(site))
    throw new Error(`${site} is not a test's site`);
}

export const probes: { [name: string]: (request: any) => Promise<unknown> } = {
  cOpen: async ({ url }) => {
    const { id } = await chrome.tabs.create({ url, active: false });
    tabs.add(id!);
    setTimeout(() => chrome.tabs.remove(id!).catch(() => {}), 180_000); // should its test stop before closing it
    return { tab: id };
  },
  cClose: async ({ tab }) => chrome.tabs.remove(own(tab).tabId),
  cTabs: async ({ site }) => {
    checkLocal(site);
    const found = await chrome.tabs.query({ url: `${site}*` });
    return await Promise.all(found.map(async ({ id }) => {
      tabs.add(id!);
      return { id, zoom: await chrome.tabs.getZoom(id!) };
    }));
  },
  cAttach: async ({ tab }) => chrome.debugger.attach(own(tab), '1.3'),
  cCdp: async ({ tab, method, params }) => {
    checkCdpMethod(method);
    return await chrome.debugger.sendCommand(own(tab), method, params);
  },

  cFileAccess: async () => ({ on: await chrome.extension.isAllowedFileSchemeAccess() }),

  // Without "message_serialization": "structured_clone" in the manifest, a Blob arrives as {}.
  cGive: async ({ tab, mark, files }) => {
    const sent = await Promise.all(files.map(async ({ url, ...file }: any) => ({ ...file, blob: await (await fetch(url)).blob() })));
    await chrome.scripting.executeScript({ target: { ...own(tab), allFrames: true }, func: receiveFiles });
    await chrome.tabs.sendMessage(tab, { mark, sent });
  },

  cListen: async ({ tab, site, events, folder }) => {
    checkLocal(site);
    stopListening();
    heard = [];
    const note = (what: string, more: object) => heard.push({ at: Date.now(), what, ...more });
    const ours = ({ url }: chrome.downloads.DownloadItem) => url.replace(/^blob:/, '').startsWith(site);
    const onEvent = (source: chrome.debugger.DebuggerSession, method: string, params?: object) => {
      if (source.tabId === tab && events.some((start: string) => method.startsWith(start)))
        note(method, { params });
    };
    const onCreated = (item: chrome.downloads.DownloadItem) => {
      if (ours(item)) {
        downloads.add(item.id);
        note('created', { item });
      }
    };
    const onChanged = (delta: chrome.downloads.DownloadDelta) => {
      if (downloads.has(delta.id))
        note('changed', { delta });
    };
    const onNaming = (item: chrome.downloads.DownloadItem, suggest: (name?: chrome.downloads.FilenameSuggestion) => void) =>
      suggest(ours(item) ? { filename: `${folder}/${item.filename}` } : undefined);
    chrome.debugger.onEvent.addListener(onEvent);
    chrome.downloads.onCreated.addListener(onCreated);
    chrome.downloads.onChanged.addListener(onChanged);
    if (folder)
      chrome.downloads.onDeterminingFilename.addListener(onNaming);
    stopListening = () => {
      chrome.debugger.onEvent.removeListener(onEvent);
      chrome.downloads.onCreated.removeListener(onCreated);
      chrome.downloads.onChanged.removeListener(onChanged);
      chrome.downloads.onDeterminingFilename.removeListener(onNaming);
    };
    clearTimeout(forgetting);
    forgetting = setTimeout(() => { stopListening(); void probes.cForget({}); }, 180_000); // should its test stop first
  },
  cHeard: async () => heard,
  cStopListening: async () => stopListening(),

  cDownload: async ({ url }) => void downloads.add(await chrome.downloads.download({ url, saveAs: false })),
  cDownloads: async () => Promise.all([...downloads].map(async id => (await chrome.downloads.search({ id }))[0])),
  cForget: async () => {
    clearTimeout(forgetting);
    for (const id of downloads) {
      await chrome.downloads.cancel(id).catch(() => {});
      await chrome.downloads.removeFile(id).catch(() => {}); // it has none if it never ended
      await chrome.downloads.erase({ id });
    }
    downloads.clear();
  },
};
