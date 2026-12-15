# Category: Write and edit Google Docs, Sheets, Slides, Forms and Word or Excel online

Evidence from the research reports: docs.google.com is the top Comet agent site (12.0%); document editing 7.8%,
spreadsheets 4.0%. Reported failures: Sheets data entry overwrote fields, a Canva deck was an incoherent stack of text
boxes, Drive cleanup was slow. Observations below come from signed-out tries on the Research profile; steps that
need an account are marked, with page behaviour taken from what the signed-out view showed plus the reports.

What I verified signed out (none of it needs an account):
- A public Google Sheet opens in view-only mode with the full editor chrome (menus, toolbar, Name box, sheet tabs).
- A public Google Doc opens in the same editor, but its text is not in the accessibility snapshot (canvas). The
  `/mobilebasic` URL of the same doc is plain DOM text with headings and links.
- A public Google Form renders its questions as real textboxes and shows "This is a required question" at once on
  Next, with no server call.
- Microsoft Excel and Word online landing pages show a template gallery without sign-in; "Create blank document"
  redirects to login.microsoftonline.com.

## 1. Workflows

### Read a public Google Sheet and find one cell
- **Steps:** open the sheet's share link; wait for the grid; click the Name box, type a cell such as F12, press Enter;
  read the cell content from the formula bar; open the sheet-tab menu to list the tabs.
- **Sites:** https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgvE2upms/edit (a public
  example sheet with a "Class Data" tab); any sheet shared as "anyone with the link".
- **Gets:** the value of the named cell and the list of tab names.
- **Done when:** the formula bar shows the cell's value and the Name box shows the cell.
- **Needs sign-in:** no for a public sheet; Google (Sheets) for the test account's own sheets.
- **Page behaviour seen:** the page loaded straight to the grid in under 1 s with "Saved to Drive" in the title bar and
  a Sign in button. Grid cells are canvas-drawn; only the formula bar textbox and the Name box hold text. Typing in the
  Name box and pressing Enter jumped the grid at once (about 0.3 s) and the formula bar updated. A "2 collaborators
  have joined" live-region line sits in the page. Menu items (File, Data) are live but most are greyed in view mode.
- **Wait cases:** c02, c03, c14, c23.

### Use the menu search in Sheets or Docs to run a command
- **Steps:** click "Search the menus"; type "sort"; read the suggestions; press Escape (edit mode: pick one).
- **Sites:** the public sheet above; any Docs or Slides file; https://docs.google.com/document/u/0/ (sign-in).
- **Gets:** the list of matching commands ("Sort sheet by column A (A to Z)" and so on); in a signed-in run, the
  command applied.
- **Done when:** the dropdown lists the suggestions, or the command has changed the sheet.
- **Needs sign-in:** no to see suggestions on a public sheet; Google to apply them.
- **Page behaviour seen:** the dropdown filled as I typed, with no visible delay (a local filter), and closed on Escape.
  File menu opened with a short animation.
- **Wait cases:** c03, c05, c11.

### Read a public Google Doc as text
- **Steps:** open the doc's share link; try to read the text; if the page shows only the editor shell, open the same
  doc id with `/mobilebasic`; read headings and links; open Tools then Word count.
- **Sites:** https://docs.google.com/document/d/10Kk3FNgNSnJLYwdwIZn6-UgXvzgHFfYNSbpZzyKA-Kc/edit (a public syllabus),
  other public syllabi found with `site:docs.google.com/document syllabus`.
- **Gets:** the doc's headings, the list of links, and the word count.
- **Done when:** the text of the first heading and the first five links are read.
- **Needs sign-in:** no for public docs.
- **Page behaviour seen:** the edit URL redirected to `?tab=t.0`; the snapshot showed the menu bar, a "Document tabs"
  side panel and an empty "Document content" textbox, with the real text only in a canvas. Tools menu opened in
  about 0.3 s. The `/mobilebasic` route is a plain server-rendered page with headings and mailto links.
- **Wait cases:** c13, c15, c03.

### Open a public Google Form, check its required questions, do not submit
- **Steps:** search Google for `site:docs.google.com/forms viewform feedback survey`; open the third result; read the
  questions; click Next with the fields empty; read the validation messages; leave without submitting.
- **Sites:** https://www.google.com/search?q=site%3Adocs.google.com%2Fforms+viewform+feedback+survey;
  a form such as https://docs.google.com/forms/d/e/1FAIpQLSd5pRDUpkOjWqXpEaYYLOLsJz2xYWbF8N1fDc2vyUmxW4RFyg/viewform.
