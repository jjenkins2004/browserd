# Search YouTube and summarize a video's page, a long article or a podcast page

Tried read-only on the Research profile, signed out, on 2026-12-14. Sites I opened: YouTube (search, filter, watch page,
transcript), Apple Podcasts, Spotify web, TED, Wikipedia, NYT, Medium, BBC, Reuters, Le Monde, Dailymotion, Bilibili,
Lex Fridman transcript page, Listen Notes, The Guardian. Where I did not step further than the load, the workflow says so.

## Workflows

### 1. Search YouTube for a lecture, filter to long videos, and summarize the top result's page

- **Steps:** open YouTube search for "stanford cs229 lecture"; open Search filters and choose "Over 20 minutes"; open the
  first regular (non-Shorts, non-ad) result; read the title, channel, view count and description; expand the description.
- **Sites:** https://www.youtube.com/results?search_query=stanford+cs229+lecture
- **Gets:** title, channel, views, upload date and a 3-sentence summary of the description.
- **Done when:** the agent has the description text from the expanded panel.
- **Needs sign-in:** no.
- **Page behaviour seen:** the results page has Google ads at the top (links to googleadservices) and Shorts shelves
  between and above regular videos; the filter button opens a menu at once and each filter is a link that reloads results
  (route change, URL gains `sp=...`). After the filter click the page never held still for 1 s in 10 s (ads and
  thumbnails keep changing). The watch page autoplays the video; "more" under the description expanded it in ~0.4 s with
  no reload.
- **Wait cases:** c03, c13, c15, c22, c26, c31, c25.

### 2. Open a YouTube video's transcript and summarize it

- **Steps:** open a video page; click "more" under the title; click "Show transcript"; read the transcript segments (or
  use the "Search transcript" box for a term); summarize.
- **Sites:** https://www.youtube.com/watch?v=9hIQjrMHTv4 (any watch page); YouTube search as in workflow 1.
- **Gets:** a 5-bullet summary with timestamps of the first and last segments.
- **Done when:** the transcript panel shows segments, and the agent has read to the last one.
- **Needs sign-in:** no. Some videos show "No captions are available" (disabled caption button), so there is no transcript.
- **Page behaviour seen:** the transcript button is inside the expanded description; clicking it opened a side panel
  within ~0.5 s, with the segments filling in a moment later (a heading and a search box first, then the list). The video
  keeps playing under it, and the page changed continuously: a "stable for 1 s" wait took 4.5 s here.
- **Wait cases:** c03, c06, c14, c22, c31.

### 3. Read a YouTube video's description, chapters and top comments

- **Steps:** open a watch page; expand the description; scroll down; wait for the Comments heading to fill with comments;
  read the first 5.
- **Sites:** https://www.youtube.com/watch?v=9hIQjrMHTv4 and any other watch page.
- **Gets:** the first five top-level comments with like counts, plus the first chapter title if there are chapters.
- **Done when:** five comments are in the page text.
- **Needs sign-in:** no (the Comments heading is there signed out; comments load lazily when scrolled into view).
- **Page behaviour seen:** the watch page loads as an app shell (player, title, a sidebar of 20+ recommended videos),
  the comments section is a heading until scrolled to. Sidebar videos change; "Autoplay is on", so the page can move to
  the next video if the first one ends.
- **Wait cases:** c09, c14, c22, c26, c31, c34.

### 4. Find a podcast on Apple Podcasts, open the latest episode and summarize its show notes

- **Steps:** open the Apple Podcasts web search for "planet money"; open the top Show; open the latest episode; read
  the episode description, runtime and the "Episode Webpage" link.
- **Sites:** https://podcasts.apple.com/us/search?term=planet%20money, https://podcasts.apple.com/us/podcast/planet-money/id290783428
- **Gets:** episode title, date, runtime and a 3-sentence summary of the notes.
- **Done when:** the episode page text (description and credits) is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the search URL renders results directly (top hit, Shows, Channels, Episodes with the full
  show notes inside the link text), no spinner needed. Clicking an episode navigated to a new server-rendered-style
  page that settled in ~1.3 s. The Play button is present; playback needs a sign-in, so nothing starts.
