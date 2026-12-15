# Research one category of browser-agent use: Enter and update records and settings in web apps (Notion databases, Slack, GitHub issues and projects)

This is for a study of browserd, a browser MCP server that AI agents use to drive a real Chrome. We will run
100–200 realistic agent tasks ("flows") on real sites and record how each page behaves after each action, to design
when an agent should consider a page ready. Earlier research found the categories of what people have browser agents
do. Your category:

**Enter and update records and settings in web apps (Notion databases, Slack, GitHub issues and projects)**. The author's own use: 1.0% of his browserd steps. The apps need sign-in; we have Notion, Slack and GitHub test accounts on another profile, which you cannot use here. Learn the workflows from help pages and public pages (public Notion pages, public GitHub repos' issues and projects).

Evidence so far: tech "no-API data entry" 4; benchmarks enterprise records 4, post or edit content 6 (from the research reports in experiments/wait/use/research/; read the matching category section in tech.md, everyday.md and benchmarks.md first).

Your job: find the **sites and specific workflows** in this category, broadly, so we can write 6–10 realistic flows
for it. Cover the big sites people use for this, plus the long tail of smaller and regional ones, and different
kinds of page (old server-rendered sites, single-page apps, sites heavy with ads, sites behind bot checks). For each
site, open it and try the workflow's first few read-only steps yourself (search, filter, open a result, open a menu)
so you can say how the pages behave.

## How to work (read all of it before starting)

You work on the web through browserd, a browser MCP server (tools named mcp__browserd__*; load them with ToolSearch
"select:mcp__browserd__session_start,mcp__browserd__tab_open,mcp__browserd__queue,mcp__browserd__tab_list,mcp__browserd__tab_close,mcp__browserd__queue_wait").
Never use WebSearch or WebFetch.

- Start one browserd session: `session_start` with profile "Research" and label "category web-app-records". Pass its id to
  every other browserd call.
- Search: `tab_open` on `https://www.google.com/search?q=<query, URL-encoded>`, read the results, then open the
  pages worth reading. If Google shows a bot check, don't answer it: use `https://duckduckgo.com/html/?q=<query>` or
  `https://www.bing.com/search?q=<query>`.
- **Tabs and memory:** keep at most 3 tabs of yours open at a time. Close each tab with `tab_close` as soon as you
  are done with it (several in one call), and at least every 20 minutes run `tab_list` and close every tab you no
  longer need. Close all your tabs before you finish.
- **Never:** sign in, type a password, create an account, solve a CAPTCHA or bot check, post, comment, vote, send a
  message, submit a form, add to cart, buy, book, accept terms or cookie banners (leave banners alone; read around
  them). Read and try read-only steps only.
- Don't mention tab_show or ask anyone anything; there is no one to answer.
- Budget: about 30 minutes.

## What to write

Write Markdown to `experiments/wait/use/category/web-app-records.md`, then reply with a 5-line summary. The file has:

1. **Workflows**: 8–15 specific workflows in this category, each as a `###` heading, with:
   - **Steps:** the actions an agent takes, in order, as a person would (search X, set filter Y, open the third
     result, read Z).
   - **Sites:** 2–4 real sites where it is done, with their start URLs.
   - **Gets:** what the agent should come back with (a number, a list of 5 items, a filled-but-unsent form).
   - **Done when:** how the agent knows it is finished.
   - **Needs sign-in:** no, or which account (we have test accounts for Google — Gmail, Drive, Docs, Sheets,
     Calendar —, Microsoft — Outlook, Word/Excel online, OneDrive —, GitHub, Slack, Notion, Reddit and Amazon;
     anything else must work signed out).
   - **Page behaviour seen:** what the pages did after each action when you tried it (search-as-you-type with a
     delay, a spinner then results, infinite scroll, a modal, a new tab, a route change without reload, a redirect,
     a long wait for the server, a streamed answer, an iframe, a map, ads and carousels that never stop changing, a
     bot check). Be concrete: "results replaced after ~1 s, a skeleton first".
   - **Wait cases:** which of the cases below the workflow exercises (ids).
2. **Sites to avoid** for agents, and why (bot checks, sign-in walls), from what you saw.

Wait cases (what can happen after an action): c01 the action does nothing; c02 only the field changes; c03 a menu or modal animates open; c04 a change after a delay timer; c05 a local filter as you type; c06 a click fetches, then re-renders; c07 each answer unlocks the next question; c08 chains of requests; c09 scrolling loads more; c10 a streamed answer; c11 autocomplete with a debounce; c12 Enter submits a search; c13 navigation to a server-rendered page; c14 app shell, then data; c15 a route change without a reload; c16 redirects; c17 a navigation that fails or hangs; c18 a new tab opens; c19 a dialog opens; c20 a download starts; c21 an upload, then server work; c22 noise that never stops; c23 background polling and a websocket; c24 the effect inside a cross-site frame; c25 noise that starts with the action; c26 noise that starts after a navigation loads; c27 a late image shifts the layout; c28 a late stylesheet changes the layout; c29 a web font swaps in; c30 an analytics ping after the action; c31 media starts playing; c32 the effect inside a same-site frame; c33 the effect arrives by websocket message; c34 an answer streamed over an event stream

Never write anyone's personal details into the file. Keep quotes under 15 words.
