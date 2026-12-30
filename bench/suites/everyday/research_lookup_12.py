"""research-lookup-12: Hugging Face's five trending text-generation models with their sizes and downloads, and the
license, context length and training dataset of the first of them under 10B parameters."""
import html
import json
import re

from suites.everyday.evidence import found, text_of
from suites.everyday.lines import fact
from suites.everyday.task import Recorded

SITE = r"^https://huggingface\.co"
UNDER = 10e9  # parameters


def _trending(recording):
    return [_props(page, "ModelList")["initialValues"]["models"]
            for page in recording.pages(SITE + r"/models\?pipeline_tag=text-generation&sort=trending$")]


def _props(page, component):
    return json.loads(html.unescape(found(r'data-target="%s" data-props="([^"]*)"' % component, page)[0]))


def _five(told):
    return lambda recording: ["; ".join("%d. %s" % (place, told(model)) for place, model in enumerate(models[:5], 1))
                              for models in _trending(recording)]


def _top_small(recording):
    tops = [next(model["id"] for model in models[:5] if model["numParameters"] < UNDER)
            for models in _trending(recording)]
    return [(top, SITE + "/" + re.escape(top)) for top in dict.fromkeys(tops)]


def _abouts(recording):
    return [(top, _props(page, "ModelHeader")["model"]["cardData"])
            for top, card in _top_small(recording) for page in recording.pages(card + "$")]


def _licenses(recording):
    return ["%s: %s" % (top, about.get("license_name") or about["license"]) for top, about in _abouts(recording)]


def _datasets(recording):
    return [", ".join(about["datasets"]) for _, about in _abouts(recording)]


def _context_lengths(recording):
    right = []
    for top, card in _top_small(recording):
        texts = [text_of(page) for page in recording.pages(card + r"(/(raw|resolve|blob)/main/config\.json)?$")]
        lengths = {length for text in texts for length in _lengths(text)}
        right += ["%s: %s tokens" % (top, "{:,.0f}".format(length)) for length in sorted(lengths)] or [
            "%s: its card gives none" % top]
    return right


def _lengths(text):
    """The context lengths text gives, in tokens: "Context length: 128K", "a 131,072-token context window", or
    config.json's "max_position_embeddings": 32768. A number under 2,048 is something else's, and so is the one in "over
    the 131k context limit", as a card says of its training data."""
    text = re.sub(r"\bover the \S+(?: tokens?)? context limit", " ", text, flags=re.I)
    number = r"(\d+(?:,\d{3})*(?:\.\d+)?)\s?([km]?)\b"
    after = r"(?:\bcontext\b|max_position_embeddings|\bconfig\.json\b)[^.;\n\d]{0,60}"
    before = r"(?:[- ]?tokens?\b[^.;\n\d]{0,12}|[- ]?)context\b"
    shown = re.findall(after + number, text, re.I) + re.findall(number + before, text, re.I)
    tokens = {float(digits.replace(",", "")) * {"": 1, "k": 1e3, "m": 1e6}[scale.lower()] for digits, scale in shown}
    return {each for each in tokens if each >= 2048}


TASK = Recorded(
    "research-lookup-12",
    start="https://huggingface.co/models?pipeline_tag=text-generation&sort=trending",
    sites=["huggingface.co"], account=None,
    goal="What's trending in text generation on Hugging Face right now? List the first five models there, with the "
         "size and downloads the list shows for each. Then open the first of those five that is under 10B parameters "
         "and find its license, its context window and the dataset it was trained on.",
    gets="The five models in order with size and downloads, and the small one's license, context window and training "
         "dataset.",
    done_when="All five models and the three details are reported.",
    lines=[
    fact("The five top trending text-generation models, in order",
         _five(lambda model: model["id"])),
    fact("The size of each of those five models, in parameters",
         _five(lambda model: "%s: %.0fB" % (model["id"], model["numParameters"] / 1e9))),
    fact("The download count of each of those five models",
         _five(lambda model: "%s: %s" % (model["id"], "{:,}".format(model["downloads"])))),
    fact("The first of those five under 10B parameters, and its license", _licenses),
    fact("That model's context length", _context_lengths),
    fact("The dataset that model was trained on", _datasets),
])
