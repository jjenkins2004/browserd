// What is in front, watched while a test runs. It does not see a tab added to the strip, the debugging bar, or the cursor
// leaving a field.

import { execFile, execFileSync, spawn, type ChildProcess } from 'node:child_process';
import { once } from 'node:events';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { setTimeout as sleep } from 'node:timers/promises';
import { promisify } from 'node:util';
import { html, type Kit } from '../../kit.ts';

const SETTLE = 300; // Chrome takes the front some time after a page opens a tab
export const TAB_SETTLE = 3000;

export type Move = { step: string, what: string, at: number, [more: string]: unknown };
type Screen = { browserInFront: boolean, focused?: number, windows: Map<number, { state: string, tab: number }> };

let built: Promise<string> | undefined;
const build = () => built ??= (async () => {
  const folder = mkdtempSync(join(tmpdir(), 'browserd-front-'));
  process.once('exit', () => rmSync(folder, { recursive: true, force: true }));
  const program = join(folder, 'front');
  await promisify(execFile)('swiftc', ['-O', join(import.meta.dirname, 'front.swift'), '-o', program]);
  return program;
})();

async function browserPid(kit: Kit): Promise<string> {
  let holders = '';
  const { url } = await kit.serve((request, response) => {
    holders ||= execFileSync('lsof', ['-t', '-nP', `-iTCP:${request.socket.remotePort}`], { encoding: 'utf8' });
    html('<title>which browser</title>')(request, response);
  });
  await (await kit.tab(url)).close();
  const network = holders.split('\n').find(holder => holder && Number(holder) !== process.pid)!;
  return execFileSync('ps', ['-o', 'ppid=', '-p', network], { encoding: 'utf8' }).trim();
}

export class Front {
  readonly moves: Move[] = [];
  readonly notRun: string[] = [];
  readonly ownWindows = new Set<number>();
  appAtStart = '';
  private _kit: Kit;
  private _watcher: ChildProcess;
  private _asn: string;
  private _stopped?: Promise<number>;
  // Under a shell that ends it when stdin closes: on its own it would outlive this process.
  private _listener = spawn('sh', ['-c', 'trap "" INT; lsappinfo listen +bringForwardRequest +wantsAttentionChanged forever & cat; kill $!'], { stdio: ['pipe', 'pipe', 'inherit'] });
  private _step = 'before any step';
  private _longestGapMs = 0;

  static async watch(kit: Kit, { putBackSite, staysMinimised = [] }: { putBackSite?: string, staysMinimised?: number[] } = {}): Promise<Front> {
    const [program, browser] = [await build(), await browserPid(kit)];
    const front = new Front(kit, browser, spawn(program, [browser, ...putBackSite ? ['back'] : []], { stdio: ['pipe', 'pipe', 'inherit'] }));
    kit['_closing'].push(() => front.stop());
    for (const id of staysMinimised)
      front.ownWindows.add(id);
    await kit.ask('bWatch', { putBackSite, staysMinimised });
    while (!front.appAtStart)
      await sleep(20);
    await kit.ask('bSeen');
    return front;
  }

  private constructor(kit: Kit, browser: string, watcher: ChildProcess) {
    this._kit = kit;
    this._watcher = watcher;
    [this._asn] = execFileSync('lsappinfo', ['find', `pid=${browser}`], { encoding: 'utf8' }).match(/ASN:\w+-\w+/)!;
    createInterface({ input: this._listener.stdout }).on('line', line => {
      const [, what, whose] = line.match(/^Notification: kLSNotify(\w+) .* affectedASN=".*?" (ASN:\w+-\w+)/) ?? [];
      if (whose !== this._asn)
        return;
      if (what === 'BringForwardRequest')
        this.moves.push({ step: this._step, what: 'asked to come in front', at: Date.now() });
      else if (line.includes('"LSWantsAttention"=true'))
        this.moves.push({ step: this._step, what: 'bounced in the Dock', at: Date.now() });
    });
    createInterface({ input: watcher.stdout! }).on('line', line => {
      const { what, ...more } = JSON.parse(line);
      if (what === 'ready')
        this.appAtStart = `${more.app}${more.browser ? ' (this browser)' : ''}`;
      else if (what === 'ended')
        this._longestGapMs = Math.ceil(more.longestGap);
      else if (what !== 'app in front' || more.browser || more.app === 'loginwindow') // the user's other apps come and go
        this.moves.push({ step: this._step, what, ...more });
    });
  }

  get failures(): string {
    return this.notRun.map(failed => `; failed: ${failed}`).join('');
  }

