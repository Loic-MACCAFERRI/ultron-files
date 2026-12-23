"""Hold Ctrl + Fn, point at something and ask: the gesture, the picture, the answer."""

from __future__ import annotations

import base64
import io
import math

import pytest
from PIL import Image

from ultron import point_ask, point_pill
from ultron.pilot_pill import KEY
from ultron.server import point_answer, ultron_brain, vision_mode

CTRL, ALT, C, CLICK, FN = 0x11, 0x12, 0x43, 0x01, 0xFF


class Desk:
    """A pretend keyboard, mouse, screen and clock."""

    def __init__(self, enabled=True):
        self.keys, self.at, self.now, self.shots = set(), (500, 500), 100.0, 0
        self.p = point_ask.PointAsk(
            lambda: enabled,
            down=lambda k: k in self.keys,
            mouse=lambda: self.at,
            shoot=self.shoot,
            title=lambda at: "Shop",
            clock=lambda: self.now,
        )

    def shoot(self):
        self.shots += 1
        return Image.new("RGB", (1920, 1080), "white"), (0, 0)

    def run(self, secs, path=None):
        n = max(1, round(secs / 0.02))
        for i in range(n):
            if path:
                self.at = path(i / n)
            self.now += 0.02
            self.p.step()


def loop(t):
    return (
        round(600 + 90 * math.cos(t * 6.6)),
        round(400 + 60 * math.sin(t * 6.6)),
    )


def line(t):
    return round(500 + 300 * t), 500


@pytest.mark.parametrize("keys", [{CTRL}, {CTRL, 0xA2}, {CTRL, 0xA2, FN}])
def test_ctrl_with_or_without_a_visible_fn_starts_it(keys):
    d = Desk()
    d.keys = set(keys)
    d.run(0.8, line)
    assert d.p.listening and d.shots == 1


@pytest.mark.parametrize("other", [ALT, C, CLICK])
def test_shortcuts_and_ctrl_click_never_start_it(other):
    d = Desk()
    d.keys = {CTRL}
    d.run(0.2, line)
    d.keys = {CTRL, other}
    d.run(0.1)
    d.keys = {CTRL}  # still holding Ctrl afterwards
    d.run(2, line)
    assert not d.p.phase and not d.shots


def test_holding_still_or_switched_off_does_nothing():
    d = Desk()
    d.keys = {CTRL}
    d.run(3)
    assert not d.p.phase
    d = Desk(enabled=False)
    d.keys = {CTRL}
    d.run(2, line)
    assert not d.p.phase


def test_after_a_circle_you_can_let_go_and_then_ask():
    d = Desk()
    d.keys = {CTRL}
    d.run(1.2, loop)
    d.keys = set()
    d.run(3)
    assert d.p.listening and d.p.wants_voice and d.p.box
    d.run(1.5)
    assert d.p.listening and not d.p.wants_voice  # now only the text box is left
    d.run(11)
    assert not d.p.phase and d.p._shot is None  # nothing asked: the picture is gone


def test_a_typed_question_isnt_cut_off_by_time_shortcuts_or_noise():
    d = Desk()
    d.keys = {CTRL}
    d.run(1.2, loop)
    d.keys = set()
    d.run(0.1)
    d.p.hearing = True
    d.p.typing("is this")
    assert not d.p.wants_voice
    d.run(30)
    d.keys = {CTRL, 0x56}  # Ctrl+V
    d.run(0.3)
    d.keys = {CTRL}
    d.run(1, line)
    assert d.p.listening and d.shots == 1
    d.keys = set()
    d.run(31)
    assert not d.p.phase  # left half typed for a minute


def test_noise_leaves_the_text_box_open():
    d = Desk()
    d.keys = {CTRL}
    d.run(1.2, loop)
    d.keys = set()
    d.run(0.1)
    d.p.unheard(d.p.heard())
    assert d.p.listening and d.p.box and not d.p.wants_voice
    d.p.heard()
    assert d.p.ask("What is this?")["question"] == "What is this?"


