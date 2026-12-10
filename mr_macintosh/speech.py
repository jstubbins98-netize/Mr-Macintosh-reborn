"""Mr. MacinTalk: read his lines out loud.

On a Mac this uses the built-in `say` command, preferring "Fred", the voice
that shipped with the original MacinTalk. On Linux it uses `espeak` or
`spd-say` when one is installed. Elsewhere it stays silent.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import threading
from functools import lru_cache

PREFERRED_MAC_VOICE = "Fred"


@lru_cache(maxsize=None)
def _mac_has_voice(name: str) -> bool:
    try:
        out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return any(line.split(" ", 1)[0] == name for line in out.splitlines())


def speech_command(text: str) -> list[str] | None:
    """The command that speaks `text` on this computer, or None if there isn't one."""
    if sys.platform == "darwin" and shutil.which("say"):
        cmd = ["say"]
        if _mac_has_voice(PREFERRED_MAC_VOICE):
            cmd += ["-v", PREFERRED_MAC_VOICE]
        return cmd + ["--", text]
    for tool in ("espeak-ng", "espeak"):
        if shutil.which(tool):
            return [tool, "--", text]
    if shutil.which("spd-say"):
        return ["spd-say", "--wait", "--", text]
    return None


class Speaker:
    """Speaks one line at a time; a new line cuts off the previous one."""

    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()

    def available(self) -> bool:
        return speech_command("test") is not None

    def stop(self) -> None:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                self._proc.terminate()
            self._proc = None

    def say(self, text: str, wait: bool = False) -> None:
        """Speak `text`. Returns at once unless wait=True (the voice lookup can be slow)."""
        text = " ".join(text.split())
        if not self.enabled or not text:
            return
        if wait:
            self._speak(text, wait=True)
        else:
            threading.Thread(target=self._speak, args=(text,), daemon=True).start()

    def _speak(self, text: str, wait: bool = False) -> None:
        cmd = speech_command(text)
        if cmd is None:
            return
        self.stop()
        with self._lock:
            try:
                self._proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                self._proc = None
                return
            proc = self._proc
        if wait:
            proc.wait()
