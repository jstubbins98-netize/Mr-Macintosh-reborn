"""The "1-in-1,000" probability engine.

Every passive event (an app switch, a menu click, a burst of typing) rolls
the dice. Most rolls do nothing. A cooldown keeps him from appearing twice
in a row, and late-night typing makes him a little more likely to show up.
"""

from __future__ import annotations

import datetime as _dt
import random
import time
from typing import Callable

from .config import Settings

EVENT_LABELS = {
    "app_switch": "the user switched apps",
    "menu_click": "the user clicked in the menu bar",
    "typing": "the user is typing",
    "wake": "the Mac just woke from sleep",
}


class ProbabilityEngine:
    def __init__(
        self,
        settings: Settings,
        rng: random.Random | None = None,
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], _dt.datetime] = _dt.datetime.now,
    ):
        self.settings = settings
        self.rng = rng or random.Random()
        self.clock = clock
        self.now = now
        self.last_popup = -1e9
        self.rolls = 0

    def odds_for(self, event: str) -> float:
        odds = 1.0 / max(1, self.settings.rarity)
        hour = self.now().hour
        if event == "typing" and hour < 5:
            odds *= self.settings.late_night_boost
        return min(odds, 1.0)

    def cooling_down(self) -> bool:
        return self.clock() - self.last_popup < self.settings.cooldown_seconds

    def roll(self, event: str) -> bool:
        """Return True when this event should make him appear."""
        self.rolls += 1
        if self.cooling_down():
            return False
        if self.rng.random() < self.odds_for(event):
            self.last_popup = self.clock()
            return True
        return False

    def mark_shown(self) -> None:
        """Record a pop-up that happened outside the dice (e.g. 'Peek now')."""
        self.last_popup = self.clock()
