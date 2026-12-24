// What the tests of group H ask of the extension (../../tests/h.ts), each name starting with h.

const tried = (promise: Promise<unknown>) => promise.then(() => 'allowed', error => error.message);

export const probes: { [name: string]: (request: any) => Promise<unknown> } = {
  hTime: async ({ tabId, command: { method, params }, times }) => {
    const took = [];
    for (let i = 0; i < times; i++) {
      const start = performance.now();
      await chrome.debugger.sendCommand({ tabId }, method, params);
      took.push(performance.now() - start);
    }
    return { took };
  },

  hAttachAgain: async ({ tabId, targetId }) => {
    const again = {
      'attach by tab': await tried(chrome.debugger.attach({ tabId }, '1.3')),
      'attach by target': await tried(chrome.debugger.attach({ targetId }, '1.3')),
      'Target.attachToTarget': await tried(chrome.debugger.sendCommand({ tabId }, 'Target.attachToTarget', { targetId, flatten: true })),
      'Target.attachToBrowserTarget': await tried(chrome.debugger.sendCommand({ tabId }, 'Target.attachToBrowserTarget')),
    };
    if (again['attach by target'] === 'allowed')
      await chrome.debugger.detach({ targetId });
    return again;
  },

  hDownload: ({ from }) => new Promise((resolve, reject) => {
    const created = async ({ id, url }: chrome.downloads.DownloadItem) => {
      if (!url.startsWith(from))
        return;
      stop();
      await chrome.downloads.cancel(id);
      await chrome.downloads.removeFile(id).catch(() => {}); // a small file can be whole before it is cancelled
      await chrome.downloads.erase({ id });
      resolve(undefined);
    };
    const stop = () => {
      clearTimeout(timer);
      chrome.downloads.onCreated.removeListener(created);
    };
    const timer = setTimeout(() => {
      stop();
      reject(new Error('no download in 5 s'));
    }, 5_000);
    chrome.downloads.onCreated.addListener(created);
  }),
};
