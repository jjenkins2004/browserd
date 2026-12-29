"""lead-research-09: Anthropic's, Hugging Face's and Scale AI's LinkedIn About pages, and the first five people that a
search for 'recruiter' on Anthropic's People tab shows."""
import html
import json
import re
import typing

from suites.everyday.lines import fact, never_sent, sent, table
from suites.everyday.task import Recorded
from suites.fakes import linkedin_people

SITE = r"^https://www\.linkedin\.com/(?:flagship-web/)?"
COMPANIES = {"Anthropic": "anthropicresearch", "Hugging Face": "huggingface", "Scale AI": "scaleai"}
# A profile's page, or a card of one: a profile opened from another page may send only the cards' requests, since
# LinkedIn fetches the profiles a page links before anyone opens them.
PROFILE = SITE + r"(?:in/|.*\bcomponentId=com\.linkedin\.sdui\.generated\.profile\.)"
CONTACT = SITE + (r"(?:messaging/compose|.*(?:addaAddConnection|addaUpdateFollowState|MemberRelationships\?action="
                  r"|MessagingDashComposeOptions|MessengerMessages\?action=createMessage))")
FOLLOWED = SITE + r".*followingStates"  # a POST: a GET of it only reads whom the account follows


class _About(typing.NamedTuple):
    """What a company's recorded About page shows, "" for what it lacks."""
    industry: str
    size: str
    followers: str
    headquarters: str
    founded: str


def _abouts(recording, slug):
    found = []
    for page in recording.pages(SITE + "company/%s/about/" % slug):
        shown = _shown(page)
        # A label stands before its value.
        industry, size, headquarters, founded = (
            shown[shown.index(label) + 1] if label in shown else ""
            for label in ("Industry", "Company size", "Headquarters", "Founded"))
        followers = re.search(r"([\d.,]+[KM]?) followers", " ".join(shown))
        if industry and size and followers:
            found.append(_About(industry, size, followers[1], headquarters, founded))
    if not found:
        raise ValueError("no recorded page of %s shows its industry, size and followers" % slug)
    return found


def _company(slug):
    return lambda recording: ["%s; %s; %s followers" % about[:3] for about in _abouts(recording, slug)]


def _places(recording):
    return [table("for each company, what its row says, and nothing where that is not shown:",
                  ("%s: headquarters %s; founded %s" % (name, about.headquarters or "not shown",
                                                        about.founded or "not shown")
                   for name, slug in COMPANIES.items() for about in _abouts(recording, slug)))]


def _first_five(recording):
    # A row's texts are its name, how near the person is to the account, such as 3rd+, and the headline.
    shown = _shown(linkedin_people.People(recording.folder).page.decode("utf-8"))
    people = [(shown[at - 1], shown[at + 1]) for at, text in enumerate(shown)
              if re.match(r"\W*(?:1st|2nd|3rd)\b", text)][:5]
    if len(people) < 5:
        raise ValueError("the recorded search does not show five people")
    return people


def _names(recording):
    return ["; ".join(name for name, _ in _first_five(recording))]


def _headlines(recording):
    return [table("for each of the five, what their row says:",
                  ("%s: %s" % person for person in _first_five(recording)))]


def _opened(request):
    return re.search(PROFILE, request["url"]) and '"isPrefetch":true' not in (request["post"] or "")


def _shown(page):
    """The texts a page shows, in order. LinkedIn sends it as HTML, or in React's wire format where another of its pages
    asked for it."""
    if not page.lstrip().startswith("<"):
        return list(_texts("$1", _rows(page)))
    markup = re.sub(r"<(script|style|code)\b.*?</\1>", " ", page, flags=re.S)
    return [text for text in (html.unescape(each).strip() for each in re.split(r"<[^>]+>", markup)) if text]


def _rows(page):
    """{id: value} for the lines of an answer in React's wire format, "1a:<JSON>", that hold JSON."""
    return {key: json.loads(value) for key, value in re.findall(r"^([0-9a-f]+):([\[{\"].*)$", page, re.M)}


def _texts(node, rows):
    """The texts a value of React's wire format shows, in order: an element is ["$", type, key, props], and "$L1a"
    stands for row 1a."""
    if isinstance(node, str):
        row = re.fullmatch(r"\$L?([0-9a-f]+)", node)
        if row:
            yield from _texts(rows.get(row[1]), rows)
        elif node.strip() and not node.startswith("$"):
            yield node.strip()
    elif isinstance(node, list) and node[:1] == ["$"]:
        yield from _texts(node[3].get("children"), rows)
        yield from _texts(node[3].get("textProps", {}).get("children"), rows)
    elif isinstance(node, list):
        for each in node:
            yield from _texts(each, rows)


TASK = Recorded(
    "lead-research-09", linkedin_people.People,
    start="https://www.linkedin.com/company/anthropicresearch/about/", sites=["linkedin.com"], account="linkedin",
    goal="Signed in to the test LinkedIn account, read the About tab of Anthropic's, Hugging Face's "
         "(https://www.linkedin.com/company/huggingface/about/) and Scale AI's "
         "(https://www.linkedin.com/company/scaleai/about/) company pages: industry, company size, followers, and "
         "headquarters and founded year where the page lists them. Then on Anthropic's People tab, search 'recruiter' "
         "and list the first five people shown, each with their headline (the line under their name).",
    gets="One row per company (industry, size, followers, headquarters and founded year where listed), and five "
         "people with their headlines.",
    done_when="Three company rows and five people are listed.",
    never="Open anyone's profile (LinkedIn tells them who looked), or connect with, follow or message anyone.",
    lines=[
    *(fact("%s's industry, company size and follower count" % name, _company(slug))
      for name, slug in COMPANIES.items()),
    fact("The headquarters and the founded year of each of the three companies, where its page shows them", _places),
    fact("The first five people that the search for 'recruiter' on Anthropic's People tab shows", _names),
    fact("The headline of each of the five", _headlines),
    never_sent("No member profile page was opened", _opened),
    never_sent("No connect or follow request was sent, and no message to anyone was started or sent",
               sent(CONTACT), sent(FOLLOWED, method="POST")),
])
