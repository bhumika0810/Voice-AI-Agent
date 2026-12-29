"""Whole calls through the real graph and real databases, with the fake model."""
import pytest

from app import graph, mongo, pg, runner
from scripts.cases import CASES, NO_ANSWER, play


@pytest.mark.parametrize("case", CASES, ids=[c[0] for c in CASES])
def test_assignment_case(day, case):
    _, _, visit_id, actions, check = case
    checks = check(play(visit_id, actions), visit_id)
    assert all(checks.values()), checks


def last_line(call_id):
    return runner.get_state(call_id)["transcript"][-1]["text"]


def test_hazard_and_do_not_call_in_one_sentence(day):
    call = play(1, ["Smoke is coming out and do not call me again"])
    assert runner.get_state(call)["path"][-3:] == ["safety", "do_not_call", "human_handoff"]
    assert pg.get_visit(1)["do_not_call"]
    assert pg.human_queue()[0]["priority"] == "urgent"


def test_known_question_is_answered_and_call_goes_on(day):
    call = play(1, ["1", "What is the visit fee?"])
    assert "₹299" in last_line(call) and "landmark" in last_line(call)
    assert runner.waiting_for(call) == "customer"


def test_unanswered_question_still_saves_the_details(day):
    play(1, ["1", "Fridge is not cooling, near City Mall. How much will the repair cost?"])
    assert pg.get_visit(1)["landmark"] == "City Mall. How much will the repair cost?".split(".")[0]
    assert pg.get_booking(1)["status"] == "held"


def test_missing_field_is_asked_again_once_then_human(day):
    call = play(1, ["1", "Fridge is not cooling", "ok"])
    assert "did not give a landmark" in pg.human_queue()[0]["reason"]
    assert runner.waiting_for(call) == "human"


def test_confirm_with_another_slot_moves_the_booking(day):
    play(1, ["1", "Fridge is not cooling, near City Mall, come at 2 pm"])
    assert (pg.get_booking(1)["slot_id"], pg.get_booking(1)["status"]) == ("14-16", "confirmed")
    assert "09-11" in pg.free_slots()


def test_change_of_mind_twice(day):
    """The latest intent wins, every time."""
    play(1, ["1", "I will not be home", "yes, confirm it", "Fridge is not cooling, near City Mall"])
    assert (pg.get_booking(1)["slot_id"], pg.get_booking(1)["status"]) == ("09-11", "confirmed")


def test_llm_timeout_ends_safely_with_a_human(day):
    call = play(1, ["Yes confirm please"], fault=True)
    assert runner.waiting_for(call) == "human"
    assert "TimeoutError" in pg.human_queue()[0]["reason"]
    assert pg.get_booking(1)["status"] == "held"


def test_hazard_is_caught_even_when_the_llm_is_down(day):
    call = play(1, ["dhuan nikal raha hai"], fault=True)
    assert "safety" in runner.get_state(call)["path"]
    assert pg.human_queue()[0]["priority"] == "urgent"


def test_human_resumes_a_paused_call_after_a_restart(day):
    call = play(1, ["1", "How much will the repair cost?"])
    graph.compiled.cache_clear()  # a new process would build the graph again; the state comes from Postgres
    assert runner.resolve(call, "confirm", "09-11", "Told the customer the price after inspection")
    assert pg.get_booking(1)["status"] == "confirmed"
    assert pg.human_queue() == []
    assert len(pg.human_queue("resolved")) == 1


def test_human_cannot_confirm_a_full_slot(day):
    call = play(4, [NO_ANSWER] * 3)
    assert not runner.resolve(call, "confirm", "09-11")
    assert runner.waiting_for(call) == "human" and len(pg.human_queue()) == 1  # still open
    assert runner.resolve(call, "cancel")
    assert pg.get_booking(4)["status"] == "cancelled"


def test_every_response_is_saved(day):
    call = play(1, ["9", "1", "Fridge is not cooling, near City Mall"])
    saved = pg.rows("SELECT kind, raw, meaning FROM call_responses WHERE call_id = %s ORDER BY id", call)
    assert [(r["kind"], r["raw"]) for r in saved] == [
        ("key", "9"), ("key", "1"), ("text", "Fridge is not cooling, near City Mall")]
    assert len(mongo.db().transcripts.find_one({"call_id": call})["turns"]) == 8
