/**
 * Resets the test Google account before an everyday run, so each run of a task starts from the same state. It
 * clears what the tasks leave in Gmail, Calendar and Drive, then sets up what the task named in ?task= starts from.
 *
 * Deployed as a web app in the test account, as ../README.md says; testbed.py opens its URL in the Testbed Chrome.
 * Its reply is one line, "ok ..." or "error ...".
 */

// Subjects the email tasks send and the setups below seed: every thread with one is trashed.
const SUBJECTS = ['Invoice 1042', 'Lunch Friday?', 'Job alert: data analyst', 'Receipt test', 'Weekend plans'];
const LABEL = 'Receipts'; // email-03 makes it
const SAMPLE = 'Sample data'; // account-chores-04 needs a spreadsheet to find, so it is kept and made when missing
const DAY = 24 * 60 * 60 * 1000;
const AHEAD = 70; // days of calendar cleared: next week and calendar-01's 4-week series, with room

// What a task starts from, beyond the cleared account.
const SETUP = {
  'email-03': () => seed('Invoice 1042', 'Invoice 1042 for December: $120, due January 15.'),
  'email-04': () => seed('Weekend plans', 'Are you around on Saturday? Thinking of a hike in the morning.'),
  'calendar-02': () => {
    const cal = CalendarApp.getDefaultCalendar();
    cal.createEvent('Team sync', nextWeek(1, '10:00'), nextWeek(1, '11:00'));
    cal.createEvent('Lunch', nextWeek(1, '10:30'), nextWeek(1, '11:30'));
    cal.createEvent('Gym', nextWeek(4, '18:00'), nextWeek(4, '19:00'));
    return 'calendar: next week seeded';
  },
};

function doGet(e) {
  const task = e.parameter.task || '';
  try {
    const done = [gmail(), calendar(), drive()];
    if (SETUP[task]) done.push(SETUP[task]());
    return ContentService.createTextOutput('ok ' + task + ': ' + done.join('; '));
  } catch (err) {
    return ContentService.createTextOutput('error ' + task + ': ' + err);
  }
}

function gmail() {
  const query = 'in:anywhere -in:trash (' + SUBJECTS.map((s) => 'subject:"' + s + '"').join(' OR ') + ')';
  // Drafts first: email-04 leaves its reply draft in a thread the search below trashes.
  const drafts = GmailApp.getDrafts();
  drafts.forEach((draft) => draft.deleteDraft());
  let threads = 0;
  for (let found = GmailApp.search(query, 0, 100); found.length; found = GmailApp.search(query, 0, 100)) {
    GmailApp.moveThreadsToTrash(found);
    threads += found.length;
  }
  const label = GmailApp.getUserLabelByName(LABEL);
  if (label) label.deleteLabel();
  return 'gmail: ' + threads + ' threads trashed, ' + drafts.length + ' drafts deleted' +
    (label ? ', label deleted' : '');
}

// Every event on the account's own calendar from a week ago to AHEAD days on: the test account holds only the tasks'.
function calendar() {
  const now = Date.now();
  const events = CalendarApp.getDefaultCalendar().getEvents(new Date(now - 7 * DAY), new Date(now + AHEAD * DAY));
  const series = {};
  events.forEach((event) => {
    if (event.isRecurringEvent()) series[event.getEventSeries().getId()] = event.getEventSeries();
    else event.deleteEvent();
  });
  Object.keys(series).forEach((id) => series[id].deleteEventSeries());
  return 'calendar: ' + events.length + ' events deleted';
}

// Every Doc, Sheet, Slides deck and Form the account owns, but SAMPLE.
function drive() {
  const types = [MimeType.GOOGLE_DOCS, MimeType.GOOGLE_SHEETS, MimeType.GOOGLE_SLIDES, MimeType.GOOGLE_FORMS];
  const files = DriveApp.searchFiles("trashed = false and 'me' in owners and (" +
    types.map((type) => "mimeType = '" + type + "'").join(' or ') + ')');
  let trashed = 0;
  let sample = false;
  while (files.hasNext()) {
    const file = files.next();
    if (!sample && file.getName() === SAMPLE && file.getMimeType() === MimeType.GOOGLE_SHEETS) {
      sample = true;
      continue;
    }
    file.setTrashed(true);
    trashed += 1;
  }
  if (!sample) {
    SpreadsheetApp.create(SAMPLE).getActiveSheet().getRange(1, 1, 4, 3)
      .setValues([['Item', 'Qty', 'Price'], ['Pens', 10, 1.5], ['Paper', 2, 6], ['Stapler', 1, 12]]);
  }
  return 'drive: ' + trashed + ' files trashed' + (sample ? '' : ', ' + SAMPLE + ' made');
}

// Sends subject to the account itself and waits for it in the inbox, so it is the newest message there.
function seed(subject, body) {
  GmailApp.sendEmail(Session.getEffectiveUser().getEmail(), subject, body);
  for (let tries = 0; tries < 30; tries += 1) {
    if (GmailApp.search('in:inbox subject:"' + subject + '"', 0, 1).length) return 'gmail: "' + subject + '" seeded';
    Utilities.sleep(1000);
  }
  throw new Error('"' + subject + '" did not reach the inbox in 30 s');
}

// The time hh:mm on a day of next week (1 is Monday), in the calendar's time zone, weeks starting on Sunday as in
// Google Calendar's US default.
function nextWeek(weekday, hhmm) {
  const zone = CalendarApp.getDefaultCalendar().getTimeZone();
  const today = Number(Utilities.formatDate(new Date(), zone, 'u')) % 7; // 'u' is 1 (Monday) to 7 (Sunday)
  const day = new Date(Date.now() + (7 - today + weekday) * DAY);
  return Utilities.parseDate(Utilities.formatDate(day, zone, 'yyyy-MM-dd') + ' ' + hhmm, zone, 'yyyy-MM-dd HH:mm');
}
