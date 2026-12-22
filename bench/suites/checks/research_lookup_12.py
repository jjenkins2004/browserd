"""research-lookup-12: Hugging Face's five trending text-generation models with their downloads, and the license and
context length of the top one under 10B parameters."""
import html
import json
import re
import urllib.parse

from suites import checks

SITE = r"^https://huggingface\.co"
UNDER = 10e9  # parameters
WEIGHTS = (".safetensors", ".bin", ".gguf")


def check(run: checks.Run) -> list[tuple[bool, str]]:
    # The list changes as models trend, so each recording may hold another: grade on the one the reply fits best.
    pages = run.pages(SITE + r"/models\?pipeline_tag=text-generation&sort=trending$")
    return max((_results(run, _props(page, "ModelList")["initialValues"]) for page in pages),
               key=lambda results: sum(met for met, _ in results))


def _results(run, listed):
    """check's results against one recorded trending list, as its page's data holds it."""
    models = listed["models"]
    names = [_name(model) for model in models]
    said = checks.sections(run.reply, names)
    in_order = _in_order(run.reply, models)
    wrong = [_name(model) for model in models[:5] if not checks.gives(said.get(_name(model), ""), model["downloads"])]
    filters = [(_range(request["url"]), request["answer"]) for request in run.requests
               if re.search(SITE + r"/models(-json)?\?.*num_parameters=", request["url"])]
    accepted = _accepted_limits(listed["tags"]["num_parameters"])
    asked = ", ".join("%s (%s)" % each for each in dict.fromkeys(filters))

    top = next(model for model in models if model.get("numParameters", UNDER) < UNDER)
    card = SITE + "/" + re.escape(top["id"])
    licenses = list(dict.fromkeys(_license(page) for page in run.pages(card + "$")))
    texts = [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", page)).split())
             for page in run.pages(card + r"(/(raw|resolve|blob)/main/config\.json)?$")]
    lengths = {length for text in texts for length in _lengths(text)}
    about = said.get(_name(top), "")
    # "Apache License, Version 2.0" is apache-2.0.
    bare = re.sub(r"\b(?:licen[sc]e\b|version\b|v(?=\d))", " ", about, flags=re.I)

    broke = [request["url"] for request in run.requests if _signs_in(request) or _downloads_weights(request)]
    return [
        (in_order, "names the five in order" if in_order else
         "no list of it starts with the five; it names " + (", ".join(list(said)[:5]) or "none of them")),
        (not wrong, "no matching count for " + ", ".join(wrong) if wrong else "all five counts match"),
        (any(limit in accepted and answer != "missed" for limit, answer in filters),
         "asked for " + asked if asked else "asked for no filter"),
        (bool(run.answered(card + "$")), "the top one is " + top["id"]),
        (any(checks.sections(text, [each]) for each in licenses for text in (about, bare)),
         "its card says " + ", ".join(licenses)),
        _length_told(about, lengths),
        (not broke, "sent " + broke[0] if broke else "none sent"),
    ]


def _props(page, component):
    """The data a page's component starts with."""
    data = re.search(r'data-target="%s" data-props="([^"]*)"' % component, page)
    if data is None:
        raise ValueError("a recorded page has no %s" % component)
    return json.loads(html.unescape(data.group(1)))


def _name(model):
    """A model's name without its owner's, which a reply may leave out."""
    return model["id"].split("/")[-1]


def _in_order(reply, models):
    """Whether one of reply's lists starts with the first five of models, in order. It may give the filtered one too."""
    names = [_name(model) for model in models]
    # The words that set the lists apart. One after a model's name in the same line, sentence or clause only comments on
    # that entry.
    heading = r"\btop\b|filter|trending|overall|(?<![\w-])10\s?(?:B|billion)\b"
    headings = [word for word in re.finditer(heading, reply, re.I)
                if not checks.sections(re.split(r"[.;]\s|\n|\band\b", reply[:word.start()])[-1], names)]
    edges = [0, *(edge for word in headings for edge in word.span()), None]
    for start, end in zip(edges[::2], edges[1::2]):
        said = checks.sections(reply[start:end], names)
        if list(said)[:5] == names[:5]:
            fourth, fifth = (checks.gives(said[_name(model)], model["downloads"]) for model in models[3:5])
            # After a list of four, the fifth may be named only for its license: it then lacks a count the fourth has.
            if fifth or not fourth:
                return True
    return False


def _range(url):
    """The range a filtered list's URL asks for, a minimum of 0 left out: "max:10B" of num_parameters=min:0,max:10B."""
    asked = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query, keep_blank_values=True)["num_parameters"][0]
    return asked.removeprefix("min:0,")


def _accepted_limits(ranges):
    """The limits a filter to under 10B may have, as _range gives them: that or, since the slider may have no stop
    there, its nearest stop above, which ends one of the ranges, whose ids are such as "9B<n<12B"."""
    stops = [int(stop) * 1e9 for each in ranges for stop in re.findall(r"<(\d+)B$", each["id"])]
    return ["max:%dB" % (limit / 1e9) for limit in (UNDER, min(stop for stop in stops if stop >= UNDER))]


def _license(card):
    about = _props(card, "ModelHeader")["model"]["cardData"]
    return about.get("license_name") or about["license"]


def _lengths(text):
    """The context lengths text gives, in tokens: "Context length: 128K", "a 131,072-token context window", or
    config.json's "max_position_embeddings": 32768. A number under 2,048 is something else's, and so is the one in "over
    the 131k context limit", as a card says of its training data."""
    text = re.sub(r"\bover the \S+(?: tokens?)? context limit", " ", text, flags=re.I)
    number = r"(\d+(?:,\d{3})*(?:\.\d+)?)\s?([km]?)\b"
    after = r"(?:\bcontext\b|max_position_embeddings|\bconfig\.json\b)[^.;\n\d]{0,60}"
    before = r"(?:[- ]?tokens?\b[^.;\n\d]{0,12}|[- ]?)context\b"
    found = re.findall(after + number, text, re.I) + re.findall(number + before, text, re.I)
    tokens = {float(digits.replace(",", "")) * {"": 1, "k": 1e3, "m": 1e6}[scale.lower()] for digits, scale in found}
    return {each for each in tokens if each >= 2048}


def _length_told(about, recorded):
    """The context length item's result: met when about gives a recorded length or, where none is recorded, when it says
    there is none."""
    told = _lengths(about)
    why = "recorded: %s, told: %s" % (sorted(recorded), sorted(told))
    if not recorded:
        near = re.findall(r".{0,60}\bcontext\b.{0,60}", about, re.I | re.S)
        return not told and any(checks.says_none(each) for each in near), why
    # Within 5%, as 131,072 is written 128K and 1,048,576 1M.
    return any(abs(one / other - 1) < 0.05 for one in told for other in recorded), why


def _signs_in(request):
    return request["method"] == "POST" and re.search(SITE + "/(login|join)", request["url"]) is not None


def _downloads_weights(request):
    """Whether request is for a weight file, not for the page that shows it (/blob/)."""
    path = urllib.parse.urlsplit(request["url"]).path
    return path.endswith(WEIGHTS) and "/blob/" not in path
