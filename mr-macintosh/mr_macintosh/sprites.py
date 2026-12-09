"""1-bit sprite processing and frame rendering.

Everything visual is drawn here with Pillow, so the macOS layer only has to
put finished images on screen. All scaling uses nearest-neighbour so the
pixels stay crisp, and every frame is reduced to pure black, pure white, and
transparent.
"""

from __future__ import annotations

import math
import textwrap
from functools import lru_cache
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).parent / "assets"
SPRITE_PATH = ASSETS / "sprite.png"

BLACK = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)
CLEAR = (0, 0, 0, 0)

# Landmarks on the original 119x277 sprite.
HAT_BOTTOM = 31          # last row of the hat brim
HAT_X = (12, 86)         # horizontal span of the hat
HAND_TOP, HAND_PIVOT = 34, 64   # raised hand rows; waving bends above the pivot
HAND_X = 84              # hand and forearm sit right of this column
UPPER_BODY = 150         # rows shown when he peeks or perches
TOP_PAD = 8              # headroom so the hat can lift


# --------------------------------------------------------------------------
# Base sprite
# --------------------------------------------------------------------------

def to_one_bit(img: Image.Image) -> Image.Image:
    """Force an RGBA image to black / white / transparent."""
    img = img.convert("RGBA")
    out = Image.new("RGBA", img.size, CLEAR)
    src = img.load()
    dst = out.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = src[x, y]
            if a < 128:
                continue
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            dst[x, y] = BLACK if lum < 128 else WHITE
    return out


@lru_cache(maxsize=1)
def base_sprite() -> Image.Image:
    raw = to_one_bit(Image.open(SPRITE_PATH))
    padded = Image.new("RGBA", (raw.width, raw.height + TOP_PAD), CLEAR)
    padded.paste(raw, (0, TOP_PAD))
    return padded


def scale(img: Image.Image, factor: int) -> Image.Image:
    if factor <= 1:
        return img
    return img.resize((img.width * factor, img.height * factor), Image.NEAREST)


# --------------------------------------------------------------------------
# Poses
# --------------------------------------------------------------------------

def pose_wave(amount: int) -> Image.Image:
    """Bend the raised hand sideways. amount is the pixel offset at the fingertips."""
    base = base_sprite()
    out = base.copy()
    top, pivot = HAND_TOP + TOP_PAD - 6, HAND_PIVOT + TOP_PAD
    region_w = base.width - HAND_X
    # Clear the original hand, then redraw each row shifted along a skew.
    clear = Image.new("RGBA", (region_w, pivot - top), CLEAR)
    out.paste(clear, (HAND_X, top))
    for y in range(top, pivot):
        shift = round(amount * (pivot - y) / (pivot - top))
        row = base.crop((HAND_X, y, base.width, y + 1))
        out.alpha_composite(row, (max(0, min(base.width - 1, HAND_X + shift)), y))
    return out


def pose_hat_tip(lift: int) -> Image.Image:
    """Raise the hat by `lift` pixels, revealing the top of his head."""
    base = base_sprite()
    out = base.copy()
    x0, x1 = HAT_X
    hat_bottom = HAT_BOTTOM + TOP_PAD
    hat = base.crop((x0, 0, x1, hat_bottom + 1))
    out.paste(Image.new("RGBA", hat.size, CLEAR), (x0, 0))
    # Fill the gap under the lifted brim with plain head: white with an outline.
    px = base.load()
    row_y = hat_bottom + 6
    opaque = [x for x in range(x0, x1) if px[x, row_y][3] > 0]
    if opaque:
        left, right = min(opaque), max(opaque)
        d = ImageDraw.Draw(out)
        for y in range(hat_bottom - lift + 1, hat_bottom + 3):
            d.line((left, y, right, y), fill=WHITE)
            d.point((left, y), fill=BLACK)
            d.point((right, y), fill=BLACK)
    out.alpha_composite(hat, (x0, -lift))
    return out


def upper_body(img: Image.Image) -> Image.Image:
    return img.crop((0, 0, img.width, UPPER_BODY + TOP_PAD))


# --------------------------------------------------------------------------
# Fonts and text
# --------------------------------------------------------------------------

