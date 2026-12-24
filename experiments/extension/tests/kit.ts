// kit0: whether the kit itself works, before any result is believed.

import { html, type Kit, type Test } from '../kit.ts';

const PAGE = `<title>kit check</title><button onclick="this.textContent='clicked'">click me</button><input id=text><input id=file type=file>`;

export const tests: { [row: string]: Test } = {
  kit0: {
    title: 'the kit works',
    async run(kit: Kit) {
      const { url } = await kit.serve(html(PAGE));
      const before = await kit.screen();
      const page = await kit.tab(url);
      await page.click('button');
      await page.type('#text', 'hello');
      await page.setInputFiles('#file', import.meta.filename);
      const saw = [await page.textContent('button'), await page.inputValue('#text'),
        await page.$eval('#file', (input: HTMLInputElement) => input.files!.length), (await page.screenshot()).length > 1000];
      const still = before === await kit.screen();
      return { ok: still && saw.join() === 'clicked,hello,1,true', found: `${saw.join(', ')}; the screen ${still ? 'did not move' : 'MOVED'}` };
    },
  },
};
