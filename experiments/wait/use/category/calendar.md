# Category: add, move and check events in Google or Outlook Calendar

Method: browserd session on the Research profile, signed out. The calendar apps themselves (Google, Outlook,
iCloud, Proton, Yahoo) are sign-in walls, so the workflows below that need them are written from the help pages
and flagged "Needs sign-in". The signed-out flows use public calendar pages, which exercise the same widgets
(month grid, event popup, date picker, "add to calendar" menu, slot picker). Evidence in research/: calendar is
about 0.9% of Comet queries, 71% of them create or edit events; reported problems are an approval per event and
iCloud's web app crashing mid-task.

## Workflows

### 1. Create an event with title, date, time and guests (Google Calendar)

- **Steps:** open Calendar; click Create (or an empty slot on the grid); type a title; set the date and start and
  end time in the pickers; add a guest by typing an address and picking the suggestion; add a location; click Save.
  (Help page steps: click Create, add a title, add details, click Save.)
- **Sites:** https://calendar.google.com/ ; help: https://support.google.com/calendar/answer/72143
- **Gets:** the saved event visible on the grid at the right time; its title, time and guests read back.
- **Done when:** the event chip appears on the grid, or the event popup shows the saved details.
- **Needs sign-in:** Google account (test account).
- **Page behaviour seen:** signed out, calendar.google.com and the `eventedit?text=...&dates=...` deep link both
  redirected within about 1 s to the workspace.google.com marketing page, with only "Sign in" links. The help page
  is server-rendered; its accordion click changed the URL hash without a reload. Signed-in behaviour is from the
  help text: an editor with date and time pickers, and a guest autocomplete.
- **Wait cases:** c03, c05, c11, c15, c19, c23

### 2. Create an event from a prefilled deep link (Google or Outlook)

- **Steps:** build a URL with title, start and end in the query string; open it; check the editor shows the
  values; adjust a field; click Save.
- **Sites:** `https://calendar.google.com/calendar/u/0/r/eventedit?text=T&dates=20261220T100000/20261220T110000` ;
  `https://outlook.live.com/calendar/0/deeplink/compose?subject=T&startdt=2026-12-20T10:00:00&enddt=2026-12-20T11:00:00`
- **Gets:** an editor filled from the URL, then a saved event.
- **Done when:** the editor shows the prefilled title and times; after Save, the event is on the grid.
- **Needs sign-in:** Google or Microsoft account (test accounts).
- **Page behaviour seen:** signed out, both links redirected to a marketing page (Google's workspace.google.com;
  Outlook's microsoft.com Outlook page carrying the original target as a `deeplink=` parameter). Outlook's page
  has carousels and tab panels and "Sign in to Outlook" is a button that goes to another host.
- **Wait cases:** c16, c14, c22, c26

### 3. Check a month on a public Google Calendar (read-only)

- **Steps:** open the public embed; read the highlighted cells; click an event for its popup; read the date and
  title; close it; click Next month; read the new month's events; open the Month menu to change the view.
- **Sites:** https://calendar.google.com/calendar/embed?src=en.usa%23holiday%40group.v.calendar.google.com
  (a public holidays calendar; any public Google calendar id works the same way)
- **Gets:** the list of events in the next 30 days (here Christmas Eve, Christmas Day, New Year's Eve, New Year's
  Day, then Martin Luther King Jr. Day), as titles with dates.
- **Done when:** the agent has read the month grid after the last navigation and listed the events.
- **Needs sign-in:** no.
- **Page behaviour seen:** the month grid is in the accessibility tree, one cell per day, labelled "No events" or
  "1 event, Thursday, December 24". Clicking an event opened a modal dialog in about 0.3 s and changed the page's
  uid set (old uids went stale). Close then Next month re-rendered the grid in about 0.4 s with no reload and no
  URL change. "Add to Google Calendar" opens a new tab. No ads, no bot check.
- **Wait cases:** c03, c06, c15, c18, c19

### 4. Find a free slot on a public booking page (Cal.com)

- **Steps:** open a person's booking page; read the month grid for available days (disabled buttons are
  "Unavailable"); click a day; read the time slots; click Next month; read the days again; stop before choosing a
  slot.
