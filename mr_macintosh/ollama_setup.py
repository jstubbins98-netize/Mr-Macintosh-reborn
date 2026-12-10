"""Find, start, and stock Ollama (Mr. Macintosh's local brain).

check()  -> what is missing: the program, the running server, or the model.
ensure() -> start Ollama and download a model if needed, reporting progress.

Ollama itself is never installed automatically. When it's missing, callers
point the user to Manual.md, which explains how to install it.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .config import Settings

Progress = Callable[[str], None]

OLLAMA_DOWNLOAD_PAGE = "https://ollama.com/download"
MANUAL_NAME = "Manual.md"
MAC_APP_LOCATIONS = [Path("/Applications/Ollama.app"), Path.home() / "Applications/Ollama.app"]
CLI_LOCATIONS = [
    Path("/usr/local/bin/ollama"),
    Path("/opt/homebrew/bin/ollama"),
    Path("/Applications/Ollama.app/Contents/Resources/ollama"),
    Path.home() / "Applications/Ollama.app/Contents/Resources/ollama",
    Path.home() / "AppData/Local/Programs/Ollama/ollama.exe",
]


class SetupError(RuntimeError):
    """Installation or startup failed; the message explains what to do."""


@dataclass
class Status:
    installed: bool
    running: bool
    has_model: bool

    @property
    def ready(self) -> bool:
        return self.installed and self.running and self.has_model

    def describe(self) -> str:
        if not self.installed:
            return "Ollama is not installed"
        if not self.running:
            return "Ollama is installed but not running"
        if not self.has_model:
            return "Ollama is running but has no language model yet"
        return "Ollama is ready"


# ---------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------

def find_cli() -> Path | None:
    found = shutil.which("ollama")
    if found:
        return Path(found)
    for p in CLI_LOCATIONS:
        if p.exists():
            return p
    return None


def find_mac_app() -> Path | None:
    for p in MAC_APP_LOCATIONS:
        if p.exists():
            return p
    return None


def _get(settings: Settings, path: str, timeout: float = 3) -> dict | None:
    try:
        with urllib.request.urlopen(settings.ollama_url.rstrip("/") + path, timeout=timeout) as r:
            return json.load(r)
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError):
        return None


def server_running(settings: Settings) -> bool:
    return _get(settings, "/api/version") is not None


def installed_models(settings: Settings) -> list[str]:
    data = _get(settings, "/api/tags") or {}
    return [m["name"] for m in data.get("models", [])]


def check(settings: Settings) -> Status:
    running = server_running(settings)
    # A reachable server counts as installed even if we can't find the files
    # (for example, Ollama running on another machine or in Docker).
    installed = running or find_cli() is not None or (sys.platform == "darwin" and find_mac_app() is not None)
    has_model = running and bool(installed_models(settings))
    return Status(installed, running, has_model)


# ---------------------------------------------------------------------------
# The user manual (Ollama is never installed automatically)
# ---------------------------------------------------------------------------

def manual_path() -> Path:
    """Where Manual.md lives: next to the package, or inside the built .app."""
    candidates = [Path(__file__).resolve().parent.parent / MANUAL_NAME]
    if os.environ.get("RESOURCEPATH"):  # set by py2app inside Mr. Macintosh.app
        candidates.insert(0, Path(os.environ["RESOURCEPATH"]) / MANUAL_NAME)
    for p in candidates:
        if p.exists():
            return p
    return candidates[-1]


def not_installed_message() -> str:
    return (
        "Ollama isn't installed. Mr. Macintosh uses it as his local brain, but he "
        "won't install it for you.\n"
        f"Follow the \"Installing Ollama\" steps in the manual: {manual_path()}\n"
        f"(Ollama downloads: {OLLAMA_DOWNLOAD_PAGE})"
    )


# ---------------------------------------------------------------------------
# Starting the server and getting a model
# ---------------------------------------------------------------------------

def start_server(settings: Settings, progress: Progress = print, wait_seconds: int = 60) -> None:
    if server_running(settings):
        return
    progress("Starting Ollama...")
    app = find_mac_app() if sys.platform == "darwin" else None
    if app is not None:
        subprocess.run(["open", "-g", "-a", str(app)], capture_output=True)
    else:
        cli = find_cli()
        if cli is None:
            raise SetupError("Ollama isn't installed, so it can't be started.")
        subprocess.Popen(
            [str(cli), "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        if server_running(settings):
            return
        time.sleep(1)
    raise SetupError(f"Ollama didn't start within {wait_seconds} seconds. Try opening it yourself.")


def pull_model(settings: Settings, progress: Progress = print) -> None:
    """Download the configured model through Ollama's API, reporting progress."""
    model = settings.ollama_model
    progress(f"Downloading the {model} language model (about 2 GB, one time only)...")
    req = urllib.request.Request(
        settings.ollama_url.rstrip("/") + "/api/pull",
        data=json.dumps({"model": model, "stream": True}).encode(),
        headers={"Content-Type": "application/json"},
    )
    last = -1
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            for raw in resp:
                if not raw.strip():
                    continue
                msg = json.loads(raw)
                if "error" in msg:
                    raise SetupError(f"Ollama couldn't download {model}: {msg['error']}")
                total, done = msg.get("total"), msg.get("completed")
                if total and done:
                    pct = done * 100 // total
                    if pct != last and pct % 5 == 0:
                        progress(f"Downloading {model}... {pct}%")
                        last = pct
                if msg.get("status") == "success":
                    progress(f"{model} is ready.")
                    return
    except (urllib.error.URLError, OSError) as exc:
        raise SetupError(f"Lost contact with Ollama while downloading {model}: {exc}") from exc
    raise SetupError(f"The download of {model} ended before it finished.")


def ensure(settings: Settings, progress: Progress = print) -> None:
    """Start and stock Ollama as needed (never installs it). Raises SetupError on failure."""
    status = check(settings)
    if not status.installed:
        raise SetupError(not_installed_message())
    if not server_running(settings):
        start_server(settings, progress)
    if not installed_models(settings):
        pull_model(settings, progress)


# ---------------------------------------------------------------------------
# Terminal flow (used by --chat and --peek, and on Linux / Windows)
# ---------------------------------------------------------------------------

def ask_in_terminal(settings: Settings) -> bool:
    """Check for Ollama; offer to start it or fetch a model. Returns True when ready."""
    status = check(settings)
    if status.ready:
        return True
    if not status.installed:
        print(not_installed_message() + "\n")
        return False
    print(f"{status.describe()}. Mr. Macintosh uses it as his local brain.")
    if not status.running:
        prompt = "Start Ollama now? [y/N]: "
    else:
        prompt = f"Download the {settings.ollama_model} model now? (about 2 GB) [y/N]: "
    try:
        answer = input(prompt).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    if answer not in ("y", "yes"):
        return False
    try:
        ensure(settings, progress=print)
    except SetupError as exc:
        print(f"Setup failed: {exc}")
        return False
    print("All set. His brain is plugged in.\n")
    return True
