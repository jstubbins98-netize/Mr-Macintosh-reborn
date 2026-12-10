"""The macOS menu bar app (PyObjC / AppKit).

Pieces:
- StatusIcon: the tiny hat in the menu bar. Click to talk, right-click for the menu.
- PopupWindow: a click-through, transparent window where he peeks out under
  the menu bar, gestures, says one line, and vanishes.
- PerchWindow: optional; he sits on the top edge of the active window and
  reads the paper, checks his watch, or naps when the Mac is idle.
- ChatDialog: a System 1 style dialog for asking him questions.
- Watchers: app switches, wake from sleep, menu bar clicks, typing bursts,
  and the Option+M shortcut, all feeding the probability engine.
"""

from __future__ import annotations

import io
import random
import subprocess
import threading
import time

import objc
import Quartz
from AppKit import (
    NSApp,
    NSApplication,
    NSAlert,
    NSAlertFirstButtonReturn,
    NSAlertSecondButtonReturn,
    NSApplicationActivationPolicyAccessory,
    NSAttributedString,
    NSBackingStoreBuffered,
    NSBezierPath,
    NSButton,
    NSColor,
    NSEvent,
    NSEventMaskKeyDown,
    NSEventMaskLeftMouseDown,
    NSEventMaskLeftMouseUp,
    NSEventMaskRightMouseUp,
    NSEventModifierFlagControl,
    NSEventModifierFlagDeviceIndependentFlagsMask,
    NSEventModifierFlagOption,
    NSEventTypeRightMouseUp,
    NSFloatingWindowLevel,
    NSFocusRingTypeNone,
    NSFont,
    NSFontAttributeName,
    NSForegroundColorAttributeName,
    NSImage,
    NSImageScaleNone,
    NSImageView,
    NSMakeRect,
    NSMenu,
    NSMenuItem,
    NSNoBorder,
    NSOffState,
    NSOnState,
    NSPanel,
    NSScreen,
    NSScrollView,
    NSStatusBar,
    NSStatusWindowLevel,
    NSTextField,
    NSTextView,
    NSVariableStatusItemLength,
    NSView,
    NSViewWidthSizable,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorStationary,
    NSWindowStyleMaskBorderless,
    NSWindowStyleMaskNonactivatingPanel,
    NSWorkspace,
    NSWorkspaceDidActivateApplicationNotification,
    NSWorkspaceDidWakeNotification,
)
from Foundation import NSData, NSObject, NSURL
from PyObjCTools import AppHelper

from . import APP_NAME, sprites
from .brain import OFFLINE_ANSWER, Brain, BrainUnavailable, Message
from .config import Settings
from .context import gather
from .engine import EVENT_LABELS, ProbabilityEngine
from . import ollama_setup
from .sounds import Sounds
from .speech import Speaker

KEY_M = 46
KEY_ESCAPE = 53
TYPING_BURST = 30  # keystrokes that count as one "typing" event


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def backing_scale() -> int:
    screen = NSScreen.mainScreen() or NSScreen.screens()[0]
    return max(1, int(round(screen.backingScaleFactor())))


def to_nsimage(img, backing: int | None = None) -> NSImage:
    """Convert a Pillow image to an NSImage that stays pixel-crisp on Retina."""
    backing = backing or backing_scale()
    big = sprites.scale(img, backing)
    buf = io.BytesIO()
    big.save(buf, format="PNG")
    data = NSData.dataWithBytes_length_(buf.getvalue(), len(buf.getvalue()))
    ns = NSImage.alloc().initWithData_(data)
    ns.setSize_((img.width, img.height))
    return ns


def retro_font(size: float = 12.0) -> NSFont:
    for name in ("ChicagoFLF", "Chicago", "Geneva", "Monaco"):
        f = NSFont.fontWithName_size_(name, size)
        if f is not None:
            return f
    return NSFont.systemFontOfSize_(size)


def primary_screen():
    return NSScreen.screens()[0]


class Target(NSObject):
    """Bridges an Objective-C target/action or notification to a Python callable."""

    def initWithCallback_(self, callback):
        self = objc.super(Target, self).init()
        if self is None:
            return None
        self.callback = callback
        return self

    def fire_(self, sender):
        self.callback(sender)


_targets: list = []


def target(callback) -> Target:
    t = Target.alloc().initWithCallback_(callback)
    _targets.append(t)  # keep a strong reference
    return t


