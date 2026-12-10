# Mr. Macintosh User Manual

Mr. Macintosh is a little man in a hat who lives in your Mac's menu bar. Every
so often he peeks out from under the menu bar, says one line about what
you're doing, and disappears. You can also click his hat and ask him
questions.

This manual covers setting him up, using him, changing his settings, and
fixing common problems.

---

## Contents

1. [What you need](#1-what-you-need)
2. [Installing Mr. Macintosh](#2-installing-mr-macintosh)
3. [Installing Ollama (his brain)](#3-installing-ollama-his-brain)
4. [Starting him up](#4-starting-him-up)
5. [Giving him permission to notice your typing](#5-giving-him-permission-to-notice-your-typing)
6. [Using Mr. Macintosh](#6-using-mr-macintosh)
7. [The menu](#7-the-menu)
8. [Mr. MacinTalk (hearing him speak)](#8-mr-macintalk-hearing-him-speak)
9. [The settings file](#9-the-settings-file)
10. [Making him a real app that starts with your Mac](#10-making-him-a-real-app-that-starts-with-your-mac)
11. [Using him from the Terminal](#11-using-him-from-the-terminal)
12. [Privacy](#12-privacy)
13. [Troubleshooting](#13-troubleshooting)
14. [Removing Mr. Macintosh](#14-removing-mr-macintosh)

---

## 1. What you need

- A Mac running **macOS 12 (Monterey) or later**
- **Python 3.10 or later**. To check, open **Terminal** (in
  Applications > Utilities) and type `python3 --version`. If it's missing or
  too old, download it from [python.org/downloads](https://www.python.org/downloads/).
- **Ollama**, a free program that runs AI models on your own Mac. It's what
  lets him think. You install it yourself; see
  [section 3](#3-installing-ollama-his-brain).
- About **3 GB of free disk space** for Ollama and its language model.

He works without Ollama, but with limits: his pop-ups use a built-in set of
lines, and he can't answer questions.

## 2. Installing Mr. Macintosh

1. Open **Terminal**.
2. Go to the `mr-macintosh` folder. For example, if it's in your Downloads
   folder:

   ```bash
   cd ~/Downloads/mr-macintosh
   ```

3. Create a private Python environment for him and install what he needs:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

   This takes a minute or two. You only do it once.

## 3. Installing Ollama (his brain)

Mr. Macintosh **does not install Ollama for you**. When he can't find it, he
shows a notice that points you to this section.

There are two ways to install Ollama. Pick one:

- **[Option A: Download it from the Ollama website](#option-a-download-from-the-ollama-website)**.
  Easiest if you've never used Terminal much.
- **[Option B: Install it with Homebrew](#option-b-install-with-homebrew)**.
  Handy if you already use Homebrew, or want updates with one command.

Then finish with [Download his language model](#download-his-language-model).

### Option A: Download from the Ollama website

1. Go to [ollama.com/download](https://ollama.com/download) and click
   **Download for macOS**.
2. Open the downloaded file. If it's a `.zip`, double-click it to unzip it.
3. Drag **Ollama** into your **Applications** folder.
4. Open **Ollama** from Applications. If macOS asks whether you're sure you
   want to open it, click **Open**. A small llama icon appears in your menu
   bar, which means Ollama is running.

Now go to [Download his language model](#download-his-language-model).

### Option B: Install with Homebrew

[Homebrew](https://brew.sh) is a free tool that installs programs from
Terminal. If you don't have it yet, install it first.

#### Installing Homebrew

1. Check whether you already have it. In Terminal, type:

   ```bash
   brew --version
   ```

   If you see a version number (for example `Homebrew 4.6.0`), skip to
   [Installing Ollama with Homebrew](#installing-ollama-with-homebrew). If you
   see `command not found: brew`, carry on.
2. Paste this whole line into Terminal and press **Return**:

   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```

3. Type your Mac's login password when asked and press **Return**. Nothing
   appears on screen while you type the password; that's normal.
4. Press **Return** again when it asks you to confirm.
5. If your Mac doesn't have Apple's **Command Line Tools**, the installer
   downloads them. This can take 5 to 15 minutes. If a window pops up asking
   to install them, click **Install**.
6. When it finishes, look for a section called **Next steps** near the end.
   On a Mac with **Apple silicon** (M1 or later) it asks you to run commands
   that let Terminal find `brew`. They are usually these three lines; paste
   them one at a time:

   ```bash
   echo >> ~/.zprofile
   echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
   eval "$(/opt/homebrew/bin/brew shellenv)"
   ```

   If the commands in **Next steps** are different, use the ones it shows
   you. On an **Intel** Mac there's usually nothing to do here.
7. Check it worked:

   ```bash
   brew --version
   ```

   You should now see a version number. If you still see
   `command not found: brew`, close Terminal, open it again, and retry.

Not sure which kind of Mac you have? Click the Apple menu > **About This
Mac**. It says **Chip: Apple M...** on Apple silicon, or
**Processor: ... Intel** on an Intel Mac.

#### Installing Ollama with Homebrew

Homebrew offers Ollama two ways. Pick one:

- **The Ollama app (recommended).** The same app as Option A, with the llama
  icon in the menu bar:

  ```bash
  brew install --cask ollama-app
  ```

  Then open **Ollama** from your Applications folder. If macOS asks whether
  you're sure you want to open it, click **Open**.

- **Ollama without the app.** A Terminal-only version that runs quietly in
  the background, with no menu bar icon:

  ```bash
  brew install ollama
  brew services start ollama
  ```

  The second command starts Ollama now and every time you log in. To stop it
  later, run `brew services stop ollama`.

Check it installed:

```bash
ollama --version
```

To update Ollama later, run `brew upgrade ollama-app` (or `brew upgrade
ollama` if you installed the version without the app).

### Download his language model

Whichever way you installed Ollama, finish with these steps:

1. Download the language model he uses. In Terminal, type:

   ```bash
   ollama pull llama3.2
   ```

   This downloads about 2 GB, one time only. If you see
   `could not connect to ollama`, Ollama isn't running yet: open it from
   Applications, or run `brew services start ollama` if you used the
   version without the app.
2. Check that it worked:

   ```bash
   ollama list
   ```

   You should see `llama3.2` in the list.

You don't need to keep Terminal open. Ollama runs in the background, and when
Mr. Macintosh starts he will start Ollama himself if it's installed but not
running.

**Shortcut:** if Ollama is installed and running but has no model yet,
Mr. Macintosh offers to download `llama3.2` for you. He always asks first.

**Using a different model:** any model you've pulled with Ollama will work.
Put its name in the `ollama_model` setting (see
[section 9](#9-the-settings-file)). If the model in the setting isn't
installed, he uses whichever model Ollama has.

## 4. Starting him up

In Terminal, inside the `mr-macintosh` folder:

```bash
source .venv/bin/activate
python3 -m mr_macintosh
```

A small hat appears in your menu bar, and after a moment he pops out to say
hello. About nine seconds later he checks for Ollama:

| What he finds | What he does |
| --- | --- |
| Ollama is installed and ready | Nothing. You're all set. |
| Ollama is installed but not running | Starts it for you |
| Ollama is running but has no model | Asks whether to download one |
| Ollama isn't installed | Shows a notice with **Open Manual**, **Not Now**, and **Don't Remind Me** |

- **Open Manual** opens this file.
- **Not Now** reminds you the next time he starts.
- **Don't Remind Me** stops the notice. You can still check at any time with
  **Check Ollama...** in his menu.

To stop him, right-click the hat and choose **Quit Mr. Macintosh**, or press
**Control + C** in the Terminal window.

## 5. Giving him permission to notice your typing

He reacts to bursts of typing, and the **Option + M** shortcut works from any
app, but only if macOS gives him **Accessibility** permission.

1. The first time he starts, macOS asks for it. Click **Open System Settings**.
2. In **System Settings > Privacy & Security > Accessibility**, turn on the
   app that runs him: **Terminal** (or iTerm), or **Mr. Macintosh** if you
   built the app.
3. Quit him and start him again.

He only counts keystrokes. He never records what you type.

Without this permission everything else still works, and clicking the hat
always opens his dialog. If permission is missing, his menu shows
**Allow Typing & Shortcut Access...** to take you to the right place.

## 6. Using Mr. Macintosh

### His pop-ups

Some things you do give him a small chance of appearing:

- switching apps
- clicking in the menu bar
- a burst of typing
- waking your Mac from sleep

The normal odds are **1 in 1,000** for each of these. When he wins the roll,
he slides out from under the menu bar, waves or tips his hat, says one line,
and slides back. He's see-through to your mouse, so he never gets in the way
of a click.

Some rules keep him polite:

- After he appears, he waits at least **5 minutes** before he can appear again.
- Typing between midnight and 5 a.m. makes him **3 times** likelier to appear.
  He has opinions about bedtime.

His lines can mention your battery level, the app you're using, the time of
day, and the *kind* of thing on your clipboard (for example "some text" or
"an image"). He never reads what's on the clipboard.

To make him appear right away, choose **Peek Out Now** from his menu.

### Asking him questions

- **Click the hat** in the menu bar, or press **Option + M**.
- Type your question in the box and press **Return** or click **Ask**.
- He remembers the conversation until you quit him.
- Close the dialog with the small box in its top-left corner, by pressing
  **Escape**, or by pressing **Option + M** again. You can drag the dialog by
  its title bar.

If Ollama isn't available, he tells you that his brain is unplugged instead
of answering.

### Perching

Turn on **Perch on Active Window** in his menu and he sits on the top edge of
whatever window you're using. He reads the *Daily Bit*, checks his watch, and
takes a nap if your Mac has been idle for 2 minutes. He hides when the window
fills the whole screen.

## 7. The menu

**Right-click** the hat (or **Control-click** it) to open his menu:

| Item | What it does |
| --- | --- |
| **Ask Mr. Macintosh...** | Opens the question dialog (Option + M) |
| **Peek Out Now** | Makes him pop out right away |
| **Perch on Active Window** | Tickbox: he sits on top of your active window |
| **Sound Effects** | Tickbox: the Sosumi alert when he appears and a floppy-drive click in the dialog |
| **Mr. MacinTalk** | Tickbox: he reads his pop-ups and answers out loud (see [section 8](#8-mr-macintalk-hearing-him-speak)) |
| **How Often He Appears** | Often (1 in 100), Classic (1 in 1,000), or Rare (1 in 10,000) |
| **Brain: ...** | Shows which model he's using, or why he's offline |
| **Check Ollama...** | Checks for Ollama now. Only shown when his brain isn't ready. |
| **Allow Typing & Shortcut Access...** | Opens the Accessibility settings. Only shown when permission is missing. |
| **Open Settings File** | Opens his settings file in TextEdit |
| **Open User Manual** | Opens this manual |
| **Quit Mr. Macintosh** | Quits him (Command + Q) |

Changes made in the menu are saved straight away.

## 8. Mr. MacinTalk (hearing him speak)

Named after the Mac's original 1984 speech software, **Mr. MacinTalk** makes
him say his lines out loud.

- Turn it on or off with the **Mr. MacinTalk** tickbox in his menu. When you
  turn it on, he says hello so you know it's working.
- When it's on, he speaks every pop-up line and every answer in the question
  dialog.
- He uses **Fred**, the voice from the original MacinTalk, if your Mac has it.
  Otherwise he uses your Mac's default voice. You can change the default voice
  in **System Settings > Accessibility > Spoken Content**.
- A new line cuts off the one before it. Closing the question dialog stops
  him mid-sentence.
- It's **off** by default. The setting is `macintalk_enabled` in the settings
  file.
- Speech plays even when **Sound Effects** is off. The two tickboxes are
  separate.

In the Terminal commands (`--chat` and `--peek`), he speaks too when
Mr. MacinTalk is on. On Linux this needs `espeak`, `espeak-ng`, or `spd-say`
to be installed.

## 9. The settings file

The menu covers the common options. Everything else is in a settings file:

`~/Library/Application Support/MrMacintosh/config.json`

Open it with **Open Settings File** in his menu. Edit the values, save the
file, then quit and restart him.

| Setting | Default | What it means |
| --- | --- | --- |
| `rarity` | `1000` | His odds of appearing for each event (1 in this number) |
| `cooldown_seconds` | `300` | Shortest time between two pop-ups, in seconds |
| `late_night_boost` | `3.0` | How much likelier he is to appear when you type between midnight and 5 a.m. |
| `popup_seconds` | `6.0` | How long a pop-up stays on screen |
| `popup_scale` | `1` | Size of his pop-ups (2 = twice as big) |
| `perch_scale` | `1` | Size of him when perching |
| `perch_enabled` | `false` | Perch on the active window |
| `nap_after_seconds` | `120` | Idle time before he naps while perching |
| `sounds_enabled` | `true` | Sound effects |
| `macintalk_enabled` | `false` | Mr. MacinTalk: speak his lines out loud |
| `ollama_url` | `http://localhost:11434` | Where Ollama is running |
| `ollama_model` | `llama3.2` | The model he thinks with |
| `ollama_notice_dismissed` | `false` | Set to `true` by **Don't Remind Me** on the Ollama notice. Set it back to `false` to see the notice again. |
| `weather_enabled` | `false` | Let him mention the weather |
| `weather_location` | *(empty)* | Your town for the weather, for example `Cupertino`. Empty means a guess based on your internet connection. |
| `share_battery` | `true` | He may mention your battery |
| `share_active_app` | `true` | He may mention the app you're using |
| `share_clipboard_type` | `true` | He may mention what *kind* of thing is on your clipboard |

If the file gets damaged, he uses the defaults. To reset everything, quit
him, delete `config.json`, and start him again.

### The authentic font

For the true 1984 look, use a Chicago-style font such as **ChicagoFLF**:

- For the question dialog, double-click the font file and click **Install**.
- For his pop-up speech bubbles, also copy the `.ttf` file into
  `mr_macintosh/assets/fonts/`.

Without it he uses Geneva or Monaco.

## 10. Making him a real app that starts with your Mac

Instead of starting him from Terminal each time, you can build a normal Mac
app:

```bash
source .venv/bin/activate
pip install py2app
python setup.py py2app
open dist
```

1. Drag **Mr. Macintosh.app** from the `dist` folder into **Applications**.
2. Open it. He appears in the menu bar with no Dock icon.
3. To start him every time you log in, go to
   **System Settings > General > Login Items** and add **Mr. Macintosh**.
4. Give **Mr. Macintosh** Accessibility permission (see
   [section 5](#5-giving-him-permission-to-notice-your-typing)).

The built app includes a copy of this manual.

## 11. Using him from the Terminal

These commands work on any computer, including Windows and Linux:

| Command | What it does |
| --- | --- |
| `python3 -m mr_macintosh` | Starts him in the menu bar (Mac only) |
| `python3 -m mr_macintosh --chat` | Chat with him in the Terminal. Type `quit` to leave. |
| `python3 -m mr_macintosh --peek` | He makes one remark and exits |
| `python3 -m mr_macintosh --setup` | Checks Ollama. Offers to start it or download a model; if it isn't installed, points you here. |
| `python3 -m mr_macintosh --preview out` | Saves sample pictures of him in a folder called `out` |
| `python3 -m mr_macintosh --odds 20000` | Simulates 20,000 events to show how often he'd appear |
| `python3 -m mr_macintosh --version` | Shows the version |

## 12. Privacy

- Everything runs on your own computer. His thinking happens in Ollama, on
  your Mac. Nothing is sent to a cloud AI service.
- The only internet request he makes is for the weather, and only if you turn
  on `weather_enabled`.
- He looks at your battery, the name of the active app, the time, and the
  *kind* of thing on your clipboard. Each of these can be turned off in the
  settings file.
- He counts keystrokes to notice typing bursts. He never records which keys
  you press.
- He never reads clipboard contents, files, or window contents.

## 13. Troubleshooting

**The hat doesn't appear in the menu bar.**
Your menu bar may be full. Quit an app that has a menu bar icon, or hold
**Command** and drag other icons to make room. Also check the Terminal window
for error messages.

**He says his brain is unplugged.**
Ollama isn't running or has no model.

1. Is Ollama installed? Look for it in Applications. If it's missing, follow
   [section 3](#3-installing-ollama-his-brain).
2. Is it running? Open it from Applications and look for the llama icon in
   the menu bar. If you installed the version without the app through
   Homebrew, run `brew services start ollama`.
3. Does it have a model? In Terminal, run `ollama list`. If the list is
   empty, run `ollama pull llama3.2`.
4. Choose **Check Ollama...** from his menu.

**The Ollama notice stopped appearing and I want it back.**
Open the settings file, set `ollama_notice_dismissed` to `false`, save, and
restart him. Or choose **Check Ollama...** from his menu at any time.

**Terminal says `command not found: brew`.**
Homebrew isn't installed, or Terminal can't find it yet. Follow
[Installing Homebrew](#installing-homebrew), including step 6, then close and
reopen Terminal.

**Option + M does nothing, or he never reacts to typing.**
He needs Accessibility permission. See
[section 5](#5-giving-him-permission-to-notice-your-typing). Restart him
after granting it.

**I never see him pop up.**
That's partly the point; he's rare. Choose **Peek Out Now** to check he's
working, or set **How Often He Appears** to **Often (1 in 100)**.

**Mr. MacinTalk is on but I can't hear him.**
Check that your Mac's volume is up and not muted. Test speech in Terminal
with `say hello`. If that's silent too, check
**System Settings > Accessibility > Spoken Content**.

**His answers are slow.**
The first answer after a while is slower because Ollama has to load the model
into memory. A Mac with Apple silicon (M1 or later) and at least 8 GB of
memory works best. A smaller model can help; for example, run
`ollama pull llama3.2:1b` and set `ollama_model` to `llama3.2:1b`.

**`pip install` fails.**
Make sure you ran `source .venv/bin/activate` first and that
`python3 --version` shows 3.10 or later.

## 14. Removing Mr. Macintosh

1. Quit him from his menu.
2. Delete the `mr-macintosh` folder and, if you built it,
   **Mr. Macintosh.app** from Applications.
3. Delete his settings folder: `~/Library/Application Support/MrMacintosh`.
4. If you added him to Login Items or Accessibility, remove him there too.

Ollama is a separate program. To remove it:

- **Installed from the website:** quit it and drag **Ollama** from
  Applications to the Trash.
- **Installed with Homebrew:** run `brew uninstall --cask ollama-app`, or
  `brew services stop ollama` then `brew uninstall ollama` for the version
  without the app.

Then delete the `~/.ollama` folder, which holds the downloaded models.
