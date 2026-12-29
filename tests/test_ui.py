"""Clicks through the real screen with Streamlit's own test tool."""
from streamlit.testing.v1 import AppTest

from app import pg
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
