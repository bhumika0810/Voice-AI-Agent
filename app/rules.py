"""Deterministic rules. No LLM and no database here, so each one is easy to test."""
import re
import unicodedata

KEYS = {"1": "confirm", "2": "cancel", "3": "reschedule"}

# Keywords back up the LLM: they still work when the LLM is down or misses the danger.
# A false alarm costs one human call, so the list is deliberately broad.
HAZARD = re.compile(
    r"\b(burning|burnt|smok\w*|spark\w*|shock\w*|fire|gas|short circuit"
    r"|jalne ki|jal (raha|rahi|gaya|gayi)|dhu+a+n?|aag|chingari|current (lag|maar)\w*)\b"
    r"|जलने|जल रह|धुआ|धुंआ|चिंगारी|करंट|गैस|आग|शॉर्ट सर्किट", re.I)
# "AC needs a gas refill" is ordinary work, not a leak.
ROUTINE_GAS = re.compile(r"\bgas (refill\w*|fill\w*|charging|top.?up)\b", re.I)

DO_NOT_CALL = re.compile(
    r"\b(do not|don'?t|never|stop) (call|phone|ring)(ing)?\b(?!.*\b(before|after|until|till|now)\b)"
    r"|\b(call|phone) mat\b|\bmat (call|phone)\b"
    r"|(कॉल|फोन) मत|मत (कॉल|फोन)", re.I)

AFTERNOON = re.compile(r"\b(after ?noon|after lunch|evening|dopahar|sha+m|lunch ke baad)\b|दोपहर|शाम|लंच के बाद", re.I)
MORNING = re.compile(r"\b(morning|before lunch|subah|savere)\b|सुबह|सवेरे", re.I)


def clean(text: str) -> str:
    # Drop the nukta dot (फ़ोन -> फोन) and curly quotes, so that one spelling matches all.
    text = unicodedata.normalize("NFD", text).replace("\u093c", "")
    return unicodedata.normalize("NFC", text).replace("’", "'")


def has_hazard_words(text: str) -> bool:
    return bool(HAZARD.search(ROUTINE_GAS.sub(" ", clean(text))))


def says_do_not_call(text: str) -> bool:
    return bool(DO_NOT_CALL.search(clean(text)))


def slots_to_offer(text: str, free: list[str]) -> list[str]:
    """Free slots in the part of the day that the customer mentioned, else all free slots."""
    if AFTERNOON.search(clean(text)):
        part = [s for s in free if s >= "14"]
    elif MORNING.search(clean(text)):
        part = [s for s in free if s < "14"]
    else:
        part = free
    return part or free


def plan_steps(heard: dict, stage: str, current_intent: str | None) -> list[str]:
    """The guard: what to do about one sentence, in priority order. All steps in the list run."""
    urgent = [step for step, on in [("safety", heard["safety_hazard"]), ("do_not_call", heard["do_not_call"])] if on]
    if urgent:
        return urgent  # both end the call, so nothing else is asked

    steps = []
    new_intent = is_new_intent(heard["intent"], stage, current_intent)
    if new_intent:
        steps.append("intent")
    if heard["question"]:
        steps.append("question")
    gave_details = any(heard[f] for f in ("appliance", "problem", "landmark", "preferred_slot", "slot_certainty"))
    if new_intent:
        if heard["intent"] in ("confirm", "reschedule"):
            steps.append("answer")  # these two go on to collect details
    elif gave_details or not steps:
        steps.append("answer")  # a sentence that is only a question does not use up a try
    return steps


def is_new_intent(intent: str, stage: str, current: str | None) -> bool:
    if intent == "confirm" and stage == "details":
        return False  # "yes, 2 to 4 is fine" accepts a slot; it does not restore the old booking
    return intent in ("confirm", "cancel", "reschedule", "not_available") and intent != current