def overlay_panel(width: float, height: float, level: int) -> NSPanel:
    """A transparent, click-through window that floats on every Space."""
    panel = NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
        NSMakeRect(0, 0, width, height),
        NSWindowStyleMaskBorderless | NSWindowStyleMaskNonactivatingPanel,
        NSBackingStoreBuffered,
        False,
    )
    panel.setOpaque_(False)
    panel.setBackgroundColor_(NSColor.clearColor())
    panel.setHasShadow_(False)
    panel.setLevel_(level)
    panel.setIgnoresMouseEvents_(True)
    panel.setHidesOnDeactivate_(False)
    panel.setCollectionBehavior_(
        NSWindowCollectionBehaviorCanJoinAllSpaces
        | NSWindowCollectionBehaviorStationary
        | NSWindowCollectionBehaviorFullScreenAuxiliary
    )
    view = NSImageView.alloc().initWithFrame_(NSMakeRect(0, 0, width, height))
    view.setImageScaling_(NSImageScaleNone)
    panel.setContentView_(view)
    return panel


class FramePlayer:
    """Plays (image, seconds) frames in a window using run-loop timers."""

    def __init__(self, panel: NSPanel):
        self.panel = panel
        self.generation = 0

    def stop(self) -> None:
        self.generation += 1

    def play(self, frames, on_done=None, loop: bool = False) -> None:
        self.generation += 1
        gen = self.generation

        def step(i: int) -> None:
            if gen != self.generation:
                return
            if i >= len(frames):
                if loop:
                    step(0)
                elif on_done:
                    on_done()
                return
            image, seconds = frames[i]
            self.panel.contentView().setImage_(image)
            AppHelper.callLater(max(seconds, 0.01), step, i + 1)

        step(0)


# ---------------------------------------------------------------------------
# Pop-up: he peeks out from under the menu bar
# ---------------------------------------------------------------------------

class PopupController:
    def __init__(self, settings: Settings, sounds: Sounds, speaker: Speaker):
        self.settings = settings
        self.sounds = sounds
        self.speaker = speaker
        self.panel = overlay_panel(10, 10, NSStatusWindowLevel + 1)
        self.player = FramePlayer(self.panel)
        self.showing = False

    def show(self, text: str) -> None:
        if self.showing:
            return
        self.showing = True
        gesture = random.choice(["wave", "hat"])
        raw = sprites.popup_frames(text, gesture, self.settings.popup_scale)
        backing = backing_scale()
        frames = []
        for i, (img, secs) in enumerate(raw):
            if secs == 0.0:  # the hold frame
                secs = self.settings.popup_seconds
            frames.append((to_nsimage(img, backing), secs))
        w, h = raw[0][0].size

        screen = primary_screen()
        vf = screen.visibleFrame()
        top = vf.origin.y + vf.size.height
        min_x = vf.origin.x + 40
        max_x = max(min_x, vf.origin.x + vf.size.width - w - 40)
        x = random.uniform(min_x, max_x)
        self.panel.setFrame_display_(NSMakeRect(x, top - h, w, h), False)
        self.panel.contentView().setFrame_(NSMakeRect(0, 0, w, h))
        self.panel.orderFrontRegardless()
        self.sounds.play("Sosumi")
        AppHelper.callLater(0.6, self.speaker.say, text)  # after he slides into view

        def done() -> None:
            self.panel.orderOut_(None)
            self.showing = False

        self.player.play(frames, on_done=done)


# ---------------------------------------------------------------------------
# Perch: he sits on the edge of the active window
# ---------------------------------------------------------------------------

def frontmost_window_bounds():
    """Bounds of the frontmost app's main window, top-left origin, or None."""
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    if app is None:
        return None
    pid = app.processIdentifier()
    infos = Quartz.CGWindowListCopyWindowInfo(
        Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements,
        Quartz.kCGNullWindowID,
    ) or []
    for info in infos:
        if info.get("kCGWindowOwnerPID") != pid or info.get("kCGWindowLayer") != 0:
            continue
        b = info.get("kCGWindowBounds")
        if b and b["Width"] >= 240 and b["Height"] >= 120:
            return b
    return None


def seconds_idle() -> float:
    return Quartz.CGEventSourceSecondsSinceLastEventType(
        Quartz.kCGEventSourceStateCombinedSessionState, Quartz.kCGAnyInputEventType
    )


