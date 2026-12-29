import pytest

from app import pg, runner, scheduler
from scripts.cases import NO_ANSWER, play

DETAILS = "It is not working, near City Mall"


def finish_booked_calls(cancel=()):
    for visit_id in range(1, 11):
        play(visit_id, ["2"] if visit_id in cancel else ["1", DETAILS])


def waiting():
    return {r["visit_id"]: r["status"] for r in pg.rows("SELECT * FROM waiting_list")}


def answer(call_id, *actions):
    for a in actions:
        runner.no_answer(call_id) if a == NO_ANSWER else runner.press(call_id, a) if a.isdigit() else runner.speak(call_id, a)


def test_waits_for_all_booked_calls(day):
    with pytest.raises(ValueError):
        scheduler.call_next()


def test_fills_by_priority_and_skips_do_not_call(day):
    finish_booked_calls(cancel=[4])  # frees 11-13
    first = scheduler.call_next()
    assert (runner.get_state(first)["visit_id"], runner.get_state(first)["call_slot"]) == (11, "11-13")
    assert pg.get_booking(11) is None  # an offer alone books nothing
    answer(first, "1", DETAILS)
    assert pg.get_booking(11)["status"] == "confirmed"

    second = scheduler.call_next()
    assert (runner.get_state(second)["visit_id"], runner.get_state(second)["call_slot"]) == (12, "14-16")
    answer(second, "2")

    third = scheduler.call_next()  # 13 is do-not-call; 14 wants 09-11, which is full
    assert (runner.get_state(third)["visit_id"], runner.get_state(third)["call_slot"]) == (14, "14-16")
    answer(third, NO_ANSWER, NO_ANSWER, NO_ANSWER)
    assert scheduler.call_next() is None
    assert waiting() == {11: "booked", 12: "declined", 13: "skipped_do_not_call", 14: "no_answer"}


def test_offered_slot_taken_during_the_call(day):
    finish_booked_calls(cancel=[4])
    call = scheduler.call_next()
    pg.place_visit(12, "11-13", "someone else was faster")
    answer(call, "1")
    lines = [t["text"] for t in runner.get_state(call)["transcript"]]
    assert any("just taken" in line for line in lines)
    assert pg.get_booking(11) is None and runner.waiting_for(call) == "customer"


def test_dispatch_list_has_only_confirmed(day):
    play(1, ["1", DETAILS])
    play(2, [NO_ANSWER] * 3)
    assert [r["customer"] for r in pg.dispatch_list()] == ["Asha Verma"]
