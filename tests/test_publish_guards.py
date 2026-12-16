"""What the publishing tools write and delete stays where it belongs (security review 2026-10-26): a ledger cell from
outside can't run as a spreadsheet formula, and upload_package's slug can't point its deletes at another folder.

  .venv\\Scripts\\python -m unittest discover -s tests -p test_publish_guards.py -v
"""
import csv
import json
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import music  # noqa: E402
import upload_package  # noqa: E402
from cozy.ledger import cell  # noqa: E402

HEAD = ["path", "kind", "title", "author", "source_url", "license", "license_url", "attribution", "modified", "date_retrieved", "notes"]


class LedgerCells(unittest.TestCase):
    def test_formula_starts_become_text(self):
        for s in ('=HYPERLINK("http://x","y")', "+1+1", "-2+3", "@SUM(A1)", "\t=1", "\r=1"):
            with self.subTest(s=s):
                self.assertEqual(cell(s), "'" + s)
        for s in ("Lofi Rain", "loudness-normalized (-3.2 dB)", "", "'=already text"):
            with self.subTest(s=s):
                self.assertEqual(cell(s), s)
        self.assertEqual(cell(None), "")
        self.assertEqual(cell(cell("=1")), cell("=1"))

    def test_music_ledger_writes_a_hostile_title_as_text_and_twice_the_same(self):
        with tempfile.TemporaryDirectory() as td:
            led = Path(td) / "asset-ledger.csv"
            keep = ["assets/keyart/x/hero.png", "AI key art", "x", "us", "", "", "", "none", "", "2026-10-01", ""]
            with open(led, "w", newline="", encoding="utf-8") as f:
                csv.writer(f, lineterminator="\n").writerows([HEAD, keep])
            track = {"file": "music/look/a.mp3", "title": '=HYPERLINK("http://evil.example","play")', "artist": "+Artist",
                     "source": "https://freemusicarchive.org/music/a/b/c/", "license": "CC0 1.0 Universal", "gain_db": -3.2,
                     "hash": "abc", "origin": "Free Music Archive"}
            music.ledger({"tracks": [track]}, ledger_path=led)
            first = led.read_bytes()
            music.ledger({"tracks": [track]}, ledger_path=led)
            self.assertEqual(led.read_bytes(), first)
            with open(led, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(rows[0]["path"], keep[0])
            self.assertEqual((rows[1]["title"], rows[1]["author"]), ("'" + track["title"], "'+Artist"))


class UploadSlug(unittest.TestCase):
    def spec(self, td, slug):
        t = Path(td) / "thumbs.json"
        t.write_text(json.dumps({"scene": "scenes/x", "out": str(Path(td) / "thumbs")}), encoding="utf-8")
        s = Path(td) / "spec.json"
        s.write_text(json.dumps({"slug": slug, "render": str(Path(td) / "render"), "video": "v.mp4", "thumbnails": str(t)}),
                     encoding="utf-8")
        return Namespace(spec=str(s))

    def test_a_slug_that_isnt_plain_words_is_refused(self):
        for slug in ("../../docs", "a/b", "..", "C:\\x", "Rainy-Alley", "", None, "a--b"):
            with self.subTest(slug=slug), tempfile.TemporaryDirectory() as td:
                with self.assertRaises(SystemExit) as cm:
                    upload_package._load_spec(self.spec(td, slug))
                self.assertIn("must be lowercase words", str(cm.exception.code))

    def test_every_published_slug_passes(self):
        for p in sorted((ROOT / "assets" / "publish").glob("*.json")):
            slug = json.loads(p.read_text(encoding="utf-8-sig"))["slug"]
            with self.subTest(spec=p.name), tempfile.TemporaryDirectory() as td:
                self.assertEqual(upload_package._load_spec(self.spec(td, slug))[1]["slug"], slug)


class ReadmePage(unittest.TestCase):
    """The upload folder's README.md gets a README.html beside it (his standing rule: a document he reads gets an HTML
    version too; until 2026-11-24 they were made by hand)."""

    MD = ("# Upload: Enchanter's Tower\n\nMade by `tools/upload_package.py` from `x.json`.\n\n> A note with **bold** & a <tag>.\n\n"
          "| File | What it's for |\n|---|---|\n| `a.mp4` | the video |\n| `title.txt` | the title |\n\n## In YouTube Studio\n\n"
          "0. **Once per channel**: x.\n1. **Create → Upload videos**, choose `a.mp4`.\n2. **Details**\n   - Title: y.\n"
          "   - Show more:\n     - Paid promotion: no.\n     - Tags: none.\n3. **Monetization**: on.\n")

    def test_its_parts_become_html(self):
        page = upload_package.readme_html(self.MD, "Upload: Enchanter's Tower")
        for want in ("<title>Upload: Enchanter&#x27;s Tower</title>", "<h1>Upload: Enchanter's Tower</h1>",
                     "<p>Made by <code>tools/upload_package.py</code> from <code>x.json</code>.</p>",
                     "<blockquote><p>A note with <strong>bold</strong> &amp; a &lt;tag&gt;.</p></blockquote>",
                     "<th>What it's for</th>", "<tr><td><code>a.mp4</code></td><td>the video</td></tr>",
                     "<h2>In YouTube Studio</h2>", '<ol start="0">', "<li><strong>Create → Upload videos</strong>, choose",
                     "<li>Title: y.</li>", "<li>Paid promotion: no.</li>",
                     "<li>Tags: none.</li></ul></li></ul></li>", "<li><strong>Monetization</strong>: on.</li></ol>"):
            with self.subTest(want=want):
                self.assertIn(want, page)
        for tag in ("ol", "ul", "li", "table", "blockquote", "p"):
            with self.subTest(tag=tag):
                self.assertEqual(page.count(f"<{tag}>") + page.count(f"<{tag} "), page.count(f"</{tag}>"))


if __name__ == "__main__":
    unittest.main()
