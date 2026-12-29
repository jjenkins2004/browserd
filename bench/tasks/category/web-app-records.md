# Enter and update records and settings in web apps: sites and workflows

Notion, Slack and GitHub need sign-in for the real work (create, edit, assign, post). Without sign-in I could try only
the read-only front half: search, filter, sort, open a record, open a menu. Every workflow below therefore ends in a
"filled-but-unsent" state or a read result. Flows 1-6 and 9-10 work signed out on public sites; the others use the
test accounts. Notes on page behaviour come from trying the signed-out pages on 2026-12-14, with the Research profile.

## Workflows

### 1. Find the right issue in a big public tracker with a filter query (GitHub)
- **Steps:** open the repo's Issues tab; click the "Filter by labels" button and read the suggestion list; close it;
  type a query like `is:issue state:open label:bug sort:comments-desc` into the search box and press Enter; read the
  count and the first five titles; open the top issue.
- **Sites:** https://github.com/microsoft/vscode/issues, https://github.com/facebook/react/issues,
  https://github.com/nodejs/node/issues
- **Gets:** list of 5 issue titles with numbers, the open count, and the top issue's labels.
- **Done when:** the result list shows the typed query's label filter and the 5 titles are read.
- **Needs sign-in:** no for reading; GitHub account for the write step (see workflow 8).
- **Page behaviour seen:** labels button opened a popover with a short list at once (~0.3 s), Escape closed it. Enter
  on the query did a soft route change: a snapshot taken right after still showed the old list and old counts; the
  new list and URL appeared a moment later. "New issue" and "Sign in" links go to the login page.
- **Wait cases:** c03, c06, c12, c15, c30

### 2. Triage a public project board: switch view, read the cards (GitHub Projects)
- **Steps:** open the public roadmap project; read the column names and counts on the default view; click a view
  tab ("Public Previews"); wait for the board; read the first three cards' titles and labels.
- **Sites:** https://github.com/orgs/github/projects/4247 (GitHub public roadmap), other public org projects
- **Gets:** the column names with counts and 3 card titles in the new view.
- **Done when:** the filter text of the new view is shown and the cards under it are real cards, not grey skeletons.
- **Needs sign-in:** no for reading; GitHub for moving cards or changing a field.
- **Page behaviour seen:** the view click changed the URL without reload (/views/12), and the board was a grey
  skeleton first, then the cards a second or two later. Cards were disabled drag-buttons while the skeleton
  was still up. Columns are wider than the 720 px viewport, so some sit off screen.
- **Wait cases:** c14, c15, c06, c23

### 3. Run a structured Jira search and open a result (Jira, ASF and Atlassian public)
- **Steps:** open the project's Issues page; read the first row; click the second issue in the list; read type,
  status, priority; then open the search page with a JQL query (`project = KAFKA AND status = Open ORDER BY created
  DESC`); read the first five keys.
- **Sites:** https://issues.apache.org/jira/projects/KAFKA/issues, https://jira.atlassian.com/issues/,
  https://jira.atlassian.com/browse/JRACLOUD-1
- **Gets:** 5 issue keys with titles, and the status and priority of one.
- **Done when:** the detail pane shows the clicked key, and the list shows 5 keys from the JQL.
- **Needs sign-in:** no; the "Create" and "Edit" controls need an account (ASF disables public signup).
- **Page behaviour seen:** a click on a list row swapped the right-hand detail pane and the URL
  (`/projects/KAFKA/issues/KAFKA-21792`) with no reload. The JQL URL loaded in ~2.6 s into a list plus detail split view.
  The first Atlassian URL I tried (JRACLOUD-1) redirected to a different issue key. A cookie modal covers
  the lower part of jira.atlassian.com; I left it. ASF has a red banner on top.
- **Wait cases:** c06, c13, c15, c16, c14

### 4. Filter a server-rendered tracker with the filter form (Redmine)
- **Steps:** open the issues list; pick "Tracker" in the "Add filter" dropdown; the new filter row appears; leave it
  at "is Defect"; click Apply; read the first five subjects.
- **Sites:** https://www.redmine.org/projects/redmine/issues; any self-hosted Redmine; also
  https://bugzilla.mozilla.org/buglist.cgi?product=Firefox&bug_status=__open__ (Bugzilla)
- **Gets:** 5 defect subjects with their ids.
- **Done when:** the page URL has `set_filter=1` with the tracker filter and the rows are all "Defect".
- **Needs sign-in:** no.
- **Page behaviour seen:** picking a filter added a row at once, with no network. Apply was a full page load
  (~3 s). The page carries rotating job-ad iframes (Criteo) and a sticky ad bar at the bottom; the ad changed on every
  load, and ad iframes shifted the element uids once (a fill on the dropdown failed on a stale uid and the
  dropdown needed a script to set it). Bugzilla opened first on a "Client Challenge" title (a short proof-of-work
  page), then redirected itself to the list without me doing anything.
