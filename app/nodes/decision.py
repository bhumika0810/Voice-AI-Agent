"""Agent 3 for one call, and the pause for a human before it. scheduler.py is agent 3 for the whole day."""
from langgraph.types import interrupt

from app import mongo, pg
from app.nodes.common import say
from app.state import CallState


def human_handoff(state: CallState) -> dict:
    """Put the case in the queue. The booking goes back to held, so nobody is sent to an unsettled case."""
    case, visit_id = state["handoff"], state["visit_id"]
    pg.set_booking_status(visit_id, "held", f"With a human: {case['reason']}")
    pg.set_call_status(visit_id, "human")
    if state["is_waiting"]:
        pg.set_waiting_status(visit_id, "human")
    pg.add_to_human_queue(state["call_id"], visit_id, case["priority"], case["reason"])
    mongo.log_decision(state["call_id"], visit_id, "sent_to_human", case["reason"], True, case["priority"])
    if case["silent"]:
        return {}
    return {"transcript": say(state, "I am passing this to a colleague, who will contact you to settle your visit.")}


def await_human(state: CallState) -> dict:
    """Pause until the Human queue tab resumes this call. A separate node, so that resuming does not queue it twice."""
    return {"human_action": interrupt({"waiting_for": "human", **state["handoff"]})}


def decision(state: CallState) -> dict:
    """Close the call: apply the human's choice if there is one, then log the outcome and its reason."""
    visit_id, action = state["visit_id"], state["human_action"]
    if action:
        reason = f"Human decided: {action.get('note') or action['action']}"
        if action["action"] == "confirm" and not pg.place_visit(visit_id, action["slot"], reason):
            # The slot filled up meanwhile. Keep the case open instead of losing it.
            return {"human_action": None}
        if action["action"] == "cancel":
            pg.set_booking_status(visit_id, "cancelled", reason)
        if action["action"] == "keep_held":
            pg.set_booking_status(visit_id, "held", reason)
        pg.resolve_queue_item(state["call_id"], reason)

    booking = pg.get_booking(visit_id)
    if state["is_waiting"] and booking:
        pg.set_waiting_status(visit_id, "declined" if booking["status"] == "cancelled" else "booked")
    elif state["is_waiting"] and action:
        pg.set_waiting_status(visit_id, "declined")
    pg.set_call_status(visit_id, "done")

    outcome = booking["status"] if booking else "not_booked"
    reason = booking["reason"] if booking else f"Waiting list: {pg.get_visit(visit_id)['waiting_status']}"
    mongo.log_decision(state["call_id"], visit_id, outcome, reason)
    return {}