- **Gets:** the list of questions with which are required, and the error text.
- **Done when:** each question title is listed and the red "This is a required question" lines appear.
- **Needs sign-in:** no to read; the form's owner may require a Google login on other forms.
- **Page behaviour seen:** the form is a normal accessibility tree (headings, textboxes marked required). Next with empty
  required fields produced "This is a required question" under each at once, with no request. The page also
  shows a "Sign in to Google to save your progress" link, which must be left alone. Google search results for this
  query loaded with no bot check.
- **Wait cases:** c02, c12, c13, c19.

### Fill a Google Form for a test account (unsent)
- **Steps:** open the form link; fill text, choice and date fields; go to the next section; stop before Submit.
- **Sites:** forms from the search above; the test account's own form at https://docs.google.com/forms/.
- **Gets:** a filled-but-unsent form with every required question answered.
- **Done when:** the last section shows the Submit button and every required error is gone.
- **Needs sign-in:** no for most public forms; Google for ones restricted to an account.
- **Page behaviour seen:** multi-section forms keep one page; Next swaps the section in place. Required messages
  appear on click, not as you type.
- **Wait cases:** c02, c07, c15.

### Search the Excel template gallery and open a result
- **Steps:** open the budget templates page; click "View all budget templates"; wait for the grid; search "invoice"
  and press Enter; read the first 10 template names; open the sixth.
- **Sites:** https://create.microsoft.com/en-us/templates/budgets (redirects to
  https://excel.cloud.microsoft/create/en/budget-templates/); https://excel.cloud.microsoft/search/budget/.
- **Gets:** a list of 10 template names with their descriptions, and the sign-in prompt that opens the sixth.
- **Done when:** the first 10 names of the invoice results are read.
- **Needs sign-in:** no to browse; Microsoft (Excel online) to open or edit a template.
- **Page behaviour seen:** the first URL redirected to a different domain (excel.cloud.microsoft). "View all" was a
  navigation into a page that took about 4.6 s to go still: shell first, then a grid of 40 cards that fill in as
  images load. Entering "invoice" and pressing Enter was a second navigation that settled in 1.7 s; each card is a
  button with a description in the accessibility tree ("Simple blue timesheet invoice, 1 of 40"). Two links with the same
  text "View all budget templates" make name-based clicks ambiguous.
- **Wait cases:** c12, c15, c16, c14, c27.

### Browse the Word online template gallery signed out and start a blank document
- **Steps:** open Word online; read the template list; type "resume" in "Search templates"; click "Create blank
  document" (this is the sign-in wall; stop there signed out, or continue as the Microsoft test account).
- **Sites:** https://www.microsoft365.com/launch/word (redirects to https://word.cloud.microsoft/en-us/);
  https://www.microsoft365.com/launch/excel; https://www.microsoft365.com/launch/powerpoint.
- **Gets:** the names of 10 resume or cover letter templates; for the signed-in run, a new blank document with a title.
- **Done when:** the template names are listed; signed in, the new blank document is open and named.
- **Needs sign-in:** no for the gallery; Microsoft account for the blank document.
- **Page behaviour seen:** the launch URL redirected (c16) to word.cloud.microsoft with an `wdOrigin` query. The
  gallery listed 32 cards at once. "Create blank document" navigated to login.microsoftonline.com in under 1 s,
  with a "Continue with Google / Apple" option; that page must not be answered.
- **Wait cases:** c14, c16, c13, c19.

### Look up a spreadsheet function in the Sheets function list
- **Steps:** open the function list; click the "Filter with a few keywords" box; type "lookup"; read the matching
  functions and their syntax; open one "Learn more" link.
- **Sites:** https://support.google.com/docs/table/25273?hl=en; https://support.microsoft.com/en-us/excel (Excel
  function reference); https://support.google.com/docs/answer/46977.
- **Gets:** the names and syntax of the lookup functions (HLOOKUP, VLOOKUP, XLOOKUP, LOOKUP) and which one takes
  `[match_mode]`.
- **Done when:** XLOOKUP's syntax line is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the table is huge (about 2,900 lines in the snapshot). The filter box narrowed the table as I typed
  and put `#query=lookup` in the URL with no reload (about 1 s). The first snapshot was already complete.
- **Wait cases:** c05, c15.

