# Each step of today's queue, and the Playwright call that replaces it

Row C11 of `unknowns.md`: the 22 steps a queue can name on the `wait` branch (main also has `wait` and `wait_for`, and
its `expect` takes only `value`), seven of browserd's own and fifteen of chrome-devtools-mcp 1.9.0's (`steps.describe`),
against playwright-core 1.66.1. `tests/c11.ts` runs each replacement, so far only in a throwaway Chrome, so C11 is still
open.

`el` is `page.locator('aria-ref=e12')`, the element a snapshot's line names, or for a step's `name` the element on the line
`steps.py`'s `_named` would choose. The `_JS` names are scripts in `browser/steps/checked.py`, each passed as a function,
not as text. **Kept**: the call does the same. **Changed**: it works, and what an agent sees or browserd must do differs.
**Missing**: no call does it.

## browserd's own steps

| Step | With Playwright | |
|---|---|---|
| `pick` | `el.click()`, `el.evaluate(CLEAR_JS)` and, only if it returns more than 0, `keyboard.press('Backspace')`, `keyboard.type(search)`, `getByRole('option', { name: text, exact: true }).click()` in the field's own frame, then `el.evaluate(READ_JS)` | Kept |
| `expect` with `value` | `el.evaluate(READ_JS)`, asked again until it holds; Playwright's own `expect` is in `@playwright/test`, not in playwright-core | Kept |
| `expect` with `text`, `gone` | `page.ariaSnapshot({ mode: 'ai' })`, read again until it holds the text, or for `gone` no longer does; `page.getByText` looks in one frame only | Changed: names and text are escaped as YAML, so browserd must unescape each line before it searches |
| `type` | `el.evaluate(SELECT_JS)`, `keyboard.type(text)`, `el.evaluate(READ_JS)` | Kept |
| `paste` | `el.evaluate(SELECT_JS)` when it has a `uid`, `HAND_JS` called with the text and `'metaKey'`, `keyboard.press('Meta+v')`, then `window.__browserdPaste.undo()` | Kept: Playwright sends a Mac's editing commands only when `Browser.getVersion` gives a Mac's user agent, as `clientSession.ts` does (C1) |
| `move_at` | `mouse.move(x, y)` | Kept |
| `click_down`, `click_up` | `mouse.down({ button, clickCount })`, `mouse.up({ button, clickCount })` | Kept |
| `click_down`'s `on` | `document.elementFromPoint` in each frame down to the point | Changed: today's `hit.read` asks Chrome's accessibility tree over a connection of its own, which the relay has none of (C10), so the words come from the DOM, and none from inside a shadow root |

## chrome-devtools-mcp's steps