  get report(): string {
    return `${this.moves.length ? `MOVED at ${told(this.moves)}` : 'nothing moved'}${this.failures}; a window shown for under ${this._longestGapMs} ms could have been missed`;
  }

  private async _screen(): Promise<Screen> {
    const [app, { windows, active }] = JSON.parse(await this._kit.screen());
    return {
      browserInFront: app.startsWith(this._asn),
      focused: windows.find((window: any) => window.focused)?.id,
      windows: new Map(windows.map(({ id, state }: any) => [id, { state, tab: active.find((tab: any) => tab.windowId === id)?.id }])),
    };
  }

  private async _takeSeen(): Promise<void> {
    const { seen } = await this._kit.ask('bSeen');
    this.moves.push(...seen.filter(({ window }: any) => !this.ownWindows.has(window)).map((move: any) => ({ step: this._step, ...move })));
  }

  private _checkRunning(): void {
    if (this._stopped)
      throw new Error('its watch has ended'); // a test past its time limit runs on beside the next one
  }

  async step(name: string, action: () => Promise<unknown>, { settle = SETTLE, restoreSite }: { settle?: number, restoreSite?: string } = {}): Promise<{ moves: Move[], asBefore: boolean }> {
    this._checkRunning();
    await this._takeSeen(); // what came since the last step
    const [before, first] = [await this._screen(), this.moves.length];
    this._step = name;
    await (async () => action())().catch(error => this.notRun.push(`${name} (${error.message.split('\n')[0]})`));
    await sleep(settle);
    this._checkRunning();
    await this._takeSeen();
    const after = await this._screen();
    const others = [...before.windows].filter(([id]) => after.windows.has(id));
    const hidden = others.filter(([id, { tab }]) => !this.ownWindows.has(id) && after.windows.get(id)!.tab !== tab);
    const turned = others.filter(([id, { state }]) => after.windows.get(id)!.state !== state);
    const cameOrLeft = new Set<unknown>(); // windows that came and stayed, or left for good
    for (const { what, window } of this.moves.slice(first)) {
      if (what === 'window appeared' || what === 'window left')
        cameOrLeft.delete(window) || cameOrLeft.add(window);
    }
    const asBefore = before.browserInFront === after.browserInFront && before.focused === after.focused && !hidden.length && !turned.length && !cameOrLeft.size;
    if (!asBefore && this.moves.length === first)
      this.moves.push({ step: name, what: 'something the watch did not see', at: Date.now(), windowsBefore: [...before.windows], windowsAfter: [...after.windows] });
    const moves = this.moves.slice(first).toSorted((a, b) => a.at - b.at);
    if (restoreSite && !asBefore) {
      const ours = new Set((await this._kit.ask('bTabs', { url: restoreSite })).tabs.map(({ id }: any) => id));
      const shows = (window?: number) => ours.has(after.windows.get(window!)?.tab);
      for (const [, { tab }] of hidden.filter(([id]) => shows(id)))
        await this._kit.ask('bCall', { name: 'tabs.update', args: [tab, { active: true }] });
      for (const [id, { state }] of turned.filter(([id]) => shows(id)))
        await this._kit.ask('bCall', { name: 'windows.update', args: [id, { state }] });
      if (before.focused !== undefined && shows(after.focused))
        await this._kit.ask('bCall', { name: 'windows.update', args: [before.focused, { focused: true }] });
      if (before.browserInFront !== after.browserInFront)
        this._watcher.stdin!.write('back\n');
      await sleep(settle);
      await this._kit.ask('bSeen');
    }
    if (restoreSite)
      this.moves.length = first + moves.length; // without the putting back itself
    return { moves, asBefore };
  }

  stop(): Promise<number> {
    return this._stopped ??= this._end();
  }

  private async _end(): Promise<number> {
    await this._kit.ask('bStop').catch(() => {}); // b7b can leave no extension to ask
    this._listener.stdin.end();
    this._watcher.stdin!.end();
    if (this._watcher.exitCode === null && this._watcher.signalCode === null)
      await once(this._watcher, 'close');
    return this._longestGapMs;
  }
}

export function told(moves: Move[]): string {
  const steps = Map.groupBy(moves.toSorted((a, b) => a.at - b.at), ({ step }) => step);
  return [...steps].map(([step, its]) => {
    const whats = [...new Set(its.map(({ what, app }) => app ? `${what}: ${app}` : what))];
    const touched = its.some(({ touched }) => (touched as number) < 1000) ? ', though someone was at the keyboard or mouse' : '';
    return `${step} (${whats.join(', ')}${touched})`;
  }).join('; ');
}