class PerchController:
    ACTIVITY_SECONDS = 25

    def __init__(self, settings: Settings):
        self.settings = settings
        self.panel = overlay_panel(sprites.PERCH_W, sprites.PERCH_H, NSFloatingWindowLevel)
        self.player = FramePlayer(self.panel)
        self.activity: str | None = None
        self.activity_started = 0.0
        self.running = False
        self._frames_cache: dict[str, list] = {}

    def frames(self, activity: str):
        if activity not in self._frames_cache:
            backing = backing_scale()
            self._frames_cache[activity] = [
                (to_nsimage(img, backing), secs)
                for img, secs in sprites.perch_frames(activity, self.settings.perch_scale)
            ]
        return self._frames_cache[activity]

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self.tick()

    def stop(self) -> None:
        self.running = False
        self.activity = None
        self.player.stop()
        self.panel.orderOut_(None)

    def choose_activity(self) -> str:
        if seconds_idle() >= self.settings.nap_after_seconds:
            return "nap"
        if self.activity in (None, "nap") or time.monotonic() - self.activity_started > self.ACTIVITY_SECONDS:
            options = ["idle", "reading", "watch"]
            if self.activity in options:
                options.remove(self.activity)
            return random.choice(options)
        return self.activity

    def tick(self) -> None:
        if not self.running:
            return
        self.place()
        wanted = self.choose_activity()
        if wanted != self.activity:
            self.activity = wanted
            self.activity_started = time.monotonic()
            self.player.play(self.frames(wanted), loop=True)
        AppHelper.callLater(0.5, self.tick)

    def place(self) -> None:
        bounds = frontmost_window_bounds()
        scale = self.settings.perch_scale
        w, h = sprites.PERCH_W * scale, sprites.PERCH_H * scale
        if bounds is None:
            self.panel.orderOut_(None)
            return
        screen_h = primary_screen().frame().size.height
        window_top = screen_h - bounds["Y"]  # convert to bottom-left origin
        # Sit with the coat tucked behind the title bar.
        y = window_top - h * 0.35
        x = bounds["X"] + bounds["Width"] - w - 40
        vf = primary_screen().visibleFrame()
        if y + h > vf.origin.y + vf.size.height:  # no room above a full-height window
            self.panel.orderOut_(None)
            return
        self.panel.setFrame_display_(NSMakeRect(x, y, w, h), False)
        self.panel.contentView().setFrame_(NSMakeRect(0, 0, w, h))
        self.panel.orderFrontRegardless()


# ---------------------------------------------------------------------------
# System 1 style chat dialog
# ---------------------------------------------------------------------------

class KeyPanel(NSPanel):
    def canBecomeKeyWindow(self):
        return True

    def canBecomeMainWindow(self):
        return True


class RetroButton(NSButton):
    """A rounded black-and-white button; the default button gets the thick ring."""

    def drawRect_(self, rect):
        b = self.bounds()
        is_default = getattr(self, "is_default", False)
        inset = 4 if is_default else 1
        body = NSMakeRect(inset, inset, b.size.width - inset * 2, b.size.height - inset * 2)
        radius = body.size.height / 2.6
        if is_default:
            ring = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                NSMakeRect(1.5, 1.5, b.size.width - 3, b.size.height - 3), radius + 3, radius + 3
            )
            ring.setLineWidth_(3)
            NSColor.blackColor().set()
            ring.stroke()
        path = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(body, radius, radius)
        pressed = self.isHighlighted()
        (NSColor.blackColor() if pressed else NSColor.whiteColor()).set()
        path.fill()
        NSColor.blackColor().set()
        path.setLineWidth_(1)
        path.stroke()
        attrs = {
            NSFontAttributeName: retro_font(12),
            NSForegroundColorAttributeName: NSColor.whiteColor() if pressed else NSColor.blackColor(),
        }
        title = NSAttributedString.alloc().initWithString_attributes_(self.title(), attrs)
        size = title.size()
        title.drawAtPoint_(((b.size.width - size.width) / 2, (b.size.height - size.height) / 2))