- **Wait cases:** c02, c13, c16, c22, c24, c26, c27

### 5. Search and switch views in a public Notion database
- **Steps:** open a public notion.site page that embeds a database; click the "Archive" view tab; click Search and
  type a word; open the Filter menu; read the property names; open one row.
- **Sites:** https://redgregory.notion.site/Auto-Archive-Tasks-80713fec6b064091b5ae6a2654cd41f7,
  https://notioner.notion.site/Tables-8ebbd55fd68e4d8aa2109520fbfd83ef,
  https://help-support.notion.site/2e39df2fc341451088fb7db1d8234137
- **Gets:** the rows in one view whose name contains the word (list of titles), and the filter property names.
- **Done when:** the table shows only matching rows and the search box holds the word.
- **Needs sign-in:** no for public pages; Notion test account for the real work (add a row, set a property).
- **Page behaviour seen:** the page shell and text came up in ~0.6 s. A view tab click replaced the rows in ~0.5 s with
  no navigation. Typing in Search filtered the rows locally while I typed and a "Clear search" chip appeared. The
  Filter button opened a small popover with a "Filter by..." box and the property list (c03). Page title and
  tabs stay the same. "Get Notion free" is a fixed button.
- **Wait cases:** c03, c05, c14, c06

### 6. Open a record's side panel and read its properties (Trello public board, OpenProject)
- **Steps:** open the public board or work-package list; dismiss the "About this board" modal if it is there; click
  "Filter cards" and type a keyword; open the first card; read the description and labels; close it.
- **Sites:** https://trello.com/b/nC8QJJoZ/trello-development-roadmap,
  https://community.openproject.org/projects/openproject/work_packages
- **Gets:** the matching card's title, labels and description; the count of matching cards.
- **Done when:** the card detail is open and its description text is on the page.
- **Needs sign-in:** no for reading; the card edit and "Add a card" controls need one.
- **Page behaviour seen:** Trello opened with an "About this board" modal that blocks everything until "Okay,
  got it" is clicked, and an Atlassian cookie bar sits on top of the board (I left it). "Filter cards" opened a side
  panel with the keyword box in focus; it did not need a click to type. OpenProject is an Angular app: an
  empty white shell first, then the table (~0.4 s); clicking a row went to a new route that redirected the
  project slug (`openproject` to `OP`) and showed a blank page, and Back showed a green spinner diamond before
  the table came back (~1 s).
- **Wait cases:** c03, c05, c14, c15, c16, c19

### 7. Read a forum list that loads more as you scroll, open a topic (Discourse)
- **Steps:** open Latest; click "Categories" and read the first category names; go back to Latest; scroll to the
  bottom and count the topics before and after; open the first topic.
- **Sites:** https://meta.discourse.org/latest, any Discourse forum (a settings and records tool for admins when
  signed in)
- **Gets:** the 4 category names, the topic count before and after the scroll, the first topic's title.
- **Done when:** the topic page shows its title and first post.
- **Needs sign-in:** no for reading; replying and editing need an account.
- **Page behaviour seen:** the Categories link was a route change with no reload, tiles shown in < 0.5 s. Scrolling
  to the bottom took the list from 30 to 60 topics in under 2.5 s. Opening a topic was another no-reload route change with
  the title in the header and the text a moment later.
- **Wait cases:** c09, c15, c14, c06

### 8. File a GitHub issue or add a project item (write step)
- **Steps:** open the test repo's Issues, click "New issue", type a title and a body, pick a label, then stop before
  "Submit new issue" (or submit in a repo made for tests). In a project: add an item row, set Status from a
  dropdown, move the card to another column.
- **Sites:** https://github.com/<test-account>/<repo>/issues/new, https://github.com/users/<test-account>/projects
- **Gets:** a filled-but-unsent issue form (title, body and label set), or the card in the new column.
- **Done when:** the label shows on the form (or the card shows the new status and column).
- **Needs sign-in:** GitHub.
- **Page behaviour seen:** only the sign-in redirect seen signed out ("New issue" goes to /login). From the read pages:
  menus and popovers open in under 0.5 s, soft route changes, skeletons on projects. Expect a label popover that
  loads its list after opening and a markdown editor with a preview tab.
- **Wait cases:** c02, c03, c06, c11, c21

### 9. Look up a record in a Notion-style database and edit one property (Notion)
- **Steps:** open the test workspace's database; use Search on a title; open the row as a side peek; change a
  Select property from its dropdown; read the property back; close the peek.
