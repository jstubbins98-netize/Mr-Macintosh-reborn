# Mr. Macintosh: The Ghost in the Menu Bar

> New here? The full user manual is in [Manual.md](Manual.md).

A small, retro macOS companion written in Python. It brings back Steve Jobs'
lost 1982 Easter egg: a little man in a hat who lives inside your Mac's menus.
He runs entirely on your computer, with no account and no subscription.

![What he looks like](preview/popup_wave.png)

## What he does

- **The "1-in-1,000" pop-up.** App switches, clicks in the menu bar, bursts of
  typing, and waking from sleep each roll the dice. Now and then he slides out
  from under the menu bar, waves or tips his hat, says one line about what he
  sees, and vanishes. You can't click him; the window lets clicks pass through.
  Late-night typing makes him a bit likelier to show up, and a cooldown stops
  him from appearing twice in a row.
- **System whispers.** His remarks can use your battery level, the active
  app's name, the *type* of thing on your clipboard (never its contents), the
  time of day, and, if you turn it on, the local weather.
- **Quick-summon dialog.** Click the hat in the menu bar, or press
  **Option + M**, to open a System 1 style dialog and ask him anything.
  Right-click the hat for options.
- **Perching (optional).** Turn on *Perch on Active Window* and he sits on the
  top edge of the window you're using, reading the *Daily Bit*, checking his
  watch, or napping once the Mac has been idle for a while.
- **Retro polish.** Pure 1-bit pixels scaled with nearest-neighbour (crisp on
  Retina), a Chicago-style font if you have one, the classic Sosumi alert, and
  a synthesized floppy-drive click.
- **Mr. MacinTalk.** Tick *Mr. MacinTalk* in his menu and he reads his
  pop-ups and answers out loud, in the classic "Fred" voice when your Mac has
  it.

## Requirements

- macOS 12 or later
- Python 3.10 or later
- [Ollama](https://ollama.com) for his brain (free, runs locally). You install it yourself; see [Manual.md](Manual.md).

## Setup

```bash
cd mr-macintosh
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python3 -m mr_macintosh
```

A hat appears in your menu bar and he says hello.

### Ollama (his brain)

Mr. Macintosh never installs Ollama for you. On startup he checks for it:

- **Not installed:** a notice points you to the step-by-step instructions in
  [Manual.md](Manual.md#3-installing-ollama-his-brain). *Open Manual* opens
  it, *Not Now* reminds you next launch, *Don't Remind Me* stops the notice.
- **Installed but not running:** he starts it for you.
- **No model yet:** he asks before downloading one (about 2 GB).

Check again any time with *Check Ollama...* in the right-click menu, or
`python3 -m mr_macintosh --setup` in the terminal.

### Permissions

Typing detection and the Option + M shortcut use macOS's Accessibility
permission. On first launch macOS asks for it; you can also grant it in
**System Settings > Privacy & Security > Accessibility** and add the app that
runs him (Terminal, iTerm, or the built `Mr. Macintosh.app`). Restart him
afterwards. Clicking the hat always works without it.

### Without Ollama

If Ollama isn't running, pop-ups still work using a built-in set of lines
that react to your battery, the hour, and the active app. The question dialog
tells you plainly that his brain is unplugged and how to fix it.

## Settings

Right-click the hat for the common options: perching, sounds, Mr. MacinTalk, and how often he
appears (1 in 100, 1 in 1,000, or 1 in 10,000). Everything else lives in
`~/Library/Application Support/MrMacintosh/config.json` (*Open Settings File*
in the menu):

| Setting | Default | Meaning |
| --- | --- | --- |
| `rarity` | `1000` | Odds per passive event (1 in N) |
| `cooldown_seconds` | `300` | Minimum gap between pop-ups |
| `late_night_boost` | `3.0` | Multiplier for typing between midnight and 5am |
| `popup_seconds` | `6.0` | How long he stays visible |
| `popup_scale`, `perch_scale` | `1` | Pixel size multiplier |
| `nap_after_seconds` | `120` | Idle time before he naps |
| `ollama_url`, `ollama_model` | `localhost:11434`, `llama3.2` | Local brain (falls back to any installed model) |
| `macintalk_enabled` | `false` | Mr. MacinTalk: speak his lines out loud |
| `ollama_notice_dismissed` | `false` | Set by *Don't Remind Me*; hides the Ollama-missing notice |
| `weather_enabled`, `weather_location` | off | Opt-in weather from wttr.in, the only network call |
| `share_battery`, `share_active_app`, `share_clipboard_type` | on | What he may look at |

Restart him after editing the file by hand.

For the authentic look, put a Chicago-style TrueType font (for example
ChicagoFLF) in `mr_macintosh/assets/fonts/` or install it in `~/Library/Fonts`.

## Build a real menu bar app

```bash
pip install py2app
python setup.py py2app
open dist   # drag "Mr. Macintosh.app" to Applications
```

The app is built as a menu-bar-only agent (no Dock icon). Add it to
**System Settings > General > Login Items** to have him move in at startup.

## Try it on any computer

These commands work on Windows and Linux too:

```bash
python3 -m mr_macintosh --chat           # talk to him in the terminal
python3 -m mr_macintosh --peek           # one observation
python3 -m mr_macintosh --setup          # check Ollama (points to Manual.md if missing)
python3 -m mr_macintosh --preview out    # save sample frames as PNGs
python3 -m mr_macintosh --odds 20000     # simulate the probability engine
python3 -m unittest discover -s tests    # run the tests
```

## How it's put together

| File | What it does |
| --- | --- |
| `mr_macintosh/sprites.py` | 1-bit sprite processing, poses, speech bubble, perch scenes, menu icon |
| `mr_macintosh/engine.py` | The 1-in-1,000 dice, cooldown, and late-night boost |
| `mr_macintosh/context.py` | Battery, active app, clipboard type, time, optional weather |
| `mr_macintosh/brain.py` | Persona, Ollama client, offline lines |
| `mr_macintosh/ollama_setup.py` | Finds and starts Ollama, downloads the model, points to the manual |
| `mr_macintosh/speech.py` | Mr. MacinTalk text-to-speech |
| `mr_macintosh/sounds.py` | Sosumi and the floppy-drive click |
| `mr_macintosh/macapp.py` | Menu bar icon, pop-up, perch, dialog, and event watchers (PyObjC) |
| `mr_macintosh/config.py` | Settings file |

### Notes on the concept

- The concept mentions Apple's on-device Foundation Models. Apple only offers
  that framework to Swift, so this Python version uses Ollama for its local
  brain.
- The concept targets under 30 MB of memory for a Swift app. A Python
  process with PyObjC and Pillow uses more than that while idle (often 60 to
  90 MB). The language model itself only loads when he speaks, and Ollama
  unloads it two minutes later.
