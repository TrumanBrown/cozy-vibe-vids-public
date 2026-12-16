"""The whole-picture thumbnails with few words (Truman 2026-11-24, the Enchanter's Tower, L250): more options showing the
full scene with less text, none of it over the pretty parts like the window. finish_video drafts them for every look not
painted by hand, Minecraft's Now Playing line and item tooltip for Minecraft looks, and every word stays off the view, the
fire and the pet.

  .venv\\Scripts\\python -m unittest tests.test_thumb_room
"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

import finish_video  # noqa: E402
import pixelfont as pf  # noqa: E402
import thumbnail as T  # noqa: E402
import upload_package  # noqa: E402
from cozy.publish import thumb_spec as TS  # noqa: E402

# the Enchanter's Tower's regions (out/plates/enchanter-tower-goldenhour/regions.json), the ones that matter here
TOWER = [{"kind": "glass", "name": "arched_window", "bbox": [0.372, 0.034, 0.648, 0.629], "area": 0.149},
         {"kind": "water", "name": "mountain_lake", "bbox": [0.437, 0.489, 0.65, 0.63], "area": 0.016},
         {"kind": "clouds", "name": "sunset_clouds", "bbox": [0.372, 0.035, 0.648, 0.376], "area": 0.067},
         {"kind": "fire", "name": "fireplace_flames", "bbox": [0.875, 0.428, 0.969, 0.683], "area": 0.019},
         {"kind": "pet", "name": "sleeping_fox", "bbox": [0.757, 0.676, 0.913, 0.802], "area": 0.0104},
         {"kind": "candle", "name": "foreground_left_candle", "bbox": [0.016, 0.731, 0.063, 0.918], "area": 0.0062}]
WORDS = {"name": "Enchanter's Tower", "music_tag": "calm minecraft music", "music_word": "Calm Minecraft", "weather_word": "clear",
         "weather_tag": "clear evening", "note": "shh, the fox's asleep", "caption": "enchanter's tower, a clear evening"}
ROOM = ("room_quiet", "room_name", "room_now_playing", "room_tooltip", "window_view")


def thumbs(regions=TOWER, music=True):
    s = TS.ThumbSpec.__new__(TS.ThumbSpec)
    s.cv2, s.np, s.IT, s.pf, s.T = cv2, np, None, pf, T
    s.f = SimpleNamespace(regions=lambda: regions, look={})
    s.w, s.p, s.frame = WORDS, {"hero": regions[-2], "pixel_look": True}, 38695
    s.small = np.full((540, 960, 3), 90, np.uint8)
    s.fonts, s.hr, s.music, s.notes = {}, "10 HR", music, []
    s.short, s.long = TS.tag_lines(WORDS, music)
    return s


def boxes(s, v):
    """Every word's box in the variant's picture: its text, its badge and chip rows, its tooltip panels."""
    out = [s.box(it) for it in v.get("text", [])]
    for row in v.get("badges", []) + v.get("chips", []):
        out += [s.box(it) for it in T.expand_chips(row)]
    return out + [[p["x0"], p["y0"], p["x1"], p["y1"]] for p in v.get("panels", [])]


def words(v):
    return upload_package.thumb_texts({"variants": [v]}, v["name"])


class WordsStayOffThePrettyParts(unittest.TestCase):
    def test_no_word_covers_the_view_the_fire_the_pet_or_the_duration(self):
        s = thumbs()
        for kind in ROOM:
            with self.subTest(kind=kind):
                v = getattr(s, kind)(kind, None)
                self.assertIsNotNone(v)
                clear = s.room_clear(TS.crop_rect(v["zoom"], v["center"]))
                for b in boxes(s, v):
                    self.assertLessEqual(max(TS.overlap(b, a) for a in clear), 0.02, (b, kind))
                    self.assertEqual(TS.overlap(b, TS.DURATION), 0.0, (b, kind))

    def test_they_say_4k_and_the_length_and_carry_no_symbols(self):
        s = thumbs()
        for kind in ROOM + ("room_letterbox",):
            with self.subTest(kind=kind):
                shown = " ".join(words(getattr(s, kind)(kind, None)))
                self.assertIn("4K", shown)
                self.assertIn("10 HR", shown)
                self.assertNotIn("\u266b", shown, "no symbols in the tags since 2026-10-26 (L158)")

    def test_the_letterbox_keeps_every_word_in_the_bars_and_the_view_in_sight(self):
        s = thumbs()
        v = s.room_letterbox("room-letterbox", None)
        for b in boxes(s, v):
            self.assertTrue(b[3] <= 0.1 or b[1] >= 0.9, b)
        cy = v["center"][1]
        self.assertLessEqual(cy - 0.4, 0.034, "the window's top")
        self.assertGreaterEqual(cy + 0.4, 0.802, "the fox")

    def test_the_window_view_frames_the_window(self):
        v = thumbs().window_view("window-view", None)
        self.assertAlmostEqual(v["zoom"], 1.527, places=2)
        self.assertEqual(v["center"], [0.51, 0.3595])
        self.assertNotIn("text", v, "only 4K and the length")
        self.assertIsNone(thumbs([g for g in TOWER if g["kind"] != "glass"]).window_view("window-view", None))

    def test_tags_move_when_their_corner_holds_something_to_keep_clear(self):
        pet = [0.0, 0.78, 0.35, 1.0]
        no_window = [g if g["kind"] != "pet" else {**g, "bbox": pet} for g in TOWER if g["kind"] not in TS.VIEW]
        s = thumbs(no_window)
        row = s.room_quiet("room-quiet", None)["chips"][0]
        b = TS.union([s.box(it) for it in T.expand_chips(row)])
        self.assertEqual(TS.overlap(b, pet), 0.0)
        self.assertLess(b[3], 0.1, "the row goes to the top when the pet takes the floor")
        window_left = [g if g["kind"] != "glass" else {**g, "bbox": [0.0, 0.0, 0.55, 0.6]} for g in TOWER]
        s = thumbs(window_left)
        row = s.small_badges(s.room_clear(TS.crop_rect(1.0, [0.5, 0.5])))[0][0]
        self.assertGreater(row["x"], 0.6, "4K and 10 HR go top right")

    def test_a_concept_with_no_clear_spot_is_dropped(self):
        """Better no room-quiet than one covering the pet: here the pet takes the floor's left and the window the top."""
        s = thumbs([g if g["kind"] != "pet" else {**g, "bbox": [0.0, 0.78, 0.35, 1.0]} for g in TOWER])
        self.assertIsNone(s.room_quiet("room-quiet", None))

    def test_without_music_the_weather_is_named_and_there_is_no_now_playing(self):
        s = thumbs(music=False)
        self.assertIsNone(s.room_now_playing("room-now-playing", None))
        self.assertIn("clear evening", words(s.room_quiet("room-quiet", None)))


