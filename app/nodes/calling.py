"""Agent 1: dials, speaks the menu and acts on the choice."""
from app import pg
from app.config import MAX_RETRIES
from app.nodes.common import handoff, say
from app.state import CallState

MENU = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
WAITING_MENU = "Press 1 to accept this slot, 2 to decline, 3 to choose another time."
CHANGE_QUESTION = "Would you like to cancel the visit or reschedule it?"


def pre_call_check(state: CallState) -> dict:
    """Runs before every dial, retries included, so do-not-call can never be missed."""
    visit = pg.get_visit(state["visit_id"])
    if visit["do_not_call"]:
        if state["is_waiting"]:
            pg.set_waiting_status(state["visit_id"], "skipped_do_not_call")
            return {"stage": "done"}
        return {"handoff": handoff(state, "Not dialled: customer is on the do-not-call list", silent=True)}
    pg.set_call_status(state["visit_id"], "in_call")
    return {"attempt": state["attempt"] + 1}


def calling(state: CallState) -> dict:
    """Speaks the menu and acts on the customer's choice."""
    if not state["todo"]:
        return speak_menu(state)
    step, rest = state["todo"][0], state["todo"][1:]
    if step == "no_answer":
        return no_answer(state)
    if step == "intent":
        return {"todo": rest, **apply_intent(state, state["heard"]["intent"])}
    return {"todo": rest, **not_understood(state, wrong_key=step == "wrong_key")}


def speak_menu(state: CallState) -> dict:
    menu = WAITING_MENU if state["is_waiting"] else MENU
    about = "a visit slot is free" if state["is_waiting"] else "your repair visit is booked"
    text = f"Hello {state['customer_name']}, for your {state['details']['appliance']}, {about} tomorrow, " \
           f"{state['call_slot']}. {menu}"
    return {"stage": "menu", "prompt": menu, "transcript": say(state, text)}


def apply_intent(state: CallState, intent: str) -> dict:
    """The latest intent wins, so each branch also undoes what an earlier choice did."""
    visit_id, update = state["visit_id"], {"intent": intent}
    if intent == "confirm":
        booking = pg.get_booking(visit_id)
        slot = booking["slot_id"] if booking else state["call_slot"]
        if pg.place_visit(visit_id, slot, f"Customer confirmed {slot}"):
            return update | {"stage": "details", "agreed_slot": slot, "transcript": say(
                state, f"Thank you. Your visit is confirmed for {slot} tomorrow. If you prefer another time, just tell me.")}
        # Only a waiting-list offer can get here: we do not hold the slot while the phone rings.
        return update | {"stage": "details", "transcript": say(state, f"Sorry, {slot} was just taken.")}
    if intent == "reschedule":
        pg.set_booking_status(visit_id, "held", "Wants another time; old slot kept until a new one is agreed")
        return update | {"stage": "details", "agreed_slot": None, "transcript": say(state, "Sure, let us find another time.")}
    if intent == "cancel":
        pg.set_booking_status(visit_id, "cancelled", "Customer cancelled; slot is free for the waiting list")
        if state["is_waiting"]:
            pg.set_waiting_status(visit_id, "declined")
        return update | {"stage": "done", "transcript": say(state, "Your visit is cancelled. Thank you for telling us."
                                                            if not state["is_waiting"] else "No problem. Thank you.")}
    # not_available: take back any confirmation, then ask what they want instead
    pg.set_booking_status(visit_id, "held", "Customer will not be home; asked whether to cancel or reschedule")
    return update | {"stage": "change", "agreed_slot": None, "prompt": CHANGE_QUESTION, "transcript": say(
        state, f"Understood, I have not kept the visit as confirmed. {CHANGE_QUESTION}")}


def not_understood(state: CallState, wrong_key: bool) -> dict:
    if state["handoff"]:
        return {}  # a human is taking over already
    if state["stage"] == "change":
        return {"handoff": handoff(state, "Customer will not be home and did not choose cancel or reschedule")}
    misses = state["misses"] + 1
    if misses > MAX_RETRIES:
        return {"misses": misses, "handoff": handoff(state, f"No valid choice after {misses} tries")}
    sorry = "Sorry, that is not a valid key." if wrong_key else "Sorry, I did not understand."
    return {"misses": misses, "transcript": say(state, f"{sorry} {state['prompt']}")}


def no_answer(state: CallState) -> dict:
    if state["stage"] != "menu":
        return {"todo": [], "handoff": handoff(state, "Customer stopped responding during the call", silent=True)}
    if state["attempt"] <= MAX_RETRIES:
        return {"todo": [], "stage": "dial"}  # goes back through pre_call_check
    if state["is_waiting"]:
        pg.set_waiting_status(state["visit_id"], "no_answer")
        return {"todo": [], "stage": "done"}  # nothing booked, so just try the next person
    return {"todo": [], "handoff": handoff(state, f"No answer after {state['attempt']} calls", silent=True)}
