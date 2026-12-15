// One headless Chrome for a whole run, and the foreground and background tabs the runs act in.
//
// Playwright's own launch makes every tab visible: it turns on focus emulation for each page, and Chrome then reports
// even a background tab as visible. So Chrome is started here, in new headless mode (no window, no focus change), and
// Playwright attaches with connectOverCDP's noDefaults, which skips focus emulation in the default context. A
// foreground tab gets focus emulation back by hand; a background tab never does.
import { chromium, type Browser, type BrowserContext, type CDPSession, type Page } from 'playwright-core';
import { spawn, execFileSync, type ChildProcess } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

export type TabMode = 'fg' | 'bg';

// The switches Playwright's own launch passes that keep Chrome quiet (no updates, sync, keychain prompts), minus
// the three that turn off background throttling, which this bench exists to see.
const FLAGS = [
  '--headless', '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check',
  '--allow-pre-commit-input', // browserd's own: without it a background tab drops input until it first draws
  '--disable-background-networking', '--disable-component-update', '--disable-default-apps', '--disable-extensions',
  '--disable-sync', '--disable-breakpad', '--metrics-recording-only', '--no-service-autorun', '--mute-audio',
  '--disable-search-engine-choice-screen', '--password-store=basic', '--use-mock-keychain',
  '--window-size=1280,900', // a desktop layout: new headless's default 800x600 gets sites' narrow ones
];

/** The app in front on macOS, so a launch can prove it took no focus. */
export function frontmost(): string {
  return execFileSync('osascript', ['-e', 'tell application "System Events" to name of first application process whose frontmost is true'])
    .toString().trim();
}

export class Chrome {
  browser!: Browser;
  context!: BrowserContext;
  cdp!: CDPSession;
  downloads!: string;
  private proc!: ChildProcess;
  private dir!: string;
  private opening: Promise<unknown> = Promise.resolve();

  /** Starts Chrome and refuses to go on if the app in front changed. */
  static async start(): Promise<Chrome> {
    const chrome = new Chrome();
    const before = frontmost();
    chrome.dir = mkdtempSync(join(tmpdir(), 'wait-bench-'));
    chrome.downloads = join(chrome.dir, 'downloads');
    chrome.proc = spawn(chromium.executablePath(), [...FLAGS, `--user-data-dir=${chrome.dir}`, 'about:blank'],
      { stdio: ['ignore', 'ignore', 'pipe'] });
    try {
      const ws = await new Promise<string>((resolve, reject) => {
        let text = '';
        chrome.proc.stderr!.on('data', (d) => {
          text += d;
          const m = text.match(/DevTools listening on (ws:\S+)/);
          if (m) resolve(m[1]);
        });
        chrome.proc.on('exit', () => reject(new Error('Chrome exited before it listened: ' + text.slice(-500))));
      });
      chrome.browser = await chromium.connectOverCDP(ws, { noDefaults: true });
      chrome.context = chrome.browser.contexts()[0];
      chrome.cdp = await chrome.browser.newBrowserCDPSession();
      await chrome.cdp.send('Browser.setDownloadBehavior', { behavior: 'allowAndName', downloadPath: chrome.downloads, eventsEnabled: true });
    } catch (e) {
      await chrome.close();
      throw e;
    }
    const after = frontmost();
    if (after !== before) {
      await chrome.close();
      throw new Error(`the app in front changed from ${before} to ${after} when Chrome started`);
    }
    return chrome;
  }

  /**
   * A tab to run in. fg: a window of its own, with focus emulation. bg: a background tab behind a blank tab in a
   * window of its own, so no other run's tab closing can bring it to the front. Tabs are opened one at a time,
   * since Chrome puts a background tab in whichever window was last active.
   */
  async open(mode: TabMode): Promise<{ page: Page; close: () => Promise<void> }> {
    const opened = this.opening.then(() => this.openNow(mode));
    this.opening = opened.catch(() => undefined);
    return opened;
  }

  private async openNow(mode: TabMode) {
    const pages: Page[] = [];
    const create = async (params: object) => {
      const [page, { targetId }] = await Promise.all([
        // A tab Target.createTarget makes has no opener; another run's popup does, and must not be taken for it.
        this.context.waitForEvent('page', { predicate: async (p) => !(await p.opener()) }),
        this.cdp.send('Target.createTarget', { url: 'about:blank', ...params }),
      ]);
      pages.push(page);
      return targetId;
    };
    const holder = await create({ newWindow: true });
    // A background tab opens in Chrome's last active window, not always the holder's; in another run's window it would
    // come to the front when that run closes its own tab. So it must share the holder's window, or is made again.
    const windowOf = async (targetId: string) => (await this.cdp.send('Browser.getWindowForTarget', { targetId })).windowId;
    for (let tries = 0; mode === 'bg'; tries++) {
      const tab = await create({ background: true });
      if (await windowOf(tab) === await windowOf(holder)) break;
      await pages.pop()!.close();
      if (tries === 4) throw new Error("a background tab never opened in its holder's window");
    }
    const page = pages[pages.length - 1];
    if (mode === 'fg') await (await this.context.newCDPSession(page)).send('Emulation.setFocusEmulationEnabled', { enabled: true });
    // The run's own tab first, then the blank one holding its window, so the run's tab is never brought forward.
    const close = async () => { for (const p of pages.reverse()) await p.close().catch(() => undefined); };
    return { page, close };
  }

  async close() {
    await this.browser?.close().catch(() => undefined);
    if (this.proc && this.proc.exitCode === null) {
      const exited = new Promise((r) => this.proc.once('exit', r));
      this.proc.kill('SIGTERM');
      await Promise.race([exited, new Promise((r) => setTimeout(r, 3000))]);
      if (this.proc.exitCode === null) this.proc.kill('SIGKILL');
    }
    rmSync(this.dir, { recursive: true, force: true });
  }
}