class DialogView(NSView):
    """Draws the double-bordered dialog, striped title bar, and close box."""

    def isFlipped(self):
        return True

    def drawRect_(self, rect):
        b = self.bounds()
        w, h = b.size.width, b.size.height
        NSColor.whiteColor().set()
        NSBezierPath.fillRect_(b)
        NSColor.blackColor().set()
        # Outer frame plus the classic inner thick frame.
        NSBezierPath.setDefaultLineWidth_(1)
        NSBezierPath.strokeRect_(NSMakeRect(0.5, 0.5, w - 1, h - 1))
        inner = NSBezierPath.bezierPathWithRect_(NSMakeRect(4, 4, w - 8, h - 8))
        inner.setLineWidth_(2)
        inner.stroke()
        # Striped title bar.
        for y in range(10, 24, 2):
            NSBezierPath.fillRect_(NSMakeRect(8, y, w - 16, 1))
        title_attrs = {NSFontAttributeName: retro_font(12), NSForegroundColorAttributeName: NSColor.blackColor()}
        title = NSAttributedString.alloc().initWithString_attributes_(APP_NAME, title_attrs)
        ts = title.size()
        box = NSMakeRect((w - ts.width) / 2 - 8, 8, ts.width + 16, 17)
        NSColor.whiteColor().set()
        NSBezierPath.fillRect_(box)
        title.drawAtPoint_(((w - ts.width) / 2, 8 + (17 - ts.height) / 2))
        # Close box.
        NSColor.whiteColor().set()
        NSBezierPath.fillRect_(NSMakeRect(14, 9, 15, 15))
        NSColor.blackColor().set()
        NSBezierPath.strokeRect_(NSMakeRect(16.5, 10.5, 11, 11))
        # Line under the title bar.
        NSBezierPath.fillRect_(NSMakeRect(4, 28, w - 8, 1))
        # Frames around the transcript and the input field.
        for frame in getattr(self, "boxed_frames", []):
            NSBezierPath.strokeRect_(NSMakeRect(
                frame.origin.x - 2.5, frame.origin.y - 2.5, frame.size.width + 5, frame.size.height + 5
            ))

    def mouseDown_(self, event):
        p = self.convertPoint_fromView_(event.locationInWindow(), None)
        if 14 <= p.x <= 29 and 9 <= p.y <= 24:
            self.window().orderOut_(None)
            return
        self.window().performWindowDragWithEvent_(event)