- **Wait cases:** c12, c13, c14, c15.

### 5. Find a podcast on Spotify web, open a show and summarize its latest episodes

- **Steps:** open the Spotify web podcast search for "lex fridman"; open the first show; read the title, the show
  description and the top three episode descriptions and outlines.
- **Sites:** https://open.spotify.com/search/lex%20fridman/podcasts, https://open.spotify.com/show/2MAi0BvDc6GTFvKFPXnkCL
- **Gets:** latest three episode titles with guest and the first five outline timestamps of the latest.
- **Done when:** three episodes' text has been read.
- **Needs sign-in:** no for reading; the page shows "Log in", "Sign up" and a "Sign up free" bar that must be left alone.
- **Page behaviour seen:** a client-rendered app: the search results list (12+ near-duplicate shows with the same name,
  including AI "summary" and translated shows) appeared ~2 s after load; the show page came from a route change with a
  ~3 s settle, the heading first, then episode rows whose text holds the full description. Play buttons present, nothing
  plays signed out.
- **Wait cases:** c14, c15, c06, c22.

### 6. Get an episode's transcript from a show's own site and summarize it

- **Steps:** from the episode description's "Transcript:" link (or the show's website), open the transcript page; scroll
  through; summarize the main claims.
- **Sites:** https://lexfridman.com/daniel-kokotajlo-transcript, https://www.npr.org/ (episode webpage link on Apple Podcasts)
- **Gets:** a 5-bullet summary and the speaker names.
- **Done when:** the page's last section (end of transcript) is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the lexfridman.com transcript is one long server-rendered page (about 2,800 snapshot lines,
  settled in ~2.3 s), no bot check, no scroll loading. Text is the entire interview, so reading it is a token cost, not a
  wait.
- **Wait cases:** c13, c27.

### 7. Search TED for a topic, open a talk and read its transcript

- **Steps:** open TED talks search for "creativity"; read the count ("890 results"); open the first talk; click "Read
  transcript"; summarize.
- **Sites:** https://www.ted.com/talks?q=creativity
- **Gets:** talk title, speaker, and a summary of the transcript.
- **Done when:** transcript text is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** the search results (sorted by Newest, a "Filter and sort" button and a cookie notice text) were
  server-rendered and settled in ~2.2 s. The talk page opened with a video player that autoplays: the page did not stay
  still for 1.5 s in 12 s. A "Read transcript" button is on the page.
- **Wait cases:** c13, c22, c31, c26.

### 8. Search Wikipedia and summarize a long article's section

- **Steps:** use Wikipedia's search for "history of the internet"; (Wikipedia redirects an exact match straight to the
  article); read the lead and the headings; open one section ("1989-2004") and summarize.
- **Sites:** https://en.wikipedia.org/wiki/Special:Search?search=history+of+the+internet
- **Gets:** the article's section list and a 5-sentence summary of one section.
- **Done when:** the section is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** a search for an exact title redirected (c16) to the article, a plain server-rendered page of
  about 8,700 snapshot lines (settled in ~1 s, almost all references). No ads, no banners. The best page for a long-text
  baseline.
- **Wait cases:** c13, c16.

### 9. Search a news site and summarize an article (BBC, The Guardian, Reuters)

- **Steps:** open the site's search (or section) page, read the first results' headlines, open the first article, read it
  and summarize.
- **Sites:** https://www.bbc.com/search?q=climate+report, https://www.theguardian.com/uk/technology, https://www.reuters.com/technology/
- **Gets:** headline, date and a 3-sentence summary of the first article.
- **Done when:** article text is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** BBC search was server-rendered and settled in ~1.8 s, with an "Accept and Continue" consent
  overlay in the page text (read around it). The Guardian settled in ~1.8 s. Reuters took ~3.8 s to settle and did not
  show a bot check on this section page (in the past it has on articles; I did not open one).
