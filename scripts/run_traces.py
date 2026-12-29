"""Send two traces to LangSmith: one normal call, and one where the LLM is made to time out.

The failure is injected on purpose and is named "FAULT INJECTED: LLM timeout" in the trace.
"""
import os

os.environ["PG_DSN"] = "postgresql://repair:repair@localhost:5433/repair_test"
os.environ["MONGO_DB"] = "repair_test"
os.environ["LANGSMITH_TRACING"] = "true"

from langsmith import Client, get_current_run_tree, traceable

from app import pg, runner, seed
from app.config import setting
from scripts.cases import play


# One parent run, so that every turn of a call sits in one trace.
@traceable(name="successful call")
def successful_call():
    call_id = play(1, ["1", "What is the visit fee?", "Fridge thanda nahi kar raha, City Mall ke paas ghar hai"])
    return summary(call_id, 1)


@traceable(name="failed call (LLM timeout injected)", tags=["fault-injection"])
def failed_call():
    call_id = play(2, ["Yes, please confirm"], fault=True)
    # The call itself ends safely, so mark the whole trace as failed to make it easy to find.
    result = summary(call_id, 2)
    get_current_run_tree().error = "LLM timeout injected twice (first try and one retry); case sent to a human"
    return result


def summary(call_id: str, visit_id: int) -> dict:
    run = get_current_run_tree()
    return {"trace_id": str(run.trace_id), "waiting_for": runner.waiting_for(call_id),
            "booking": pg.get_booking(visit_id)["status"], "human_queue": [q["reason"] for q in pg.human_queue()],
            "transcript": runner.get_state(call_id)["transcript"]}


def main():
    if not setting("LANGSMITH_API_KEY"):
        raise SystemExit("Set LANGSMITH_API_KEY in .env first.")
    client = Client()
    try:
        next(iter(client.list_projects(limit=1)), None)  # uploads fail silently, so check the key first
    except Exception as e:
        raise SystemExit(f"LangSmith refused the key: {str(e)[:200]}\nCheck the key and LANGSMITH_ENDPOINT (region).")
    seed.reset()
    results = [successful_call(), failed_call()]
    client.flush()
    for name, result in zip(("Successful", "Failed"), results):
        print(f"{name}: trace {result['trace_id']}, booking {result['booking']}, queue {result['human_queue']}")
    print(f"Open project '{setting('LANGSMITH_PROJECT', 'default')}' in LangSmith and press Share on each.")


if __name__ == "__main__":
    main()
