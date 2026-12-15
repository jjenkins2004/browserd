# Search and read social threads and feeds, draft a reply without posting

Tried signed out on the Research profile on 2026-12-14. Where a draft needs a reply box, only Reddit has a test account;
every other site below is read-only and signed out. "Draft" means the agent writes the reply text in its answer (or
types it into an open, unsent reply box on Reddit and leaves it there).

## Workflows

### 1. Find the best-answered Reddit threads on a topic and summarize the consensus
- **Steps:** open Reddit search, type the topic, set type Posts, sort Top, time Past year; open the top 3 results;
  in each, read the first ~15 top-level comments and the sort menu (Best); note the common recommendations.
- **Sites:** https://www.reddit.com/search/?q=mechanical%20keyboard%20recommendation&type=posts&sort=top&t=year ;
  https://www.reddit.com/r/AskReddit/top/?t=day ; https://lemmy.world/search (Reddit-like alternative).
- **Gets:** a list of 5 recommendations with how many threads name each, and the thread URLs.
- **Done when:** three threads are read and the list is written.
- **Needs sign-in:** no.
- **Page behaviour seen:** the search URL with filters in the query string loads results in ~1.7 s with no skeleton
  I could catch. Scrolling to the bottom added ~19 results within 3 s (18 to 37 links), infinite scroll. Promoted
  posts are mixed into the feed as normal-looking rows. Opening a result is a route change that took ~0.5 s to navigate
  and ~2.5 s until the page was still; comments are in `article` elements (about 25 shown at first), with "N more
  replies" buttons that fetch on click. The sort menu (Best/Hot/New/Top) is a small popup of links. The Add-comment
  button is disabled when signed out and a Log In link sits in the header.
- **Wait cases:** c12, c06, c09, c15, c03, c14, c22.

### 2. Read a Reddit thread, then draft a reply without posting it
- **Steps:** open a given thread URL; read the post and the top comments; click Reply under a chosen comment or the
  top-level comment box; type the draft; stop before the Comment button; clear or leave the draft.
- **Sites:** https://www.reddit.com/r/AskReddit/ (any thread); https://news.ycombinator.com/item?id=1 (reply box
  appears after sign-in, which we have no account for, so read-only there).
- **Gets:** a filled-but-unsent reply, and the text of it in the answer.
- **Done when:** the reply box holds the draft and no submit was clicked.
- **Needs sign-in:** Reddit account (test account) to see the reply box; signed out the box is disabled (I only saw
  that).
- **Page behaviour seen:** signed out, thread load is a route change with the comment tree rendered after ~2 s; the
  Reply buttons exist on every comment but the composer was not tried (needs sign-in). The composer is expected to be a
  rich-text field that expands on focus.
- **Wait cases:** c15, c14, c02, c19, c11.

### 3. Search Hacker News for a topic and read the best-voted discussion
- **Steps:** open HN Algolia search with the query; switch the type to Stories and sort to Popularity; set the date
  range (Last 24h / Past Week / Past Month / Past Year / Custom) in the third dropdown; open the top result's comments
  page on news.ycombinator.com; read the top comments.
- **Sites:** https://hn.algolia.com/?q=browser%20agent&type=story&sort=byPopularity ; https://news.ycombinator.com/ ;
  https://hn.algolia.com/?q=claude&type=comment .
- **Gets:** the 5 top stories with points and comment counts, plus a 3-line summary of the top comment thread.
- **Done when:** the 5 titles with counts and the summary are written.
- **Needs sign-in:** no.
- **Page behaviour seen:** Algolia results arrive ~1.3 s after load with no visible skeleton; changing a dropdown
  filter re-fetches and replaces results in place (search-as-you-type, no URL reload). The filter dropdowns are
  listbox popups that open instantly. The news.ycombinator.com item pages are plain server-rendered HTML, fully
  loaded when the navigation returns; the `[–]` collapse links are client-side only. Pagination is buttons 1 to 6.
- **Wait cases:** c11, c05, c06, c03, c13.

