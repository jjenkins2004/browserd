/**
 * Copyright (c) Microsoft Corporation.
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

// Changed by browserd: brings back a tab that another extension's frame took the debugger from, and the badge's tooltip
// names browserd.
import type { ClientSession } from './clientSession';

const NON_DEBUGGABLE_SCHEMES = ['chrome:', 'edge:', 'devtools:'];
const REANNOUNCE_DELAY_MS = 150;
const MOST_LOSSES = 10;
const LOSSES_WITHIN_MS = 30_000;

export function isDebuggableUrl(url: string | undefined): boolean {
  return !NON_DEBUGGABLE_SCHEMES.some(scheme => url?.startsWith(scheme));
}

export class OwnedTab {
  readonly tabId: number;
  readonly session: ClientSession;
  private _announced: boolean;
  private _attached = false;
  private _disposed = false;
  private _losses: number[] = []; // when each of the latest was

  constructor(tab: chrome.tabs.Tab, session: ClientSession, announce: boolean) {
    this.tabId = tab.id!;
    this.session = session;
    this._announced = !announce;
  }

  async attach(requiredVersion: string): Promise<void> {
    await chrome.debugger.attach({ tabId: this.tabId }, requiredVersion);
    if (this._disposed) {
      await this._detachDebugger();
      throw new Error(`Tab ${this.tabId} is not owned by this client`);
    }
    this._setAttached(true);
  }

  async sendCommand(cdpSessionId: string | undefined, method: string, params?: { [key: string]: unknown }): Promise<unknown> {
    const target = cdpSessionId ? { tabId: this.tabId, sessionId: cdpSessionId } : { tabId: this.tabId };
    return await chrome.debugger.sendCommand(target, method, params);
  }

  async dispose(): Promise<void> {
    this._disposed = true;
    if (!this._attached)
      return;
    this._setAttached(false);
    await this._detachDebugger();
  }

  didNavigate(tab: chrome.tabs.Tab): void {
    // Chrome resets the badge of a tab on navigation.
    if (this._attached)
      showBadge(this.tabId, true);
    else if (this._losses.length)
      this._announced = false;
    this.announce(tab);
  }

  didReceiveDebuggerEvent(source: chrome.debugger.DebuggerSession, method: string, params?: object): void {
    if (this._attached)
      this.session.cdpEvent(source, method, params);
  }

  didDetachDebugger(reason: string): void {
    this._setAttached(false);
    this.session.tabDetached(this.tabId);
    // Chrome reports target_closed for a tab that stays open, for example when a subframe goes to an unknown scheme.
    if (reason === 'target_closed')
      void this._comeBack();
  }

  private async _comeBack(): Promise<void> {
    // On a second loss a new call takes over: this one would attach before the new frame is empty.
    const now = Date.now();
    const losses = this._losses = [...this._losses.filter(at => now - at < LOSSES_WITHIN_MS), now];
    if (losses.length > MOST_LOSSES) // a page can put a new frame in each time
      return;
    const over = () => losses !== this._losses || this._attached || this._disposed;
    for (let tries = 0; tries < 10 && !over(); tries++) {
      await emptyForeignFrames(this.tabId).catch(() => {});
      const tab = await chrome.tabs.get(this.tabId).catch(() => undefined);
      if (!tab || over())
        return;
      this._announced = false;
      this.announce(tab);
      await new Promise(resolve => setTimeout(resolve, REANNOUNCE_DELAY_MS));
    }
  }

  // The debugger is attached to each tab that is announced to the client.
  announce(tab: chrome.tabs.Tab): void {
    if (this._announced || !isDebuggableUrl(tab.url))
      return;
    this._announced = true;
    this.session.tabClaimed(tab);
  }

  private _setAttached(attached: boolean): void {
    this._attached = attached;
    // A detached tab is announced again when the client can attach to it.
    if (!attached)
      this._announced = false;
    showBadge(this.tabId, attached);
  }

  private async _detachDebugger(): Promise<void> {
    await chrome.debugger.detach({ tabId: this.tabId }).catch(() => {});
  }
}

// A new service worker has no clients, so the debuggers that the previous one left attached have no owner.
export async function detachDebuggersOfPreviousServiceWorker(): Promise<void> {
  const targets = await chrome.debugger.getTargets();
  await Promise.all(targets.map(async ({ tabId, attached }) => {
    if (tabId === undefined || !attached)
      return;
    // The detach fails for the debugger of another tool, which stays attached.
    await chrome.debugger.detach({ tabId }).then(() => showBadge(tabId, false), () => {});
  }));
}

async function emptyForeignFrames(tabId: number): Promise<void> {
  await chrome.scripting.executeScript({ target: { tabId, allFrames: true }, injectImmediately: true, func: async () => {
    const found: HTMLIFrameElement[] = [];
    const visit = (root: ParentNode) => {
      for (const element of root.querySelectorAll('*')) {
        const shadow = element instanceof HTMLElement && chrome.dom.openOrClosedShadowRoot(element);
        if (shadow)
          visit(shadow);
        if (element instanceof HTMLIFrameElement && element.src.startsWith('chrome-extension://'))
          found.push(element);
      }
    };
    visit(document);
    if (!found.length)
      return;
    // Attaching gives the field in use a new focus event, for which a password manager puts its frame in again.
    (document.activeElement as HTMLElement | null)?.blur();
    const emptied = found.map(frame => new Promise<void>(resolve => {
      // A load of what was in the frame before can still arrive.
      const before = frame.contentDocument;
      frame.addEventListener('load', () => frame.contentDocument && frame.contentDocument !== before && resolve());
      // Not by its src, which a password manager sets back.
      frame.contentWindow!.location.replace('about:blank');
    }));
    // Playwright throws, uncaught, if it attaches before the frame has left the other extension's process.
    await Promise.race([Promise.all(emptied), new Promise(resolve => setTimeout(resolve, 1000))]);
  } });
}

function showBadge(tabId: number, attached: boolean): void {
  const updates = attached ? [
    chrome.action.setBadgeText({ tabId, text: '✓' }),
    chrome.action.setBadgeBackgroundColor({ tabId, color: '#4CAF50' }),
    chrome.action.setTitle({ tabId, title: 'An agent is using this tab through browserd' }),
  ] : [
    chrome.action.setBadgeText({ tabId, text: '' }),
    chrome.action.setTitle({ tabId, title: '' }),
  ];
  // The tab can be closed already.
  void Promise.all(updates).catch(() => {});
}