| Step | With Playwright | |
|---|---|---|
| `take_snapshot` | `page.ariaSnapshot({ mode: 'ai' })` | Changed: see below |
| `take_snapshot` with `under`, `find`, `after`, `full` | the same, cut by browserd as today | Kept, but `find` must unescape as `expect` does |
| `take_snapshot` with `verbose` | none | Missing |
| `click`, with `dblClick` | `el.click()`, `el.dblclick()` | Changed in a frame of another site: see below |
| `click` on a native select's option | `select.selectOption(…)` | Changed: a locator's click on the option fails, so browserd must see from the snapshot's line that it is an option |
| `hover` | `el.hover()` | Kept |
| `drag` | `from.dragTo(to)` | Kept |
| `fill` | `el.fill(value)`; a native select, `el.selectOption({ label })`; a checkbox, radio or switch, `el.setChecked(value === 'true')` | Changed: text goes in as one input event with no key presses, where today a value under 100 characters is typed key by key; `type` still sends keys |
| `fill_form` | the same, field by field | Changed the same way |
| `press_key` | `keyboard.press(key)` | Kept, as for `paste` |
| `type_text`, with `submitKey` | `keyboard.type(text)`, with `keyboard.press('Tab')` for each tab in it, `keyboard.press(submitKey)` | Kept |
| `handle_dialog` | `page.on('dialog')`, `dialog.accept(promptText)`, `dialog.dismiss()` | Changed: with no listener Playwright accepts a `beforeunload` dialog and dismisses every other, so browserd must always listen; and a navigation a dialog stopped fails before Chrome has the answer, so the next step waits for `dismiss()` to end |
| `evaluate_script` | `frame.evaluate(fn, handles)`, `frame` being the first handle's `ownerFrame()`, or the page with no handles, and `fn` made in Node by `` new Function('elements', `return (${text})(...elements)`) ``, since Playwright calls a function and not its text, and gives it one argument | Kept, `dialogAction` by the dialog listener, `filePath` by browserd |
| `list_console_messages` | `page.consoleMessages({ filter })` | Changed: the page's own messages are in it, which today's list lacks, since Playwright sends Runtime.enable (D1); the last 200 only, and no stack traces |
| `get_console_message` | the same list, and `message.args()` | Changed the same way |
| `navigate_page` to a url, `back`, `forward`, `reload` | `page.goto(url)`, `goBack`, `goForward`, `reload` | Changed: only web addresses, not `file:` or `data:` (F2), back and forward need `waitUntil: 'commit'` (C10), a goto right after a failed one must wait for Chrome's error page, and a certificate warning can only be left by `chrome.tabs.update` (C9). One that fails or times out throws, where today the step reports it and counts as ok |
| `navigate_page` with `ignoreCache` | none; `page.route('**', route => route.continue())` around the reload turns the cache off | Changed |
| `navigate_page` with `initScript` | `page.addInitScript(script)`, then `dispose()` | Kept |
| `navigate_page` with `handleBeforeUnload` | the dialog listener, for a dialog of type `beforeunload` | Kept |
| `take_screenshot` | `page.screenshot({ type, quality, scale: 'css' })`, one image pixel to a CSS pixel | Kept, but browserd must still shrink a viewport over 2,000 px (`screenshot.LONGEST`) |
| `take_screenshot` with `uid` | `el.screenshot()` | Changed in a frame of another site: see below |
| `take_screenshot` with `fullPage` | `page.screenshot({ fullPage: true })` | Kept |
| `take_screenshot` with `scale` | none: Playwright's `scale` is only `css` or `device` | Missing: browserd shrinks the image itself |
| `upload_file` | `el.setInputFiles(paths)`, or `waitForEvent('filechooser')` and `chooser.setFiles(paths)` | Kept |

## What a snapshot's refs do that today's uids do not

- After any `ariaSnapshot` call only the refs in that snapshot work; an unchanged element has the same ref in each. One of
  a part of the page, or without `mode: 'ai'`, leaves the rest dead until the next whole one with refs, so browserd may
  only ever take whole ones and cut them itself.
- An element whose role or name changed has a new ref in the next snapshot, where today's uid stays with the element. So
  once an `expect` reads a snapshot, a button that went from Follow to Following is lost to the steps after it.
- Only what is visible and takes a pointer has a ref, and nothing in a closed shadow root is in the snapshot (C2).

## Acting in a frame of another site

When such a frame must first scroll into view, `el.click()` sometimes presses nothing and reports no error, and
`el.screenshot()` and `el.scrollIntoViewIfNeeded()` time out. So browserd scrolls first, by
`el.evaluate(one => one.scrollIntoView({ block: 'center' }))`, and waits 150 ms. It is the same over a debugging port (C2).

## What the queue does beside its steps

The recorder, the download watcher, the dialog answerer, the screencast that keeps a tab drawn, the pointer steps with
`click_down`'s hit test, viewport screenshots and `paste`'s key press all speak to the debugging port themselves today, through `browser/chrome/cdp.py`. The relay lets a
second client see none of the first's tabs and refuses `newCDPSession`, so each has to move to a Playwright call in the
one client that has the tab. `tests/c1.ts` (C10) has the events, the screencast and the requests working there.
