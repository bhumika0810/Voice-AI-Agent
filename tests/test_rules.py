import pytest

from app import rules
from app.nodes.guard import NOTHING_HEARD


@pytest.mark.parametrize("text", [
    "There is a burning smell", "smoke is coming out", "I got a shock", "it is sparking", "I smell gas",
    "jalne ki smell aa rahi hai", "dhuan nikal raha hai", "dhua nikal raha hai", "current lag raha hai",
    "जलने की बदबू आ रही है", "धुआँ निकल रहा है", "धुआं निकल रहा है", "करंट लग रहा है"])
def test_hazards_are_found(text):
    assert rules.has_hazard_words(text)


@pytest.mark.parametrize("text", [
    "The fridge is not cooling", "AC needs a gas refill", "paani leak ho raha hai", "ठंडा नहीं कर रहा", "near Firoz market"])
def test_ordinary_problems_are_not_hazards(text):
    assert not rules.has_hazard_words(text)


@pytest.mark.parametrize("text", [
    "Do not call me again", "don’t call me", "stop calling me", "call mat karna", "mujhe phone mat karo",
    "मुझे कॉल मत करना", "फ़ोन मत करो"])
def test_do_not_call_is_found(text):
    assert rules.says_do_not_call(text)


@pytest.mark.parametrize("text", ["Don't call before 10", "Call me again tomorrow", "Please call my wife"])
def test_other_remarks_about_calls(text):
    assert not rules.says_do_not_call(text)


def test_offer_matches_part_of_day():
    free = ["09-11", "14-16", "16-18"]
    assert rules.slots_to_offer("after lunch maybe", free) == ["14-16", "16-18"]
    assert rules.slots_to_offer("subah", free) == ["09-11"]
    assert rules.slots_to_offer("morning", ["14-16"]) == ["14-16"]  # nothing in the morning: offer what exists


def heard(**changes):
    return NOTHING_HEARD | changes


@pytest.mark.parametrize("said, stage, current, steps", [
    (heard(safety_hazard=True, do_not_call=True, question="cost?"), "details", "confirm", ["safety", "do_not_call"]),
    (heard(intent="cancel", question="fee?"), "details", "confirm", ["intent", "question"]),
    (heard(intent="reschedule", preferred_slot="14-16", question="fee?"), "menu", None, ["intent", "question", "answer"]),
    (heard(question="fee?"), "details", "confirm", ["question"]),
    (heard(question="fee?", landmark="City Mall"), "details", "confirm", ["question", "answer"]),
    (heard(intent="confirm", preferred_slot="14-16"), "details", "reschedule", ["answer"]),
    (heard(), "menu", None, ["answer"]),
])
def test_steps_are_planned_in_priority_order(said, stage, current, steps):
    assert rules.plan_steps(said, stage, current) == steps
