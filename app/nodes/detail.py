"""Agent 2: collects the problem, the landmark and the time slot."""
from app import pg, rules
from app.nodes.common import handoff, say
from app.state import CallState

FIELD_NAMES = {"problem": "what is wrong with the appliance", "landmark": "a landmark near your address",
               "slot": "the time slot you prefer"}


def detail(state: CallState) -> dict:
    """Collect problem, landmark and slot. Each missing field is asked for, then asked once more, then escalated."""
    heard = state["heard"]
    details = state["details"] | {f: heard[f] for f in ("appliance", "problem", "landmark") if heard[f]}
    pg.save_details(state["visit_id"], details)
    update = {"todo": state["todo"][1:], "details": details}

    slot_update, slot_line = settle_slot(state)
    update |= slot_update
    now = {**state, **update}
    if now["handoff"]:
        return update  # details are saved; the human asks for the rest
    if slot_line and not now["agreed_slot"]:
        return update | {"prompt": slot_line, "transcript": say(state, slot_line)}  # settle the time first

    missing = [f for f in ("problem", "landmark") if not details.get(f)]
    if not now["agreed_slot"]:
        missing.append("slot")
    if not missing:
        line = f"{slot_line} Thank you, I have everything. See you tomorrow, {now['agreed_slot']}.".strip()
        return update | {"stage": "done", "transcript": say(state, line)}

    asked = {f: state["asked"].get(f, 0) + 1 for f in missing}
    never_given = [FIELD_NAMES[f] for f in missing if asked[f] > 2]
    if never_given:
        return update | {"handoff": handoff(now, f"Customer did not give {' or '.join(never_given)}")}
    names = [FIELD_NAMES[f] for f in missing]
    question = f"Please tell me {', '.join(names[:-1])}{' and ' if names[1:] else ''}{names[-1]}."
    return update | {"asked": state["asked"] | asked, "prompt": question,
                     "transcript": say(state, f"{slot_line} {question}".strip())}


def settle_slot(state: CallState) -> tuple[dict, str]:
    """Act on the time in this sentence. Returns (state update, what to say)."""
    heard, wanted = state["heard"], state["heard"]["preferred_slot"]
    if wanted and wanted == state["agreed_slot"]:
        return {}, ""
    if wanted and pg.place_visit(state["visit_id"], wanted, f"Customer chose {wanted}"):
        return {"agreed_slot": wanted}, f"Your visit is set for {wanted} tomorrow."

    asked_for_time = wanted or heard["slot_certainty"] == "vague"
    if state["slots_offered"] and not state["agreed_slot"]:
        return {"handoff": handoff(state, "Customer did not accept any of the free slots offered")}, ""
    if not asked_for_time:
        return {}, ""
    free = pg.free_slots()
    if not free:
        return {"agreed_slot": None, "handoff": handoff(state, "Customer wants another time but no slot is free")}, ""
    offer = rules.slots_to_offer(state["event"]["value"] or "", free)
    why = f"Sorry, {wanted} is full." if wanted else "I need an exact slot."
    return {"agreed_slot": None, "slots_offered": True}, f"{why} Free tomorrow: {', '.join(offer)}. Which one do you want?"
