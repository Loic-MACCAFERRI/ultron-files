"""Point and ask (Windows): hold Ctrl + Fn, move the mouse over something and ask
about it out loud, or let go and type. The answer appears in a pill at the top of the screen.

Most keyboards never tell Windows about Fn, so Ctrl + Fn arrives as Ctrl on its own.
That is what this waits for: Ctrl held with no other key or click, and the mouse moving.
Shortcuts (Ctrl+C, Ctrl+click, AltGr) press something else, which cancels it.

The picture is taken when the pill appears, kept in memory only, and leaves this
module only together with a spoken question.
"""

from __future__ import annotations

import base64
import ctypes
import io
import logging
import math
import threading
import time
from collections.abc import Callable

log = logging.getLogger("ultron.desktop")

HOLD_S = 0.45  # Ctrl alone for this long...
MOVE = 60  # ...and the mouse moved this far (at 100 % scale)
AFTER_S = 4.0  # after a circle you may let go first and ask aloud within this time
TYPE_S = 15.0  # ...or start typing within this time
IDLE_S = 60.0  # a question left half typed goes away
VIEW = (1000, 640)  # the least that is shown around what you point at
CTRL, ESC = 0x11, 0x1B
# Mouse buttons and every key, except Ctrl itself (0x11, 0xA2, 0xA3) and 0xFF, which
# is how some keyboards do report Fn.
_OTHER = [k for k in range(1, 0xFF) if k not in (3, CTRL, 0xA2, 0xA3)]

Point = tuple[int, int]
Box = tuple[int, int, int, int]


def _down(key: int) -> bool:
    return bool(ctypes.windll.user32.GetAsyncKeyState(key) & 0x8000)


def _mouse() -> Point:
    from ctypes import wintypes

    p = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def length(path: list[Point]) -> float:
    return sum(math.dist(a, b) for a, b in zip(path, path[1:], strict=False))


def circled(path: list[Point], scale: float = 1.0) -> Box | None:
    """The box the mouse went around, or None when it only moved or hovered."""
    if len(path) < 8:
        return None
    # Only the last loop counts: moving to the thing first isn't part of the circle.
    end = path[-1]
    best = None
    for i in range(len(path) - 7):
        part = path[i:]
        xs, ys = [p[0] for p in part], [p[1] for p in part]
        w, h = max(xs) - min(xs), max(ys) - min(ys)
        if w < 40 * scale or h < 16 * scale:
            break
        closed = math.dist(path[i], end) < 0.4 * math.hypot(w, h)
        if closed and length(part) > 1.6 * (w + h):
            best = (min(xs), min(ys), max(xs), max(ys))
    return best


