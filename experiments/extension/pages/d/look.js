// What a page can see of whoever drives it, told to the test's server over and over. It runs as the page's script, as
// a cross-site frame's and as a worker; its own address says which.

const { searchParams } = new URL(globalThis.document?.currentScript.src ?? location.href);
const NAMES = /^__|playwright|puppeteer|cdc_/i; // Chrome gives a window no such name of its own
// How often a logged Error's stack was formatted, and read: that happens only for a debugger that sent Runtime.enable.
let formatted = 0, got = 0;
let clicked, called; // the last click's stack and whether it was trusted; the last mark()'s stack

Error.prepareStackTrace = (error, calls) => { formatted++; return [error, ...calls].join('\n    at '); };
globalThis.mark = () => { called = new Error('called').stack; };
globalThis.document?.querySelector('button')?.addEventListener('click', event => {
  clicked = { trusted: event.isTrusted, stack: new Error('clicked').stack };
});

async function look() {
  formatted = got = 0;
  console.debug(new Error('looking'));
  console.debug(Object.defineProperty(new Error('looking'), 'stack', { get() { got++; return ''; } }));
  await new Promise(done => setTimeout(done, 100));
  const logged = { formatted, got };
  const extension = searchParams.get('extension');
  const names = [globalThis, globalThis.document, navigator].filter(Boolean).flatMap(Reflect.ownKeys).map(String);
  await fetch('/report', { method: 'POST', body: JSON.stringify({
    where: searchParams.get('where'),
    logged,
    webdriver: navigator.webdriver,
    names: names.filter(name => NAMES.test(name)),
    extension: extension ? await fetch(`chrome-extension://${extension}/manifest.json`).then(() => true, () => false) : undefined,
    size: globalThis.document && [innerWidth, innerHeight, outerWidth, outerHeight, devicePixelRatio],
    focus: globalThis.document && [document.hasFocus(), document.visibilityState],
    typed: globalThis.document?.querySelector('input')?.value,
    clicked,
    called,
  }) });
  setTimeout(look, 200);
}
void look();
