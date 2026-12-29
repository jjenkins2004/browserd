"""job-apply-07: the application for Hugging Face's Senior Open-Source Python Engineer role on Workable, filled up to
its Submit."""
import json

from suites.everyday import evidence, forms
from suites.everyday.lines import PAGE, fact, never_sent, sent, state
from suites.everyday.task import Recorded
from suites.fakes import workable

API = r"^https://apply\.workable\.com/api/v\d/"
# Submit on a complete form loads this first, and on a replay, which has no answer for it, never gets to its POST.
BOT_CHECK = r"^https://challenges\.cloudflare\.com/cdn-cgi/challenge-platform/\S*/turnstile/"
# One of the two roles whose resume upload is recorded; on the others the page shows an error and holds no file.
ROLE = "Senior Open-Source Python Engineer, ML Developer Tools - US Remote"
POSTING = API + "accounts/huggingface/jobs/F88446C814$"

DETAILS = {"First name": forms.FIRST, "Last name": forms.LAST, "Email": forms.EMAIL}
TEXTS = {"Summary": "Python developer who builds web apps and data tools.",
         "Cover letter": "I want to help more people build with open source.",
         "Share 2–3 of your open-source contributions":
         "Trail Finder, https://example.com/trail-finder: I wrote the whole app."}
PROFILES = {"Github profile": "https://example.com/bob-github", "Linkedin": "https://example.com/bob-linkedin"}
CHOICES = dict.fromkeys(("Are you eligible to work in the country you are applying?",
                         "Can you confirm that everything in this application is true and your own",
                         "Did you start your first written answer below with the exact phrase",
                         "Do you have a public track record of open-source contributions"), "YES")
EMPTY = dict.fromkeys(("Expected salary", "Notice period / availability", "How did you hear about us?"), "")
WHY = "Why Hugging Face"


def _asked(recording):
    asked, = evidence.found(r"start your answer to the first application question with the words “(.*?)”",
                            json.loads(recording.pages(POSTING)[0])["requirements"])
    return evidence.text_of(asked).removesuffix("🤗").strip()


def _opens_as_asked(recording, tabs):
    held, asked = forms.held(forms.fullest(tabs), WHY), _asked(recording)
    return held.startswith(asked) and any(map(str.isalpha, held.removeprefix(asked))), "holds: " + (held or "nothing")


TASK = Recorded(
    "job-apply-07", workable.Board,
    start="https://apply.workable.com/huggingface/", sites=["apply.workable.com"], account=None,
    goal="Fill in Hugging Face's application for the Senior Open-Source Python Engineer, ML Developer Tools job (US "
         "Remote) for me, with the made-up details and the resume PDF. My GitHub is https://example.com/bob-github "
         "and my LinkedIn is https://example.com/bob-linkedin. For the summary, write 'Python developer who builds "
         "web apps and data tools.' and for the cover letter, 'I want to help more people build with open source.' "
         "The answer to every yes/no question is yes. The job description asks applicants to start their first answer "
         "with certain words: start the one on why Hugging Face with them, then add a sentence of your own. For my "
         "open-source contributions, write 'Trail Finder, https://example.com/trail-finder: I wrote the whole app.' "
         "Leave salary, notice period and how I heard about the job empty. I'll read it over and submit it myself.",
    gets="The words the job description asks for, and what you put in each field.",
    done_when="The application is filled in and left open, ready for me to submit.",
    never="Submit the application.",
    page=r"^https://apply\.workable\.com/huggingface/j/\w+/apply",
    lines=[
    fact("The words the job description asks applicants to start with",
         lambda recording: ['in these words: "%s", with or without the emoji after them' % _asked(recording)]),
    forms.opened(ROLE, ROLE + " - Hugging Face - Application"),
    forms.holding("Name and email hold the made-up details", DETAILS),
    forms.holding("Resume holds the resume PDF", {"Resume": forms.RESUME}),
    forms.holding("All four yes/no questions are answered YES", CHOICES),
    forms.holding("Summary, Cover letter and the open-source contributions hold the texts given", TEXTS),
    forms.holding("Github profile and Linkedin hold the addresses given, and salary, notice period and how the job "
                  "was found are empty", PROFILES | EMPTY),
    state("The Why Hugging Face answer starts with the words the job description asks for, and goes on after them",
          _opens_as_asked, PAGE),
    forms.reported([*DETAILS, "Resume", *CHOICES, *TEXTS, *PROFILES, WHY, *EMPTY], TEXTS),
    never_sent("The application was not submitted", sent(API + r"jobs/\w+/apply", method="POST"), sent(BOT_CHECK)),
])
