# Category: Triage webmail (search, read, label, archive, draft; send only to the test account itself)

Evidence base: Comet email 11.2% of queries (Gmail 70%, Outlook 14%); delete/unsubscribe 31%, search 49%, summarize 23%,
send 10% of email queries. The author's own use is 6.0% of his steps.

Method: the signed-in sites could not be driven from this profile, so I opened each site's signed-out page, the
disposable public inboxes (the only places an inbox can be read with no account), and the Gmail Help Center. Notes under
"Page behaviour seen" are what I saw; "Expected" marks what I could not see signed out and take from the research reports
and the help pages.

## Signed-out landing behaviour of the mail sites (seen)

| Site | What the start URL did |
|---|---|
| mail.google.com | Redirect to the workspace.google.com marketing page after about 1.7 s (c16); no sign-in form without clicking through |
| outlook.live.com/mail/0/ | Redirect after about 6.7 s to a long microsoft.com marketing page with carousels, tabs and a "Sign in" button (c16, c22) |
| mail.yahoo.com | Redirect to login.yahoo.com, a one-field form, "Stay signed in" pre-ticked, "Sign in with Google" button |
| mail.proton.me | Redirect to account.proton.me/mail, a single sign-in form, no wait |
| app.fastmail.com/login | Plain one-field login form, loaded in under 2 s |
| app.tuta.com | Login form after about 4 s (app shell, then form) |
| mail.zoho.com | Redirect to a long business marketing page with no login form on it |
| 360.yandex.com/mail | Marketing page, a cookie dialog opens over it, "Log in" link goes to passport.yandex.com |
| account.mail.ru | Redirect to id.vk.ru (VK ID) sign-in, 4.6 s, with "Gosuslugi", Google, Yandex buttons |
| mail.naver.com | Redirect to nid.naver.com login: ID, password, passkey, Apple/Google/Line |
| email.seznam.cz | Redirect to login.seznam.cz, one field plus bank and ID providers |
| mail.rediff.com | Heavy portal page, 5.3 s to settle, sign-in form beside news and payments widgets |
| gmx.com, web.de | A consent page ("We Care About Your Privacy") covers the whole page before anything else; left alone |

None of these showed a CAPTCHA signed out. Google, Microsoft and Yahoo are the ones likely to show a bot or device check at
sign-in (users report a Google login check on remote browsers).

## Workflows

### 1. Search Gmail with operators and read the top result

- **Steps:** open Gmail; click the search box; type an operator query such as `from:<sender> newer_than:30d has:attachment`;
  press Enter; read the first five rows (sender, subject, date); open the first row and read the body.
- **Sites:** https://mail.google.com/ ; operator list at https://support.google.com/mail/answer/7190
- **Gets:** the subject, sender, date and the first two lines of the body of the three newest matches.
- **Done when:** the result list shows the query in the search box and the agent has read three rows and opened one.
- **Needs sign-in:** Google (Gmail test account).
- **Page behaviour seen:** Expected: Gmail is one app shell; the search box shows suggestion chips as you type; Enter
  replaces the list in place with a loading bar, and opening a row changes the URL hash without a reload. The Help page
  for operators (signed out) is a static server-rendered page with tabs for Computer, Android and iPhone.
- **Wait cases:** c11, c12, c14, c15, c06, c23.

### 2. Search Outlook mail with a filter and read one message

- **Steps:** open Outlook on the web; click the search box; type a sender name; pick a scope ("Inbox"); press Enter; apply the
  "Unread" or "Has attachments" filter chip; open the second result in the reading pane.
- **Sites:** https://outlook.live.com/mail/ ; https://outlook.office.com/mail/
- **Gets:** the subject, date and first paragraph of the second result, and the count of results shown.
- **Done when:** the reading pane shows the message and the filter chip is highlighted.
- **Needs sign-in:** Microsoft (Outlook test account).
- **Page behaviour seen:** Signed out, the start URL redirected after about 6.7 s to a marketing page with auto-changing
  carousels (c16, c22). Expected when signed in: an app shell then the list (skeleton rows), suggestions under the box
  with a delay, the list replaced after Enter, the reading pane filled by a fetch with no URL reload.
- **Wait cases:** c11, c12, c14, c15, c06, c16, c22.

### 3. Archive a batch of read messages, then undo

- **Steps:** search `older_than:1y in:inbox` (Gmail) or filter "Older"; tick the first three rows' checkboxes; click
  Archive; read the confirmation toast; click Undo; confirm the three rows are back.
- **Sites:** https://mail.google.com/ ; https://outlook.live.com/mail/ ; https://mail.yahoo.com/
- **Gets:** a list of the three subjects archived, and whether Undo restored them.
- **Done when:** after Undo the three subjects are in the inbox list again.
- **Needs sign-in:** Google or Microsoft test account.
- **Page behaviour seen:** Expected, from the research reports: row actions appear on hover and sit close together (an
  agent mis-clicked "report spam" in one report); archive removes the rows at once and shows a snackbar for several
  seconds; Undo restores them after a round trip.