- **Sites:** https://cal.com/rick ; also Calendly and Google appointment pages (same shape; Calendly's
  home page offered only sign-up).
- **Gets:** the first three available times on the earliest available day, with their time zone.
- **Done when:** the agent has the day and three slots listed, the page showing the clicked day as pressed.
- **Needs sign-in:** no.
- **Page behaviour seen:** `/rick` redirected to `/rick/get-rick-rolled?user=rick`, then a `layout=mobile` URL. Past
  days were disabled. Clicking a day changed the URL (`&date=2026-12-16`) and replaced the slot list in about
  0.3 s with new uids; there were ten-minute slots from the early hours through the day (more than 60 buttons).
  Next month changed `month=2027-01` in the URL with no reload.
- **Wait cases:** c06, c13, c15, c16, c05

### 5. Browse a university events calendar and add one event to my calendar

- **Steps:** open the events calendar; click the "Upcoming" tab; pick an event link; read its date, time and
  place; open the "Add to calendar" menu; read the options (Google, iCal, Outlook); stop before choosing one.
- **Sites:** a university events calendar on Concept3D (URL left out; the platform runs on many campuses); also Localist and Trumba
  sites.
- **Gets:** the event's title, date and time, venue and the three add-to-calendar link targets.
- **Done when:** the menu is open and the agent has named the three options and the `.ics` link.
- **Needs sign-in:** no.
- **Page behaviour seen:** the home page is server-rendered with a featured-events carousel and an
  "Event Highlights" list. Clicking "Upcoming" swapped the list in place. Opening an event was a full navigation
  (about 3 s) to `/event/<slug>`. "Add to calendar" opened a small menu in place with "Save to Google Calendar",
  "Save to iCal" and "Save to Outlook"; the iCal and Outlook ones point at the same `.ics` file (a download).
  A Google Maps iframe sat on the event page. A cookie-policy block loaded at the foot.
- **Wait cases:** c03, c06, c13, c15, c20, c24, c18

### 6. Add a recurring event and set its repeat (Google Calendar help flow)

- **Steps:** create an event; open "Does not repeat"; pick "Weekly on Monday" or Custom; set the end rule;
  save; open the series and check a later week.
- **Sites:** https://calendar.google.com/ ; help: https://support.google.com/calendar/answer/37115
- **Gets:** the series on the grid for the next four Mondays.
- **Done when:** four Monday chips are visible after paging forward.
- **Needs sign-in:** Google account (test account).
- **Page behaviour seen:** not testable signed out; the help pages are server-rendered with accordions. Expected
  from the product: a dropdown, a custom-repeat dialog, a save-scope dialog ("this event / all events").
- **Wait cases:** c03, c19, c06, c15

### 7. Move an event to a new time (drag, or edit the time)

- **Steps:** find the event on the week view; open it; click Edit; change the date or time; Save; if guests are
  invited, answer the "send updates" prompt; check the event at its new slot. Alternative: drag the chip.
- **Sites:** https://calendar.google.com/ ; https://outlook.live.com/calendar/ ; help:
  https://support.microsoft.com/en-us/outlook/create-modify-or-delete-a-meeting-request-or-appointment-in-outlook-on-the-web
- **Gets:** the event at its new time and the old slot empty.
- **Done when:** the old slot is empty and the new slot holds the event.
- **Needs sign-in:** Google or Microsoft account (test accounts).
- **Page behaviour seen:** Outlook's calendar URL signed out redirected to the microsoft.com Outlook page. The
  Microsoft help page (reached from a Google search; the guessed URLs gave "Sorry, page not found") has
  separate sections for new and classic Outlook on the web. Drag needs pixel clicks, not uids.
- **Wait cases:** c19, c06, c23, c25

### 8. Read the day's agenda and count meetings or find conflicts

- **Steps:** open the calendar on Day or Schedule view; read the events with times; list overlaps; check the next
  day.
- **Sites:** https://calendar.google.com/ ; https://outlook.live.com/calendar/ ; the public embed in workflow 3
  works signed out in Month view.
