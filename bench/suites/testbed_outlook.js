/**
 * Resets the test Microsoft account before an everyday run by clicking through Outlook's own pages; testbed.py
 * evaluates it in a tab of each page and calls one function there.
 *
 *   mail()      on https://outlook.live.com/mail/0/: deletes the Tests folder email-06 makes and the inbox messages
 *               it sends, then empties Drafts (email-07's reply), Sent Items, Junk Email and Deleted Items. The inbox
 *               keeps the five messages email-07 reads.
 *   calendar()  on https://outlook.live.com/calendar/0/view/month: deletes up to 20 events in February 2027, the month
 *               calendar-03 books.
 *
 * testbedOutlook(run) runs one of them and resolves to "ok <what it did>", or "error <why>" when Outlook's pages no
 * longer look the way it expects.
 */
(() => {
  const FOLDER = 'Tests';  // email-06 makes it
  const SENT = /Outlook test/;  // email-06's subject, also in the bounce Outlook sends when the address is wrong
  const EMPTIED = ['Drafts', 'Sent Items', 'Junk Email', 'Deleted Items'];  // Deleted Items last: it gets the rest
  const MONTH = 'February 2027';
  const FIRST_DAY = '1, February, 2027';

  const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
  // An element's text without the icon glyphs Outlook's icon font puts in it (Unicode's private use area).
  const text = (e) => e.textContent.replace(/[\ue000-\uf8ff]/g, '').trim();

  async function until(find, what, seconds = 15) {
    const end = Date.now() + seconds * 1000;
    while (Date.now() < end) {
      const found = find();
      if (found) return found;
      await sleep(250);
    }
    throw new Error('no ' + what);
  }

  // find() is asked again each try, since Outlook redraws its folder list and message list into new elements.
  async function menu(find, item) {
    // Outlook keeps closed menus in the page, so the open one is the last.
    const entry = () => [...document.querySelectorAll('[role=menuitem]')]
      .filter((e) => text(e) === item).pop();
    // A right-click while Outlook is still loading opens nothing, so it is sent again until the menu opens.
    for (let i = 0; i < 10 && !entry(); i++) {
      const element = find();
      const box = element.getBoundingClientRect();
      element.dispatchEvent(new MouseEvent('contextmenu',
        {bubbles: true, cancelable: true, clientX: box.x + 10, clientY: box.y + 5, button: 2}));
      await sleep(1500);
    }
    (await until(entry, 'menu item ' + item, 1)).click();
    await sleep(800);
  }

  async function confirm(names) {
    const button = await until(() => [...document.querySelectorAll('[role=dialog] button, [role=alertdialog] button')]
      .find((b) => names.includes(text(b))), 'button ' + names.join(' or '));
    button.click();
    await sleep(1500);
  }

  // A folder's title reads like "Drafts - 1 item (0 unread)". The last match is the account's folder, not its copy
  // under Favorites.
  const folder = (name) => [...document.querySelectorAll('[role=tree] [role=treeitem]')]
    .filter((e) => (e.getAttribute('title') || '').split(' - ')[0] === name).pop();
  const count = (name) => +((folder(name).getAttribute('title').match(/ - (\d+) items?/) || [0, 0])[1]);

  async function mail() {
    await until(() => folder('Inbox'), 'folder list', 60);
    await sleep(1500);
    const done = [];
    if (folder(FOLDER)) {
      await menu(() => folder(FOLDER), 'Delete');
      await confirm(['Delete', 'OK', 'Yes']);
      done.push(FOLDER + ' deleted');
    }
    folder('Inbox').click();
    await sleep(2000);
    for (const tab of ['Other', 'Focused']) {
      const pick = [...document.querySelectorAll('[role=tab]')].find((t) => text(t) === tab);
      if (pick) {
        pick.click();
        await sleep(2000);
      }
      const row = () => [...document.querySelectorAll('[aria-label="Message list"] [role=option]')]
        .find((o) => SENT.test(o.getAttribute('aria-label') || o.textContent));
      for (let i = 0; i < 20 && row(); i++) {
        await menu(row, 'Delete');
        await sleep(1200);
        done.push('a message deleted');
      }
    }
    for (const name of EMPTIED) {
      if (!count(name)) continue;
      await menu(() => folder(name), 'Empty');
      await confirm(['Delete all', 'Delete', 'OK', 'Yes']);
      await until(() => !count(name), name + ' emptied');
      done.push(name + ' emptied');
    }
    return done.join(', ') || 'nothing to do';
  }

  async function calendar() {
    // The grid has no month buttons of its own at this width; the date picker beside it steps to the month, and
    // picking a day there moves the grid.
    const header = () => [...document.querySelectorAll('button')]
      .find((b) => /select to change the month/.test(b.getAttribute('aria-label') || ''));
    await until(header, 'date picker', 60);
    for (let i = 0; i < 36 && text(header()) !== MONTH; i++) {
      [...document.querySelectorAll('button')].find((b) => /^Go to next month/.test(b.getAttribute('title') || ''))
        .click();
      await sleep(600);
    }
    if (text(header()) !== MONTH) throw new Error('the date picker never reached ' + MONTH);
    [...document.querySelectorAll('button')].find((b) => b.getAttribute('aria-label') === FIRST_DAY).click();
    await until(() => document.querySelector('[role=main]').textContent.includes('Feb 1'), 'the grid at ' + MONTH);
    await sleep(2000);
    // An event's label reads like "Return flight, 10:00 AM to 2:00 PM, Saturday, February 13, 2027, Busy".
    const events = () => [...document.querySelectorAll('[role=main] [role=button][aria-label]')]
      .filter((e) => / February \d+, 2027/.test(e.getAttribute('aria-label')));
    let deleted = 0;
    for (; deleted < 20 && events().length; deleted++) {
      const event = events()[0];
      const title = event.getAttribute('aria-label').split(',')[0];
      event.click();
      const card = await until(() => [...document.querySelectorAll('.ms-Callout')]
        .find((c) => c.textContent.includes(title)), 'the card of ' + title);
      [...card.querySelectorAll('button')].find((b) => (b.getAttribute('aria-label') || text(b)) === 'Delete')
        .click();
      await confirm(['Delete']);
      await sleep(1000);
    }
    return deleted + ' events deleted in ' + MONTH;
  }

  window.testbedOutlook = (run) => ({mail, calendar})[run]().then((done) => 'ok ' + done, (e) => 'error ' + e.message);
})();