class ChatDialog:
    W, H = 440, 360

    def __init__(self, brain: Brain, settings: Settings, sounds: Sounds, speaker: Speaker):
        self.brain = brain
        self.settings = settings
        self.sounds = sounds
        self.speaker = speaker
        self.history: list[Message] = []
        self.busy = False
        self.font = retro_font(12)
        self._build()

    def _build(self) -> None:
        W, H = self.W, self.H
        panel = KeyPanel.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(0, 0, W, H), NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
        )
        panel.setLevel_(NSFloatingWindowLevel)
        panel.setHasShadow_(True)
        panel.setReleasedWhenClosed_(False)
        panel.setCollectionBehavior_(NSWindowCollectionBehaviorCanJoinAllSpaces)
        view = DialogView.alloc().initWithFrame_(NSMakeRect(0, 0, W, H))
        panel.setContentView_(view)

        head = sprites.base_sprite().crop((10, 0, 90, 78))
        head_view = NSImageView.alloc().initWithFrame_(NSMakeRect(14, 40, 80, 78))
        head_view.setImageScaling_(NSImageScaleNone)
        head_view.setImage_(to_nsimage(head))
        view.addSubview_(head_view)

        tx_frame = NSMakeRect(106, 42, W - 124, H - 120)
        scroll = NSScrollView.alloc().initWithFrame_(tx_frame)
        scroll.setHasVerticalScroller_(True)
        scroll.setBorderType_(NSNoBorder)
        cs = scroll.contentSize()
        tv = NSTextView.alloc().initWithFrame_(NSMakeRect(0, 0, cs.width, cs.height))
        tv.setMinSize_((0, cs.height))
        tv.setMaxSize_((1e7, 1e7))
        tv.setVerticallyResizable_(True)
        tv.setHorizontallyResizable_(False)
        tv.setAutoresizingMask_(NSViewWidthSizable)
        tv.textContainer().setContainerSize_((cs.width, 1e7))
        tv.textContainer().setWidthTracksTextView_(True)
        tv.setEditable_(False)
        tv.setSelectable_(True)
        tv.setBackgroundColor_(NSColor.whiteColor())
        scroll.setDocumentView_(tv)
        view.addSubview_(scroll)

        field_frame = NSMakeRect(18, H - 58, W - 120, 22)
        field = NSTextField.alloc().initWithFrame_(field_frame)
        field.setBezeled_(False)
        field.setBordered_(False)
        field.setDrawsBackground_(True)
        field.setBackgroundColor_(NSColor.whiteColor())
        field.setTextColor_(NSColor.blackColor())
        field.setFocusRingType_(NSFocusRingTypeNone)
        field.setFont_(self.font)
        field.setPlaceholderString_("Ask me anything...")
        field.setTarget_(target(lambda _s: self.submit()))
        field.setAction_("fire:")
        view.addSubview_(field)

        button = RetroButton.alloc().initWithFrame_(NSMakeRect(W - 92, H - 64, 74, 34))
        button.is_default = True
        button.setTitle_("Ask")
        button.setTarget_(target(lambda _s: self.submit()))
        button.setAction_("fire:")
        view.addSubview_(button)

        view.boxed_frames = [tx_frame, field_frame]
        self.panel, self.view, self.transcript, self.field = panel, view, tv, field
        self._say(APP_NAME, "Well, hello. You found me. What's on your mind?")

    # -- transcript ------------------------------------------------------------

    def _append(self, text: str) -> None:
        attrs = {NSFontAttributeName: self.font, NSForegroundColorAttributeName: NSColor.blackColor()}
        s = NSAttributedString.alloc().initWithString_attributes_(text, attrs)
        storage = self.transcript.textStorage()
        storage.appendAttributedString_(s)
        self.transcript.scrollRangeToVisible_((storage.length(), 0))

    def _say(self, who: str, text: str) -> None:
        self._append(f"{who}:\n")
        self._append(text + "\n\n")

    # -- actions ---------------------------------------------------------------

    def toggle(self) -> None:
        if self.panel.isVisible() and self.panel.isKeyWindow():
            self.panel.orderOut_(None)
        else:
            self.show()

    def show(self) -> None:
        if not self.panel.isVisible():
            screen = primary_screen().visibleFrame()
            x = screen.origin.x + screen.size.width - self.W - 24
            y = screen.origin.y + screen.size.height - self.H - 12
            self.panel.setFrameOrigin_((x, y))
            self.sounds.play("floppy")
        NSApp.activateIgnoringOtherApps_(True)
        self.panel.makeKeyAndOrderFront_(None)
        self.panel.makeFirstResponder_(self.field)

    def hide(self) -> None:
        self.panel.orderOut_(None)
        self.speaker.stop()

    def submit(self) -> None:
        question = str(self.field.stringValue()).strip()
        if not question or self.busy:
            return
        self.field.setStringValue_("")
        self._say("You", question)
        self._append("(thinking...)\n")
        self.busy = True
        self.sounds.play("floppy")
        ctx = gather(self.settings)

        def work() -> None:
            try:
                answer = self.brain.ask(question, self.history, ctx)
                ok = True
            except BrainUnavailable as exc:
                answer = f"{OFFLINE_ANSWER}\n({exc})"
                ok = False
            AppHelper.callAfter(self._finish, question, answer, ok)

        threading.Thread(target=work, daemon=True).start()

    def _finish(self, question: str, answer: str, ok: bool) -> None:
        storage = self.transcript.textStorage()
        marker = "(thinking...)\n"
        text = str(storage.string())
        if text.endswith(marker):
            storage.deleteCharactersInRange_((len(text) - len(marker), len(marker)))
        self._say(APP_NAME, answer)
        self.speaker.say(answer)
        if ok:
            self.history += [Message("user", question), Message("assistant", answer)]
        self.busy = False


# ---------------------------------------------------------------------------
# The app
# ---------------------------------------------------------------------------

