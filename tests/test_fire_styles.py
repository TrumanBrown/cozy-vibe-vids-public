r"""The fire's styles (scene audio fire_style, 2026-11-24: Truman heard the Enchanter's Tower's synthesized crackle as a
bit high and not natural, and asked for options, Minecraft's own fire among them). Free and offline, about 30 s; the two
Minecraft styles need the game installed and are skipped without it.

  .venv\Scripts\python -m unittest discover -s tests -p test_fire_styles.py -v

Every style renders a block the same alone or inside a longer range (random access), stays well under full scale where
a log settles and the game's peaky sounds pile up (C and D first clipped at +11 and +9 dBFS), and the default is the
fire every scene had before, to the bit. A recorded fire is named in his blurb as a public domain recording and the
game's as Minecraft's own, out of the list of synthesized sounds.
"""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import finish_video  # noqa: E402
from cozy.audio.ambience import FIRE_STYLES, Ambience, make_cfg  # noqa: E402
from cozy.audio.dsp import SR  # noqa: E402
from cozy.audio.minecraft import GAME_FIRES  # noqa: E402

P = 1200


def timeline(style=None):
    audio = {"bed": "quiet_night", "extra_db": {"fire": -2.0}, "fire_pan": 0.6, **({"fire_style": style} if style else {})}
    events = [{"type": "ember", "t": 40.5, "dur": 2.5, "n": 6, "power": 0.8, "seed": 11, "id": 1}]
    return {"seed": 7, "loopSeconds": 15, "duration": 3600, "events": events, "audio": audio}


def ambience(style=None):
    tl = timeline(style)
    try:
        amb = Ambience(tl, make_cfg(tl))
    except SystemExit as e:              # mc_music.minecraft_dir: no Minecraft install on this machine
        raise unittest.SkipTest(f"{style}: {e}")
    with tempfile.TemporaryDirectory() as d:
        amb.calibrate(d)
    return amb


class Styles(unittest.TestCase):
    def test_the_default_is_the_fire_every_scene_had(self):
        a, b = ambience(None), ambience("synth")
        self.assertEqual(a.master, b.master)
        x, y = a.render(36.0, 6.0), b.render(36.0, 6.0)
        for k in x:
            self.assertTrue(np.array_equal(x[k], y[k]), k)

    def test_each_style_renders_the_same_in_any_order_and_stays_under_full_scale(self):
        for style in FIRE_STYLES:
            with self.subTest(style=style):
                try:
                    amb = ambience(style)
                except unittest.SkipTest:
                    continue
                long, short = amb.render(36.0, 9.0), amb.render(38.0, 5.0)
                for k in short:
                    self.assertTrue(np.array_equal(long[k][2 * SR: 7 * SR], short[k]), f"{style} {k}")
                x = sum(long.values())                            # a log settles at 40.5 s
                self.assertLess(20 * np.log10(np.abs(x).max()), -1.5, style)
                self.assertGreater(np.sqrt((x ** 2).mean()), 10 ** (-40 / 20), f"{style}: the fire is silent")

    def test_an_unknown_style_stops(self):
        with self.assertRaises(ValueError):
            Ambience(timeline("bonfire"), make_cfg(timeline("bonfire")))

    def test_game_fires_use_the_games_ranges(self):
        self.assertEqual(GAME_FIRES["minecraft"]["pitch"], [0.3, 1.0])
        self.assertEqual(GAME_FIRES["minecraft"]["volume"], [1.0, 2.0])
        self.assertEqual(GAME_FIRES["campfire"]["pitch"], [0.6, 1.3])
        self.assertEqual(GAME_FIRES["campfire"]["volume"], [0.5, 1.5])
        self.assertEqual(len(GAME_FIRES["campfire"]["sounds"]), 6)


