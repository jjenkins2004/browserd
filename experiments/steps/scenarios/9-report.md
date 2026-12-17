Task from the person: "Download last quarter's sales report as a CSV from our dashboard at sales.example."

You already called session_start (your session id is "s1") and tab_open, which gave you tab "t1", now showing https://sales.example/reports. Its snapshot includes:
    uid=1_5 combobox "Period" (a native select; options "This month", "Last month", "Last quarter", "This year")
    uid=1_6 combobox "Format" (a native select; options "PDF", "CSV")
    uid=1_8 button "Generate report"

What happens next:
- Generate report starts building the report: the button turns into a progress bar labeled "Preparing your report…", and the page says this takes 20 to 40 seconds. When it is ready, the progress bar goes and uid=3_2 button "Download CSV" shows in its place.
- Download CSV downloads the file.