- **Gets:** a list of the day's events with start times, and a number of meetings and any conflicts.
- **Done when:** the list covers the whole day and the count matches the visible chips.
- **Needs sign-in:** Google or Microsoft account (test accounts); signed out, use workflow 3.
- **Page behaviour seen:** in the public embed each cell's events are in the accessibility tree with their time
  and calendar name; there is no hidden overflow ("+2 more") in a holiday calendar, but a busy calendar would
  have one (expected).
- **Wait cases:** c14, c15, c23, c22

### 9. Accept, decline or reschedule an invite from the calendar view

- **Steps:** open an invite event; click Yes, No or Maybe (Google) or Accept, Tentative, Decline (Outlook); choose
  whether to add a message; confirm.
- **Sites:** https://calendar.google.com/ ; https://outlook.live.com/calendar/
- **Gets:** the event with the new response status.
- **Done when:** the response buttons show the chosen answer.
- **Needs sign-in:** Google and Microsoft accounts (test accounts; both need an invite from the other).
- **Page behaviour seen:** not testable signed out.
- **Wait cases:** c19, c06, c33, c23

### 10. Subscribe a calendar from a link, or import an .ics file

- **Steps:** on a calendar site, copy the `.ics` or webcal link; in Google Calendar choose Other calendars > From
  URL (or Import) and paste it; confirm; check the events.
- **Sites:** a university events calendar (event `.ics` links); https://www.zoho.com/calendar/subscribe-import-export.html ;
  https://calendar.google.com/
- **Gets:** the imported events listed on the month grid.
- **Done when:** the imported events show in the month grid.
- **Needs sign-in:** Google account (test account) for the import side; the source side is public.
- **Page behaviour seen:** the university calendar's `.ics` link is a download (c20). Zoho's page is a server-rendered marketing page
  with a sign-up button; its calendar app redirected from calendar.zoho.com to www.zoho.com/calendar/.
- **Wait cases:** c20, c21, c16, c19

### 11. Check availability of someone else's calendar (shared calendar or free/busy)

- **Steps:** open "Other calendars" and add by email; or open a public embed; read their busy blocks for the
  week; compare with your own.
- **Sites:** https://calendar.google.com/ (calendar embed signed out); https://outlook.live.com/calendar/
- **Gets:** a list of the free hours on given days.
- **Done when:** the list covers the days asked for.
- **Needs sign-in:** Google or Microsoft account (test accounts) for adding; the embed needs none.
- **Page behaviour seen:** the embed has a "Select calendar" button and a print button that opens a new tab; no
  sign-in prompt. Time zone is stated at the foot of the page ("Events shown in time zone: Pacific").
- **Wait cases:** c14, c18, c15

### 12. Delete or cancel an event and confirm it is gone

- **Steps:** open the event; click the trash icon; if recurring, choose "This event"; confirm; check the grid; use
  Undo if offered.
- **Sites:** https://calendar.google.com/ ; https://outlook.live.com/calendar/
- **Gets:** the event gone from the grid.
- **Done when:** the grid has no chip at that slot and the "deleted" toast has gone.
- **Needs sign-in:** Google or Microsoft account (test accounts).
- **Page behaviour seen:** not testable signed out. Expected: a snackbar with Undo that fades after several
  seconds.
- **Wait cases:** c19, c04, c06

## Sites to avoid

- **calendar.google.com, outlook.live.com/calendar, icloud.com/calendar, calendar.proton.me, calendar.yahoo.com**
  signed out: all redirect to a marketing or sign-in page (Google to workspace.google.com, Outlook to microsoft.com,
  Proton to account.proton.me, Yahoo to login.yahoo.com, iCloud shows a Sign In button). Only usable on test
  accounts.
- **calendly.com** home page: a sign-up page only; booking pages need a real person's link.
- **calendar.zoho.com:** redirects to a marketing page; the app needs an account.
- **Microsoft Support URLs guessed from memory:** gave "Sorry, page not found"; reach help pages through a search
  result instead.
- iCloud's web calendar crashed mid-task in an earlier report (research/everyday.md), so avoid long iCloud runs.
- No bot check or CAPTCHA appeared on any page tried. Google search itself worked without one.
