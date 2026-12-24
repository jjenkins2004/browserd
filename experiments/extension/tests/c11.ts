// C11: every step a queue can name today, done by the Playwright call ../steps.md gives for it.

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Dialog, Frame, Locator } from 'playwright-core';
import { html, type Kit, type Test } from '../kit.ts';
import { butNot, failures, is, pageFile, type Check } from './c1.ts';

const CHECKED = join(import.meta.dirname, '../../../browser/steps/checked.py');
const browserdScript = (name: string) => new RegExp(`^${name} = r"""(.*?)"""`, 'ms').exec(readFileSync(CHECKED, 'utf8'))![1];
const functionFrom = (text: string): (...args: any[]) => any => new Function(`return (${text})`)();
const stepScript = (text: string) => new Function('elements', `return (${text})(...elements)`) as (elements: unknown[]) => any;

async function textUnderPoint(frame: Frame, x: number, y: number): Promise<string> {
  const hit = (await frame.evaluateHandle(([x, y]) => document.elementFromPoint(x, y), [x, y])).asElement()!;
  const inside = await hit.contentFrame();
  if (!inside)
    return await hit.evaluate((element: any) => element.innerText);
  const [left, top] = await hit.evaluate((element: any) => {
    const box = element.getBoundingClientRect();
    return [box.x + element.clientLeft, box.y + element.clientTop];
  });
  return await textUnderPoint(inside, x - left, y - top);
}

async function until(holds: () => Promise<boolean>, why: string): Promise<void> {
  for (const end = performance.now() + 3000; !await holds();) {
    if (performance.now() > end)
      throw new Error(why);
    await new Promise(again => setTimeout(again, 100));
  }
}

