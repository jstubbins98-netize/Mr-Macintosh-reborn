"""Retro sound effects.

macOS still ships the classic Sosumi alert. The floppy-drive click is
synthesized once into a small WAV file so nothing needs to be downloaded.
"""

from __future__ import annotations

import math
import random
import struct
import sys
import wave
from pathlib import Path

from .config import config_dir

IS_MAC = sys.platform == "darwin"


def floppy_click_path() -> Path:
    path = config_dir() / "floppy_click.wav"
    if path.exists():
        return path
    rate = 22050
    rng = random.Random(1984)
    samples: list[int] = []
    # Three short mechanical ticks: a burst of noise with a fast decay.
    for tick in range(3):
        n = int(rate * 0.018)
        for i in range(n):
            env = math.exp(-i / (rate * 0.003))
            thump = math.sin(2 * math.pi * 180 * i / rate)
            val = (rng.uniform(-1, 1) * 0.7 + thump * 0.3) * env
            samples.append(int(val * 20000))
        samples.extend([0] * int(rate * (0.035 + 0.01 * tick)))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    return path


class Sounds:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled and IS_MAC
        self._cache: dict[str, object] = {}

    def _sound(self, key: str):
        if key in self._cache:
            return self._cache[key]
        from AppKit import NSSound  # type: ignore

        if key == "floppy":
            snd = NSSound.alloc().initWithContentsOfFile_byReference_(str(floppy_click_path()), True)
        else:
            snd = NSSound.soundNamed_(key)  # e.g. "Sosumi", "Tink", "Pop"
        self._cache[key] = snd
        return snd

    def play(self, key: str) -> None:
        if not self.enabled:
            return
        snd = self._sound(key)
        if snd is not None:
            snd.stop()
            snd.play()
