"""One screen, three tabs. The UI only calls runner, scheduler, pg and mongo; no business rule lives here.

The look is in assets/style.css. Everything shown through st.html is escaped first, because customers type it.
"""
import base64
import hmac
import json
import re
import time
from functools import lru_cache
from html import escape

import streamlit as st

from app import mongo, pg, runner, scheduler, seed
from app.config import ROOT, SLOTS, flag, setting, tomorrow

SIMULATOR, BOARD, QUEUE = "Call simulator", "Schedule board", "Human queue"
KEYS = {"1": "Confirm", "2": "Cancel", "3": "Reschedule", "7": "Wrong key"}
WAITING_KEYS = KEYS | {"1": "Accept", "2": "Decline"}
DECISIONS = {"confirm": "Confirm", "cancel": "Cancel", "keep_held": "Keep held"}


@lru_cache
def style() -> str:
    image = base64.b64encode((ROOT / "assets/hero.jpg").read_bytes()).decode()
    return (ROOT / "assets/style.css").read_text().replace("HERO_IMAGE", f"data:image/jpeg;base64,{image}")


def title(text: str, side: str = "") -> None:
    st.html(f'<div class="title">{escape(text)}<span>{escape(side)}</span></div>')


def plain(text: str) -> str:
    """Switch off Markdown in text that goes into a button label."""
    return re.sub(r"([\\`*_{}\[\]()#+\-!|<>~$:])", r"\\\1", text)


# --- before the main screen ---

def ask_password() -> None:
    """Shown on a hosted copy, where APP_PASSWORD is set."""
    with st.container(key="panel_gate"):
        title("Repair visit agent")
        with st.form("sign_in", border=False):
            typed = st.text_input("Password", type="password")
            if st.form_submit_button("Open the demo", type="primary"):
                if hmac.compare_digest(typed.encode(), setting("APP_PASSWORD").encode()):
                    st.session_state.signed_in = True
                    st.rerun()
                time.sleep(1)  # slows down guessing
                st.error("That password is not right.")


def load_fresh_day() -> None:
    with st.spinner("Loading fresh demo data..."):
        seed.reset()
    for name in ("call_id", "case_id"):
        st.session_state.pop(name, None)
    st.rerun()


def ask_to_load_data() -> None:
    with st.container(key="panel_gate"):
        title(f"No visits are loaded for {tomorrow():%A}, {tomorrow().day} {tomorrow():%B}")
        st.write("The demo needs 10 booked visits and 4 waiting customers for tomorrow. This replaces any older demo data.")
        if st.button("Load demo data", type="primary"):
            load_fresh_day()


# --- header ---

def show_header(bookings: list[dict], open_cases: int) -> None:
    count = {status: sum(b["status"] == status for b in bookings) for status in ("confirmed", "held")}
    places = len(SLOTS) * len(pg.rows("SELECT id FROM technicians"))
    count["free"] = places - len(bookings)
    day = tomorrow()
    bar = "".join(f'<i class="{status}"></i>' * n for status, n in count.items())
    legend = "".join(f'<span class="{status}"><i></i>{n} {status}</span>' for status, n in count.items())
    # The number of open cases is drawn with CSS: a changing tab label would send the user back to the first tab.
    badge = f""".st-key-tabbar [role="tab"]:nth-of-type(3)::after {{ content: "{open_cases}"; margin-left: 8px;
                background: #D3BCF3; color: #14180C; border-radius: 6px; padding: 1px 6px; font-size: 12px; font-weight: 600; }}"""
    st.html(f"<style>{style()}{badge if open_cases else ''}</style>")
    st.html(f"""<div class="hero"><div><h1>Tomorrow’s repair visits</h1><p>{day:%A}, {day.day} {day:%B}</p></div>
                <div class="load"><div class="bar">{bar}</div><div class="legend">{legend}</div></div></div>""")


# --- call simulator ---

def send(action, *args):
    with st.spinner("Agent is thinking..."):
        action(st.session_state.call_id, *args)
    st.rerun()


def show_customers(on_call_with: str | None) -> None:
    pending = [v for v in scheduler.calls_left() if v["call_status"] == "pending"]
    if pending:
        visit = st.selectbox("Customer to call", pending, format_func=lambda v: f"{v['name']} ({v['slot_id']})")
        if st.button("Start call", type="primary", width="stretch", disabled=bool(on_call_with)):
            st.session_state.call_id = runner.start_call(visit["id"])
            st.rerun()
        if on_call_with:
            st.caption(f"Finish the call with {on_call_with} first.")
    else:
        st.write("All booked customers have been called. Next: the waiting list, on the Schedule board.")
    title("Booked customers")
    lines = []
    for v in pg.booked_visits():
        note = {"pending": "to call", "in_call": "on the phone", "human": "with a human"}.get(v["call_status"])
        note = note or (v["status"] if v["status"] == "cancelled" else f"{v['status']} {v['slot_id']}")
        look = "now" if v["call_status"] == "in_call" else v["status"]
        lines.append(f'<div class="{look}"><i></i><span>{escape(v["name"])}</span><small>{note}</small></div>')
    st.html(f'<div class="calls">{"".join(lines)}</div>')


