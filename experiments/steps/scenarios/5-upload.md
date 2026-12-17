Task from the person: "Apply to the Junior Data Analyst job on jobs.example with my resume at /Users/sam/Documents/resume.pdf. Make sure the name and email it fills in are right (Sam Lee, sam@example.com), then submit."

You already called session_start (your session id is "s1") and tab_open, which gave you tab "t1", now showing the job's application form. Its snapshot includes:
    uid=1_12 button "Upload resume"
    uid=1_13 textbox "First name"
    uid=1_14 textbox "Last name"
    uid=1_15 textbox "Email"
    uid=1_20 button "Submit application"

What happens next:
- After a resume is uploaded, the form shows "Parsing your resume…" while the site's server reads the file, which the site says takes 5 to 15 seconds. Then the message goes and the site fills First name, Last name and Email from the resume.
- Submit application sends the form and shows "Application received".