def test_without_a_circle_letting_go_ends_it_unless_you_are_speaking():
    d = Desk()
    d.keys = {CTRL}
    d.run(0.8, line)
    d.p.hearing = True
    d.keys = set()
    d.run(3)
    assert d.p.listening
    d.p.hearing = False
    d.run(0.1)
    assert not d.p.phase


def test_question_answer_and_closing():
    d = Desk()
    d.keys = {CTRL}
    d.run(1.2, loop)
    turn = d.p.heard()
    sent = d.p.ask("Is this worth paying?")
    assert sent["window"] == "Shop" and sent["image"].startswith("data:image/jpeg")
    d.keys = set()
    d.run(20)
    assert d.p.phase == "thinking"  # a slow answer is waited for
    d.p.slow(turn)
    assert "Still looking" in d.p.question
    assert d.p.show("No, sir.", turn) and d.p.phase == "answer"
    assert d.p.question == "Is this worth paying?"
    d.run(9)
    assert not d.p.phase


def test_escape_closes_it_and_a_late_answer_is_dropped():
    d = Desk()
    d.keys = {CTRL}
    d.run(1.2, loop)
    turn = d.p.heard()
    d.keys = {point_ask.ESC}
    d.run(0.1)
    assert not d.p.phase and not d.p.show("late", turn)


def test_the_picture_shows_what_was_circled():
    shot = Image.new("RGB", (1920, 1080), "white")
    path = [(100, 900)] + [loop(i / 60) for i in range(61)]
    ring = point_ask.circled(path)
    assert ring and abs(ring[0] - 510) < 6 and abs(ring[2] - 690) < 6
    raw = base64.b64decode(point_ask.picture(shot, (0, 0), path).split(",", 1)[1])
    img = Image.open(io.BytesIO(raw))
    assert img.size == point_ask.VIEW
    assert point_ask.circled([line(i / 60) for i in range(61)]) is None


def test_the_view_stays_on_the_screen():
    screen = (0, 0, 1920, 1080)
    for at in [(0, 0), (1919, 1079), (960, 540)]:
        x0, y0, x1, y1 = point_ask.view_box(at, None, screen)
        assert (x1 - x0, y1 - y0) == point_ask.VIEW
        assert x0 >= 0 and y0 >= 0 and x1 <= 1920 and y1 <= 1080


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_the_pill_grows_with_the_answer_and_never_overflows(scale):
    short = point_pill.render("answer", "What?", "Yes, sir.", 0, scale)
    long = point_pill.render("answer", "What?", "word " * 400 + "x" * 900, 0, scale)
    assert short.width == long.width == round(point_pill.W * scale)
    assert short.height < long.height < 190 * scale
    assert short.getpixel((0, 0)) == KEY
    assert point_pill.render("listening", "", "", 3, scale).height == round(
        point_pill.H * scale
    )


def test_cancel_stops_the_voice_and_drops_the_question():
    stopped = []
    d = Desk()
    d.p.on_cancel = lambda: stopped.append(1)
    d.keys = {CTRL}
    d.run(1.2, loop)
    turn = d.p.heard()
    d.p.cancel()
    assert stopped == [1] and d.p.ask("Is it good?") is None
    d.run(2, loop)  # Ctrl still held: it doesn't come straight back
    assert not d.p.phase and not d.p.show("late", turn)


@pytest.mark.parametrize("scale", [1.0, 1.5])
def test_only_the_button_counts_as_the_button(scale):
    x0, y0, x1, y1 = point_pill.BUTTON
    assert point_pill.on_button((x0 + x1) / 2 * scale, (y0 + y1) / 2 * scale, scale)
    assert not point_pill.on_button(100 * scale, 26 * scale, scale)


@pytest.fixture
def looks(monkeypatch):
    seen = []

    def look(image, q, prompt="", local=True, prefer=""):
        seen.append(prompt)
        return "Sony WH-1000XM4\nEUR 449" if "First line" in prompt else "A headset."

    monkeypatch.setattr(vision_mode, "look", look)
    return seen


