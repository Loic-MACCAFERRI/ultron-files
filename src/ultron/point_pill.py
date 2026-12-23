"""The point-and-ask pill: Ultron's orb, the question and the answer, drawn like
pilot_pill (3x and scaled down; everything outside it is the see-through KEY)."""

from __future__ import annotations

import functools
import math

import numpy as np
from PIL import Image, ImageColor, ImageDraw

from ultron.pilot_pill import KEY, SS, _font, _mix

W = 560  # logical width; the height follows the answer
H = 52
LINES = 6
RED = "#ff2a1f"  # the orb's own colour and the first theme
TEXT, TEXT_FAMILY = "segoeui.ttf", "Segoe UI"
BUTTON = (W - 82, 13, W - 14, 39)  # Cancel / Close, logical
FIELD = (54, 10, W - 92, 42)  # the text box, logical
FIELD_BG = (34, 28, 34)


def on_button(x: float, y: float, scale: float) -> bool:
    """Is this point of the pill (real pixels) on its button?"""
    x0, y0, x1, y1 = (v * scale for v in BUTTON)
    return x0 <= x <= x1 and y0 <= y <= y1


def _hue(accent: str) -> float:
    """YIQ hue angle, as hueAngle in the HUD's neuralOrb.ts."""
    r, g, b = ImageColor.getrgb(accent)[:3]
    return math.atan2(
        0.211 * r - 0.523 * g + 0.312 * b, 0.596 * r - 0.274 * g - 0.322 * b
    )


@functools.cache
def _turn(accent: str) -> np.ndarray | None:
    """The colour matrix that turns the red orb to the theme, or None for red."""
    a = _hue(accent) - _hue(RED)
    if abs(math.atan2(math.sin(a), math.cos(a))) < 0.05:
        return None
    to_yiq = np.array(
        [[0.299, 0.587, 0.114], [0.596, -0.274, -0.322], [0.211, -0.523, 0.312]]
    )
    to_rgb = np.array([[1, 0.956, 0.621], [1, -0.272, -0.647], [1, -1.106, 1.703]])
    c, s = math.cos(a), math.sin(a)
    return to_rgb @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]]) @ to_yiq


def tint(orb: Image.Image, accent: str) -> Image.Image:
    """Ultron's red orb in the theme's colour, like the big one in the HUD."""
    m = _turn(accent)
    if m is None:
        return orb
    px = np.asarray(orb.convert("RGBA")).astype(np.float32)
    px[..., :3] = np.clip(px[..., :3] @ m.T, 0, 255)
    return Image.fromarray(px.astype(np.uint8), "RGBA")


def wrap(text: str, font, width: float, most: int = LINES) -> list[str]:  # noqa: ANN001
    lines, line = [], ""
    for word in text.split():
        while font.getlength(word) > width:  # a long link: cut it
            n = next(
                i for i in range(len(word), 0, -1) if font.getlength(word[:i]) <= width
            )
            lines.append((line + " " + word[:n]).strip() if not line else line)
            if line:
                line = ""
                continue
            word = word[n:]
        if line and font.getlength(f"{line} {word}") > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        lines.append(line)
    if len(lines) > most:
        last = lines[most - 1]
        while last and font.getlength(last + "…") > width:
            last = last[:-1]
        lines = [*lines[: most - 1], last.rstrip() + "…"]
    return lines


def render(
    phase: str,
    question: str,
    answer: str,
    tick: int,
    scale: float,
    orb=None,  # noqa: ANN001
    hover: bool = False,
    accent: str = RED,
    box: bool = False,
) -> Image.Image:
    """One frame; *orb* is an RGBA picture of Ultron's orb."""
    u = SS * scale
    acc = ImageColor.getrgb(accent)[:3]
    small, body = _font(TEXT, round(13 * u)), _font(TEXT, round(16 * u))
    left, right = 58 * u, (W - BUTTON[0] + 12) * u
    width = W * u - left - right
    if phase == "answer":
        head = wrap(question, small, width, 1)
        lines = wrap(answer, body, width)
    else:
        head = []
        dots = "." * (tick // 5 % 4)
        lines = wrap(
            (question or "One moment")
            if phase == "thinking"
            else ""
            if box
            else question or f"Ask about this{dots}",
            body,
            width,
            2,
        )
    line_h, head_h = 22 * u, 20 * u
    text_h = len(head) * head_h + len(lines) * line_h
    w, h = round(W * u), round(max(H * u, text_h + 24 * u))
    radius = round(H * u / 2)

    img = Image.new("RGB", (w, h), KEY)
    grad = Image.new("RGB", (1, h))
    for y in range(h):
        grad.putpixel((0, y), _mix((24, 20, 24), (10, 8, 11), y / h))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    img.paste(grad.resize((w, h)), (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(
        (u * 0.5, u * 0.5, w - u * 1.5, h - u * 1.5),
        radius,
        outline=_mix((40, 36, 42), acc, 0.45 if phase == "answer" else 0.85),
        width=round(u * 1.2),
    )
    if orb is not None:
        size = round(44 * u)
        o = tint(orb, accent).resize((size, size), Image.LANCZOS)
        img.paste(o, (round(7 * u), round(H * u / 2 - size / 2)), o)

    # dark letters on a light theme's lit button (gold, cyan), white on the others
    light = 0.299 * acc[0] + 0.587 * acc[1] + 0.114 * acc[2] > 130
    on_acc = (16, 10, 14) if light else (255, 255, 255)
    if box:  # the window puts a real text field on top of this
        d.rounded_rectangle(
            tuple(v * u for v in FIELD),
            8 * u,
            fill=FIELD_BG,
            outline=_mix((40, 36, 42), acc, 0.5),
            width=round(u),
        )
    btn = tuple(v * u for v in BUTTON)
    d.rounded_rectangle(
        btn,
        (btn[3] - btn[1]) / 2,
        fill=_mix((30, 25, 30), acc, 0.8 if hover else 0.12),
        outline=_mix((40, 36, 42), acc, 1.0 if hover else 0.6),
        width=round(u),
    )
    d.text(
        ((btn[0] + btn[2]) / 2, (btn[1] + btn[3]) / 2),
        "Close" if phase == "answer" else "Cancel",
        font=small,
        fill=on_acc if hover else (226, 214, 220),
        anchor="mm",
    )

    y = (h - text_h) / 2
    for ln in head:
        d.text(
            (left, y + head_h / 2), ln, font=small, fill=(168, 158, 166), anchor="lm"
        )
        y += head_h
    for ln in lines:
        d.text((left, y + line_h / 2), ln, font=body, fill=(243, 240, 242), anchor="lm")
        y += line_h

    if phase == "thinking":  # a light runs along the bottom edge
        span, yy = w * 0.22, h - 3.2 * u
        head_x = (tick * 0.045 % 1.3 - 0.15) * w
        for i in range(24):
            t = i / 23
            x0 = head_x - span * (1 - t)
            if radius < x0 < w - radius:
                d.rectangle(
                    (x0, yy, x0 + span / 23 + 1, yy + 1.4 * u),
                    fill=_mix((10, 8, 11), acc, t**2),
                )
    return img.resize((round(W * scale), round(h / SS)), Image.LANCZOS)
