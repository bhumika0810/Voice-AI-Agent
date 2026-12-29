"""Double booking must be impossible in the database itself."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from psycopg.errors import UniqueViolation

from app import pg
from app.config import tomorrow

INSERT = """INSERT INTO bookings (visit_id, technician_id, visit_date, slot_id, status, reason)
            VALUES (%s, %s, %s, %s, 'held', 'test')"""


def test_database_rejects_same_technician_and_slot(day):
    with pytest.raises(UniqueViolation):
        pg.rows(INSERT, 11, 1, tomorrow(), "09-11")


def test_database_rejects_second_active_booking_for_a_visit(day):
    with pytest.raises(UniqueViolation):
        pg.rows(INSERT, 1, 3, tomorrow(), "16-18")


def test_cancelled_booking_frees_the_slot(day):
    pg.set_booking_status(1, "cancelled", "test")
    assert pg.place_visit(11, "09-11", "test")["technician_id"] == 1


def test_race_for_the_last_place(day):
    """14-16 has one free technician. Eight calls ask for it at the same moment; one gets it."""
    visits, gate = [1, 2, 3, 4, 5, 6, 11, 12], Barrier(8)

    def grab(visit_id):
        gate.wait()
        return pg.place_visit(visit_id, "14-16", "race")

    with ThreadPoolExecutor(8) as threads:
        won = [b for b in threads.map(grab, visits) if b]
    assert len(won) == 1
    active = pg.rows("SELECT technician_id FROM bookings WHERE slot_id = '14-16' AND status IN ('held', 'confirmed')")
    assert sorted(r["technician_id"] for r in active) == [1, 2, 3]


def test_losers_of_a_race_take_the_next_technician(day):
    """Free all of 14-16; three calls at once must get three different technicians."""
    for visit_id in (7, 8):
        pg.set_booking_status(visit_id, "cancelled", "test")
    gate = Barrier(3)

    def grab(visit_id):
        gate.wait()
        return pg.place_visit(visit_id, "14-16", "race")["technician_id"]

    with ThreadPoolExecutor(3) as threads:
        assert sorted(threads.map(grab, [1, 2, 3])) == [1, 2, 3]


def test_failed_move_keeps_the_old_slot(day):
    assert pg.place_visit(4, "09-11", "test") is None
    assert (pg.get_booking(4)["slot_id"], pg.get_booking(4)["status"]) == ("11-13", "held")
