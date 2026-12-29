"""The one typed state that every node reads and updates. Plain values only, so Postgres can checkpoint it."""
from operator import add
from typing import Annotated, TypedDict


class CallState(TypedDict):
    call_id: str
    visit_id: int
    customer_id: int
    customer_name: str
    is_waiting: bool          # True: we offer a freed slot. False: we confirm an existing booking.
    call_slot: str            # the slot this call is about
    fault: bool               # simulate an LLM timeout

    stage: str                # dial -> menu -> (change) -> details -> done
    attempt: int              # which dial this is
    misses: int               # wrong keys and unclear replies at the menu
    intent: str | None        # latest intent wins
    event: dict               # what just came from the customer: {"kind": ..., "value": ...}
    heard: dict               # the extraction of the last sentence
    prompt: str               # the question the customer still has to answer
    todo: list[str]           # steps left for the last sentence, in priority order

    details: dict             # appliance, problem, landmark collected so far
    asked: dict               # how often each missing field was asked for
    agreed_slot: str | None
    slots_offered: bool       # we offer free slots only once

    handoff: dict | None      # {"reason", "priority", "silent"} once a human is needed
    human_action: dict | None  # what the human decided

    transcript: Annotated[list[dict], add]
    path: Annotated[list[str], add]   # nodes visited, for the UI and RESULTS.md


def new_state(call_id: str, visit: dict, slot: str, is_waiting: bool, fault: bool = False) -> dict:
    return dict(
        call_id=call_id, visit_id=visit["id"], customer_id=visit["customer_id"], customer_name=visit["name"],
        is_waiting=is_waiting, call_slot=slot, fault=fault,
        stage="dial", attempt=0, misses=0, intent=None, event={}, heard={}, prompt="", todo=[],
        details={"appliance": visit["appliance"]}, asked={}, agreed_slot=None, slots_offered=False,
        handoff=None, human_action=None, transcript=[], path=[])
