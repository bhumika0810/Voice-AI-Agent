"""Helpers that several nodes share."""
from app import mongo
from app.state import CallState


def say(state: CallState, text: str) -> list[dict]:
    mongo.add_turn(state["call_id"], state["visit_id"], "agent", text)
    return [{"speaker": "agent", "text": text}]


def handoff(state: CallState, reason: str, priority: str = "normal", silent: bool = False) -> dict:
    """Ask for a human. When one sentence gives two reasons, keep both."""
    old = state["handoff"]
    if old:
        reason = f"{old['reason']}; {reason}"
        priority = "urgent" if "urgent" in (priority, old["priority"]) else "normal"
        silent = silent or old["silent"]
    return {"reason": reason, "priority": priority, "silent": silent}