### Pick a Vertex42 spreadsheet template and read what it contains
- **Steps:** open the Excel templates page; use the search box for "gantt"; read the results; open a template page;
  read its description and the download link text (do not download).
- **Sites:** https://www.vertex42.com/ExcelTemplates/; https://www.smartsheet.com/free-templates;
  https://www.template.net/.
- **Gets:** the template title, the file type offered and the description of the Gantt template.
- **Done when:** the template page's heading and its "Download" button label are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the page is dense with ads: a full-width ad above the content, another between sections, a
  floating "Excel Templates" bar that appeared after scrolling. After typing "gantt" and Enter in the search box
  the URL did not change within 2.4 s (the search appears to run through an embedded Google search), so the agent has to
  look for results elsewhere on the page or in an overlay.
- **Wait cases:** c01, c22, c25, c27.

### Find a Canva template for a resume or a presentation
- **Steps:** open the Canva templates search for "resume"; read the first template titles; open "All filters"; pick a
  style; read the result count.
- **Sites:** https://www.canva.com/templates/?query=resume; https://www.canva.com/presentations/templates/;
  https://slidesgo.com/.
- **Gets:** the number of results (20,136+ for "resume") and the first 5 template titles.
- **Done when:** the result count and 5 titles are read.
- **Needs sign-in:** no to browse; Canva login to edit.
- **Page behaviour seen:** a "But first, cookies" bottom sheet covers the lower half of the view on arrival (leave it);
  the heading, search combobox and the first cards were ready at once; Canva shows a Log in button and a download-the-app
  section below.
- **Wait cases:** c14, c27, c11, c26.

### Update a spreadsheet from a list of web pages (signed in)
- **Steps:** open the test account's sheet; read the column of company sites; open each site and read the contact
  email; type the value back into the matching cell; check the "Saved" status.
- **Sites:** https://docs.google.com/spreadsheets/; https://excel.cloud.microsoft/ (Excel online); the sites listed in
  the sheet.
- **Gets:** the sheet with the new column filled for the first 5 rows.
- **Done when:** five cells hold values and the title bar shows "Saved to Drive".
- **Needs sign-in:** Google (Sheets) or Microsoft (Excel online).
- **Page behaviour seen:** from the public sheet: cells are drawn on a canvas, so the agent selects a cell through the
  Name box and types; the formula bar is the only readable text, and the status button reads "Document status:
  Saved to Drive." (this is the signal to look for after an edit). The reports add that Sheets entry overwrote
  fields when the agent clicked the wrong cell.
- **Wait cases:** c02, c04, c23, c30.

### Draft a Google Doc or Slides deck from research (signed in)
- **Steps:** open docs.google.com/document/create; type a title and three headings; paste a paragraph under each; open
  Slides and add three slides; read the save status.
- **Sites:** https://docs.google.com/document/create; https://docs.google.com/presentation/create;
  https://docs.google.com/document/u/0/.
- **Gets:** a doc with a title and three headed sections, and a deck with three slides.
- **Done when:** the title bar shows "Saved to Drive" and the outline lists the three headings.
- **Needs sign-in:** Google.
- **Page behaviour seen:** the create URLs go to accounts.google.com sign-in when signed out (a redirect that
  carried the continue URL; one tab call returned "Requesting main frame too early" while the redirect was still
  running). When signed in the editors are canvas-based, so the document text is not in the snapshot.
- **Wait cases:** c16, c04, c23, c30, c29.

## 2. Sites to avoid for agents

- **docs.google.com home, /document/create, /spreadsheets/create:** redirect to the Google sign-in page signed out; the
  sign-in page must not be answered.
- **Word, Excel and PowerPoint online "create" and "open":** go to login.microsoftonline.com; the only signed-out view is the
  template gallery.
- **Guessed Google file ids:** return "Sorry, the file you have requested does not exist"; find real public files
  through search, never by making up an id.
- **zoho.com/sheet/templates/:** a 404 on the URL I tried (the site's page changed); find it through the site's own
  menu.
- **Vertex42 search:** the search box did not change the page; heavy ads (full-width banners, a floating bar).
- **Canva:** a cookie bottom sheet covers the page (leave it); editing needs a login.
- **Google Docs and Sheets editing as an agent:** the grid and the document text are drawn on a canvas; read a doc
  through `/mobilebasic` and a sheet through the formula bar and Name box.
- **Google Search for `site:docs.google.com` queries:** worked without a bot check in this run; if one appears, use
  DuckDuckGo or Bing.