### 4. Read a long old-style forum thread and pull the decisions out of it
- **Steps:** open the forum's topic list, open the 4th topic, read every reply on page 1, follow the pager to page 2.
- **Sites:** https://steamcommunity.com/app/730/discussions/ ; https://meta.discourse.org/latest ;
  https://slashdot.org/ (story comments).
- **Gets:** a list of the positions taken and who agreed, in 5 bullets.
- **Done when:** the last page is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** Steam lists are server-rendered tables whose rows keep changing ("Just now",
  reply counts tick up) between loads; opening a topic is a full navigation (~2 s still) with a numbered pager
  (`forum_paging`). Discourse (Meta) opens a topic as a route change without reload (~2 s) and loads further posts as
  you scroll; its first view held one post element. Slashdot loads a story page with a full-width consent banner at
  the bottom and an ad column.
- **Wait cases:** c13, c15, c09, c22, c26.

### 5. Search Mastodon or another fediverse server for a hashtag and read recent posts
- **Steps:** open the hashtag page, scroll until about 80 posts are loaded, read them, open one post's reply thread.
- **Sites:** https://mastodon.social/tags/browsers ; https://mastodon.social/explore ;
  https://lemmy.world/c/technology .
- **Gets:** 10 posts on the topic with author handle, time and a one-line gist each.
- **Done when:** 10 posts are listed.
- **Needs sign-in:** no for hashtag and explore pages; keyword search of posts needs an account.
- **Page behaviour seen:** Mastodon renders an app shell then 40 posts in ~2 s; scrolling to the bottom appended
  another 40 within ~2.7 s (40 to 80 `article` nodes, page height 11,800 px to 24,000 px). A Sign up button is pinned
  at the bottom. Lemmy.world showed a Cloudflare "Just a moment" page title that stayed stale after the real page had
  rendered (the tab title was wrong, the content was right); then 20 posts, and its search page loaded filters
  (Posts/All/Top All Time) and results in ~2 s.
- **Wait cases:** c14, c09, c22, c16, c26.

### 6. Read the comments under a YouTube video
- **Steps:** search YouTube for a topic, open the top non-sponsored result, scroll to the comments, read the first 15
  top comments, open one comment's replies.
- **Sites:** https://www.youtube.com/results?search_query=browser+automation+mcp ; https://www.youtube.com/ .
- **Gets:** the 5 most-liked comments quoted in a line each and the video title.
- **Done when:** 5 comments are written down.
- **Needs sign-in:** no.
- **Page behaviour seen:** the results page took ~8 s to go still, the first row was a Sponsored ad, then 19 video
  renderers. Opening a video is a route change; the page never reaches a 1.5 s still window within 15 s (video
  plays, an ad played first and then the video started, `paused` false). Comments are absent (0) until the comments
  section is scrolled into view; after scrollIntoView on `#comments` 16 comment threads appeared within ~4 s.
- **Wait cases:** c15, c31, c22, c09, c14, c25.

### 7. Read the answers on a Stack Overflow question and pick the accepted one
- **Steps:** open a tag page sorted by votes, open the first question, read the question and the accepted answer.
- **Sites:** https://stackoverflow.com/questions/tagged/playwright?tab=votes ; https://meta.discourse.org/search .
- **Gets:** the question title, the accepted answer's key line, and the vote count.
- **Done when:** the accepted answer is read.
- **Needs sign-in:** no.
- **Page behaviour seen:** server-rendered; load went still after ~2.8 s, the tag page carries a sign-up promo box
  and a sponsored block. Opening a question is a navigation (~2.5 s plus ~4.6 s still), 14 answer elements on a
  high-vote question.
- **Wait cases:** c13, c26, c22, c30.

### 8. Scan a social hashtag page for public posts without logging in
- **Steps:** open the tag page, take a screenshot-read of the first screen, open one post.
- **Sites:** https://www.instagram.com/explore/tags/webdesign/ ; https://www.tumblr.com/tagged/web%20design ;
  https://www.threads.com/search?q=browser%20agent .
