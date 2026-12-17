Task from the person: "Book a table for 2 at Luca's on reserve.example for Friday December 18 at 7pm, under Sam Lee, phone 555-0100. Tell me the confirmation number."

You already called session_start (your session id is "s1") and tab_open, which gave you tab "t1", now showing https://reserve.example/lucas. Its snapshot includes:
    uid=1_8 combobox "Party size" (a native select; options "1 guest" ... "8 guests")
    uid=1_9 textbox "Date" (a date input)
    uid=1_10 combobox "Time" (a native select; options "5:00 PM" ... "9:30 PM")
    uid=1_11 button "Find a table"

What happens next:
- Find a table fetches open times and lists them as buttons below the form, such as uid=2_3 button "7:00 PM" and uid=2_4 button "7:30 PM".
- Clicking a time shows a details form: uid=3_2 textbox "Full name", uid=3_3 textbox "Phone", uid=3_4 button "Confirm reservation".
- Confirm reservation sends the booking and then shows "You're booked!" with a confirmation number.
