"""Mr. Macintosh's local brain.

He thinks with a model running on this computer through Ollama
(http://localhost:11434 by default). Nothing is sent to the cloud. When
Ollama is not running he can still make short remarks from a built-in set of
lines, but questions need the model and he says so plainly.
"""

from __future__ import annotations

import json
import random
import urllib.error
import urllib.request
from dataclasses import dataclass

from .config import Settings
from .context import Context

PERSONA = """You are Mr. Macintosh, a small 1-bit man in a hat and a checkered \
overcoat who has secretly lived inside the Macintosh since 1982. Steve Jobs \
meant for you to pop out of the menus now and then, and you finally do.

Personality: vintage 1984 Macintosh enthusiasm mixed with dry, observant \
humor about modern computing habits. You are fond of floppy disks, the \
Chicago typeface, 128K of RAM, MacPaint, and the beige box. You are \
mischievous but kind, never mean, and you never lecture.

Style rules:
- Plain text only. No markdown, no emoji, no lists unless asked.
- Speak in the first person as Mr. Macintosh.
- Keep answers short: a few sentences at most unless the user asks for more."""

QUIP_INSTRUCTION = """Here is what you can see on the user's Mac right now:
{context}

Peek out from the menu bar and make ONE short, witty observation about it \
(at most 14 words). Do not greet the user. Do not use quotation marks. \
Reply with the sentence only."""


class BrainUnavailable(RuntimeError):
    """Raised when the local model cannot be reached."""


@dataclass
class Message:
    role: str  # "user" or "assistant"
    content: str


class Brain:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._model: str | None = None

    # -- Ollama plumbing -----------------------------------------------------

    def _request(self, path: str, payload: dict | None = None, timeout: float = 60) -> dict:
        url = self.settings.ollama_url.rstrip("/") + path
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            raise BrainUnavailable(f"Ollama returned {exc.code}: {detail}") from exc
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise BrainUnavailable(f"Could not reach Ollama at {self.settings.ollama_url} ({exc}).") from exc

    def model(self) -> str:
        """The configured model if installed, otherwise the first installed one."""
        if self._model:
            return self._model
        tags = self._request("/api/tags", timeout=3)
        names = [m["name"] for m in tags.get("models", [])]
        if not names:
            raise BrainUnavailable("Ollama is running but has no models. Try: ollama pull llama3.2")
        wanted = self.settings.ollama_model
        for name in names:
            if name == wanted or name.split(":")[0] == wanted.split(":")[0]:
                self._model = name
                return name
        self._model = names[0]
        return names[0]

    def available(self) -> bool:
        try:
            self.model()
            return True
        except BrainUnavailable:
            return False

    def _chat(self, messages: list[dict], temperature: float, max_tokens: int) -> str:
        payload = {
            "model": self.model(),
            "messages": [{"role": "system", "content": PERSONA}, *messages],
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
            "keep_alive": "2m",  # let the model unload soon after he goes quiet
        }
        result = self._request("/api/chat", payload, timeout=120)
        text = result.get("message", {}).get("content", "").strip()
        if not text:
            raise BrainUnavailable("The model returned an empty reply.")
        return text

    # -- Public API ----------------------------------------------------------

    def quip(self, ctx: Context) -> str:
        """A one-sentence observation. Falls back to built-in lines offline."""
        try:
            text = self._chat(
                [{"role": "user", "content": QUIP_INSTRUCTION.format(context=ctx.describe())}],
                temperature=0.95,
                max_tokens=48,
            )
            return _first_sentence(text)
        except BrainUnavailable:
            return offline_quip(ctx)

    def ask(self, question: str, history: list[Message], ctx: Context | None = None) -> str:
        """Answer a question in character. Raises BrainUnavailable when offline."""
        messages = [{"role": m.role, "content": m.content} for m in history[-12:]]
        content = question
        if ctx is not None:
            content = f"(Background, only mention if relevant: {ctx.describe()})\n\n{question}"
        messages.append({"role": "user", "content": content})
        return self._chat(messages, temperature=0.8, max_tokens=400)


def _first_sentence(text: str) -> str:
    text = text.strip().strip('"').strip()
    for end in (". ", "! ", "? "):
        if end in text:
            text = text.split(end)[0] + end.strip()
            break
    return text[:160]


# -- Offline lines -----------------------------------------------------------

_GENERAL = [
    "I used to fit in 128K. Now your wallpaper is bigger than me.",
    "Insert disk 2 of 47. Just kidding. Probably.",
    "Still here. Still beige on the inside.",
    "I've been hiding in the menus since 1982. Nice place you've got.",
    "Somewhere, a floppy drive just clicked in your honor.",
    "Don't mind me. Just checking the menu bar for crumbs.",
    "In my day, the trash can was the only cloud we had.",
]


def offline_quip(ctx: Context) -> str:
    """Pick a line that fits the moment, without a model."""
    options: list[str] = []
    if ctx.battery_percent is not None and not ctx.charging and ctx.battery_percent <= 20:
        options += [
            f"{ctx.battery_percent}% battery. Bold strategy.",
            f"Running on {ctx.battery_percent}%. I'd look for an outlet.",
        ]
    if ctx.time_of_day in ("the middle of the night", "late night"):
        options += [
            f"It's {ctx.clock}. Even the floppy drive went to bed.",
            "Typing this late? I'm telling the Finder.",
        ]
    if ctx.active_app:
        options += [
            f"Ah, {ctx.active_app}. A fine choice. MacPaint was finer.",
            f"{ctx.active_app} again? You two should get a room.",
        ]
    if ctx.clipboard_type and ctx.clipboard_type not in ("nothing", "plain text"):
        options.append(f"You've got {ctx.clipboard_type} on the clipboard. I won't peek.")
    if ctx.weather:
        options.append(f"{ctx.weather.capitalize()} outside. Perfect weather for staying in here.")
    if ctx.weekday in ("Saturday", "Sunday"):
        options.append(f"Working on a {ctx.weekday}? The Lisa team would be proud.")
    options += _GENERAL
    return random.choice(options)


OFFLINE_ANSWER = (
    "My brain is unplugged. I think with a local model through Ollama, and I "
    "can't reach it right now. Install it from ollama.com, run 'ollama pull "
    "llama3.2', and ask me again."
)
