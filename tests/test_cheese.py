r"""The rolling cheese wheel (src/library/cheese3d.js, timeline/cheese.js): free, offline, a few seconds.

  .venv\Scripts\python -m unittest discover -s tests -p test_cheese.py -v

Truman's signature detail for the Skyrim house (2026-12-16): once every 20 minutes a wheel of cheese rolls in from
out of sight, across the floor and out of sight again, the game's physics joke. These hold it to what a rolling wheel
does: it turns by the distance it covers over its radius (never sliding), keeps moving along its way while it slows,
leans only a little (into its bend), comes once a loop and never twice at once, and is cropped by the critic where it
really is.
"""
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_scenes import NODE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


@unittest.skipUnless(NODE, "node isn't on PATH")
class CheeseWheel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "cheese.json"
            r = subprocess.run([NODE, str(ROOT / "tests" / "js_cheese.mjs"), str(out)], cwd=ROOT, capture_output=True, text=True,
                               timeout=300)
            if r.returncode != 0:
                raise RuntimeError(f"tests/js_cheese.mjs failed:\n{r.stderr[-2000:]}")
            cls.js = json.loads(out.read_text(encoding="utf-8"))

    def test_it_rolls_without_sliding(self):
        fr = self.js["frames"]
        for a, b in zip(fr, fr[1:]):
            ds = b["s"] - a["s"]
            self.assertGreater(ds, 0, f"stopped at {b['tau']:.2f} s: it has to roll out of sight")
            # a whole turn per pi diameters: the turn between two frames is the distance over the radius (half a diameter)
            self.assertAlmostEqual(b["roll"] - a["roll"], ds / 0.5, delta=1e-6)

    def test_it_slows_but_keeps_going(self):
        fr, ev = self.js["frames"], self.js["ev"]
        v0 = (fr[1]["s"] - fr[0]["s"]) * 30
        v1 = (fr[-1]["s"] - fr[-2]["s"]) * 30
        self.assertLess(v1, v0, "it should ease off as it rolls")
        self.assertGreater(v1, 0.5, "it should still be rolling as it goes out of sight")
        self.assertAlmostEqual(fr[-1]["s"], ev["len"], delta=0.05 * ev["len"])
        self.assertIsNone(self.js["before"])
        self.assertIsNone(self.js["after"])

    def test_it_moves_smoothly_and_leans_little(self):
        fr = self.js["frames"]
        for a, b in zip(fr, fr[1:]):
            self.assertLess(math.hypot((b["x"] - a["x"]) * 3840, (b["y"] - a["y"]) * 2160), 30, "a jump between frames")
            self.assertLess(abs(b["h"] - a["h"]), 0.08, "its heading snapped")
        self.assertLess(max(abs(f["lean"]) for f in fr), math.radians(6), "a cheese wheel this slow barely leans")

    def test_once_a_loop_never_two_at_once(self):
        vs = [v for v in self.js["visits"] if 0 <= v["t"] < 36000]
        self.assertEqual(len(vs), 30, "one roll per 20 minute loop over the 10 h")
        for a, b in zip(vs, vs[1:]):
            self.assertGreater(b["t"], a["t"] + a["dur"])
            self.assertAlmostEqual(b["t"] - a["t"], 1200, delta=1e-6)
        self.assertLess(vs[0]["t"], 120, "the signature detail comes early in the video")

    def test_critic_crops_the_wheel_where_it_is(self):
        import critic
        ev = self.js["ev"]
        for f in self.js["frames"][::7]:
            x, y = critic.cheese_xy(ev, f["tau"])
            self.assertAlmostEqual(x, f["x"], delta=1e-4)
            self.assertAlmostEqual(y, f["y"], delta=1e-4)


if __name__ == "__main__":
    unittest.main()