def test_what_is_this_is_answered_from_the_picture(looks, monkeypatch):
    monkeypatch.setattr(ultron_brain, "_run_tool", lambda *a: pytest.fail("no tools"))
    assert point_answer.answer("img", "What is this about?", 'My "Shop"\n') == (
        "A headset."
    )
    assert len(looks) == 1 and "What is this about?" in looks[0]


def test_worth_it_is_looked_up_first(looks, monkeypatch):
    ran, asked = [], []
    monkeypatch.setattr(
        ultron_brain, "_run_tool", lambda c, n, a, s: ran.append((n, a)) or "EUR 250"
    )
    monkeypatch.setattr(
        ultron_brain,
        "_chat",
        lambda m, tools: asked.append((m, tools)) or {"content": "No, sir."},
    )
    assert point_answer.answer("img", "Is this worth paying?") == "No, sir."
    assert ran == [("web_search", {"query": "Sony WH-1000XM4 review worth it price"})]
    messages, tools = asked[0]
    assert tools is False and "EUR 250" in messages[-1]["content"]


def test_a_failed_search_still_gets_an_answer(looks, monkeypatch):
    def broken(*a):
        raise RuntimeError("offline")

    monkeypatch.setattr(ultron_brain, "_run_tool", broken)
    assert point_answer.answer("img", "Is this worth paying?") == "A headset."


def test_the_pill_takes_the_theme_colour():
    orb = Image.new("RGBA", (96, 96), (200, 30, 20, 255))
    assert point_pill.tint(orb, point_pill.RED) is orb
    r, g, b, a = point_pill.tint(orb, "#2f9bff").getpixel((40, 40))
    assert b > g > r and a == 255
    red = point_pill.render("thinking", "What?", "", 3, 1.0)
    blue = point_pill.render("thinking", "What?", "", 3, 1.0, None, False, "#2f9bff")
    rim = (280, 0)
    assert red.getpixel(rim)[0] > red.getpixel(rim)[2]
    assert blue.getpixel(rim)[2] > blue.getpixel(rim)[0]


def test_the_window_tells_the_desktop_app_its_theme(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    monkeypatch.setitem(ultron_brain._THEME, "accent", "")
    app = FastAPI()
    app.include_router(ultron_brain.ultron_router)
    c = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 5000))
    assert c.post("/v1/ultron/theme", params={"accent": "red;"}).status_code == 400
    assert c.post("/v1/ultron/theme", params={"accent": "#FFC247"}).status_code == 200
    seen = c.get("/v1/ultron/events", params={"client": "hud"}).json()
    assert seen["accent"] == "#ffc247"


def test_with_only_the_local_model_it_is_named_then_looked_up(monkeypatch):
    prompts, ran = [], []

    def look(image, q, prompt="", local=True, prefer=""):
        prompts.append(prompt)
        return "Bambu Lab P2S\nPrice: $1,499" if local else ""

    def chat(messages, tools):
        assert "1,499" not in messages[-1]["content"]  # the small model makes these up
        return {"content": "Yes, sir."}

    monkeypatch.setattr(vision_mode, "look", look)
    monkeypatch.setattr(ultron_brain, "_chat", chat)
    monkeypatch.setattr(
        ultron_brain, "_run_tool", lambda c, n, a, s: ran.append(a) or ""
    )
    q = "is this 3d printer worth buying compared to other printers"
    assert point_answer.answer("img", q) == "Yes, sir."
    assert "only that name" in prompts[-1]
    assert ran == [{"query": "Bambu Lab P2S vs alternatives review price"}]


def test_made_up_figures_and_rivals_are_caught():
    data = "Bambu Lab P2S costs $549.00, rated 4,5 by 1,200 owners. Rival: X2D, $799"
    assert not point_answer.unbacked(
        "The P2S is $549, the X2D $799 (1200 owners).", data
    )
    assert point_answer.unbacked("Rated 4.8/5, beats the MK4.", data) == [
        "4.8",
        "5",
        "mk4",
    ]
    text = "Yes, it scores 4.8. It costs $549, less than the X2D. The MK4 is slower."
    assert point_answer.only_backed(text, data) == (
        "Yes. It costs $549, less than the X2D."
    )
    assert "check the price" in point_answer.only_backed("No, it's $9.", data)
