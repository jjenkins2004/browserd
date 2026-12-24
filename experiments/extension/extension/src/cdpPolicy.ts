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

// Changed by browserd: lists the commands and addresses allowed, where Playwright's lists the commands refused, and takes
// the cookies out of network events.
const ALLOWED: { [domain: string]: string } = {
  Browser: 'getVersion setDownloadBehavior',
  CSS: 'disable enable getStyleSheetText startRuleUsageTracking stopRuleUsageTracking',
  DOM: 'describeNode disable enable getBoxModel getContentQuads getDocument getFrameOwner querySelector resolveNode scrollIntoViewIfNeeded setFileInputFiles',
  Emulation: 'setDefaultBackgroundColorOverride setDeviceMetricsOverride setEmulatedMedia setFocusEmulationEnabled setGeolocationOverride setScriptExecutionDisabled setTouchEmulationEnabled setUserAgentOverride',
  Fetch: 'continueRequest continueWithAuth disable enable failRequest fulfillRequest takeResponseBodyAsStream',
  IO: 'close read',
  Input: 'dispatchDragEvent dispatchKeyEvent dispatchMouseEvent dispatchTouchEvent insertText setInterceptDrags',
  Inspector: 'enable',
  Log: 'enable',
  Network: 'enable getResponseBody loadNetworkResource setBypassServiceWorker setCacheDisabled setExtraHTTPHeaders',
  Page: 'addScriptToEvaluateOnNewDocument bringToFront captureScreenshot close createIsolatedWorld enable getFrameTree getLayoutMetrics getNavigationHistory handleJavaScriptDialog navigate navigateToHistoryEntry printToPDF reload removeScriptToEvaluateOnNewDocument screencastFrameAck setBypassCSP setFontFamilies setInterceptFileChooserDialog setLifecycleEventsEnabled startScreencast startScreenRecording stopScreencast stopScreenRecording',
  // Not disable: Chrome would no longer tell which worlds a new page has, and ClientSession lets only those be used.
  Runtime: 'addBinding callFunctionOn enable evaluate getProperties releaseObject runIfWaitingForDebugger',
  Security: 'setIgnoreCertificateErrors',
  // Not sendMessageToTarget: it carries any command past this list.
  Target: 'closeTarget createTarget getTargetInfo setAutoAttach',
  WebAuthn: 'enable',
  // No Profiler, Tracing or Network.emulateNetworkConditions: they cover a whole renderer process, which the user's tab
  // on the same site may share.
};
const COOKIE_HEADER = /^(set-)?cookie$/i;
const HOLDS_COOKIES = /^((set-)?cookie|(associated|blocked|exempted)Cookies|(request)?HeadersText)$/i;
const allowed = new Set(Object.entries(ALLOWED).flatMap(([domain, names]) => names.split(' ').map(name => `${domain}.${name}`)));

// Not a site's service or shared worker: the user's tabs on the site use the same one.
export const OWN_TARGETS = [{ type: 'iframe' }, { type: 'worker' }];

export function checkCdpMethod(method: string, params?: any): void {
  if (!allowed.has(method))
    throw new Error(`${method} is not allowed: a session has only its own tabs`);
  // Page.navigate opens a page as this extension: about:blank gets its origin, and a worker in a data: frame can load its
  // files. A new blank tab can do neither.
  if (params?.url !== undefined && !isWebAddress(params.url) && !(method === 'Target.createTarget' && params.url === 'about:blank'))
    throw new Error(`${method} is not allowed: ${params.url} is not a web address`);
  // This number counts the nodes of a whole renderer process, the user's tabs in it included. Only resolveNode checks whose the node is.
  if (params?.backendNodeId !== undefined && method !== 'DOM.resolveNode')
    throw new Error(`${method} is not allowed: a node is named by its objectId`);
  // Chrome puts it in every world of the page, where another name could replace a function that an extension calls.
  if (method === 'Runtime.addBinding' && params?.name !== '__playwright__binding__')
    throw new Error(`${method} is not allowed: it would reach other extensions' code`);
  if (params?.binaryResponseHeaders !== undefined || params?.responseHeaders?.some(({ name }: { name: string }) => COOKIE_HEADER.test(name)))
    throw new Error(`${method} is not allowed: it would change the user's cookies`);
}

// A page cannot read its site's HttpOnly cookies, and these events would give them.
export function withoutCookies(value: unknown): unknown {
  if (Array.isArray(value))
    return value.filter(item => !COOKIE_HEADER.test(item?.name)).map(withoutCookies);
  if (!value || typeof value !== 'object')
    return value;
  return Object.fromEntries(Object.entries(value).filter(([key]) => !HOLDS_COOKIES.test(key)).map(([key, item]) => [key, withoutCookies(item)]));
}

function isWebAddress(address: string): boolean {
  // chrome.tabs would open a relative address, null here, as the extension's own page, which can read every tab.
  const url = URL.parse(address);
  return !!url && ['http:', 'https:'].includes(url.protocol);
}