class ThePlan(unittest.TestCase):
    def finish(self, minecraft):
        f = finish_video.Finish.__new__(finish_video.Finish)
        f._regs, f.scene, f.look, f.minecraft, f.period, f.fps = TOWER, "enchanter-tower-goldenhour", {}, minecraft, 1200.0, 30
        return f

    def test_a_minecraft_look_gets_the_room_concepts_after_the_close_up(self):
        plan = self.finish(True).thumb_plan(None)
        self.assertEqual([n for n, _, _ in plan["concepts"]],
                         ["pixel-fox", "room-now-playing", "room-name", "window-view", "room-quiet", "room-letterbox",
                          "room-tooltip", "pixel-place-card", "pixel-polaroid", "pixel-sign"])
        self.assertEqual(plan["trio"], ["pixel-fox", "room-now-playing", "window-view"])

    def test_other_pixel_looks_skip_minecrafts_own(self):
        plan = self.finish(False).thumb_plan(None)
        names = [n for n, _, _ in plan["concepts"]]
        self.assertNotIn("room-now-playing", names)
        self.assertNotIn("room-tooltip", names)
        self.assertEqual(plan["trio"], ["pixel-fox", "room-name", "window-view"])

    def test_a_look_with_its_own_fonts_gets_them_too(self):
        """The Skyrim house (2026-12-16) was the first look with its own fonts finished since L250, and got none."""
        f = self.finish(False)
        looks = finish_video.config("aesthetics")["aesthetics"]
        f.look = looks["skyrim-home"]
        plan = f.thumb_plan(None)
        names = [n for n, _, _ in plan["concepts"]]
        self.assertEqual(names[:5], ["pixel-fox", "room-name", "window-view", "room-quiet", "room-letterbox"])
        self.assertIn("place-name", names, "the look-styled concepts stay")
        self.assertEqual(plan["trio"][:2], ["pixel-fox", "room-name"])
        f.look = looks["ink-gouache"]
        self.assertNotIn("room-name", [n for n, _, _ in f.thumb_plan(None)["concepts"]], "painted looks: no pixel letters")


if __name__ == "__main__":
    unittest.main()