def view_box(
    at: Point, ring: tuple[int, int, int, int] | None, screen: tuple[int, int, int, int]
) -> tuple[int, int, int, int]:
    """The part of the screen to look at: around the circle or the pointer, on screen."""
    x0, y0, x1, y1 = ring or (*at, *at)
    out = []
    for lo, hi, least, s0, s1 in (
        (x0, x1, VIEW[0], screen[0], screen[2]),
        (y0, y1, VIEW[1], screen[1], screen[3]),
    ):
        size = min(max(hi - lo + 120, least), s1 - s0)
        start = min(max((lo + hi) // 2 - size // 2, s0), s1 - size)
        out.append((start, start + size))
    return out[0][0], out[1][0], out[0][1], out[1][1]


def picture(shot, origin: Point, path: list[Point], scale: float = 1.0) -> str:  # noqa: ANN001
    """The part pointed at, marked in red, as a JPEG data URL."""
    from PIL import ImageDraw

    ox, oy = origin
    pts = [(x - ox, y - oy) for x, y in path]
    ring = circled(pts, scale)
    box = view_box(pts[-1], ring, (0, 0, *shot.size))
    img = shot.crop(box).convert("RGB")
    d = ImageDraw.Draw(img)
    if ring:
        x0, y0, x1, y1 = (v - box[i % 2] for i, v in enumerate(ring))
        d.ellipse((x0, y0, x1, y1), outline=(255, 30, 30), width=4)
    else:
        x, y = pts[-1][0] - box[0], pts[-1][1] - box[1]
        d.ellipse((x - 26, y - 26, x + 26, y + 26), outline=(255, 30, 30), width=4)
    img.thumbnail((1280, 1280))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def grab():
    """(screenshot of every monitor, its top-left corner)."""
    from PIL import ImageGrab

    m = ctypes.windll.user32.GetSystemMetrics
    return ImageGrab.grab(all_screens=True), (m(76), m(77))


def window_title(at: Point) -> str:
    """The title of the window under the mouse: often the page or the product."""
    from ctypes import wintypes

    u32 = ctypes.windll.user32
    u32.WindowFromPoint.argtypes = [wintypes.POINT]
    u32.WindowFromPoint.restype = u32.GetAncestor.restype = wintypes.HWND
    u32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    buf = ctypes.create_unicode_buffer(200)
    u32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    u32.GetWindowTextW(
        u32.GetAncestor(u32.WindowFromPoint(wintypes.POINT(*at)), 2), buf, 200
    )
    return buf.value


class PointAsk:
    """The gesture and what the pill shows. *phase*: "" | listening | thinking | answer."""

    def __init__(
        self,
        enabled: Callable[[], bool],
        on_cancel: Callable[[], None] = lambda: None,
        *,
        down: Callable[[int], bool] = _down,
        mouse: Callable[[], Point] = _mouse,
        shoot: Callable = grab,
        title: Callable[[Point], str] = window_title,
        clock: Callable[[], float] = time.time,
        scale: float = 1.0,
    ):
        self.enabled, self.on_cancel = enabled, on_cancel
        self.down, self.mouse, self.shoot = down, mouse, shoot
        self.title, self.clock, self.scale = title, clock, scale
        self.phase = self.question = self.answer = self._said = ""
        self.until = 0.0  # when the answer goes away
        self.held = False
        self.hearing = False  # mid-question: letting go of Ctrl doesn't cut it off
        self.box = False  # let go after a circle: the pill has a text box
        self._typed = False  # something is in it
        self._deaf = False  # only noise was heard: from now on it's typing only
        self._edited = 0.0
        self.asked = 0  # counts questions, so a late answer to an old one is dropped
        self._since = self._released = self._grace = 0.0
        self._spoiled = False
        self._path: list[Point] = []
        self._shot = None

    # -- the gesture (own thread) --

    def step(self) -> None:
        """Look at the keys and the mouse once."""
        now = self.clock()
        if self.phase and self.down(ESC):
            self.cancel()
        if self.phase == "answer" and now > self.until:
            self.close()
        if not self.down(CTRL):
            if self.held:
                self.held, self._released = False, now
                # A circle is clearly meant for Ultron; without one, letting go ends it.
                ring = circled(self._path, self.scale)
                self._grace = TYPE_S if ring else 0.6
                self.box = bool(ring) and self.phase == "listening"
            self._since, self._spoiled = 0.0, False
            late = (
                now - self._edited > IDLE_S
                if self._typed
                else now - self._released > self._grace
            )
            if self.phase == "listening" and late and not self.hearing:
                self.close()
            return
        if self._spoiled or (self._typed and self.phase == "listening"):
            return  # Ctrl+V and the like in the text box are just editing
        if any(self.down(k) for k in _OTHER) or not self.enabled():
            self._spoiled, self.held = True, False
            if self.phase == "listening" and not self.box:
                self.close()
            return
        at = self.mouse()
        if not self._since:
            self._since = now
            if self.phase != "listening":
                self._path = [at]
        if at != self._path[-1]:
            self._path = [*self._path[-299:], at]
        if (
            not self.held
            and now - self._since >= HOLD_S
            and length(self._path) >= MOVE * self.scale
        ):
            self._shot = self.shoot()  # before the pill is on it
            self.held, self.hearing = True, False
            self.box = self._typed = self._deaf = False
            self.question = self.answer = ""
            self.asked += 1
            self.phase = "listening"

    def run(self) -> None:
        # Without this Windows hands this thread scaled coordinates.
        ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
        while True:
            try:
                self.step()
            except Exception:
                log.warning("Point and ask", exc_info=True)
                time.sleep(1)
            time.sleep(0.015 if self._since else 0.04)

    def start(self) -> None:
        threading.Thread(target=self.run, daemon=True, name="ultron-point").start()

    # -- the question and the answer --

    @property
    def listening(self) -> bool:
        return self.phase == "listening"

    @property
    def wants_voice(self) -> bool:
        """Is a spoken question still expected? Not once you type."""
        if self.phase != "listening" or self._typed or self._deaf:
            return False
        return self.held or self.hearing or self.clock() - self._released < AFTER_S

    def typing(self, text: str) -> None:
        """The text box changed."""
        self._typed, self._edited = bool(text.strip()), self.clock()
        if self._typed:
            self.hearing = False

    def heard(self) -> int:
        """The question is complete: show that it is being worked on."""
        self.phase, self.hearing = "thinking", False
        return self.asked

    def unheard(self, turn: int) -> None:
        """It was only noise: back to the text box if there is one, else close."""
        if turn != self.asked or self.phase != "thinking":
            return
        if self.box:
            self.phase, self._deaf, self._released = "listening", True, self.clock()
        else:
            self.close()

    def ask(self, question: str) -> dict | None:
        """What to send with the question, or None when it was cancelled meanwhile."""
        shot, path = self._shot, list(self._path)
        if not shot or not path or self.phase != "thinking":
            return None
        self.question = self._said = question
        self._shot = None
        return {
            "image": picture(*shot, path, self.scale),
            "question": question,
            "window": self.title(path[-1]),
        }

    def slow(self, turn: int) -> None:
        if turn == self.asked and self.phase == "thinking":
            self.question = "Still looking. This one can take a minute."

    def show(self, answer: str, turn: int) -> bool:
        if turn != self.asked or self.phase != "thinking":
            return False  # closed, or a newer question is on screen
        self.question = self._said
        self.answer, self.phase = answer, "answer"
        self.keep(max(8.0, len(answer) / 14))  # time to read it
        return True

    def keep(self, seconds: float) -> None:
        self.until = max(self.until, self.clock() + seconds)

    def cancel(self) -> None:
        """Esc or the pill's button: drop the question, or stop reading the answer."""
        self.close()
        self.on_cancel()

    def close(self) -> None:
        self.phase = self.question = self.answer = ""
        self._shot, self.hearing = None, False
        self.box = self._typed = self._deaf = False
        self.until = 0.0