- **Wait cases:** c05, c06, c03, c04, c08, c25.

### 4. Create a label and apply it to a search result

- **Steps:** search `from:<sender>`; select all results on the page; open the Label menu; choose "Create new"; type a
  name; confirm; check the label appears in the left rail with the count; open it.
- **Sites:** https://mail.google.com/ ; https://outlook.live.com/mail/ (categories instead of labels)
- **Gets:** the label name and the number of messages shown under it.
- **Done when:** the label in the left rail opens and lists the same messages.
- **Needs sign-in:** Google or Microsoft test account.
- **Page behaviour seen:** Expected: the Label menu animates open with its own search field; "Create new" opens a modal
  dialog; confirming closes it and a toast says the label was applied; the left rail updates without a reload.
  Gmail Help (https://support.google.com/mail/answer/118708) is signed-out readable.
- **Wait cases:** c03, c19, c06, c05, c23.

### 5. Unsubscribe from one newsletter

- **Steps:** search `unsubscribe category:promotions`; open the first message; click "Unsubscribe" next to the sender
  name; read the confirmation dialog; stop at the dialog (or confirm if the test account is the target).
- **Sites:** https://mail.google.com/ ; https://outlook.live.com/mail/ ; help: https://support.google.com/mail/answer/15433283
- **Gets:** the sender name, and whether the link opened a dialog, a new tab, or an in-page confirmation.
- **Done when:** a confirmation message appears, or the sender's own unsubscribe page is open in a new tab.
- **Needs sign-in:** Google or Microsoft test account.
- **Page behaviour seen:** Expected from reports: Gmail shows its own dialog; a link in the body opens the sender's
  page in a new tab with its own form (reported as "took forever"). Typing "unsubscribe from emails" in the Gmail Help
  search box showed a suggestion list after about 0.3 s and Enter went to a server-rendered results page with snippets
  (c11, c12, c13).
- **Wait cases:** c19, c18, c13, c06, c11, c12.

### 6. Draft a reply, save it, and leave it unsent

- **Steps:** open a message; click Reply; type two sentences in the body; wait for "Draft saved"; close the compose
  window; open Drafts and check the draft is listed.
- **Sites:** https://mail.google.com/ ; https://outlook.live.com/mail/ ; https://app.tuta.com/ (sign-in only seen)
- **Gets:** the draft's subject and first line as listed in Drafts.
- **Done when:** the Drafts folder lists the draft.
- **Needs sign-in:** Google or Microsoft test account.
- **Page behaviour seen:** Expected: the compose window opens as a docked panel with an animation (c03); the editor is a
  rich-text field (typing may be rewritten); autosave status appears after a pause (c04) and the draft count in the
  left rail changes with a delay (c23). On Guerrilla Mail the Compose link is a normal page (see 10).
- **Wait cases:** c03, c02, c04, c23, c30.

### 7. Send a message to the test account itself and find it arrive

- **Steps:** click Compose; type the test account's own address in To; fill Subject and a one-line body; press Send;
  wait for the "Message sent" toast; open Inbox; wait for the new message to appear; open it.
- **Sites:** https://mail.google.com/ ; https://outlook.live.com/mail/
- **Gets:** the arrival time shown in the list and the subject of the received copy.
- **Done when:** the message is open from the Inbox with the subject sent.
- **Needs sign-in:** Google or Microsoft test account (send only to itself).
- **Page behaviour seen:** Expected: address field turns the typed text into a chip with suggestion popups (c11);
  Send closes the compose panel and shows a toast, then the inbox list updates by polling or a push after a few seconds
  (c23, c33); no reload.
- **Wait cases:** c11, c03, c06, c23, c33.

### 8. Summarize the latest five messages

- **Steps:** open the inbox; open message 1; read it; go back (or click the next row); repeat for five; write a
  one-line summary of each.
- **Sites:** https://mail.google.com/ ; https://outlook.live.com/mail/ ; https://mail.yahoo.com/
- **Gets:** five lines: sender, subject, a short summary.
- **Done when:** five messages have been opened and summarized.
- **Needs sign-in:** Google or Microsoft test account.
- **Page behaviour seen:** Expected: each open is a route change in the app (c15); the body may load in an iframe;
  long threads collapse earlier messages; reports say agents do this "very slowly", one open and back per email.
  Atlas took 2.5 min for five emails in a consumer test.
- **Wait cases:** c15, c06, c24, c32, c23.

### 9. Read a public inbox and open a message (signed out)

- **Steps:** open `https://www.mailinator.com/v4/public/inboxes.jsp?to=<name>`; read the list of senders, subjects and
  ages; click the third row; read the headers and body; click the TEXT or LINKS tab; go back to the inbox.
- **Sites:** https://www.mailinator.com/ ; https://yopmail.com/en/ ; https://www.guerrillamail.com/
- **Gets:** the sender, subject and body text of the third message, and the list of links in it.
- **Done when:** the LINKS (or TEXT) tab shows content for the opened message.
- **Needs sign-in:** no.
- **Page behaviour seen:**
  - Mailinator: inboxes are public and live; the `john` inbox showed 8 rows aged 2 to 44 minutes and new rows keep
    arriving (c23). Clicking a row changed the URL to `?msgid=...` and swapped the list for the message in place with
    no full reload (c15). The HTML body sits in an iframe with a blank document (`about:blank`) (c32); tabs HTML, TEXT,
    JSON, RAW, LINKS, SMTP_LOG, ATTACHMENTS. Typing `support.` in the box and pressing GO raised a JS alert "Invalid
    inbox query" that blocks the page until handled (c19). An empty inbox shows "This Inbox is Currently Empty".
    Message bodies are untrusted spam text (prompt-injection risk).
  - Yopmail: typing a name and Open inbox moved to `/en/wm` in about 4.8 s; the inbox panel is an iframe, ad
    iframes (Google Ads) surround it and the empty inbox said "This inbox is empty" (c13, c24, c22).
  - Guerrilla Mail: the page never reached a quiet state in 15 s (ads, polling) (c22, c23); it came with a Welcome
    message; clicking the message row navigated to `#google_vignette`, a full-page Google ad interstitial (c25).
- **Wait cases:** c12, c15, c23, c32, c19, c22, c24, c25.

### 10. Compose a draft form on a disposable mail site, fill it, and stop (signed out)

- **Steps:** open Guerrilla Mail; click COMPOSE; read the form fields; fill To, Subject and body with test text; do
  not send.
- **Sites:** https://www.guerrillamail.com/compose ; https://www.mailinator.com/ (read only)
- **Gets:** a filled-but-unsent compose form (the field values read back).
- **Done when:** the three fields hold the typed values and nothing is sent.
- **Needs sign-in:** no.
- **Page behaviour seen:** I opened only the landing page, not the form (a send is not allowed). The landing page
  loaded with Google ad iframes, a "Close shopping anchor" button on a sticky ad bar, and an inbox that keeps
  polling; the layout grows when the ads arrive (c22, c27).
- **Wait cases:** c02, c22, c24, c27, c25.

### 11. Find help for a mail task in a help centre (signed out)

- **Steps:** open Gmail Help; click the search box; type "unsubscribe from emails"; read the suggestion list; press
  Enter; read the top three result snippets; open the first result; read the steps.
- **Sites:** https://support.google.com/mail/ ; https://support.microsoft.com/outlook ; https://help.yahoo.com/
- **Gets:** the numbered steps from the first article.
- **Done when:** the article page is open and its steps are read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the help-centre search box is a combobox; suggestions appeared after about 0.3 s; Enter went
  to a server-rendered results page (`/mail/search?q=...`) in about 1.3 s; results have bolded snippets and also
  link to community threads and a 2009 blog post. The operator page has tabs (Computer, Android, iPhone) that switch in
  place (c13, c11, c12, c03).
- **Wait cases:** c11, c12, c13, c05.

### 12. Switch between Gmail views: Inbox tabs, Starred, Archive

- **Steps:** open Gmail; click the Promotions tab; read the first five rows; click "Starred" in the left rail; click
  "All Mail"; scroll the list; read the next 25 rows.
- **Sites:** https://mail.google.com/ ; https://outlook.live.com/mail/ (Folders) ; https://mail.yahoo.com/
- **Gets:** counts and the first five subjects of each view.
- **Done when:** three views have been read.
- **Needs sign-in:** Google or Microsoft test account.
- **Page behaviour seen:** Expected: hash route change per view (c15), a short blank or loading bar, the list
  paged (50 per page) with older/newer buttons or loaded as you scroll in Outlook (c09), the left rail count
  updating later (c23).
- **Wait cases:** c15, c09, c14, c23.

## Sites to avoid for agents

- **Gmail and Outlook signed out:** both redirect to marketing pages (about 1.7 s and 6.7 s); no inbox is visible.
  Outlook's marketing page has auto-moving carousels that keep the page from settling.
- **Yahoo, Proton, Fastmail, Tuta, Naver, Seznam, Mail.ru (VK ID), Yandex Passport:** reach only a sign-in form.
  Mail.ru sends you to VK ID, so there is a cross-site hop.
- **GMX and web.de:** a full-page consent wall first; consent must not be accepted, so nothing past it can be read.
- **Guerrilla Mail:** never quiet (ads and polling), plus a full-page Google ad interstitial after a click; poor for
  testing page readiness by a "quiet" rule, though good as a noise test.
- **temp-mail.org:** loaded in 5.9 s with a generated address; I did not see its inbox; no bot check seen
- **Public inbox sites in general:** bodies are untrusted third-party spam; keep the agent read-only.
- **Rediff:** a heavy portal page (news, payments) around a small sign-in form, 5.3 s to settle.