- **Sites:** https://www.notion.so (test account), https://www.notion.so/help/guides/creating-a-database for the steps
- **Gets:** the row's new property value.
- **Done when:** the table row shows the new value after the peek is closed.
- **Needs sign-in:** Notion.
- **Page behaviour seen:** the public version above showed local filtering and fast popovers. The Notion help page
  opens with a cookie box over the lower right and a top banner; a "Try Notion" button sits in the header. The editor
  saves in the background; I could not see saving here.
- **Wait cases:** c03, c05, c06, c23, c33

### 10. Post a message or change a setting in Slack (write step)
- **Steps:** open the workspace, use the search box with a keyword and read the first three results, open a channel,
  type a message into the box but do not send (or send in a test channel), open the preferences and change one
  toggle.
- **Sites:** https://app.slack.com/client/<workspace> (test account); the steps are written up at
  https://slack.com/help/articles/202528808-Search-in-Slack
- **Gets:** three search results with channel names; a drafted message in the box; the toggle's new state.
- **Done when:** the search results list is visible and the draft is in the composer; the toggle shows its new state.
- **Needs sign-in:** Slack.
- **Page behaviour seen:** only the help pages seen. The help article loads in ~0.6 s, has an embedded YouTube
  video (cross-site frame, play button) and a floating help chat button that stays on every page. A click on
  a word in the article body followed a link I did not mean, and the next page took ~3.5 s; typing into the help
  search icon without opening it did nothing (the field is a header icon that has to be clicked first). Expect
  the real app to be a single page with a websocket (typing indicators, new messages arriving while the agent works).
- **Wait cases:** c01, c10 (not seen), c23, c33, c24, c31

### 11. Search a long list with a token-based filter (GitLab work items)
- **Steps:** open the project's issues (the /issues URL becomes /work_items); click the search box; read the token
  list (Type, Label, Assignee, Author, Status, Milestone...); type "Label" and pick the token; choose a value; read
  the first 5 results.
- **Sites:** https://gitlab.com/gitlab-org/gitlab/-/issues, https://youtrack.jetbrains.com/issues (YouTrack)
- **Gets:** the count and 5 titles with their labels.
- **Done when:** the filter shows a token chip and the count changed from 49,352.
- **Needs sign-in:** no for reading.
- **Page behaviour seen:** GitLab redirected /issues to /work_items?view_mode=list on load (~0.7 s) and rendered
  the list at once. Clicking the search box opened a token menu; typing "Label" narrowed it to one item plus
  "Search for this text". YouTrack opens with a blocking "Cookie Settings" modal over the whole page (a framed box
  with Accept All / Manage Settings); with the modal up the queue could not reach the page's search box at all.
- **Wait cases:** c03, c05, c11, c16, c19

### 12. Open a long row-by-row record page with a template (Airtable Universe, shared base)
- **Steps:** open the Universe gallery; read the first three template names; open one; read its description; find the
  "Use template" control (needs an account).
- **Sites:** https://airtable.com/universe, https://www.airtable.com/universe/expzCCzb2b2Q8RI48/insomniac-events-staffing-template
- **Gets:** 3 names and one description paragraph.
- **Done when:** the template page's description is read.
- **Needs sign-in:** no for the gallery; the base itself and copying need an account (not in our set).
- **Page behaviour seen:** the gallery loaded in 0.6 s with a cookie box at the bottom and a "Sign up" button. A
  template page is a marketing page with a hero image, not an editable grid, so nothing here exercises record
  edits. Useful only as a short read-only flow.
- **Wait cases:** c13, c27, c28

## Sites to avoid for agents

- **Airtable (public side):** Universe pages are marketing pages; copying a base or opening a shared view needs an
  Airtable account, which we lack. Cookie box covers the bottom of every page.
- **YouTrack (JetBrains public):** a full-page Cookie Settings modal blocks the search box; we leave banners alone, so
  the agent cannot get past it.
- **Mantis (mantisbt.org/bugs):** timed out (ERR_TIMED_OUT) on load; useful only as a failure case (c17), not a flow.
- **Wikipedia Sandbox and other protected pages:** the edit URL shows "View source", the page is protected; editing
  needs an account.
- **Slack (outside the test account):** no public workspace pages; the help centre is read-only text.
- **Bugzilla (Mozilla):** works, but first shows a "Client Challenge" page. It cleared on its own here; I would not
  count on it for repeated runs from one IP.
- **Redmine.org:** works, but the Criteo job-ad iframes and the sticky bottom ad shift element ids and add
  noise; use it as a noisy flow, not as the main one.
- **Atlassian cloud pages (jira.atlassian.com, Trello):** work signed out, but a cookie modal or bar and the
  "About this board" modal cover the content; expect to need to read around them.
