"""Decision agent, second half: once all calls are over, fill free slots from the waiting list."""
from app import mongo, pg, runner


def calls_left() -> list[dict]:
    """Booked visits still to be called or on the phone. Cases with a human count as over: their slot is held."""
    return pg.rows("""SELECT v.id, c.name, b.slot_id, v.call_status FROM visits v JOIN customers c ON c.id = v.customer_id
                      JOIN bookings b ON b.visit_id = v.id
                      WHERE v.call_status IN ('pending', 'in_call')
                      AND NOT EXISTS (SELECT 1 FROM waiting_list w WHERE w.visit_id = v.id) ORDER BY v.id""")


def next_offer() -> tuple[dict, str] | None:
    """The next waiting customer to call, and the slot to offer. Highest priority first; their preferred slot if free."""
    free = pg.free_slots()
    if not free:
        return None
    for person in pg.rows("""SELECT w.*, c.name, c.do_not_call FROM waiting_list w JOIN visits v ON v.id = w.visit_id
                             JOIN customers c ON c.id = v.customer_id WHERE w.status = 'waiting' ORDER BY w.priority"""):
        if person["do_not_call"]:
            pg.set_waiting_status(person["visit_id"], "skipped_do_not_call")
            mongo.log_decision(None, person["visit_id"], "skipped", f"{person['name']} is on the do-not-call list")
            continue
        slot = person["preferred_slot"] if person["preferred_slot"] in free else free[0]
        return person, slot
    return None


def call_next() -> str | None:
    """Offer a slot to the next waiting customer through the same calling agent. Books nothing by itself."""
    if calls_left():
        raise ValueError("Finish the booked calls first: a later cancellation could free a better slot")
    offer = next_offer()
    if not offer:
        return None
    person, slot = offer
    why = "their preferred slot" if slot == person["preferred_slot"] else "preferred slot is full, so the first free one"
    mongo.log_decision(None, person["visit_id"], "offer", f"Priority {person['priority']}: offered {slot}, {why}")
    pg.set_waiting_status(person["visit_id"], "offered")
    return runner.start_call(person["visit_id"], slot)
