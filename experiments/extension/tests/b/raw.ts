// A session without Playwright, which turns focus emulation on in every tab whatever it is told: here a tab gets only
// Page.enable and what the test sends.

import { setTimeout as sleep } from 'node:timers/promises';
import type { Kit } from '../../kit.ts';
import { Wire, type CdpEvent } from '../h/wire.ts';

export type Command = [method: string, params?: object];

export class Raw {
  private _kit: Kit;
  private _wire: Wire;
  private _sessionByTarget = new Map<string, { sessionId: string, tabId?: number }>();

  static async open(kit: Kit): Promise<Raw> {
    const wire = await Wire.open(kit);
    const raw = new Raw(kit, wire);
    await wire.call('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: false, flatten: true });
    return raw;
  }

  private constructor(kit: Kit, wire: Wire) {
    this._kit = kit;
    this._wire = wire;
    wire.heard.add(({ method, params }) => {
      if (method === 'Target.attachedToTarget')
        this._sessionByTarget.set(params.targetInfo.targetId, { sessionId: params.sessionId, tabId: params.targetInfo.tabId });
    });
  }

  async tab(sentFirst: Command[] = []): Promise<RawTab> {
    const { targetId } = await this._wire.call('Target.createTarget', { url: 'about:blank', background: true });
    while (!this._sessionByTarget.has(targetId))
      await sleep(5);
    const tab = new RawTab(this._wire, targetId, this._sessionByTarget.get(targetId)!);
    this._kit['_closing'].push(() => tab.close());
    for (const [method, params] of [...sentFirst, ['Page.enable'] as Command])
      await tab.call(method, params);
    return tab;
  }
}

export class RawTab {
  readonly tabId?: number;
  private _wire: Wire;
  private _targetId: string;
  private _sessionId: string;

  constructor(wire: Wire, targetId: string, { sessionId, tabId }: { sessionId: string, tabId?: number }) {
    this._wire = wire;
    this._targetId = targetId;
    this._sessionId = sessionId;
    this.tabId = tabId;
  }

  call(method: string, params?: object): Promise<any> {
    return this._wire.call(method, params, this._sessionId);
  }

  async goto(url: string): Promise<void> {
    const parsed = new Promise<void>(resolve => {
      const hear = ({ method, sessionId }: CdpEvent) => {
        if (method === 'Page.domContentEventFired' && sessionId === this._sessionId) {
          this._wire.heard.delete(hear);
          resolve();
        }
      };
      this._wire.heard.add(hear);
    });
    await this.call('Page.navigate', { url });
    await parsed;
  }

  async evaluate(expression: string): Promise<any> {
    const { result, exceptionDetails } = await this.call('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (exceptionDetails)
      throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
    return result.value;
  }

  async send(input: 'click' | 'key'): Promise<void> {
    if (input === 'click') {
      for (const type of ['mousePressed', 'mouseReleased'])
        await this.call('Input.dispatchMouseEvent', { type, x: 50, y: 50, button: 'left', clickCount: 1 });
    } else {
      const key = { key: 'a', code: 'KeyA', windowsVirtualKeyCode: 65 };
      await this.call('Input.dispatchKeyEvent', { type: 'keyDown', text: 'a', ...key });
      await this.call('Input.dispatchKeyEvent', { type: 'keyUp', ...key });
    }
  }

  close(): Promise<unknown> {
    return this._wire.call('Target.closeTarget', { targetId: this._targetId });
  }
}