def show_call(call_id: str, state: dict, waiting_for: str | None) -> None:
    title(state["customer_name"], f"{state['details']['appliance']}, {state['agreed_slot'] or state['call_slot']}")
    with st.container(height=384, border=False, key="talk", autoscroll=True):
        turns = "".join(f'<div class="{t["speaker"]}"><b>{t["speaker"].title()}</b><span>{escape(t["text"])}</span></div>'
                        for t in state["transcript"])
        st.html(f'<div class="talk">{turns}</div>')
    if waiting_for == "customer":
        show_call_controls(WAITING_KEYS if state["is_waiting"] else KEYS)
    elif waiting_for == "human":
        st.html(f'<div class="state human"><b>Waiting for a human</b>{escape(state["handoff"]["reason"])}</div>')
    else:
        booking = pg.get_booking(state["visit_id"])
        outcome = f"The visit is {booking['status']}, {booking['slot_id']}." if booking else "No visit was booked."
        st.html(f'<div class="state"><b>Call finished</b>{outcome}</div>')


def show_call_controls(names: dict) -> None:
    with st.container(key="keys"):
        for column, (key, name) in zip(st.columns(5, gap="small"), [*names.items(), (None, "No answer")]):
            if key and column.button(f"**{key}** {name}", key=f"key_{key}", width="stretch"):
                send(runner.press, key)
            if not key and column.button(name, key="no_answer", width="stretch"):
                send(runner.no_answer)
    with st.form("speech", clear_on_submit=True, border=False):
        box, button = st.columns([5, 1], vertical_alignment="bottom")
        text = box.text_input("Customer says (English, Hindi or Hinglish)")
        if button.form_submit_button("Say it", type="primary", width="stretch") and text.strip():
            send(runner.speak, text.strip())


def show_reading(call_id: str, state: dict) -> None:
    title("Graph path")
    st.html(f'<div class="path">{"".join(f"<div>{escape(node)}</div>" for node in state["path"])}</div>')
    title("Last extraction")
    last = mongo.db().extractions.find_one({"call_id": call_id}, sort=[("at", -1)])
    if not last:
        st.html('<div class="quiet">No sentence yet. Key presses do not need the model.</div>')
        return
    found = {"text": last["text"], **last["after_rules"]} | ({"error": last["error"]} if last["error"] else {})
    text = escape(json.dumps(found, indent=2, ensure_ascii=False), quote=False)
    st.html('<pre class="json">' + re.sub(r'^(\s*)("\w+"):', r"\1<i>\2</i>:", text, flags=re.M) + "</pre>")


def show_simulator() -> None:
    call_id = st.session_state.get("call_id")
    state = runner.get_state(call_id) if call_id else {}
    waiting_for = runner.waiting_for(call_id) if state else None
    with st.container(key="desk"):
        left, middle, right = st.columns([272, 620, 330])
        with left.container(key="panel_customers", height="stretch"):
            show_customers(state["customer_name"] if waiting_for == "customer" else None)
        with middle.container(key="panel_call", height="stretch"):
            if state:
                show_call(call_id, state, waiting_for)
            else:
                title("No call yet")
                st.html('<div class="quiet">Choose a customer and start the call. The conversation appears here.</div>')
        with right.container(key="panel_reading", height="stretch"):
            if state:
                show_reading(call_id, state)
            else:
                title("What the agent does")
                st.html('<div class="quiet">The path through the graph and the extracted JSON appear here.</div>')


# --- schedule board ---

def offer_next() -> None:
    """Runs before the page is drawn again, so the simulator tab opens with the new call."""
    call = scheduler.call_next()
    if call:
        st.session_state.call_id = call
        st.session_state.tabs = SIMULATOR
    else:
        st.session_state.board_note = "No free slot, or nobody left on the waiting list."


