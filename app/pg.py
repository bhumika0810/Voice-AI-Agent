"""All PostgreSQL reads and writes. Each function is one transaction."""
from functools import lru_cache

from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import ROOT, setting, tomorrow

ACTIVE = "status IN ('held', 'confirmed')"


@lru_cache
def pool() -> ConnectionPool:
    # autocommit is what the LangGraph checkpointer needs; our writes open transactions explicitly.
    return ConnectionPool(setting("PG_DSN"), min_size=1, max_size=10, open=True,
                          check=ConnectionPool.check_connection,  # hosted databases close idle connections
                          kwargs={"autocommit": True, "row_factory": dict_row, "prepare_threshold": None})


def rows(sql: str, *args) -> list[dict]:
    with pool().connection() as conn:
        cur = conn.execute(sql, args or None)
        return cur.fetchall() if cur.description else []


def row(sql: str, *args) -> dict | None:
    found = rows(sql, *args)
    return found[0] if found else None


# --- reads ---

def get_visit(visit_id: int) -> dict:
    return row("""SELECT v.*, c.name, c.phone, c.do_not_call, w.priority, w.preferred_slot, w.status AS waiting_status
                  FROM visits v JOIN customers c ON c.id = v.customer_id
                  LEFT JOIN waiting_list w ON w.visit_id = v.id WHERE v.id = %s""", visit_id)


def get_booking(visit_id: int) -> dict | None:
    """The latest booking of a visit, cancelled ones included."""
    return row("SELECT * FROM bookings WHERE visit_id = %s ORDER BY id DESC LIMIT 1", visit_id)


def free_slots() -> list[str]:
    """Slots where at least one technician is free."""
    return [r["slot"] for r in rows(
        f"""SELECT DISTINCT s.id AS slot FROM slots s CROSS JOIN technicians t
            WHERE NOT EXISTS (SELECT 1 FROM bookings b WHERE b.technician_id = t.id AND b.slot_id = s.id
                              AND b.visit_date = %s AND b.{ACTIVE}) ORDER BY slot""", tomorrow())]


def board() -> list[dict]:
    """Every active booking, for the schedule screen."""
    return rows(f"""SELECT b.visit_id, b.technician_id, t.name AS technician, b.slot_id, b.status, b.reason, c.name AS customer
                    FROM bookings b JOIN technicians t ON t.id = b.technician_id
                    JOIN visits v ON v.id = b.visit_id JOIN customers c ON c.id = v.customer_id
                    WHERE b.visit_date = %s AND b.{ACTIVE}""", tomorrow())


def booked_visits() -> list[dict]:
    """The customers who had a booking from the start, each with the latest booking, for the call screen."""
    return rows("""SELECT v.id, c.name, v.call_status, b.slot_id, b.status
                   FROM visits v JOIN customers c ON c.id = v.customer_id
                   JOIN LATERAL (SELECT * FROM bookings WHERE visit_id = v.id ORDER BY id DESC LIMIT 1) b ON true
                   WHERE NOT EXISTS (SELECT 1 FROM waiting_list w WHERE w.visit_id = v.id) ORDER BY v.id""")


def dispatch_list() -> list[dict]:
    return rows((ROOT / "sql/schedule.sql").read_text())


# --- bookings ---

def place_visit(visit_id: int, slot: str, reason: str) -> dict | None:
    """Book or move a visit into a slot, as confirmed. Returns None when the slot is full.

    Two calls can pick the same technician at the same moment. The unique index then rejects
    the second one, and we try again with the next free technician.
    """
    while True:
        try:
            with pool().connection() as conn, conn.transaction():
                now = conn.execute(f"SELECT * FROM bookings WHERE visit_id = %s AND {ACTIVE} FOR UPDATE",
                                   (visit_id,)).fetchone()
                if now and now["slot_id"] == slot:
                    technician = now["technician_id"]
                else:
                    free = conn.execute(
                        f"""SELECT id FROM technicians t WHERE NOT EXISTS (
                                SELECT 1 FROM bookings b WHERE b.technician_id = t.id AND b.visit_date = %s
                                AND b.slot_id = %s AND b.{ACTIVE}) ORDER BY id LIMIT 1""",
                        (tomorrow(), slot)).fetchone()
                    if not free:
                        return None
                    technician = free["id"]
                if now:
                    return conn.execute(
                        """UPDATE bookings SET technician_id = %s, slot_id = %s, status = 'confirmed', reason = %s,
                           updated_at = now() WHERE id = %s RETURNING *""",
                        (technician, slot, reason, now["id"])).fetchone()
                return conn.execute(
                    """INSERT INTO bookings (visit_id, technician_id, visit_date, slot_id, status, reason)
                       VALUES (%s, %s, %s, %s, 'confirmed', %s) RETURNING *""",
                    (visit_id, technician, tomorrow(), slot, reason)).fetchone()
        except UniqueViolation:
            continue  # someone else took that technician first; look again


def set_booking_status(visit_id: int, status: str, reason: str) -> None:
    """Hold, confirm or cancel the active booking. Does nothing when there is none."""
    rows(f"UPDATE bookings SET status = %s, reason = %s, updated_at = now() WHERE visit_id = %s AND {ACTIVE}",
         status, reason, visit_id)


# --- calls, customers, queue ---

def save_response(call_id: str, visit_id: int, attempt: int, kind: str, raw: str | None, meaning: str) -> None:
    rows("""INSERT INTO call_responses (call_id, visit_id, attempt, kind, raw, meaning)
            VALUES (%s, %s, %s, %s, %s, %s)""", call_id, visit_id, attempt, kind, raw, meaning)


def save_details(visit_id: int, details: dict) -> None:
    rows("""UPDATE visits SET appliance = coalesce(%s, appliance), problem = coalesce(%s, problem),
            landmark = coalesce(%s, landmark) WHERE id = %s""",
         details.get("appliance"), details.get("problem"), details.get("landmark"), visit_id)


def set_do_not_call(customer_id: int) -> None:
    rows("UPDATE customers SET do_not_call = true WHERE id = %s", customer_id)


def set_call_status(visit_id: int, status: str) -> None:
    rows("UPDATE visits SET call_status = %s WHERE id = %s", status, visit_id)


def set_waiting_status(visit_id: int, status: str) -> None:
    rows("UPDATE waiting_list SET status = %s WHERE visit_id = %s", status, visit_id)


def add_to_human_queue(call_id: str, visit_id: int, priority: str, reason: str) -> None:
    rows("""INSERT INTO human_queue (call_id, visit_id, priority, reason) VALUES (%s, %s, %s, %s)
            ON CONFLICT (call_id) DO NOTHING""", call_id, visit_id, priority, reason)


def resolve_queue_item(call_id: str, resolution: str) -> None:
    rows("UPDATE human_queue SET status = 'resolved', resolution = %s WHERE call_id = %s", resolution, call_id)


def human_queue(status: str = "open") -> list[dict]:
    """Urgent first, then oldest first."""
    return rows("""SELECT q.*, c.name, c.do_not_call, b.slot_id FROM human_queue q
                   JOIN visits v ON v.id = q.visit_id JOIN customers c ON c.id = v.customer_id
                   LEFT JOIN bookings b ON b.visit_id = v.id AND b.status IN ('held', 'confirmed')
                   WHERE q.status = %s ORDER BY (q.priority = 'urgent') DESC, q.created_at""", status)
