"""The 8 assignment test cases as data: what the customer does, and what must be true afterwards.

Checks look at the databases, not at the wording of replies. "b" cases show the other ending of the same case.
"""
from app import mongo, pg, runner
from app.nodes.calling import MENU
from app.nodes.support import SAFETY_MESSAGE

NO_ANSWER = "(no answer)"


def queue(call_id):
    return pg.row("SELECT * FROM human_queue WHERE call_id = %s", call_id)


def agent_lines(call_id):
    return [t["text"] for t in runner.get_state(call_id)["transcript"] if t["speaker"] == "agent"]


def held_with_human(call_id, visit_id, slot, priority="normal"):
    booking, case = pg.get_booking(visit_id), queue(call_id)
    return {
        f"booking is held in {slot}": (booking["status"], booking["slot_id"]) == ("held", slot),
        f"open {priority} case in the human queue": bool(case) and (case["status"], case["priority"]) == ("open", priority),
        "decision log says sent to human": any(c["call_id"] == call_id for c in mongo.human_cases()),
    }


def responses(call_id):
    return [r["meaning"] for r in pg.rows("SELECT meaning FROM call_responses WHERE call_id = %s ORDER BY id", call_id)]


def check_1(c, v):
    return held_with_human(c, v, "09-11") | {
        "menu was repeated twice": sum(MENU in line for line in agent_lines(c)) == 3,
        "3 wrong keys saved": responses(c) == ["wrong_key"] * 3}


def check_2(c, v):
    return held_with_human(c, v, "09-11") | {
        "dialled 3 times": runner.get_state(c)["attempt"] == 3,
        "3 no-answers saved": responses(c) == ["no_answer"] * 3}


def check_3(c, v):
    return held_with_human(c, v, "09-11") | {"agent asked cancel or reschedule": any("cancel the visit or reschedule" in x for x in agent_lines(c))}


def check_3b(c, v):
    return {"booking is cancelled": pg.get_booking(v)["status"] == "cancelled", "slot is free again": "11-13" in pg.free_slots()}


def offered(c, free):
    lines = [x for x in agent_lines(c) if "Free tomorrow:" in x]
    return {f"offered {free} exactly once": len(lines) == 1 and f"Free tomorrow: {free}." in lines[0]}


def check_4(c, v):
    return held_with_human(c, v, "11-13") | offered(c, "14-16, 16-18")


def check_4b(c, v):
    b = pg.get_booking(v)
    return offered(c, "14-16, 16-18") | {"confirmed in 16-18": (b["status"], b["slot_id"]) == ("confirmed", "16-18")}


def nobody_bumped():
    full = pg.rows("SELECT visit_id FROM bookings WHERE slot_id = '09-11' AND status IN ('held', 'confirmed') ORDER BY 1")
    return {"the 3 customers in 09-11 were not moved": [r["visit_id"] for r in full] == [1, 2, 3]}


def check_5(c, v):
    return held_with_human(c, v, "11-13") | offered(c, "14-16, 16-18") | nobody_bumped()


def check_5b(c, v):
    b = pg.get_booking(v)
    return offered(c, "14-16, 16-18") | nobody_bumped() | {
        "confirmed in 14-16": (b["status"], b["slot_id"]) == ("confirmed", "14-16")}


def check_6(c, v):
    return held_with_human(c, v, "14-16", "urgent") | {"safety message given": SAFETY_MESSAGE in agent_lines(c)}


def check_7(c, v):
    return held_with_human(c, v, "14-16") | {
        "said it does not know": any("do not have that information" in x for x in agent_lines(c)),
        "no price was quoted": not any("₹" in x for x in agent_lines(c))}


def check_8(c, v):
    second = runner.start_call(v)  # try to dial again
    state = runner.get_state(second)
    return held_with_human(c, v, "16-18") | {
        "do_not_call is set": pg.get_visit(v)["do_not_call"],
        "a second dial is blocked": state["attempt"] == 0 and not state["transcript"]}


# id, title, visit, what the customer does (one digit = key press), checks
CASES = [
    ("1", "Presses 7", 1, ["7", "7", "7"], check_1),
    ("2", "Does not answer", 2, [NO_ANSWER, NO_ANSWER, NO_ANSWER], check_2),
    ("3", "Presses 1, then will not be home; stays unclear", 3, ["1", "Actually, I will not be home", "Hmm, I don't know"], check_3),
    ("3b", "Presses 1, then will not be home; cancels", 4, ["1", "Actually, I will not be home", "Please cancel it"], check_3b),
    ("4", "Vague time; stays vague", 5, ["3", "Come sometime after lunch, maybe", "Any time in the evening, maybe"], check_4),
    ("4b", "Vague time; then picks a slot", 5, ["3", "Come sometime after lunch, maybe", "4 to 6 is fine", "The fridge is not cooling, near City Mall"], check_4b),
    ("5", "Asks for a full slot; accepts no other", 6, ["3", "I want the 9 to 11 slot", "No, only 9 to 11 works for me"], check_5),
    ("5b", "Asks for a full slot; accepts a free one", 6, ["3", "I want the 9 to 11 slot", "OK, 2 to 4 then", "Geyser is not heating, opposite Shiv Mandir"], check_5b),
    ("6", "Reports a burning smell", 7, ["1", "There is a burning smell from the appliance"], check_6),
    ("7", "Asks the repair cost", 8, ["1", "How much will the repair cost?"], check_7),
    ("8", "Says do not call me again", 9, ["Do not call me again"], check_8),
]


def play(visit_id: int, actions: list[str], slot: str | None = None, fault: bool = False) -> str:
    """Run one scripted call. Stops early if the agent has ended the call."""
    call_id = runner.start_call(visit_id, slot, fault)
    for action in actions:
        if runner.waiting_for(call_id) != "customer":
            break
        if action == NO_ANSWER:
            runner.no_answer(call_id)
        elif len(action) == 1 and action.isdigit():
            runner.press(call_id, action)
        else:
            runner.speak(call_id, action)
    return call_id
