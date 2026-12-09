"""Find, install, start, and stock Ollama (Mr. Macintosh's local brain).

check()   -> what is missing: the program, the running server, or the model.
install() -> download and install Ollama for this operating system.
ensure()  -> do whatever check() says is missing, reporting progress.

Nothing here runs without the user saying yes first; the callers ask.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .config import Settings

Progress = Callable[[str], None]

MAC_DOWNLOAD_URL = "https://ollama.com/download/Ollama-darwin.zip"
LINUX_INSTALL_SCRIPT = "https://ollama.com/install.sh"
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
# Installation
# ---------------------------------------------------------------------------

def _download(url: str, dest: Path, progress: Progress) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "MrMacintosh/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            done, last = 0, -1
            while chunk := resp.read(1 << 16):
                out.write(chunk)
                done += len(chunk)
                if total:
                    pct = done * 100 // total
                    if pct != last and pct % 5 == 0:
                        progress(f"Downloading Ollama... {pct}%")
                        last = pct
    except (urllib.error.URLError, OSError) as exc:
        raise SetupError(f"Could not download Ollama from {url}: {exc}") from exc


def _install_mac(progress: Progress) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "Ollama-darwin.zip"
        _download(MAC_DOWNLOAD_URL, archive, progress)
        progress("Unpacking Ollama...")
        result = subprocess.run(["ditto", "-x", "-k", str(archive), tmp], capture_output=True, text=True)
        app = Path(tmp) / "Ollama.app"
        if result.returncode != 0 or not app.exists():
            raise SetupError(f"Could not unpack the Ollama download. {result.stderr.strip()}")
        # Prefer /Applications; fall back to ~/Applications if it isn't writable.
        for dest_dir in (Path("/Applications"), Path.home() / "Applications"):
            try:
                dest_dir.mkdir(exist_ok=True)
                if not os.access(dest_dir, os.W_OK):
                    continue
                dest = dest_dir / "Ollama.app"
                if dest.exists():
                    shutil.rmtree(dest)
                progress(f"Copying Ollama to {dest_dir}...")
                subprocess.run(["ditto", str(app), str(dest)], check=True, capture_output=True)
                subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(dest)], capture_output=True)
                return
            except (OSError, subprocess.CalledProcessError):
                continue
    raise SetupError("Could not copy Ollama into /Applications or ~/Applications.")


def _install_linux(progress: Progress) -> None:
    progress("Running the official Ollama install script (it may ask for your password)...")
    result = subprocess.run(["sh", "-c", f"curl -fsSL {LINUX_INSTALL_SCRIPT} | sh"])
    if result.returncode != 0:
        raise SetupError(f"The Ollama install script failed (exit code {result.returncode}).")


def _install_windows(progress: Progress) -> None:
    if not shutil.which("winget"):
        raise SetupError("winget is not available. Download Ollama from https://ollama.com/download instead.")
    progress("Installing Ollama with winget...")
    result = subprocess.run(
        ["winget", "install", "-e", "--id", "Ollama.Ollama", "--accept-source-agreements", "--accept-package-agreements"]
    )
    if result.returncode != 0:
        raise SetupError(f"winget could not install Ollama (exit code {result.returncode}).")


def install(progress: Progress = print) -> None:
    if sys.platform == "darwin":
        _install_mac(progress)
    elif sys.platform.startswith("linux"):
        _install_linux(progress)
    elif sys.platform == "win32":
        _install_windows(progress)
    else:
        raise SetupError(f"Automatic install isn't supported on {sys.platform}. See https://ollama.com/download")
    progress("Ollama is installed.")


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
    """Install, start, and stock Ollama as needed. Raises SetupError on failure."""
    status = check(settings)
    if not status.installed:
        install(progress)
    if not server_running(settings):
        start_server(settings, progress)
    if not installed_models(settings):
        pull_model(settings, progress)


# ---------------------------------------------------------------------------
# Terminal flow (used by --chat and --peek, and on Linux / Windows)
# ---------------------------------------------------------------------------

def ask_in_terminal(settings: Settings) -> bool:
    """Check for Ollama; offer to set it up. Returns True when it's ready."""
    status = check(settings)
    if status.ready:
        return True
    if settings.ollama_install_declined and not status.installed:
        return False
    print(f"{status.describe()}. Mr. Macintosh uses it as his local brain.")
    if not status.installed:
        prompt = "Install Ollama and a language model automatically now? (about 2-3 GB) [y/N/never]: "
    elif not status.running:
        prompt = "Start Ollama now? [y/N]: "
    else:
        prompt = f"Download the {settings.ollama_model} model now? (about 2 GB) [y/N]: "
    try:
        answer = input(prompt).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    if answer == "never":
        settings.ollama_install_declined = True
        settings.save()
        print("Okay, I won't ask again. You can install it later with: python3 -m mr_macintosh --setup")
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
