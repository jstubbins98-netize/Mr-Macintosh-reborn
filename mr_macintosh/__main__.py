"""Command-line entry point.

    python -m mr_macintosh            run the menu bar app (macOS)
    python -m mr_macintosh --chat     talk to him in the terminal (any OS)
    python -m mr_macintosh --peek     get one observation in the terminal
    python -m mr_macintosh --setup    check for Ollama (points to Manual.md if missing)
    python -m mr_macintosh --preview  save sample animation frames as PNGs
    python -m mr_macintosh --odds N   simulate N passive events
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

from . import APP_NAME, __version__


def chat() -> None:
    from .brain import OFFLINE_ANSWER, Brain, BrainUnavailable, Message
    from .config import Settings
    from .context import gather
    from .ollama_setup import ask_in_terminal
    from .speech import Speaker

    settings = Settings.load()
    ask_in_terminal(settings)
    brain = Brain(settings)
    speaker = Speaker(settings.macintalk_enabled)
    history: list[Message] = []
    status = f"local model {brain.model()}" if brain.available() else "offline (Ollama not reachable)"
    print(f"{APP_NAME} [{status}]. Type a question, or 'quit' to leave.\n")
    while True:
        try:
            q = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if q.lower() in ("quit", "exit", "bye"):
            print(f"{APP_NAME}: Back to the menus I go.")
            break
        if not q:
            continue
        try:
            answer = brain.ask(q, history, gather(settings))
            history += [Message("user", q), Message("assistant", answer)]
        except BrainUnavailable as exc:
            answer = f"{OFFLINE_ANSWER} ({exc})"
        print(f"{APP_NAME}: {answer}\n")
        speaker.say(answer)


def peek() -> None:
    from .brain import Brain
    from .config import Settings
    from .context import gather
    from .ollama_setup import ask_in_terminal
    from .speech import Speaker

    settings = Settings.load()
    ask_in_terminal(settings)
    ctx = gather(settings, "the user asked him to peek out")
    print(f"[{ctx.describe()}]")
    line = Brain(settings).quip(ctx)
    print(f"{APP_NAME}: {line}")
    Speaker(settings.macintalk_enabled).say(line, wait=True)


def setup() -> None:
    from .config import Settings
    from .ollama_setup import ask_in_terminal, check

    settings = Settings.load()
    if check(settings).ready:
        print("Ollama is ready. His brain is plugged in.")
        return
    ask_in_terminal(settings)


def odds(n: int) -> None:
    from .config import Settings
    from .engine import ProbabilityEngine

    settings = Settings.load()
    t = [0.0]
    engine = ProbabilityEngine(settings, rng=random.Random(), clock=lambda: t[0])
    shown = 0
    for _ in range(n):
        t[0] += 2.0  # one passive event every two seconds
        if engine.roll(random.choice(["app_switch", "menu_click", "typing"])):
            shown += 1
    hours = n * 2 / 3600
    print(f"{n} events over {hours:.1f} simulated hours -> {shown} appearances "
          f"(rarity 1 in {settings.rarity}, cooldown {settings.cooldown_seconds}s).")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="mr_macintosh", description=f"{APP_NAME}: The Ghost in the Menu Bar")
    parser.add_argument("--chat", action="store_true", help="talk to him in the terminal")
    parser.add_argument("--peek", action="store_true", help="print one observation and exit")
    parser.add_argument("--setup", action="store_true", help="check for Ollama; points to Manual.md if it is missing")
    parser.add_argument("--preview", nargs="?", const="preview", metavar="DIR", help="save sample frames as PNGs")
    parser.add_argument("--odds", type=int, metavar="N", help="simulate N passive events")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    if args.chat:
        return chat()
    if args.peek:
        return peek()
    if args.setup:
        return setup()
    if args.preview:
        from .sprites import render_preview

        for p in render_preview(Path(args.preview)):
            print(p)
        return
    if args.odds:
        return odds(args.odds)

    if sys.platform != "darwin":
        print(f"{APP_NAME} lives in the macOS menu bar, so the full app needs a Mac.\n"
              "On this computer you can still try: --chat, --peek, --preview, --odds.")
        sys.exit(1)
    from .macapp import main as run_app

    run_app()


if __name__ == "__main__":
    main()
