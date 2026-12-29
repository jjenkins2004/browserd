// The actions, done as an agent's tools do them: mouse and keyboard events through CDP, at the element's centre.
// None waits on the page the way Playwright's actionability checks do (those wait for animation frames, which a
// background tab never draws), so the action is over when its events are sent and the wait is the rule's alone.
import type { CDPSession, Frame, Page } from 'playwright-core';
import type { Action } from './recording.ts';

const target = (page: Page, a: Action): Frame => (a.frame ? page.frames().find((f) => f !== page.mainFrame())! : page.mainFrame());

async function centre(page: Page, a: Action): Promise<[number, number]> {
  const box = await target(page, a).locator(a.sel!).boundingBox({ timeout: 5000 });
  if (!box) throw new Error(`${a.sel} has no box`);
  return [box.x + box.width / 2, box.y + box.height / 2];
}

/** What an action needs done before it starts, and outside its timing: focus for keys, the pointer away for hover. */
export async function prepare(page: Page, a: Action) {
  if (a.kind === 'type' || a.kind === 'press') await target(page, a).locator(a.sel!).focus({ timeout: 5000 });
  if (a.kind === 'hover') await page.mouse.move(5, 5);
}

export async function act(page: Page, cdp: CDPSession, a: Action) {
  switch (a.kind) {
    case 'click': {
      const [x, y] = await centre(page, a);
      return page.mouse.click(x, y);
    }
    case 'hover': {
      const [x, y] = await centre(page, a);
      return page.mouse.move(x, y);
    }
    case 'type':
      return page.keyboard.type(a.text!, { delay: 50 });
    case 'press':
      return page.keyboard.press(a.key!);
    case 'scroll': {
      // Not the mouse wheel: in a background tab its event waits on a compositor frame that never comes.
      const { root } = await cdp.send('DOM.getDocument');
      const { nodeId } = await cdp.send('DOM.querySelector', { nodeId: root.nodeId, selector: a.sel! });
      return void (await cdp.send('DOM.scrollIntoViewIfNeeded', { nodeId }));
    }
    case 'goto':
      // Page.navigate answers once the navigation has its response, before the page loads.
      return void (await cdp.send('Page.navigate', { url: a.url! }));
    case 'upload':
      return target(page, a).locator(a.sel!).setInputFiles(
        { name: 'resume.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4\n% a test file\n') }, { timeout: 5000 });
  }
}