class MrMacintoshApp:
    def __init__(self):
        self.settings = Settings.load()
        self.sounds = Sounds(self.settings.sounds_enabled)
        self.speaker = Speaker(self.settings.macintalk_enabled)
        self.brain = Brain(self.settings)
        self.engine = ProbabilityEngine(self.settings)
        self.popup = PopupController(self.settings, self.sounds, self.speaker)
        self.perch = PerchController(self.settings)
        self.dialog = ChatDialog(self.brain, self.settings, self.sounds, self.speaker)
        self.keystrokes = 0
        self.fetching = False
        self.monitors: list = []
        self.setting_up = False

    # -- appearance --------------------------------------------------------

    def appear(self, trigger: str | None = None) -> None:
        if self.fetching or self.popup.showing:
            return
        self.fetching = True

        def work() -> None:
            ctx = gather(self.settings, EVENT_LABELS.get(trigger or "", None))
            text = self.brain.quip(ctx)
            AppHelper.callAfter(self._show_popup, text)

        threading.Thread(target=work, daemon=True).start()

    def _show_popup(self, text: str) -> None:
        self.fetching = False
        self.popup.show(text)

    def on_event(self, kind: str) -> None:
        if self.engine.roll(kind):
            self.appear(kind)

    # -- menu bar ------------------------------------------------------------

    def build_status_item(self) -> None:
        self.status_item = NSStatusBar.systemStatusBar().statusItemWithLength_(NSVariableStatusItemLength)
        icon = to_nsimage(sprites.menu_bar_icon(18 * backing_scale()), 1)
        icon.setSize_((icon.size().width / backing_scale(), 18))
        icon.setTemplate_(True)
        button = self.status_item.button()
        button.setImage_(icon)
        button.setToolTip_(f"{APP_NAME} (click to talk, right-click for options)")
        button.setTarget_(target(lambda _s: self.status_clicked()))
        button.setAction_("fire:")
        button.sendActionOn_(NSEventMaskLeftMouseUp | NSEventMaskRightMouseUp)
        self.menu = self.build_menu()

    def status_clicked(self) -> None:
        event = NSApp.currentEvent()
        right = event is not None and (
            event.type() == NSEventTypeRightMouseUp or event.modifierFlags() & NSEventModifierFlagControl
        )
        if right:
            self.refresh_menu()
            self.status_item.setMenu_(self.menu)
            self.status_item.button().performClick_(None)
            self.status_item.setMenu_(None)
        else:
            self.dialog.toggle()

    def _item(self, title: str, callback, key: str = "") -> NSMenuItem:
        item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(title, "fire:", key)
        item.setTarget_(target(lambda _s: callback()))
        return item

    def build_menu(self) -> NSMenu:
        menu = NSMenu.alloc().init()
        menu.setAutoenablesItems_(False)
        ask = self._item("Ask Mr. Macintosh...", self.dialog.show, "m")
        ask.setKeyEquivalentModifierMask_(NSEventModifierFlagOption)
        menu.addItem_(ask)
        menu.addItem_(self._item("Peek Out Now", self.peek_now))
        menu.addItem_(NSMenuItem.separatorItem())

        self.perch_item = self._item("Perch on Active Window", self.toggle_perch)
        menu.addItem_(self.perch_item)
        self.sound_item = self._item("Sound Effects", self.toggle_sounds)
        menu.addItem_(self.sound_item)
        self.macintalk_item = self._item("Mr. MacinTalk", self.toggle_macintalk)
        self.macintalk_item.setToolTip_("Read his pop-ups and answers out loud")
        menu.addItem_(self.macintalk_item)

        rarity_menu = NSMenu.alloc().init()
        self.rarity_items = {}
        for n, label in ((100, "Often (1 in 100)"), (1000, "Classic (1 in 1,000)"), (10000, "Rare (1 in 10,000)")):
            item = self._item(label, lambda n=n: self.set_rarity(n))
            rarity_menu.addItem_(item)
            self.rarity_items[n] = item
        rarity = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("How Often He Appears", None, "")
        rarity.setSubmenu_(rarity_menu)
        menu.addItem_(rarity)

        menu.addItem_(NSMenuItem.separatorItem())
        self.brain_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Brain: checking...", None, "")
        self.brain_item.setEnabled_(False)
        menu.addItem_(self.brain_item)
        self.setup_item = self._item("Check Ollama...", lambda: self.offer_ollama_setup(explicit=True))
        menu.addItem_(self.setup_item)
        self.access_item = self._item("Allow Typing & Shortcut Access...", self.open_accessibility)
        menu.addItem_(self.access_item)
        menu.addItem_(self._item("Open Settings File", self.open_settings))
        menu.addItem_(self._item("Open User Manual", self.open_manual))
        menu.addItem_(NSMenuItem.separatorItem())
        menu.addItem_(self._item("Quit Mr. Macintosh", lambda: NSApp.terminate_(None), "q"))
        return menu

    def refresh_menu(self) -> None:
        s = self.settings
        self.perch_item.setState_(NSOnState if s.perch_enabled else NSOffState)
        self.sound_item.setState_(NSOnState if s.sounds_enabled else NSOffState)
        self.macintalk_item.setState_(NSOnState if s.macintalk_enabled else NSOffState)
        for n, item in self.rarity_items.items():
            item.setState_(NSOnState if s.rarity == n else NSOffState)
        self.access_item.setHidden_(accessibility_trusted(prompt=False))

        def check() -> None:
            if self.setting_up:
                return
            try:
                label, ready = f"Brain: {self.brain.model()} (local)", True
            except BrainUnavailable:
                label, ready = "Brain: offline (" + ollama_setup.check(self.settings).describe() + ")", False
            AppHelper.callAfter(self.brain_item.setTitle_, label)
            AppHelper.callAfter(self.setup_item.setHidden_, ready)

        threading.Thread(target=check, daemon=True).start()

    # -- menu actions --------------------------------------------------------

    def peek_now(self) -> None:
        self.engine.mark_shown()
        self.appear(None)

    def toggle_perch(self) -> None:
        self.settings.perch_enabled = not self.settings.perch_enabled
        self.settings.save()
        (self.perch.start if self.settings.perch_enabled else self.perch.stop)()

    def toggle_sounds(self) -> None:
        self.settings.sounds_enabled = not self.settings.sounds_enabled
        self.sounds.enabled = self.settings.sounds_enabled
        self.settings.save()

    def toggle_macintalk(self) -> None:
        self.settings.macintalk_enabled = not self.settings.macintalk_enabled
        self.speaker.enabled = self.settings.macintalk_enabled
        self.settings.save()
        if self.settings.macintalk_enabled:
            self.speaker.say("Hello. I am Mr. MacinTalk.")
        else:
            self.speaker.stop()

    def set_rarity(self, n: int) -> None:
        self.settings.rarity = n
        self.settings.save()

    def open_settings(self) -> None:
        subprocess.Popen(["open", "-t", str(Settings.path())])

    def open_manual(self) -> None:
        path = ollama_setup.manual_path()
        if not path.exists():
            self._alert("Manual not found", f"Expected it at {path}.")
            return
        subprocess.Popen(["open", "-t", str(path)])

    def open_accessibility(self) -> None:
        accessibility_trusted(prompt=True)
        url = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
        NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(url))

    # -- Ollama setup --------------------------------------------------------

    def offer_ollama_setup(self, explicit: bool = False) -> None:
        """Check for Ollama in the background. Never installs it."""
        if self.setting_up:
            return

        def work() -> None:
            status = ollama_setup.check(self.settings)
            AppHelper.callAfter(self._ask_about_ollama, status, explicit)

        threading.Thread(target=work, daemon=True).start()

    def _ask_about_ollama(self, status, explicit: bool) -> None:
        if status.ready:
            if explicit:
                self._alert("Ollama is ready", "Mr. Macintosh's brain is already plugged in.")
            return
        if status.installed and not status.running:
            # Already installed: just start it, no need to ask.
            self._run_setup("Starting Ollama...")
            return
        if not status.installed:
            if self.settings.ollama_notice_dismissed and not explicit:
                return
            self._ollama_missing_notice()
            return

        alert = NSAlert.alloc().init()
        alert.setMessageText_("Ollama needs a language model")
        alert.setInformativeText_(
            f"Ollama is running but has no models. Download {self.settings.ollama_model} "
            "now? (about 2 GB, one time only)"
        )
        alert.addButtonWithTitle_("Download")
        alert.addButtonWithTitle_("Not Now")
        alert.setIcon_(self._alert_icon())
        NSApp.activateIgnoringOtherApps_(True)
        if alert.runModal() == NSAlertFirstButtonReturn:
            self._run_setup("Getting Ollama ready...")

    def _ollama_missing_notice(self) -> None:
        """Ollama isn't installed: point to the manual instead of installing it."""
        alert = NSAlert.alloc().init()
        alert.setMessageText_("Ollama isn't installed")
        alert.setInformativeText_(
            "Mr. Macintosh thinks with Ollama, a free program that runs AI models on your Mac. "
            "He won't install it for you.\n\n"
            "The user manual (Manual.md) shows how to install it, step by step. Until then, "
            "his pop-ups use built-in lines and he can't answer questions."
        )
        alert.addButtonWithTitle_("Open Manual")
        alert.addButtonWithTitle_("Not Now")
        alert.addButtonWithTitle_("Don't Remind Me")
        alert.setIcon_(self._alert_icon())
        NSApp.activateIgnoringOtherApps_(True)
        choice = alert.runModal()
        if choice == NSAlertFirstButtonReturn:
            self.open_manual()
        elif choice != NSAlertSecondButtonReturn:  # Don't Remind Me
            self.settings.ollama_notice_dismissed = True
            self.settings.save()

    @staticmethod
    def _alert_icon():
        return to_nsimage(sprites.upper_body(sprites.base_sprite()).crop((0, 0, 119, 100)))

    def _run_setup(self, first_message: str) -> None:
        self.setting_up = True
        self.brain_item.setTitle_(f"Brain: {first_message}")
        self.status_item.button().setToolTip_(first_message)

        def progress(msg: str) -> None:
            AppHelper.callAfter(self.brain_item.setTitle_, f"Brain: {msg}")
            AppHelper.callAfter(self.status_item.button().setToolTip_, msg)

        def work() -> None:
            try:
                ollama_setup.ensure(self.settings, progress)
                AppHelper.callAfter(self._setup_finished, None)
            except ollama_setup.SetupError as exc:
                AppHelper.callAfter(self._setup_finished, str(exc))

        threading.Thread(target=work, daemon=True).start()

    def _setup_finished(self, error: str | None) -> None:
        self.setting_up = False
        self.brain._model = None  # pick up the newly installed model
        self.status_item.button().setToolTip_(f"{APP_NAME} (click to talk, right-click for options)")
        if error:
            self.brain_item.setTitle_("Brain: setup failed")
            self._alert("Ollama setup didn't finish", error)
            return
        self.refresh_menu()
        self._show_popup("There we go. My brain is plugged in.")

    def _alert(self, title: str, text: str) -> None:
        alert = NSAlert.alloc().init()
        alert.setMessageText_(title)
        alert.setInformativeText_(text)
        NSApp.activateIgnoringOtherApps_(True)
        alert.runModal()

    # -- watchers ------------------------------------------------------------

    def install_watchers(self) -> None:
        center = NSWorkspace.sharedWorkspace().notificationCenter()
        center.addObserver_selector_name_object_(
            target(lambda _n: self.on_event("app_switch")), "fire:", NSWorkspaceDidActivateApplicationNotification, None
        )
        center.addObserver_selector_name_object_(
            target(lambda _n: self.on_event("wake")), "fire:", NSWorkspaceDidWakeNotification, None
        )

        def global_handler(event) -> None:
            if event.type() == 1:  # left mouse down
                if NSEvent.mouseLocation().y >= primary_screen().frame().size.height - 26:
                    self.on_event("menu_click")
                return
            if self.is_hotkey(event):
                self.dialog.show()
                return
            self.keystrokes += 1
            if self.keystrokes >= TYPING_BURST:
                self.keystrokes = 0
                self.on_event("typing")

        def local_handler(event):
            if event.type() == 10:  # key down inside our own windows
                if self.is_hotkey(event):
                    self.dialog.toggle()
                    return None
                if event.keyCode() == KEY_ESCAPE and self.dialog.panel.isKeyWindow():
                    self.dialog.hide()
                    return None
            return event

        self.monitors.append(NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
            NSEventMaskKeyDown | NSEventMaskLeftMouseDown, global_handler
        ))
        self.monitors.append(NSEvent.addLocalMonitorForEventsMatchingMask_handler_(NSEventMaskKeyDown, local_handler))

    @staticmethod
    def is_hotkey(event) -> bool:
        flags = event.modifierFlags() & NSEventModifierFlagDeviceIndependentFlagsMask
        return event.keyCode() == KEY_M and (flags & ~0x10000) == NSEventModifierFlagOption  # ignore Caps Lock

    # -- run -----------------------------------------------------------------

    def run(self) -> None:
        app = NSApplication.sharedApplication()
        app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)  # no Dock icon
        self.build_status_item()
        self.install_watchers()
        if not accessibility_trusted(prompt=True):
            print(
                "[Mr. Macintosh] Typing detection and the Option+M shortcut need Accessibility access.\n"
                "                Grant it in System Settings > Privacy & Security > Accessibility,\n"
                "                then restart. Clicking the hat icon always works."
            )
        if self.settings.perch_enabled:
            self.perch.start()
        # A small hello so the user knows he moved in.
        AppHelper.callLater(1.5, lambda: self._show_popup("Hello again. I've been in here since 1982."))
        AppHelper.callLater(9.0, self.offer_ollama_setup)
        AppHelper.runEventLoop(installInterrupt=True)


def accessibility_trusted(prompt: bool) -> bool:
    try:
        from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt  # type: ignore

        return bool(AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: prompt}))
    except Exception:
        return False


def main() -> None:
    MrMacintoshApp().run()