class Blurb(unittest.TestCase):
    def blurb(self, style, brief=None):
        tl = {"audio": {"bed": "cabin_snow", **({"fire_style": style} if style else {})}, "events": []}
        f = finish_video.Finish.__new__(finish_video.Finish)
        f._tl, f.dry, f.period, f.sc = tl, False, P, {"audio": dict(tl["audio"])}
        if brief is not None:
            f.brief = brief
        return "\n".join(f.blurb_lines())

    def test_a_synthesized_fire_reads_as_before(self):
        for style in (None, "synth", "wood"):
            text = self.blurb(style)
            self.assertIn("(wind, the crackling fire and every other effect) is synthesized in my engine. I love", text)
            self.assertIn("No stock footage, recordings or sound-effect libraries.", text)

    def test_a_recorded_fire_is_named_as_a_recording(self):
        text = self.blurb("recording")
        self.assertIn("(wind and every other effect) is synthesized in my engine. The crackling fire is a public domain "
                      "recording. I love", text)
        self.assertIn("\nNo stock footage.", text)
        self.assertNotIn("sound-effect libraries", text)

    def test_the_games_fire_is_named_as_the_games(self):
        text = self.blurb("minecraft")
        self.assertIn("(wind and every other effect) is synthesized in my engine. The fire is Minecraft's own fire sound. "
                      "I love", text)
        self.assertNotIn("public domain", text)
        self.assertIn("\nNo stock footage.", text)
        self.assertIn("The fire's crackle is Minecraft's own campfire sound.", self.blurb("campfire"))

    def test_he_can_keep_his_standard_description(self):
        """His lines stay (the notes point him at the one about recordings), but a fire that isn't synthesized never goes
        in the list of synthesized sounds: that would be untrue (2026-11-24)."""
        for style in ("minecraft", "recording"):
            with self.subTest(style=style):
                text = self.blurb(style, brief={"publish": {"recording_note": False}})
                self.assertIn("(wind and every other effect) is synthesized in my engine. I love", text)
                self.assertIn("No stock footage, recordings or sound-effect libraries.", text)
                self.assertNotIn("public domain", text)
                self.assertNotIn("Minecraft's own", text)
        text = self.blurb("wood", brief={"publish": {"recording_note": False}})
        self.assertIn("(wind, the crackling fire and every other effect) is synthesized in my engine. I love", text)

    def test_a_kept_description_gets_a_note_in_the_upload_folder(self):
        """Truman 2026-11-24: give him the normal description and he edits it; the upload notes say which line to look at."""
        tl = {"audio": {"bed": "cabin_snow", "fire_style": "recording"}, "events": []}
        f = finish_video.Finish.__new__(finish_video.Finish)
        f._tl, f.dry, f.period, f.sc = tl, False, P, {"audio": dict(tl["audio"])}
        f.brief = {"publish": {"recording_note": False}}
        self.assertEqual(f.kept_sources(), ["the crackling fire is a public domain recording"])
        f.sc = {"audio": {"bed": "cabin_snow", "fire_style": "campfire"}}
        self.assertEqual(f.kept_sources(), ["the fire's crackle is Minecraft's own campfire sound"])
        f.brief = {}
        self.assertEqual(f.kept_sources(), [])


class RecordedBedUnderMusic(unittest.TestCase):
    """L249: a bed that is one close recording sits well under the music; the recorded fire offered at the default -2 dB
    sounded right next to him, and he picked -13."""

    def lint(self, audio):
        import review
        out = []
        review._lint_recorded_bed(out, {"audio": audio})
        return out

    def test_a_recorded_fire_at_the_default_level_fails(self):
        out = self.lint({"bed": "quiet_night", "extra_db": {"fire": -2}, "fire_style": "recording", "music": {"order": "smooth"}})
        self.assertEqual([(i, ok) for i, ok, _ in out], [("L249", False)])

    def test_his_level_and_a_synthesized_fire_pass(self):
        out = self.lint({"bed": "quiet_night", "extra_db": {"fire": -2}, "fire_style": "recording", "music": {"ambience_db": -13}})
        self.assertEqual([(i, ok) for i, ok, _ in out], [("L249", True)])
        self.assertEqual(self.lint({"bed": "quiet_night", "extra_db": {"fire": -2}}), [])
        self.assertEqual(self.lint({"bed": "hotspring_snow", "music": {"ambience_db": -19}})[0][:2], ("L249", True))


if __name__ == "__main__":
    unittest.main()
