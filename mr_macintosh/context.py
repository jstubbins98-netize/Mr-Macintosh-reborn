"""Lightweight, private context signals.

Only small pieces of metadata are read: battery percentage, the name of the
active app, the *type* of what is on the clipboard (never its contents), the
time of day, and optionally the weather. Nothing here leaves the computer
except the opt-in weather lookup.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from .config import Settings

IS_MAC = sys.platform == "darwin"


@dataclass
class Context:
    time_of_day: str
    clock: str
    weekday: str
    battery_percent: int | None = None
    charging: bool | None = None
    active_app: str | None = None
    clipboard_type: str | None = None
    weather: str | None = None
    trigger: str | None = None
    extras: dict = field(default_factory=dict)

    def describe(self) -> str:
        """One compact line per fact, used inside the model prompt."""
        parts = [f"Local time: {self.clock} on a {self.weekday} ({self.time_of_day})."]
        if self.battery_percent is not None:
            state = "charging" if self.charging else "on battery"
            parts.append(f"Battery: {self.battery_percent}% ({state}).")
        if self.active_app:
            parts.append(f"Active app: {self.active_app}.")
        if self.clipboard_type:
            parts.append(f"Clipboard holds: {self.clipboard_type}.")
        if self.weather:
            parts.append(f"Weather outside: {self.weather}.")
        if self.trigger:
            parts.append(f"What just happened: {self.trigger}.")
        return " ".join(parts)


def _time_of_day(hour: int) -> str:
    if hour < 5:
        return "the middle of the night"
    if hour < 12:
        return "morning"
    if hour < 17:
        return "afternoon"
    if hour < 21:
        return "evening"
    return "late night"


def battery() -> tuple[int | None, bool | None]:
    if not IS_MAC:
        return None, None
    try:
        out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return None, None
    m = re.search(r"(\d+)%;\s*([a-zA-Z ]+);", out)
    if not m:
        return None, None  # desktop Macs have no battery
    state = m.group(2).strip().lower()
    return int(m.group(1)), state in ("charging", "charged", "finishing charge", "ac attached")


def active_app() -> str | None:
    if not IS_MAC:
        return None
    try:
        from AppKit import NSWorkspace  # type: ignore

        app = NSWorkspace.sharedWorkspace().frontmostApplication()
        return str(app.localizedName()) if app else None
    except Exception:
        return None


_PASTEBOARD_TYPES = [
    ("public.file-url", "a file"),
    ("public.url", "a web link"),
    ("public.png", "an image"),
    ("public.tiff", "an image"),
    ("public.jpeg", "an image"),
    ("com.adobe.pdf", "a PDF"),
    ("public.rtf", "formatted text"),
    ("public.html", "web page text"),
    ("public.utf8-plain-text", "plain text"),
]


def clipboard_type() -> str | None:
    """Return a description of the clipboard's type. The contents are never read."""
    if not IS_MAC:
        return None
    try:
        from AppKit import NSPasteboard  # type: ignore

        types = set(str(t) for t in (NSPasteboard.generalPasteboard().types() or []))
    except Exception:
        return None
    if not types:
        return "nothing"
    for uti, label in _PASTEBOARD_TYPES:
        if uti in types:
            return label
    return "something unusual"


_weather_cache: tuple[float, str | None] = (0.0, None)


def weather(location: str) -> str | None:
    """Opt-in weather lookup through wttr.in, cached for 30 minutes."""
    global _weather_cache
    now = _dt.datetime.now().timestamp()
    if now - _weather_cache[0] < 1800:
        return _weather_cache[1]
    url = "https://wttr.in/" + urllib.parse.quote(location) + "?format=j1"
    try:
        with urllib.request.urlopen(url, timeout=4) as resp:
            data = json.load(resp)
        cur = data["current_condition"][0]
        result = f"{cur['weatherDesc'][0]['value'].lower()}, {cur['temp_C']}°C"
    except Exception:
        result = None
    _weather_cache = (now, result)
    return result


def gather(settings: Settings, trigger: str | None = None) -> Context:
    now = _dt.datetime.now()
    ctx = Context(
        time_of_day=_time_of_day(now.hour),
        clock=now.strftime("%-I:%M %p") if IS_MAC or sys.platform.startswith("linux") else now.strftime("%I:%M %p"),
        weekday=now.strftime("%A"),
        trigger=trigger,
    )
    if settings.share_battery:
        ctx.battery_percent, ctx.charging = battery()
    if settings.share_active_app:
        ctx.active_app = active_app()
    if settings.share_clipboard_type:
        ctx.clipboard_type = clipboard_type()
    if settings.weather_enabled:
        ctx.weather = weather(settings.weather_location)
    return ctx
