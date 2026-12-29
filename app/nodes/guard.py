"""Hears the customer, understands the sentence and plans what to do about it."""
from langgraph.types import interrupt

from app import mongo, pg, rules
from app.llm import ask
from app.nodes.common import handoff
from app.prompts import EXTRACT
from app.schemas import Extraction
from app.state import CallState

NOTHING_HEARD = dict(intent="other", appliance=None, problem=None, landmark=None, preferred_slot=None,
                     slot_certainty=None, language="en", urgency="normal", safety_hazard=False, do_not_call=False,
                     question=None, needs_human=False, reason="")


def listen(state: CallState) -> dict:
    """Pause until the customer does something. Nothing else happens here, because LangGraph re-runs
    a node from its first line when it resumes after interrupt()."""
    return {"event": interrupt({"waiting_for": "customer"})}


def guard(state: CallState) -> dict:
    """Runs on everything the customer does: save it, understand it, and plan the steps in priority order."""
    kind, value = state["event"]["kind"], state["event"].get("value")
    heard, update = dict(NOTHING_HEARD), {}

    if kind == "no_answer":
        todo, meaning = ["no_answer"], "no_answer"
    elif kind == "key":
        intent = rules.KEYS.get(value)
        heard["intent"] = intent or "other"
        todo = rules.plan_steps(heard, state["stage"], state["intent"]) if intent else ["wrong_key"]
        meaning = intent or "wrong_key"
    else:
        heard, error = understand(state, value)
        todo, meaning = rules.plan_steps(heard, state["stage"], state["intent"]), heard["intent"]
        if error:
            meaning = "not_understood"
            update["handoff"] = handoff(state, f"The language model failed: {error}")
            # Keyword rules still ran, so danger and do-not-call are handled even now.
            todo = [step for step in todo if step in ("safety", "do_not_call")]
        elif heard["urgency"] == "high" and not heard["safety_hazard"]:
            update["handoff"] = handoff(state, f"Urgent: {heard['reason']}", "urgent")
        elif heard["needs_human"]:
            update["handoff"] = handoff(state, "Customer asked to speak to a person")

    pg.save_response(state["call_id"], state["visit_id"], state["attempt"], kind, value, meaning)
    text = {"key": f"[pressed {value}]", "no_answer": "[no answer]"}.get(kind, value)
    mongo.add_turn(state["call_id"], state["visit_id"], "customer", text)
    return {"heard": heard, "todo": todo, "transcript": [{"speaker": "customer", "text": text}], **update}


def understand(state: CallState, text: str) -> tuple[dict, str | None]:
    """LLM extraction, plus the keyword rules on top."""
    agent_line = next((t["text"] for t in reversed(state["transcript"]) if t["speaker"] == "agent"), "")
    result, error = ask(EXTRACT, Extraction, {"agent_line": agent_line, "text": text}, state["fault"])
    heard = result.model_dump() if result else dict(NOTHING_HEARD)
    heard["safety_hazard"] = heard["safety_hazard"] or rules.has_hazard_words(text)
    heard["do_not_call"] = heard["do_not_call"] or rules.says_do_not_call(text)
    if heard["slot_certainty"] == "vague":
        heard["preferred_slot"] = None  # never act on a guess
    if heard["intent"] == "not_available" and (heard["preferred_slot"] or heard["slot_certainty"]):
        heard["intent"] = "reschedule"  # "not home at 9, come at 4" already names another time
    mongo.save_extraction(state["call_id"], text, result.model_dump() if result else None, heard, error)
    return heard, error
