"""Wires the nodes into one LangGraph graph."""
from functools import lru_cache

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph

from app import pg
from app.nodes.calling import calling, pre_call_check
from app.nodes.decision import await_human, decision, human_handoff
from app.nodes.detail import detail
from app.nodes.guard import guard, listen
from app.nodes.support import do_not_call, faq, safety
from app.state import CallState


def next_step(state: CallState) -> str:
    """Used after every working node: finish the planned steps first, then see where the call stands."""
    if state["todo"]:
        step = state["todo"][0]
        if step == "answer":
            return "detail" if state["stage"] == "details" else "calling"
        return {"safety": "safety", "do_not_call": "do_not_call", "question": "faq"}.get(step, "calling")
    if state["handoff"]:
        return "human_handoff"
    if state["stage"] == "dial":
        return "pre_call_check"
    if state["stage"] == "done":
        return "decision"
    return "listen"


def after_check(state: CallState) -> str:
    if state["handoff"]:
        return "human_handoff"
    return "decision" if state["stage"] == "done" else "calling"


def after_decision(state: CallState) -> str:
    reopened = state["handoff"] and not state["human_action"]
    return "await_human" if reopened else END


def recorded(node):
    """Wrap a node so that it adds its name to state["path"]."""
    def run(state: CallState) -> dict:
        return {**node(state), "path": [node.__name__]}
    return run


def build() -> StateGraph:
    graph = StateGraph(CallState)
    for node in (pre_call_check, calling, guard, safety, do_not_call, faq, detail, human_handoff, decision):
        graph.add_node(node.__name__, recorded(node))
    graph.add_node("listen", listen)  # the two pauses are not shown in the path
    graph.add_node("await_human", await_human)

    graph.add_edge(START, "pre_call_check")
    graph.add_conditional_edges("pre_call_check", after_check, ["calling", "human_handoff", "decision"])
    graph.add_edge("listen", "guard")
    everywhere = ["safety", "do_not_call", "calling", "faq", "detail", "human_handoff",
                  "pre_call_check", "decision", "listen"]
    for name in ("guard", "safety", "do_not_call", "calling", "faq", "detail"):
        graph.add_conditional_edges(name, next_step, everywhere)
    graph.add_edge("human_handoff", "await_human")
    graph.add_edge("await_human", "decision")
    graph.add_conditional_edges("decision", after_decision, ["await_human", END])
    return graph


@lru_cache
def compiled():
    # The Postgres checkpointer keeps a paused call alive across restarts, so a human can resume it hours later.
    return build().compile(checkpointer=PostgresSaver(pg.pool()))
