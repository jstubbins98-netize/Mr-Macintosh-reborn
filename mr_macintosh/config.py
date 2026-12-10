"""User settings, stored as JSON in the user's Application Support folder."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


def config_dir() -> Path:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    path = base / "MrMacintosh"
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass
class Settings:
    # Odds that any single passive event (app switch, menu click, keystroke
    # burst) makes him appear. 1000 means "1 in 1,000".
    rarity: int = 1000
    # Minimum seconds between two pop-ups, so he never overstays his welcome.
    cooldown_seconds: int = 300
    # Late-night typing (midnight to 5am) makes him this many times likelier.
    late_night_boost: float = 3.0
    # How long a pop-up stays on screen before he vanishes.
    popup_seconds: float = 6.0
    # Pixel scale for the sprite. 1-bit art is scaled with nearest neighbour.
    popup_scale: int = 1
    perch_scale: int = 1
    # Sit on the edge of the active window and do idle things.
    perch_enabled: bool = False
    # Seconds without input before he starts napping.
    nap_after_seconds: int = 120
    sounds_enabled: bool = True
    # Mr. MacinTalk: read his pop-ups and answers out loud.
    macintalk_enabled: bool = False
    # Local brain.
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    # Set when the user chooses "Don't Remind Me" on the Ollama-missing notice.
    ollama_notice_dismissed: bool = False
    # Weather needs a network lookup, so it is off unless the user opts in.
    weather_enabled: bool = False
    weather_location: str = ""
    # Which context signals he may read.
    share_battery: bool = True
    share_active_app: bool = True
    share_clipboard_type: bool = True
    extra: dict = field(default_factory=dict)

    @classmethod
    def path(cls) -> Path:
        return config_dir() / "config.json"

    @classmethod
    def load(cls) -> "Settings":
        p = cls.path()
        if not p.exists():
            s = cls()
            s.save()
            return s
        try:
            data = json.loads(p.read_text())
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[Mr. Macintosh] Could not read {p}: {exc}. Using defaults.", file=sys.stderr)
            return cls()
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def save(self) -> None:
        self.path().write_text(json.dumps(asdict(self), indent=2))
