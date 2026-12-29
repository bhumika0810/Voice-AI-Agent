"""What the UI and the scripts use to drive calls. A call_id is also the LangGraph thread id."""
import uuid

from langgraph.types import Command

from app import pg
from app.config import flag
from app.graph import compiled
from app.state import new_state


def start_call(visit_id: int, slot: str | None = None, fault: bool = False) -> str:
    """Dial a customer. slot is given only for a waiting-list offer."""
    visit = pg.get_visit(visit_id)
    booking = pg.get_booking(visit_id)
    call_id = f"call-{visit_id}-{uuid.uuid4().hex[:8]}"
    state = new_state(call_id, visit, slot or booking["slot_id"], is_waiting=slot is not None,
                      fault=fault or flag("FAULT_LLM_TIMEOUT"))
    compiled().invoke(state, _config(call_id))
    return call_id


def press(call_id: str, key: str) -> dict:
    return _customer(call_id, {"kind": "key", "value": key})


def speak(call_id: str, text: str) -> dict:
    return _customer(call_id, {"kind": "text", "value": text})


def no_answer(call_id: str) -> dict:
    return _customer(call_id, {"kind": "no_answer"})


def resolve(call_id: str, action: str, slot: str | None = None, note: str = "") -> bool:
    """A human settles a case: confirm (with a slot), cancel or keep_held. False when the slot was already full."""
    if action not in ("confirm", "cancel", "keep_held") or (action == "confirm" and not slot):
        raise ValueError("action must be confirm (with a slot), cancel or keep_held")
    if waiting_for(call_id) != "human":
        raise ValueError("This call is not waiting for a human")
    compiled().invoke(Command(resume={"action": action, "slot": slot, "note": note}), _config(call_id))
    return waiting_for(call_id) is None


def get_state(call_id: str) -> dict:
    return compiled().get_state(_config(call_id)).values


def waiting_for(call_id: str) -> str | None:
    """"customer", "human", or None when the call is over."""
    interrupts = compiled().get_state(_config(call_id)).interrupts
    return interrupts[0].value["waiting_for"] if interrupts else None


def _customer(call_id: str, event: dict) -> dict:
    if waiting_for(call_id) != "customer":
        raise ValueError("This call is not waiting for the customer")
    compiled().invoke(Command(resume=event), _config(call_id))
    return get_state(call_id)


def _config(call_id: str) -> dict:
    # recursion_limit is a safety net; one customer turn needs fewer than ten steps.
    return {"configurable": {"thread_id": call_id}, "run_name": "repair-call",
            "metadata": {"call_id": call_id}, "recursion_limit": 30}