export const tests: { [row: string]: Test } = {
  c11: {
    title: 'each step of today\'s queue, done by Playwright',
    user: 'Stay in another tab. Near the end a "Leave site?" box may open twice and take you to the test\'s tab. Press nothing in it, and go back to your tab afterwards.',
    async run(kit: Kit) {
      let cached = 0;
      let other = '';
      const site = await kit.serve((request, response) => {
        if (request.url === '/cached.js') {
          cached++;
          return void response.writeHead(200, { 'content-type': 'text/javascript', 'cache-control': 'max-age=3600' }).end('');
        }
        if (request.url === '/missing.png')
          return void response.writeHead(404).end();
        const body = {
          '/': pageFile('steps.html') + `<iframe src="${other}frame" width=300 height=80></iframe><script src=/cached.js nonce=ours></script>`,
          '/frame': `<button>In a frame</button><script nonce=ours>setTimeout(() => document.body.append('late words'), 500)</script>`,
          '/stays': `<button>touch</button><script nonce=ours>onbeforeunload = event => event.preventDefault()</script>`,
        }[request.url!] ?? `<title>${request.url}</title>${request.url}<script nonce=ours>window.first = window.early ?? 'nothing'</script>`;
        response.setHeader('content-security-policy', `script-src 'nonce-ours'`); // blocks eval, as many sites do
        html(body)(request, response);
      });
      const { url } = site;
      other = site.other;
      const tab = await kit.tab(url);
      tab.setDefaultTimeout(3000);
      const snapshot = () => tab.ariaSnapshot({ mode: 'ai' });
      const elementOnLine = async (line: string) => {
        const ref = new RegExp(`${line}.*?\\[ref=(\\w+)\\]`).exec(await snapshot())?.[1];
        if (!ref)
          throw new Error(`no ref on the snapshot's line for ${line}`);
        return tab.locator(`aria-ref=${ref}`);
      };
      const reads = (one: Locator): Promise<{ value: string }> => one.evaluate(functionFrom(browserdScript('READ_JS')));
      const log = (): Promise<string[]> => tab.evaluate('log.splice(0)');
      const center = async (one: Locator) => {
        const { x, y, width, height } = (await one.boundingBox())!;
        return [x + width / 2, y + height / 2] as const;
      };
      const answerNextDialog = (how: (dialog: Dialog) => Promise<void>) => {
        const answered = new Promise<void>((done, failed) => tab.once('dialog', dialog => how(dialog).then(done, failed)));
        answered.catch(() => {}); // or one nobody awaits ends the whole run
        return answered;
      };

      const steps: Check[] = [
        ['fill', async () => { const box = await elementOnLine('textbox "Name"'); await box.fill('Ada'); is((await reads(box)).value, 'Ada'); }],
        ['fill a long text', async () => { const box = await elementOnLine('textbox "Notes"'); await box.fill('long '.repeat(100)); is((await reads(box)).value.length >= 499, true); }],
        ['fill a select', async () => { const box = await elementOnLine('combobox "Size"'); await box.selectOption({ label: 'Large' }); is((await reads(box)).value, 'Large'); }],
        ['fill a date', async () => { const box = tab.getByLabel('Date'); await box.fill('1957-08-01'); is((await reads(box)).value, '1957-08-01'); }],
        ['fill_form', async () => {
          await tab.getByLabel('Name').fill('Grace');
          await tab.getByLabel('Agree').setChecked(true);
          await tab.getByRole('switch').setChecked(true);
          is([await tab.inputValue('#name'), await tab.isChecked('#check'), await tab.getAttribute('#switch', 'aria-checked')], ['Grace', true, 'true']);
        }],
        ['take_snapshot', async () => is((await snapshot()).includes('button "Save draft"'), true)],
        ['a ref outlives the next snapshot', async () => {
          const button = await elementOnLine('button "Save draft"');
          await tab.evaluate(`$('late').textContent = 'more'`);
          await snapshot();
          is(await button.count(), 1);
        }],
        ['a snapshot of a part, or without refs, ends every other ref until the next whole one', async () => {
          const button = await elementOnLine('button "Save draft"');
          const after: number[] = [];
          for (const take of [() => tab.locator('#list').ariaSnapshot({ mode: 'ai' }), snapshot, () => tab.ariaSnapshot(), snapshot]) {
            await take();
            after.push(await button.count());
          }
          is(after, [0, 1, 0, 1]);
        }],
        ['a renamed element gets a new ref', async () => {
          const button = await elementOnLine('button "Insert"');
          await tab.evaluate(`$('insert').ariaLabel = 'Insert more'`);
          const before = await button.count();
          await snapshot();
          const after = await button.count();
          await tab.evaluate(`$('insert').ariaLabel = null`);
          is([before, after], [1, 0]);
        }],
        ['click', async () => { await log(); await (await elementOnLine('button "Save draft"')).click(); is(await log(), ['mousedown 1', 'mouseup 1', 'click 1']); }],
        ['click dblClick', async () => { await (await elementOnLine('button "Save draft"')).dblclick(); is((await log()).at(-1), 'dblclick 2'); }],
        ['click by name, in a menu the step before opened', async () => {
          await (await elementOnLine('button "Insert"')).click();
          await tab.getByRole('menuitem', { name: 'Table' }).click();
          is(await log(), ['inserted']);
        }],
        ['click on a native select\'s option', async () => {
          const option = tab.locator('#list option').first();
          is(await option.click({ timeout: 500 }).then(() => 'clicked', () => 'refused'), 'refused');
          await tab.locator('#list').selectOption(await option.evaluate((one: any) => one.value));
          is((await reads(tab.locator('#list'))).value, 'Small');
        }],
        ['hover', async () => { await tab.getByText('hover here').hover(); is(await log(), ['hovered']); }],
        ['drag', async () => { await tab.getByText('drag me').dragTo(tab.getByText('drop here')); is(await tab.textContent('#dropped'), 'carried'); }],
        ['type_text with a tab in it', async () => {
          await tab.fill('#phone', '');
          await tab.click('#phone');
          await tab.keyboard.type('5');
          await tab.keyboard.press('Tab');
          await tab.keyboard.type('Lin');
          is([await tab.inputValue('#phone'), await tab.inputValue('#name')], ['5', 'Lin']);
        }],
        ['type_text with submitKey', async () => { await tab.click('#search'); await tab.keyboard.type('words'); await tab.keyboard.press('Enter'); is(await log(), ['searched words']); }],
        ['press_key', async () => { await tab.press('#search', 'End'); await tab.keyboard.press('Shift+Home'); await tab.keyboard.press('Backspace'); is(await tab.inputValue('#search'), ''); }],
        ['type', async () => {
          const box = await elementOnLine('textbox "Phone"');
          await box.fill('5');
          is(await box.evaluate(functionFrom(browserdScript('SELECT_JS'))), { focused: 'text' });
          await tab.keyboard.type('2135550100');
          is((await reads(box)).value, '(213) 555-0100');
        }],
        ['paste', async () => {
          const box = await elementOnLine('textbox "Editor"');
          is(await box.evaluate(functionFrom(browserdScript('SELECT_JS'))), { focused: 'editable' });
          is(await tab.evaluate(`(${browserdScript('HAND_JS')})('say "hi"', 'metaKey')`), null);
          await tab.keyboard.press('Meta+v').finally(() => tab.evaluate('window.__browserdPaste.undo()'));
          is((await reads(box)).value, 'say "hi"');
        }],
        ['pick', async () => {
          const box = await elementOnLine('combobox "City"');
          await box.fill('London');
          await box.click();
          is(await box.evaluate(functionFrom(browserdScript('CLEAR_JS'))), 6);
          await tab.keyboard.press('Backspace');
          await tab.keyboard.type('Paris');
          await tab.getByRole('option', { name: 'Paris', exact: true }).click();
          is([(await reads(box)).value, await tab.getByRole('option', { name: 'Paris' }).count()], ['Paris', 0]);
        }],
        ['expect text, in a frame', async () => {
          await tab.reload({ waitUntil: 'commit' });
          await until(async () => (await snapshot()).includes('late words'), 'the text never showed');
        }],
        ['expect gone', async () => {
          await tab.evaluate(`$('late').textContent = 'Parsing...'; setTimeout(() => $('late').textContent = '', 500)`);
          is((await snapshot()).includes('Parsing...'), true);
          await until(async () => !(await snapshot()).includes('Parsing...'), 'the text never went');
        }],
        ['expect value', async () => { await tab.check('#check'); is((await reads(tab.locator('#check'))).value, 'true'); }],
        ['move_at, click_down, click_up', async () => {
          await tab.locator('#button').scrollIntoViewIfNeeded();
          const [x, y] = await center(tab.locator('#button'));
          await log();
          await tab.mouse.move(x, y);
          for (const clickCount of [1, 2]) {
            await tab.mouse.down({ clickCount });
            await tab.mouse.up({ clickCount });
          }
          is(await log(), ['mousedown 1', 'mouseup 1', 'click 1', 'mousedown 2', 'mouseup 2', 'click 2', 'dblclick 2']);
        }],
        ['click_down on', async () => {
          const inside = tab.frameLocator('iframe').getByRole('button');
          await inside.scrollIntoViewIfNeeded();
          const words = [await textUnderPoint(tab.mainFrame(), ...await center(inside)), await textUnderPoint(tab.mainFrame(), ...await center(tab.locator('#attach')))];
          is(words, ['In a frame', 'Attach']);
        }],
        ['handle_dialog', async () => { void answerNextDialog(dialog => dialog.accept('this one')); await (await elementOnLine('button "Ask"')).click(); is(await tab.textContent('#answer'), 'this one'); }],
        ['evaluate_script', async () => {
          is(await tab.evaluate(stepScript('async () => ({ title: document.title })'), []), { title: 'steps' });
          const elements = await Promise.all(['#button', '#list'].map(one => tab.locator(one).elementHandle()));
          is(await tab.evaluate(stepScript('(one, two) => [one.id, two.id]'), elements), ['button', 'list']);
          const framed = await tab.frameLocator('iframe').getByRole('button').elementHandle();
          is(await (await framed!.ownerFrame())!.evaluate(stepScript('el => el.innerText'), [framed]), 'In a frame');
        }],
        ['evaluate_script dialogAction', async () => { void answerNextDialog(dialog => dialog.dismiss()); is(await tab.evaluate(functionFrom(`() => confirm('Sure?')`)), false); }],
        ['list_console_messages', async () => {
          const said = (await tab.consoleMessages()).map(message => `${message.type()} ${message.text()}`);
          is([said.some(line => line.startsWith('log said by the page')), said.includes('warning a warning'), said.some(line => line.includes('404'))], [true, true, true]);
        }],
        ['get_console_message', async () => {
          const [message] = (await tab.consoleMessages()).filter(message => message.text().startsWith('said'));
          is(await message.args()[1].jsonValue(), { n: 1 });
        }],
        ['take_screenshot', async () => {
          const kinds = [await tab.screenshot({ type: 'jpeg', quality: 80, scale: 'css' }), await tab.screenshot({ type: 'webp', scale: 'css' }), await tab.screenshot({ fullPage: true }),
            await tab.locator('#button').screenshot()].map(image => image.subarray(0, 4).toString('latin1'));
          is(kinds, ['\xff\xd8\xff\xe0', 'RIFF', '\x89PNG', '\x89PNG']);
          const height = (png: Buffer) => png.readUInt32BE(20);
          is([height(await tab.screenshot({ scale: 'css' })), height(await tab.screenshot({ scale: 'css', fullPage: true }))],
              await tab.evaluate('[innerHeight, Math.max(innerHeight, document.documentElement.scrollHeight)]'));
        }],
        ['upload_file', async () => { await tab.locator('#file').setInputFiles([import.meta.filename, CHECKED]); is(await tab.evaluate(`[...$('file').files].map(file => file.name)`), ['c11.ts', 'checked.py']); }],
        ['upload_file by a button that opens a chooser', async () => {
          const attach = await elementOnLine('button "Attach"');
          const [chooser] = await Promise.all([tab.waitForEvent('filechooser'), attach.click()]);
          await chooser.setFiles(import.meta.filename);
          is(await tab.textContent('#attached'), 'c11.ts');
        }],
        ['navigate_page reload', async () => { await tab.reload({ waitUntil: 'domcontentloaded' }); is(await tab.title(), 'steps'); }],
        ['navigate_page ignoreCache', async () => {
          const before = cached;
          await tab.reload();
          const kept = cached === before;
          await tab.route('**', route => route.continue());
          await tab.reload();
          await tab.unroute('**');
          is([kept, cached - before], [true, 1]);
        }],
        ['navigate_page initScript', async () => {
          const added = await tab.addInitScript('window.early = "early"');
          await tab.goto(url + 'one');
          const first = await tab.evaluate('window.first');
          await added.dispose();
          await tab.goto(url + 'two');
          is([first, await tab.evaluate('window.first')], ['early', 'nothing']);
        }],
        ['navigate_page back and forward', async () => {
          await tab.goBack({ waitUntil: 'commit' });
          const back = tab.url();
          await tab.goForward({ waitUntil: 'commit' });
          is([back, tab.url()], [url + 'one', url + 'two']);
        }],
        ['navigate_page handleBeforeUnload', async () => {
          await tab.goto(url + 'stays');
          await tab.click('button');
          // The goto fails before Chrome has the answer, and one sent in between fails too.
          const dismissed = answerNextDialog(dialog => dialog.dismiss());
          await tab.goto(url + 'left').catch(() => {});
          await dismissed;
          const stayed = tab.url();
          void answerNextDialog(dialog => dialog.accept());
          await tab.goto(url + 'left');
          is([stayed, tab.url()], [url + 'stays', url + 'left']);
        }],
      ];
      const failed = await failures(steps, 8000);
      const works = steps.length - Object.keys(failed).length;
      return { ok: works === steps.length, found: `${works} of ${steps.length} work${butNot(failed)}`, data: failed };
    },
  },
};
