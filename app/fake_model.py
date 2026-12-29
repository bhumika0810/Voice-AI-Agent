"""Offline stand-in for the LLM: plain keyword matching.

It exists so that tests of the rules are fast, free and repeatable, and so the UI opens without a key.
It is not a language model: use LLM_PROVIDER=groq to judge how well customers are understood.
"""
import re

from app import rules
from app.schemas import Extraction, FaqAnswer

INTENTS = [
    ("not_available", r"not be (home|there)|won't be (home|there)|ghar (pe|par) nahi|घर पर नहीं"),
    ("reschedule", r"reschedule|another time|change the time|time badal|समय बदल"),
    ("cancel", r"\bcancel|रद्द"),
    ("confirm", r"\bconfirm|\byes\b|\bhaan\b|हाँ"),
]
SLOT_WORDS = [("09-11", r"\b(9|09)\b|नौ"), ("11-13", r"\b11\b|ग्यारह"),
              ("14-16", r"\b(2|14)\b|दो बजे"), ("16-18", r"\b(4|16)\b|चार बजे")]
APPLIANCES = [("refrigerator", r"fridge|refrigerator|फ्रिज"), ("washing machine", r"washing machine|वॉशिंग मशीन"),
              ("air conditioner", r"\bac\b|air conditioner|एसी"), ("geyser", r"geyser|गीजर")]
PROBLEM = r"[^,.]*(not \w+ing|leak|noise|nahi (kar|chal)|band|kharab|खराब|नहीं)[^,.]*"
LANDMARK = r"(?:near|opposite|behind) ([^,.]+)|([^,.]+?) ke (?:paas|saamne)|([^,.।]+?) के पास"
QUESTION = r"[^.]*\b(how much|what|do you|can i|which|is there|kitna)\b[^.]*\?"


def answer_for(schema):
    return {Extraction: extract, FaqAnswer: answer_faq}[schema]


def first(pairs, text):
    return next((name for name, pattern in pairs if re.search(pattern, text, re.I)), None)


def extract(inputs: dict) -> Extraction:
    text = rules.clean(inputs["text"])
    vague = bool(re.search(r"maybe|sometime|shayad|शायद|any ?time", text, re.I)
                 or rules.AFTERNOON.search(text) or rules.MORNING.search(text))
    slot = None if vague else first(SLOT_WORDS, text)
    place = re.search(LANDMARK, text, re.I)
    problem = re.search(PROBLEM, text, re.I)
    question = re.search(QUESTION, text, re.I)
    intent = first(INTENTS, text)
    details = slot or vague or place or problem
    if intent == "not_available":
        problem = None  # "will not be home" is not a fault of the appliance
    return Extraction(
        intent=intent or ("give_details" if details else "other"),
        appliance=first(APPLIANCES, text),
        problem=problem.group(0).strip() if problem else None,
        landmark=next(g for g in place.groups() if g).strip() if place else None,
        preferred_slot=slot,
        slot_certainty="vague" if vague else "firm" if slot else None,
        language="hi" if re.search(r"[\u0900-\u097f]", text) else "en",
        urgency="normal", safety_hazard=False, do_not_call=False,  # the keyword rules cover these two
        question=question.group(0).strip() if question else None,
        needs_human=bool(re.search(r"speak to|talk to a", text, re.I)),
        reason="Keyword match by the offline fake model",
    )


def answer_faq(inputs: dict) -> FaqAnswer:
    """Found only when one passage contains every main word of the question."""
    small = {"what", "is", "the", "do", "you", "how", "much", "a", "for", "of", "will", "i", "can", "does", "your", "are"}
    words = set(re.findall(r"[a-z]+", inputs["question"].lower())) - small
    for passage in inputs["passages"].split("\n\n"):
        title, _, body = passage.removeprefix("Title: ").partition("\n")
        if words and words <= set(re.findall(r"[a-z]+", passage.lower())):
            return FaqAnswer(found=True, answer=body.strip(), source=title)
    return FaqAnswer(found=False, answer=None, source=None)