def show_board(bookings: list[dict]) -> None:
    cells = {(b["technician_id"], b["slot_id"]): b for b in bookings}
    html = '<span class="h"></span>' + "".join(f'<span class="h">{slot}</span>' for slot in SLOTS)
    for technician in pg.rows("SELECT * FROM technicians ORDER BY id"):
        html += f'<div class="who">{escape(technician["name"])}</div>'
        for slot in SLOTS:
            b = cells.get((technician["id"], slot))
            name = f'<b><span class="slot">{slot}</span>{escape(b["customer"]) if b else "Free"}</b>'
            why = f'<small>{b["status"].title()}. {escape(b["reason"])}</small>' if b else ""
            html += f'<div class="cell {b["status"] if b else "free"}">{name}{why}</div>'
    with st.container(key="panel_board"):
        st.html(f'<div class="matrix">{html}</div>')
        st.caption("Only confirmed visits are dispatched. Held slots are kept until a human settles them.")

    left, right = st.columns([330, 930])
    with left.container(key="panel_waiting", height="stretch"):
        show_waiting_list()
    with right.container(key="panel_dispatch", height="stretch"):
        title("Dispatch list for tomorrow")
        visits = pg.dispatch_list()
        if visits:
            head = "".join(f"<th>{column.title()}</th>" for column in visits[0])
            body = "".join("<tr>" + "".join(f"<td>{escape(str(x or 'Not given'))}</td>" for x in v.values()) + "</tr>"
                           for v in visits)
            st.html(f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
        else:
            st.html('<div class="quiet">No visit is confirmed yet.</div>')
    show_start_again()


def show_start_again() -> None:
    with st.popover("Start again with fresh data"):
        st.write("This deletes every call, booking and human case, for everyone using this demo.")
        if st.button("Delete and load fresh data", type="primary"):
            load_fresh_day()


def show_waiting_list() -> None:
    title("Waiting list")
    people = pg.rows("""SELECT w.priority, c.name, w.preferred_slot, w.status FROM waiting_list w
                        JOIN visits v ON v.id = w.visit_id JOIN customers c ON c.id = v.customer_id ORDER BY w.priority""")
    st.html('<div class="wait">' + "".join(
        f"""<div class="{p['status']}"><b>{p['priority']}</b><span><strong>{escape(p['name'])}</strong>
            <small>Wants {p['preferred_slot']}</small></span><em>{p['status'].replace('_', ' ')}</em></div>"""
        for p in people) + "</div>")
    left = len(scheduler.calls_left())
    if left:
        st.caption(f"Booked calls left: {left}. The waiting list starts after them.")
    else:
        st.button("Offer a free slot to the next waiting customer", type="primary", width="stretch", on_click=offer_next)
    if note := st.session_state.pop("board_note", None):
        st.info(note)


# --- human queue ---

def show_queue(cases: list[dict], bookings: list[dict]) -> None:
    if not cases:
        with st.container(key="panel_empty"):
            title("No open cases")
            st.html('<div class="quiet">Unclear and urgent calls will appear here.</div>')
        return
    chosen = next((c for c in cases if c["id"] == st.session_state.get("case_id")), cases[0])
    left, right = st.columns([360, 900])
    with left.container(key="panel_cases"):
        title("Open cases")
        with st.container(key="cases"):
            for case in cases:
                tag = ":red-badge[Urgent]" if case["priority"] == "urgent" else ":gray-badge[Normal]"
                if st.button(f"**{plain(case['name'])}** {tag}  \n{plain(case['reason'])}", key=f"case_{case['id']}",
                             type="primary" if case is chosen else "secondary", width="stretch"):
                    st.session_state.case_id = case["id"]
                    st.rerun()
    with right.container(key="panel_case"):
        show_case(chosen, next((b for b in bookings if b["visit_id"] == chosen["visit_id"]), None))


def show_case(case: dict, booking: dict | None) -> None:
    facts = {"Appliance": pg.get_visit(case["visit_id"])["appliance"], "Slot": case["slot_id"] or "none",
             "Technician": booking["technician"] if booking else "none"}
    warning = '<p class="dnc">Do not call this customer. Use another channel.</p>' if case["do_not_call"] else ""
    st.html(f"""<div class="case"><span class="tag {case['priority']}">{case['priority'].title()}</span>
                <h2>{escape(case['name'])}</h2>
                <div class="facts">{''.join(f'<span>{k} <b>{escape(v)}</b></span>' for k, v in facts.items())}</div>
                <p class="why">{escape(case['reason'])}</p>{warning}</div>""")
    slots = [case["slot_id"]] if case["slot_id"] else []
    slots += [s for s in pg.free_slots() if s not in slots]
    with st.container(width=520):
        one, two = st.columns([3, 2])
        action = one.segmented_control("Decision", list(DECISIONS), format_func=DECISIONS.get, key=f"act_{case['id']}")
        slot = two.selectbox("Slot, if confirming", slots, key=f"slot_{case['id']}")
        note = st.text_input("Note", key=f"note_{case['id']}")
        if st.button("Resolve and resume", type="primary", key=f"go_{case['id']}"):
            if not action:
                st.error("Choose a decision first.")
            elif action == "confirm" and not slot:
                st.error("No slot is free, so this visit cannot be confirmed.")
            elif runner.resolve(case["call_id"], action, slot, note):
                st.rerun()
            else:
                st.error("That slot was just taken. Pick another one.")


st.set_page_config(page_title="Repair visit agent", layout="wide")
if setting("APP_PASSWORD") and not st.session_state.get("signed_in"):
    st.html(f"<style>{style()}</style>")
    ask_password()
    st.stop()
if not seed.is_ready():
    st.html(f"<style>{style()}</style>")
    ask_to_load_data()
    st.stop()
all_bookings, open_cases = pg.board(), pg.human_queue()
show_header(all_bookings, len(open_cases))
with st.container(key="tabbar"):
    simulator, board, queue = st.tabs([SIMULATOR, BOARD, QUEUE], key="tabs", on_change="rerun")
    with simulator:
        if setting("LLM_PROVIDER", "groq") == "fake":
            st.warning("Offline fake model: keyword matching only. Set LLM_PROVIDER=groq in .env for the real model.")
        if flag("FAULT_LLM_TIMEOUT"):
            st.error("Fault injection is on: every model call will time out.")
        show_simulator()
    with board:
        show_board(all_bookings)
    with queue:
        show_queue(open_cases, all_bookings)