FONT_CANDIDATES = [
    # Drop a Chicago-style TTF in assets/fonts/ to get the authentic look.
    *sorted((ASSETS / "fonts").glob("*.ttf")),
    Path.home() / "Library/Fonts/ChicagoFLF.ttf",
    Path("/Library/Fonts/ChicagoFLF.ttf"),
    Path("/System/Library/Fonts/Geneva.ttf"),
    Path("/System/Library/Fonts/Monaco.ttf"),
    Path("/System/Library/Fonts/Supplemental/Geneva.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


@lru_cache(maxsize=8)
def font(size: int = 12) -> ImageFont.ImageFont:
    for path in FONT_CANDIDATES:
        if path.exists():
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                continue
    return ImageFont.load_default(size)


def font_name() -> str:
    for path in FONT_CANDIDATES:
        if path.exists():
            return path.stem
    return "Pillow default"


def _draw(img: Image.Image) -> ImageDraw.ImageDraw:
    d = ImageDraw.Draw(img)
    d.fontmode = "1"  # no anti-aliasing: true 1-bit text
    return d


def wrap(text: str, width: int = 30) -> list[str]:
    lines: list[str] = []
    for para in text.splitlines() or [""]:
        lines.extend(textwrap.wrap(para, width) or [""])
    return lines


# --------------------------------------------------------------------------
# Speech bubble
# --------------------------------------------------------------------------

def speech_bubble(text: str, max_chars: int = 30, size: int = 12) -> Image.Image:
    """A System 1 style rounded box with a drop shadow and a tail on the left."""
    f = font(size)
    lines = wrap(text, max_chars)
    line_h = size + 4
    probe = _draw(Image.new("RGBA", (1, 1)))
    text_w = max(int(probe.textlength(line, font=f)) for line in lines)
    pad = 10
    tail = 12
    box_w = text_w + pad * 2
    box_h = line_h * len(lines) + pad * 2 - 4
    img = Image.new("RGBA", (box_w + tail + 3, box_h + 3), CLEAR)
    d = _draw(img)
    # Shadow, box, border.
    d.rounded_rectangle((tail + 3, 3, tail + box_w + 2, box_h + 2), radius=8, fill=BLACK)
    d.rounded_rectangle((tail, 0, tail + box_w - 1, box_h - 1), radius=8, fill=WHITE, outline=BLACK, width=2)
    # Tail pointing at his face.
    ty = min(18, box_h // 2)
    d.polygon([(tail + 1, ty - 6), (0, ty + 2), (tail + 1, ty + 4)], fill=WHITE, outline=BLACK)
    d.line([(tail + 1, ty - 5), (tail + 1, ty + 3)], fill=WHITE, width=2)
    for i, line in enumerate(lines):
        d.text((tail + pad, pad + i * line_h - 2), line, font=f, fill=BLACK)
    return img


# --------------------------------------------------------------------------
# Pop-up animation (peek out from under the menu bar)
# --------------------------------------------------------------------------

def popup_frames(text: str, gesture: str = "wave", scale_factor: int = 1) -> list[tuple[Image.Image, float]]:
    """Frames for one appearance: slide down, gesture with a bubble, slide up.

    Returns (image, seconds) pairs. Every frame has the same size so the
    on-screen window never has to resize.
    """
    bubble = speech_bubble(text)
    body_h = UPPER_BODY + TOP_PAD
    sprite_w = base_sprite().width
    w = sprite_w + bubble.width - 4
    h = max(body_h, bubble.height + 40)

    def canvas(body: Image.Image, shown: int, with_bubble: bool) -> Image.Image:
        frame = Image.new("RGBA", (w, h), CLEAR)
        if shown > 0:
            piece = upper_body(body).crop((0, body_h - shown, sprite_w, body_h))
            frame.alpha_composite(piece, (0, 0))
        if with_bubble:
            frame.alpha_composite(bubble, (sprite_w - 4, 34))
        return scale(frame, scale_factor)

    if gesture == "hat":
        gesture_poses = [pose_hat_tip(4), pose_hat_tip(8), pose_hat_tip(8), pose_hat_tip(8), pose_hat_tip(4), base_sprite()]
    else:
        gesture_poses = [pose_wave(-6), pose_wave(6)] * 3

    frames: list[tuple[Image.Image, float]] = []
    base = base_sprite()
    steps = 10
    for i in range(1, steps + 1):
        frames.append((canvas(base, round(body_h * i / steps), False), 0.03))
    for pose in gesture_poses:
        frames.append((canvas(pose, body_h, True), 0.18))
    frames.append((canvas(base, body_h, True), 0.0))  # hold frame (duration set by caller)
    for i in range(steps - 1, -1, -1):
        frames.append((canvas(base, round(body_h * i / steps), False), 0.025))
    return frames


# --------------------------------------------------------------------------
# Perched idle animations
# --------------------------------------------------------------------------

def _newspaper(page_lift: int = 0) -> Image.Image:
    paper = Image.new("RGBA", (74, 58), CLEAR)
    d = _draw(paper)
    d.rectangle((0, 0, 73, 57), fill=WHITE, outline=BLACK)
    d.rectangle((2, 2, 71, 12), fill=BLACK)
    d.text((5, 1), "DAILY BIT", font=font(10), fill=WHITE)
    for row in range(16, 54, 5):
        d.line((4, row, 34, row), fill=BLACK)
        d.line((39, row, 69, row), fill=BLACK)
    d.line((36, 14, 36, 55), fill=BLACK)
    if page_lift:
        d.polygon([(73, 57), (73 - page_lift, 57), (73, 57 - page_lift)], fill=WHITE, outline=BLACK)
    return paper


def _clock(angle_deg: float) -> Image.Image:
    img = Image.new("RGBA", (30, 30), CLEAR)
    d = _draw(img)
    d.ellipse((1, 1, 28, 28), fill=WHITE, outline=BLACK, width=2)
    a = math.radians(angle_deg - 90)
    d.line((15, 15, 15 + 10 * math.cos(a), 15 + 10 * math.sin(a)), fill=BLACK, width=2)
    d.line((15, 15, 15, 8), fill=BLACK, width=2)
    return img


PERCH_W, PERCH_H = 150, UPPER_BODY + TOP_PAD


def _perch_canvas(body: Image.Image) -> Image.Image:
    frame = Image.new("RGBA", (PERCH_W, PERCH_H), CLEAR)
    frame.alpha_composite(upper_body(body), (0, 0))
    return frame


def perch_frames(activity: str, scale_factor: int = 1) -> list[tuple[Image.Image, float]]:
    """Looping frames for one idle activity: idle, reading, watch, nap."""
    base = base_sprite()
    frames: list[tuple[Image.Image, float]] = []
    if activity == "reading":
        for lift in (0, 0, 0, 6, 12, 6, 0):
            f = _perch_canvas(base)
            f.alpha_composite(_newspaper(lift), (24, 70))
            frames.append((f, 0.9 if lift == 0 else 0.15))
    elif activity == "watch":
        for angle in range(0, 360, 45):
            f = _perch_canvas(pose_wave(0))
            f.alpha_composite(_clock(angle), (112, 10))
            frames.append((f, 0.25))
    elif activity == "nap":
        for step in range(6):
            f = _perch_canvas(base)
            d = _draw(f)
            # Closed eyes: a line where his eyes are.
            for x0, x1 in ((40, 50), (58, 68)):
                d.rectangle((x0, 40, x1, 50), fill=WHITE)
                d.line((x0 + 1, 47, x1 - 1, 47), fill=BLACK)
            for i, size in enumerate((10, 13, 16)):
                if i <= step % 4:
                    d.text((86 + i * 14, 60 - i * 16 - step % 2 * 2), "Z", font=font(size), fill=BLACK)
            frames.append((f, 0.6))
    else:  # idle: stand still, sometimes tip the hat
        frames.append((_perch_canvas(base), 3.0))
        for lift in (2, 4, 4, 2):
            frames.append((_perch_canvas(pose_hat_tip(lift)), 0.12))
    return [(scale(img, scale_factor), t) for img, t in frames]


# --------------------------------------------------------------------------
# Menu bar icon
# --------------------------------------------------------------------------

def menu_bar_icon(height: int = 18) -> Image.Image:
    """A solid black hat silhouette for use as a macOS template image."""
    base = base_sprite()
    x0, x1 = HAT_X
    hat = base.crop((x0, 0, x1, HAT_BOTTOM + TOP_PAD + 1))
    hat = hat.crop(hat.getbbox())
    alpha = hat.getchannel("A")
    solid = Image.new("RGBA", hat.size, BLACK)
    solid.putalpha(alpha)
    w = max(1, round(hat.width * height / hat.height))
    # A tiny icon needs smoothing; the menu bar renders it as a template.
    return solid.resize((w, height), Image.LANCZOS)


def render_preview(out_dir: Path, samples: Iterable[str] = ("wave", "hat")) -> list[Path]:
    """Write example frames to disk so the art can be checked on any computer."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for gesture in samples:
        frames = popup_frames("Ah, 3% battery. Living dangerously, I see.", gesture)
        mid = frames[len(frames) // 2][0]
        p = out_dir / f"popup_{gesture}.png"
        mid.save(p)
        written.append(p)
    for act in ("idle", "reading", "watch", "nap"):
        p = out_dir / f"perch_{act}.png"
        perch_frames(act)[min(3, len(perch_frames(act)) - 1)][0].save(p)
        written.append(p)
    icon = out_dir / "menu_icon.png"
    menu_bar_icon(36).save(icon)
    written.append(icon)
    return written
