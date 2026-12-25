# Research: what web-agent benchmarks and usage reports say people do

This is for a study of browserd, a browser MCP server that AI agents use to drive a real Chrome. We will build
100–200 realistic agent tasks on real sites and record how pages behave after each action. First we need to know,
with evidence, what people really have browser agents do. You cover **benchmarks, datasets and published usage
data**.

Look at: the task lists and site lists of WebArena, VisualWebArena, Mind2Web and Online-Mind2Web, WebVoyager,
WebLINX, AssistantBench, BrowseComp, WebGames, WorkArena, REAL (agi.inc), Halluminate's Westworld, and others you
find; how their tasks split by kind and by site (give the numbers from their papers or repos). Then any published
usage data on agents and browsing: Anthropic's Economic Index and Claude usage reports, OpenAI's "How people use
ChatGPT" study, Perplexity's Comet or agent usage posts, Browserbase or Browser Use usage stats, a16z or other
surveys of agent use, and analytics on which sites agents visit most (for example Cloudflare's reports on AI agent
traffic). Note where benchmark task mixes differ from what usage data says people do.

## How to work (read all of it before starting)

You research on the web through browserd, a browser MCP server (tools named mcp__browserd__*). Never use WebSearch
or WebFetch.

- Start one browserd session: `session_start` with profile "Research" and label "agent use research benchmarks". Pass its id to every
  other browserd call.
- Search: `tab_open` on `https://www.google.com/search?q=<query, URL-encoded>`, then read the results page
  (`queue` with take_snapshot, or evaluate_script returning `document.body.innerText.slice(0, 20000)`), then
  `tab_open` the pages worth reading. If Google shows a bot check, don't answer it: search
  `https://duckduckgo.com/html/?q=<query>` or `https://www.bing.com/search?q=<query>` instead.
- **Tabs and memory:** keep at most 3 tabs of yours open at a time. Close each tab with `tab_close` as soon as you
  are done reading it (several in one call), and at least every 20 minutes run `tab_list` and close every tab you
  no longer need. Close all your tabs before you finish.
- **Never:** sign in, type a password, create an account, solve a CAPTCHA or bot check, post, comment, vote, send a
  message, submit a form, buy, accept terms or cookie banners (leave banners alone; read around them). Read only.
- Don't mention tab_show or ask the user anything; there is no one to answer.
- Budget: about 45 minutes and 40–70 pages read. Prefer sources with numbers (surveys, usage reports, telemetry,
  benchmark task lists) and many independent user posts over one vendor's marketing.

## What to write

Write your findings as Markdown to `experiments/wait/use/research/benchmarks.md` (create the folder if needed), then reply with a 10-line summary.
The file has:

1. **Candidate categories** of specific browser actions people have an agent do (not broad topics: "compare one
   product's price across 3 retailers", not "shopping"). For each, as a `###` heading with its name:
   - **What they do:** 3–6 concrete examples, each naming the site(s) where the sources say so.
   - **Who:** tech people, everyday people, or both.
   - **Evidence:** each source as `- <url> — <what it shows, one line; quotes under 15 words>`, and a strength line:
     how many independent sources, and whether any is measured (counts, surveys, logs) or only anecdote.
   - **Page behaviour:** what the pages do after an action, where you can tell (search-as-you-type, infinite
     scroll, single-page app, long server work, streaming answer, new tab, file download/upload, iframes, maps,
     rich editors, heavy ads). This matters most: the study is about when a page is ready after an action.
   - **Needs sign-in:** no, or which account.
2. **Sites named most often**, with counts.
3. **What people say goes wrong** with browser agents on these tasks (one line each, with a source).
4. **Sources read**, every URL, one line each.

Never write anyone's personal details (names of private people, emails, handles) into the file.