- **Wait cases:** c13, c26, c27, c30.

### 10. Open a paywalled or member-only article and summarize what is visible

- **Steps:** open the NYT technology section; open the first article (or a Medium search for "attention economy" and
  open the first story); read until the paywall or "Member-only story" gate; summarize what is visible.
- **Sites:** https://www.nytimes.com/section/technology, https://medium.com/search?q=attention+economy
- **Gets:** headline plus the summary of the visible text, and a note whether a gate stopped the text.
- **Done when:** the text ends in a gate or the end of the article.
- **Needs sign-in:** no; the paywall is the wall (do not sign in).
- **Page behaviour seen:** the NYT section settled in ~1.4 s and shows 20+ headlines plus "Log in" and "Subscribe"
  links; the first click went to a video page (not an article) and settled in 1.7 s. Medium search results listed ten
  stories with "Member-only story" buttons on several; clicking a result did not navigate within my test (the click
  reported success and the page text was still the search page).
- **Wait cases:** c01, c13, c19, c26.

### 11. Search a regional or video site and summarize a result (Le Monde, Bilibili, Dailymotion)

- **Steps:** open the site's search for a topic ("intelligence artificielle", "machine learning lecture", "ted talk");
  read the first results' titles; open the first and summarize its page.
- **Sites:** https://www.lemonde.fr/recherche/?search_keywords=intelligence+artificielle,
  https://search.bilibili.com/all?keyword=machine+learning+lecture, https://www.dailymotion.com/search/ted%20talk/videos
- **Gets:** the first three result titles and a summary of the first page.
- **Done when:** the first result's text is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Le Monde redirected the search to `&page=1`, settled in ~2.1 s with a big consent bar ("Accepter
  et continuer") that must be left alone. Bilibili redirected to its `search.bilibili.com/zh-Hans/all` URL and a login
  modal (a QR code and "login" form) opens over the results after ~3.5 s; results text is behind it. Dailymotion's
  results settled in ~1.6 s with a cookie notice; all results are "Verified Partner" uploads.
- **Wait cases:** c16, c19, c13, c26.

### 12. Summarize a YouTube Shorts-heavy or ad-heavy results page (find the best video, not the Shorts)

- **Steps:** search YouTube for a topic, scroll the results past Shorts shelves and sponsored cards, list the first 5
  regular videos with channel and length.
- **Sites:** https://www.youtube.com/results?search_query=stanford+cs229+lecture
- **Gets:** a list of 5 regular videos (title, channel, length), skipping ads and Shorts.
- **Done when:** five regular watch links have been listed.
- **Needs sign-in:** no.
- **Page behaviour seen:** the snapshot had 3 sponsored blocks (googleadservices links) before the first video and 2
  Shorts shelves of 5-10 items each; the list grows when scrolled (infinite scroll).
- **Wait cases:** c09, c22, c25, c26.

## Sites to avoid

- **Listen Notes** (listennotes.com): a "Just a moment... Are you a robot?" check with a "Verify you are human" box on
  the first request. Unusable for agents.
- **Bilibili** search: a login modal with a QR code covers the results after a few seconds, and most pages push sign-in;
  read-only use is poor.
- **Medium**: many stories are "Member-only story"; the result click did not open the story for me. Use only to test
  gate handling.
- **NYT, Le Monde, BBC**: paywall, "Subscribe" and consent bars. Readable around, but the text can stop at a gate.
- **Spotify web**: nothing plays without sign-in, and search lists many near-duplicate shows; use Apple Podcasts instead.
- **YouTube and TED watch pages**: they never hold still (autoplay, ads, sidebars), so a "page is still for 1 s" wait
  runs to its limit; use element-based waits (the transcript or comments heading) instead.
- **Reuters**: no bot check on the section page, but known for one on articles; I did not open an article.
