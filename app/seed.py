"""Create the tables and load mock data. Run: python -m app.seed"""
from langgraph.checkpoint.postgres import PostgresSaver

from app import mongo, pg
from app.config import ROOT, SLOTS, tomorrow

TECHNICIANS = ["Ravi", "Salma", "Joseph"]

# Visits 1-10 are booked. 09-11 and 11-13 are full; 14-16 and 16-18 have one free technician each.
BOOKED = [
    # name, appliance, technician, slot
    ("Asha Verma", "refrigerator", 1, "09-11"),
    ("Imran Khan", "washing machine", 2, "09-11"),
    ("Neha Gupta", "air conditioner", 3, "09-11"),
    ("Suresh Rao", "microwave oven", 1, "11-13"),
    ("Pooja Nair", "refrigerator", 2, "11-13"),
    ("Vikram Singh", "geyser", 3, "11-13"),
    ("Meena Joshi", "water purifier", 1, "14-16"),
    ("Arjun Das", "washing machine", 2, "14-16"),
    ("Kavita Shah", "air conditioner", 1, "16-18"),
    ("Rahul Mehta", "refrigerator", 2, "16-18"),
]
WAITING = [
    # name, appliance, priority, preferred slot, do_not_call
    ("Farah Ali", "refrigerator", 1, "11-13", False),
    ("Gopal Iyer", "geyser", 2, "14-16", False),
    ("Leela Bose", "microwave oven", 3, "16-18", True),  # shows that do-not-call is skipped
    ("Manoj Patil", "washing machine", 4, "09-11", False),
]


def reset() -> None:
    """Drop everything and load a fresh day."""
    pg.rows("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    pg.rows((ROOT / "sql/schema.sql").read_text())
    PostgresSaver(pg.pool()).setup()  # LangGraph's own checkpoint tables
    for name in ("transcripts", "extractions", "decision_logs"):
        mongo.db()[name].drop()
        mongo.db()[name].create_index("call_id")

    for i, name in enumerate(TECHNICIANS, 1):
        pg.rows("INSERT INTO technicians VALUES (%s, %s)", i, name)
    for slot in SLOTS:
        pg.rows("INSERT INTO slots VALUES (%s)", slot)

    for i, (name, appliance, technician, slot) in enumerate(BOOKED, 1):
        add_visit(i, name, appliance)
        pg.rows("""INSERT INTO bookings (visit_id, technician_id, visit_date, slot_id, status, reason)
                   VALUES (%s, %s, %s, %s, 'held', 'Booked earlier; not confirmed yet')""",
                i, technician, tomorrow(), slot)
    for i, (name, appliance, priority, slot, do_not_call) in enumerate(WAITING, len(BOOKED) + 1):
        add_visit(i, name, appliance, do_not_call)
        pg.rows("INSERT INTO waiting_list (visit_id, priority, preferred_slot) VALUES (%s, %s, %s)", i, priority, slot)


def is_ready() -> bool:
    """False on a new database, and on the day after the data was loaded."""
    if not pg.row("SELECT to_regclass('public.waiting_list') AS name")["name"]:
        return False
    return pg.row("SELECT 1 AS found FROM visits WHERE visit_date = %s LIMIT 1", tomorrow()) is not None


def add_visit(i: int, name: str, appliance: str, do_not_call: bool = False) -> None:
    pg.rows("INSERT INTO customers VALUES (%s, %s, %s, %s)", i, name, f"MOCK-{i:04d}", do_not_call)
    pg.rows("INSERT INTO visits (id, customer_id, visit_date, appliance) VALUES (%s, %s, %s, %s)",
            i, i, tomorrow(), appliance)


if __name__ == "__main__":
    reset()
    print(f"Seeded {len(BOOKED)} booked visits and {len(WAITING)} waiting customers for {tomorrow()}.")