- **Gets:** 5 posts with author and caption snippet.
- **Done when:** 5 posts are listed or a sign-in wall stops it (report which).
- **Needs sign-in:** no, but it is walled quickly.
- **Page behaviour seen:** Instagram redirects /explore/tags/ to /popular/<tag>/ and shows a grid of reels signed
  out (~1.8 s); opening a reel is a route change with a "Get the full experience" modal over it and the reel
  autoplaying. Tumblr shows the tag page with a pinned "Join over 100 million users" sign-up bar and a hero video
  banner that autoplays muted. Threads shows search results behind a "Say more with Threads" login dialog that sits
  over the content.
- **Wait cases:** c16, c19, c31, c22, c14.

### 9. Search a regional or non-English social site and read a post
- **Steps:** open the site's search with a non-English query, read the first result card, open the post.
- **Sites:** https://pikabu.ru/search?q=%D0%B1%D1%80%D0%B0%D1%83%D0%B7%D0%B5%D1%80 ;
  https://habr.com/en/search/?q=browser%20automation&target_type=posts ;
  https://slashdot.org/ .
- **Gets:** the first 5 post titles with ratings and a one-line summary of one.
- **Done when:** 5 titles are listed.
- **Needs sign-in:** no.
- **Page behaviour seen:** Pikabu loads ~1.9 s with a "sign in with Yandex ID" popup over the header and a cookie
  notice at the bottom; 796 posts with a sort control. Habr showed the page with an "Use the search icon to see
  results" empty state until Enter was pressed in the search box, then results appeared in ~3.3 s; a banner ad sits
  at the top.
- **Wait cases:** c19, c12, c14, c22, c27.

### 10. Browse a "lobsters-style" or new-style link aggregator and open the comments
- **Steps:** open the front page, open the search page, search a term sorted by relevance, open the top result's
  comment thread.
- **Sites:** https://lobste.rs/ ; https://lobste.rs/search?q=browser&what=stories&order=relevance ;
  https://news.ycombinator.com/news .
- **Gets:** 5 stories with domain, tags and comment count.
- **Done when:** the 5 stories are listed.
- **Needs sign-in:** no.
- **Page behaviour seen:** server-rendered, essentially instant (still on return, no skeletons, no ads); the
  results showed "14409 results" with a form-submit search (full navigation).
- **Wait cases:** c13, c12.

### 11. Compare how a topic is discussed on two sites, then draft a reply for one
- **Steps:** search the same topic on Hacker News Algolia and on Reddit; read the top thread on each; write a
  4-line comparison and a short reply draft (text only, not posted).
- **Sites:** https://hn.algolia.com/ ; https://www.reddit.com/search/ ; https://lobste.rs/search .
- **Gets:** a comparison and the reply text.
- **Done when:** both threads are read and the draft is written.
- **Needs sign-in:** no.
- **Page behaviour seen:** the two sites together exercise search that replaces results in place (Algolia) and a
  query-URL search with infinite scroll (Reddit); see workflows 1 and 3.
- **Wait cases:** c11, c12, c09, c15.

## Sites to avoid for agents

- **X (x.com):** a search URL redirects at once to a "Log in to X" dialog; nothing is readable signed out.
- **Old Reddit (old.reddit.com):** now says "Log in to use old Reddit" and redirects to login; use www.reddit.com,
  which is readable signed out.
- **Quora:** the search URL redirects to the home page with a login card.
- **LinkedIn:** a feed URL redirects to the sign-in page (authwall).
- **Facebook:** a public page loads under a "See more from ..." login dialog.
- **Bluesky search:** the search page loads its tabs but shows no posts signed out, only Sign in / Create account.
- **Zhihu:** answered with a "start verification" bot check page; Weibo redirected to its visitor login page. Do not
  attempt either.
- **Threads and Instagram:** content shows briefly or behind a sign-in modal; a reel autoplays; treat as walled.
- **YouTube watch pages:** the page never goes still (video and ads); use page-text reads rather than waiting for
  quiet.
- **Sites with consent or sign-in popups over the content** (Slashdot, Pikabu, Tumblr): readable, but the overlay
  stays; leave it alone and read around it.
