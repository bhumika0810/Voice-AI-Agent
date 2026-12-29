"""What can interrupt a normal call: danger, do-not-call and questions."""
from app import pg, rag
from app.nodes.common import handoff, say
from app.state import CallState

SAFETY_MESSAGE = (
    "This may be dangerous. Please stop using the appliance now. Switch it off and unplug it only if it is safe to do "
    "so. If you see fire or smoke, move away and call the emergency services on 112. "
    "कृपया उपकरण का इस्तेमाल तुरंत बंद करें। आग या धुआँ दिखे तो दूर जाएँ और 112 पर कॉल करें।")


def safety(state: CallState) -> dict:
    return {"todo": state["todo"][1:], "transcript": say(state, SAFETY_MESSAGE),
            "handoff": handoff(state, f"Safety hazard: \"{state['event']['value']}\"", "urgent")}


def do_not_call(state: CallState) -> dict:
    pg.set_do_not_call(state["customer_id"])
    update = {"todo": state["todo"][1:],
              "transcript": say(state, "Understood. We will not call you again. Goodbye.")}
    if pg.get_booking(state["visit_id"]) or state["handoff"]:
        # Asking for no more calls is not the same as cancelling, so a person decides about the visit.
        update["handoff"] = handoff(state, "Asked not to be called again; settle the visit without calling", silent=True)
    else:
        pg.set_waiting_status(state["visit_id"], "skipped_do_not_call")
        update["stage"] = "done"
    return update


def faq(state: CallState) -> dict:
    todo = state["todo"][1:]
    answer, note = rag.answer(state["heard"]["question"], state["fault"])
    if answer is None:
        return {"todo": todo, "transcript": say(state, "Sorry, I do not have that information."),
                "handoff": handoff(state, f"Question not answered ({note}): {state['heard']['question']}")}
    if not todo and not state["handoff"] and state["stage"] != "done":
        answer = f"{answer} {state['prompt']}"  # go back to what we were asking
    return {"todo": todo, "transcript": say(state, answer)}
