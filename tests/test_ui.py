"""Clicks through the real screen with Streamlit's own test tool."""
from streamlit.testing.v1 import AppTest

from app import pg, seed
from app.config import ROOT
from scripts.cases import play


def click(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception, app.exception


def test_call_then_human_resolves_it(day):
    app = AppTest.from_file(str(ROOT / "ui.py"), default_timeout=20).run()
    assert not app.exception, app.exception
    click(app, "Start call")
    click(app, "**1** Confirm")
    app.text_input[0].input("There is a burning smell")
    click(app, "Say it")
    assert pg.human_queue()[0]["priority"] == "urgent"
    next(c for c in app.segmented_control if c.label == "Decision").set_value("confirm")
    click(app, "Resolve and resume")
    assert pg.human_queue() == []
    assert pg.get_booking(1)["status"] == "confirmed"


def test_offer_opens_the_new_call(day):
    """The waiting list button must show the new call at once, not the call before it."""
    for visit_id in range(1, 11):
        play(visit_id, ["2"])
    app = AppTest.from_file(str(ROOT / "ui.py"), default_timeout=20).run()
    click(app, "Offer a free slot to the next waiting customer")
    assert app.session_state["tabs"] == "Call simulator"
    click(app, "**1** Accept")
    assert pg.get_booking(11)["status"] == "confirmed"


def test_customer_text_cannot_add_html(day):
    call = play(1, ["1", "Smoke <img src=x onerror=alert(1)>"])
    app = AppTest.from_file(str(ROOT / "ui.py"), default_timeout=20)
    app.session_state["call_id"] = call
    app.run()
    assert not app.exception, app.exception
    shown = " ".join(h.proto.body for h in app.get("html"))
    assert "&lt;img" in shown and "<img" not in shown


def test_password_protects_everything(day, monkeypatch):
    monkeypatch.setenv("APP_PASSWORD", "मेरा-secret")
    app = AppTest.from_file(str(ROOT / "ui.py"), default_timeout=20).run()
    assert [b.label for b in app.button] == ["Open the demo"]
    app.text_input[0].input("wrong")
    click(app, "Open the demo")
    assert app.error and [b.label for b in app.button] == ["Open the demo"]
    app.text_input[0].input("मेरा-secret")
    click(app, "Open the demo")
    assert "Start call" in [b.label for b in app.button]


def test_new_or_old_database_offers_to_load_data(day):
    pg.rows("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    assert not seed.is_ready()
    app = AppTest.from_file(str(ROOT / "ui.py"), default_timeout=20).run()
    click(app, "Load demo data")
    assert seed.is_ready() and "Start call" in [b.label for b in app.button]
    pg.rows("UPDATE visits SET visit_date = visit_date - 1")
    assert not seed.is_ready()


def test_start_again_forgets_the_old_call(day):
    app = AppTest.from_file(str(ROOT / "ui.py"), default_timeout=20).run()
    click(app, "Start call")
    click(app, "Delete and load fresh data")
    assert "call_id" not in app.session_state
    assert pg.get_visit(1)["call_status"] == "pending"
