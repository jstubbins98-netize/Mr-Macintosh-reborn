"""Tests for the parts that run on any operating system."""

import random
import unittest

from mr_macintosh import sprites
from mr_macintosh.brain import Brain, BrainUnavailable, offline_quip
from mr_macintosh.config import Settings
from mr_macintosh.context import Context
from mr_macintosh.engine import ProbabilityEngine
from mr_macintosh import ollama_setup


def is_one_bit(img) -> bool:
    allowed = {sprites.BLACK, sprites.WHITE}
    px = img.load()
    return all(
        px[x, y] in allowed or px[x, y][3] == 0
        for y in range(img.height)
        for x in range(img.width)
    )


class SpriteTests(unittest.TestCase):
    def test_base_sprite_is_one_bit(self):
        self.assertTrue(is_one_bit(sprites.base_sprite()))

    def test_popup_frames_share_one_size(self):
        frames = sprites.popup_frames("A quick test line.", "wave")
        sizes = {img.size for img, _ in frames}
        self.assertEqual(len(sizes), 1)
        self.assertEqual(sum(1 for _, t in frames if t == 0.0), 1)  # exactly one hold frame

    def test_scaling_is_nearest_neighbour(self):
        frame = sprites.popup_frames("Hi.", "hat", scale_factor=2)[12][0]
        self.assertTrue(is_one_bit(frame))

    def test_perch_activities(self):
        for act in ("idle", "reading", "watch", "nap"):
            frames = sprites.perch_frames(act)
            self.assertTrue(frames)
            self.assertEqual(frames[0][0].size, (sprites.PERCH_W, sprites.PERCH_H))


class EngineTests(unittest.TestCase):
    def test_rate_is_about_one_in_rarity(self):
        s = Settings(rarity=1000, cooldown_seconds=0)
        e = ProbabilityEngine(s, rng=random.Random(42))
        hits = sum(e.roll("app_switch") for _ in range(200_000))
        self.assertTrue(150 < hits < 250, hits)

    def test_cooldown_blocks_repeat(self):
        t = [0.0]
        s = Settings(rarity=1, cooldown_seconds=300)
        e = ProbabilityEngine(s, clock=lambda: t[0])
        self.assertTrue(e.roll("menu_click"))
        t[0] = 100
        self.assertFalse(e.roll("menu_click"))
        t[0] = 301
        self.assertTrue(e.roll("menu_click"))


class BrainTests(unittest.TestCase):
    def test_offline_quip_uses_context(self):
        ctx = Context(time_of_day="afternoon", clock="2:00 PM", weekday="Tuesday",
                      battery_percent=5, charging=False)
        random.seed(0)
        lines = {offline_quip(ctx) for _ in range(200)}
        self.assertTrue(any("5%" in line for line in lines))

    def test_unreachable_ollama_raises_on_ask_and_falls_back_on_quip(self):
        brain = Brain(Settings(ollama_url="http://127.0.0.1:9"))
        ctx = Context(time_of_day="morning", clock="9:00 AM", weekday="Monday")
        with self.assertRaises(BrainUnavailable):
            brain.ask("hello?", [])
        self.assertTrue(brain.quip(ctx))


class OllamaSetupTests(unittest.TestCase):
    def test_unreachable_server_is_not_ready(self):
        status = ollama_setup.check(Settings(ollama_url="http://127.0.0.1:9"))
        self.assertFalse(status.running)
        self.assertFalse(status.ready)

    def test_missing_ollama_points_to_manual_and_never_installs(self):
        s = Settings(ollama_url="http://127.0.0.1:9")
        self.assertFalse(hasattr(ollama_setup, "install"))
        self.assertTrue(ollama_setup.manual_path().exists())
        if not ollama_setup.check(s).installed:
            self.assertIn("Manual.md", ollama_setup.not_installed_message())
            with self.assertRaises(ollama_setup.SetupError):
                ollama_setup.ensure(s, progress=lambda _m: None)
            self.assertFalse(ollama_setup.ask_in_terminal(s))


class SpeechTests(unittest.TestCase):
    def test_disabled_speaker_is_silent(self):
        from mr_macintosh import speech

        called = []
        original = speech.speech_command
        speech.speech_command = lambda text: called.append(text)
        try:
            speech.Speaker(enabled=False).say("hello")
        finally:
            speech.speech_command = original
        self.assertEqual(called, [])

    def test_macintalk_off_by_default(self):
        self.assertFalse(Settings().macintalk_enabled)


if __name__ == "__main__":
    unittest.main()
