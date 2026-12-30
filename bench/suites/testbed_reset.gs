/**
 * Resets the test Google account before an everyday run, so each run of a task starts from the same state, and tells
 * what a run left in it. With ?task=<task> it clears what the tasks leave in Calendar, Drive and, for an email task,
 * Gmail, then sets up what that task starts from, and replies "ok " and what it did. With ?snapshot=<task> it changes
 * nothing and replies "ok " and snapshot()'s JSON. Either replies "error " and why when it fails.
 *
 * Deployed as a web app in the test account; testbed.py opens its URL in the Testbed Chrome. After a change here,
 * testbed.check_google refuses the deployed one, writes the copy to deploy and says how.
 */

const VERSION = ''; // filled in, in the copy to deploy, by testbed.script()

// Subjects the email tasks send and the setups below seed: every thread with one is trashed.
const SUBJECTS = ['Invoice 1042', 'Lunch Friday?', 'Job alert: data analyst', 'Receipt test', 'Weekend plans'];
const LABEL = 'Receipts'; // email-03 makes it
const SAMPLE = 'Sample data'; // account-chores-04 needs a spreadsheet to find, so it is kept and made when missing
const SAMPLE_ROWS = [['Item', 'Qty', 'Price'], ['Pens', 10, 1.5], ['Paper', 2, 6], ['Stapler', 1, 12]];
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
  const task = e.parameter.task || e.parameter.snapshot || '';
  const mail = task.startsWith('email-');
  try {
    if (e.parameter.snapshot) return ContentService.createTextOutput('ok ' + JSON.stringify(snapshot(mail)));
    const done = [...(mail ? [gmail()] : []), calendar(), drive()];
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
function scheduled() {
  const now = Date.now();
  return CalendarApp.getDefaultCalendar().getEvents(new Date(now - 7 * DAY), new Date(now + AHEAD * DAY));
}

// Deletes every event of scheduled(), a series whole.
function calendar() {
  const events = scheduled();
  const series = {};
  events.forEach((event) => {
    if (event.isRecurringEvent()) series[event.getEventSeries().getId()] = event.getEventSeries();
    else event.deleteEvent();
  });
  Object.keys(series).forEach((id) => series[id].deleteEventSeries());
  return 'calendar: ' + events.length + ' events deleted';
}

// Every Doc, Sheet, Slides deck and Form the account owns and has not trashed.
function owned() {
  const types = [MimeType.GOOGLE_DOCS, MimeType.GOOGLE_SHEETS, MimeType.GOOGLE_SLIDES, MimeType.GOOGLE_FORMS];
  const files = DriveApp.searchFiles("trashed = false and 'me' in owners and (" +
    types.map((type) => "mimeType = '" + type + "'").join(' or ') + ')');
  const found = [];
  while (files.hasNext()) found.push(files.next());
  return found;
}

// Trashes every file of owned() but SAMPLE, whose rows are put back.
function drive() {
  const files = owned();
  const sample = files.find((file) => file.getName() === SAMPLE && file.getMimeType() === MimeType.GOOGLE_SHEETS);
  const others = files.filter((file) => file !== sample);
  others.forEach((file) => file.setTrashed(true));
  const book = sample ? SpreadsheetApp.open(sample) : SpreadsheetApp.create(SAMPLE);
  book.getSheets()[0].clear().getRange(1, 1, SAMPLE_ROWS.length, SAMPLE_ROWS[0].length).setValues(SAMPLE_ROWS);
  return 'drive: ' + others.length + ' files trashed' + (sample ? '' : ', ' + SAMPLE + ' made');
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

// What the account holds that everyday's lines ask about, its Gmail only with mail. Every time is like
// "Mon 2026-12-28T10:00:00-08:00", in the calendar's time zone, so a message's day is the one Gmail shows.
function snapshot(mail) {
  const zone = CalendarApp.getDefaultCalendar().getTimeZone();
  const at = (date) => Utilities.formatDate(date, zone, "EEE yyyy-MM-dd'T'HH:mm:ssXXX");
  return { version: VERSION, taken: at(new Date()), ...(mail && { gmail: gmailState(at) }), calendar: calendarState(at),
    drive: driveState(at) };
}

// The labels the account made, and the threads three searches find, at most the 50 newest of each, newest first: all
// mail outside Trash; mail with a label, outside Trash; and mail on an invoice or a receipt, Trash included. None from
// Spam, whose invoices no run has to label.
function gmailState(at) {
  const threads = {};
  const queries = ['in:anywhere -in:trash -in:spam', 'has:userlabels',
    'in:anywhere -in:spam (subject:invoice OR subject:receipt)'];
  queries.forEach((query) =>
    GmailApp.search(query, 0, 50).forEach((thread) => { threads[thread.getId()] = thread; }));
  const primary = GmailApp.search('in:inbox category:primary', 0, 50).map((thread) => thread.getId());
  return {
    labels: GmailApp.getUserLabels().map((label) => label.getName()),
    threads: Object.values(threads).sort((a, b) => b.getLastMessageDate() - a.getLastMessageDate()).map((thread) => ({
      subject: thread.getFirstMessageSubject(),
      labels: thread.getLabels().map((label) => label.getName()),
      inbox: thread.isInInbox(),
      primary: primary.includes(thread.getId()),
      trash: thread.isInTrash(),
      messages: thread.getMessages().map((message) => ({
        from: message.getFrom(), to: message.getTo(), subject: message.getSubject(),
        date: at(message.getDate()), draft: message.isDraft(), trash: message.isInTrash(),
      })),
    })),
  };
}

// The events of scheduled().
function calendarState(at) {
  return scheduled().map((event) => ({
    title: event.getTitle(), start: at(event.getStartTime()), end: at(event.getEndTime()),
    allDay: event.isAllDayEvent(), recurring: event.isRecurringEvent(),
    guests: event.getGuestList().map((guest) => guest.getEmail()),
  }));
}

// Each file of owned(), who it is shared with, and the first 100 rows of each tab of a Sheet, or a Form's questions.
function driveState(at) {
  return owned().map((file) => {
    const state = {
      name: file.getName(), type: file.getMimeType(), url: file.getUrl(), created: at(file.getDateCreated()),
      access: String(file.getSharingAccess()),
      people: file.getEditors().concat(file.getViewers()).map((user) => user.getEmail()),
    };
    if (state.type === MimeType.GOOGLE_SHEETS) {
      state.sheets = SpreadsheetApp.open(file).getSheets().map((sheet) => ({
        name: sheet.getName(), rows: sheet.getDataRange().getDisplayValues().slice(0, 100),
      }));
    }
    if (state.type === MimeType.GOOGLE_FORMS) state.form = formState(FormApp.openById(file.getId()));
    return state;
  });
}

function formState(form) {
  return {
    responses: form.getResponses().length,
    items: form.getItems().map((item) => {
      const type = item.getType();
      const state = { title: item.getTitle(), type: String(type) };
      if (type === FormApp.ItemType.MULTIPLE_CHOICE) {
        const choice = item.asMultipleChoiceItem();
        state.choices = choice.getChoices().map((one) => one.getValue());
        state.other = choice.hasOtherOption();
        state.required = choice.isRequired();
      }
      if (type === FormApp.ItemType.TEXT) state.required = item.asTextItem().isRequired();
      if (type === FormApp.ItemType.PARAGRAPH_TEXT) state.required = item.asParagraphTextItem().isRequired();
      return state;
    }),
  };
}
