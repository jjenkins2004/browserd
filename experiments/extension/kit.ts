// What every test uses: the relay, a session in the browser under test, a local site, and whether the screen moved.

import { execFileSync, spawn } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { chromium, type Browser, type Page } from 'playwright-core';
import { ADDRESS, TOKEN } from './config.ts';

const HTTP = ADDRESS.replace('ws:', 'http:');

export type Found = {
  ok: boolean | 'look'; // 'look': it ran, and a person has to judge
  found: string; // one line, with its numbers
  data?: unknown; // the measurements, for the results file
};
export type Test = {
  title: string;
  user?: string; // what the user must do or watch
  needsExtension?: boolean; // nothing to compare over a debugging port, so --compare leaves it out
  longest?: number; // ms it may take in place of 3 minutes; a test that sets it runs only when its row is named
  run(kit: Kit): Promise<Found>;
};
export type Target = { id: string, brand: 'chrome' | 'port' };

export async function targets(): Promise<Target[]> {
  const browsers: { id: string }[] = await (await fetch(`${HTTP}/browsers?token=${TOKEN}`)).json();
  return browsers.map((browser): Target => ({ ...browser, brand: 'chrome' }));
}

export class Kit {
  readonly target: Target;
  private _endpoint: string;
  private _closing: (() => Promise<unknown>)[] = [];

  constructor(target: Target, endpoint = `${ADDRESS}/cdp/${target.id}?token=${TOKEN}`) {
    this.target = target;
    this._endpoint = endpoint;
  }

  // One request to the extension: background.ts's own answers, or a probe of the test's group.
  async ask(what: string, more: object = {}): Promise<any> {
    const response = await fetch(`${HTTP}/ask/${this.target.id}?token=${TOKEN}`, { method: 'POST', body: JSON.stringify({ do: what, ...more }) });
    const body: any = await response.json();
    if (!response.ok)
      throw new Error(body.error);
    return body;
  }

  // A new session: a browser that holds only its own tabs. noDefaults leaves out Playwright's download handling, default
  // fonts and media emulation, but not focus emulation, which playwright-core 1.66 turns on for every page either way.
  async session({ noDefaults = false } = {}): Promise<Browser> {
    const browser = await chromium.connectOverCDP(this._endpoint, { noDefaults });
    this._closing.push(() => browser.close());
    return browser;
  }

  // A background tab in a session of its own.
  async tab(url?: string, options?: { noDefaults: boolean }): Promise<Page> {
    const page = await (await this.session(options)).contexts()[0].newPage();
    // Over a debugging port it would outlive its session. Playwright waits without end for a tab that will not close.
    this._closing.push(() => Promise.race([page.close(), sleep(5000)]));
    page.setDefaultTimeout(10_000);
    if (url)
      await page.goto(url);
    return page;
  }

  // A local site for this test. `url` and `other` reach the same pages as two different sites.
  async serve(handler: http.RequestListener): Promise<{ url: string, other: string }> {
    const server = http.createServer(handler);
    await new Promise<void>(listening => server.listen(0, '127.0.0.1', listening));
    this._closing.push(async () => { server.closeAllConnections(); server.close(); });
    const { port } = server.address() as AddressInfo;
    return { url: `http://127.0.0.1:${port}/`, other: `http://localhost:${port}/` };
  }

  // The app in front, the focused window and the tab each window shows.
  async screen(): Promise<string> {
    return JSON.stringify([execFileSync('lsappinfo', ['front'], { encoding: 'utf8' }).trim(), await this.ask('screen')]);
  }

  // Closes what the test opened, last first.
  async close(): Promise<void> {
    for (const close of this._closing.reverse())
      await close().catch(() => {});
  }
}

// The comparison: the same tests over a debugging port, as browserd works today, in a headless Chrome of its own with an
// empty profile. It has no extension, so ask() refuses.
export class PortKit extends Kit {
  private constructor(endpoint: string) {
    super({ id: 'port', brand: 'port' }, endpoint);
  }

  static async start(): Promise<{ kit(): PortKit, stop(): Promise<void> }> {
    const folder = mkdtempSync(join(tmpdir(), 'browserd-extension-port-'));
    const chrome = spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', ['--headless=new', '--no-first-run',
      '--use-mock-keychain', '--remote-debugging-port=0', '--allow-pre-commit-input', `--user-data-dir=${folder}`, 'about:blank'],
      { stdio: 'ignore', env: { ...process.env, CFFIXED_USER_HOME: folder } }); // or its downloads land in the user's folder
    process.once('exit', () => chrome.kill()); // a signal ends run.ts before a test closes its kit
    const written = join(folder, 'DevToolsActivePort');
    const gone = new Promise(resolve => chrome.on('exit', resolve));
    const stop = async () => {
      chrome.kill();
      await gone;
      rmSync(folder, { recursive: true, force: true, maxRetries: 5 });
    };
    for (let tries = 0; !existsSync(written) && tries < 100; tries++)
      await sleep(100);
    if (!existsSync(written)) {
      await stop();
      throw new Error('the headless Chrome did not start in 10 s');
    }
    const [port, path] = readFileSync(written, 'utf8').split('\n');
    return { kit: () => new PortKit(`ws://127.0.0.1:${port}${path}`), stop };
  }

  override async ask(what: string): Promise<never> {
    throw new Error(`${what} needs the extension`);
  }

  override async screen(): Promise<string> {
    return execFileSync('lsappinfo', ['front'], { encoding: 'utf8' }).trim();
  }
}

export const html = (body: string): http.RequestListener =>
  (_, response) => response.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }).end(`<!doctype html>${body}`);
