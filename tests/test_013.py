"""Tests for Sieve Notes 0.16.0: export_slides."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from sieve_notes import export_slides  # noqa: E402

VAULT_SRC = str(REPO / "examples" / "vault_wikilink")

DECK_MD = (
    "---\ntitle: 発表\n---\n"
    "# 発表\n\n導入の文。\n\n---\n\n"
    "## 背景\n\n- 一\n- 二\n\n---\n\n"
    "## まとめ\n\n結論 [[ideas/plan]]。 ![[figures/diagram.png]]\n"
)


def _prep(td, deck_content=DECK_MD):
    v = os.path.join(td, "v")
    shutil.copytree(VAULT_SRC, v)
    with open(os.path.join(v, "deck.md"), "w", encoding="utf-8",
              newline="\n") as f:
        f.write(deck_content)
    return v


class TestHrSplit(unittest.TestCase):
    """the default hr split."""

    def test_slides_count_and_path(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            r = export_slides(v, "deck.md", os.path.join(td, "out"))
            self.assertEqual(r["exit_code"], 0)
            self.assertEqual(r["slides"], 3)
            self.assertEqual(r["split"], "hr")
            self.assertEqual(r["path"], "deck.slides.html")
            self.assertEqual(r["attachments"], 1)

    def test_links_and_embeds(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            r = export_slides(v, "deck.md", os.path.join(td, "out"))
            self.assertEqual(r["links"]["outside"], 1)
            self.assertEqual(r["embeds"]["attached"], 1)

    def test_html_structure(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            out = os.path.join(td, "out")
            r = export_slides(v, "deck.md", out)
            html = Path(out, "deck.slides.html").read_text("utf-8")
            self.assertIn("scroll-snap", html)
            self.assertIn("@page", html)
            self.assertIn("break-after", html)
            self.assertNotIn("<script", html)
            self.assertIn("<title>発表</title>", html)
            self.assertEqual(html.count('<section class="slide"'), 3)
            self.assertIn("1 / 3", html)
            self.assertIn("3 / 3", html)
            self.assertNotIn("<hr>", html)

    def test_attachment_copied(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            out = os.path.join(td, "out")
            export_slides(v, "deck.md", out)
            src = Path(v, "figures", "diagram.png").read_bytes()
            dst = Path(out, "figures", "diagram.png").read_bytes()
            self.assertEqual(src, dst)

    def test_no_attachments(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            out = os.path.join(td, "out")
            r = export_slides(v, "deck.md", out, copy_attachments=False)
            self.assertEqual(r["attachments"], 0)
            self.assertFalse(Path(out, "figures", "diagram.png").exists())


class TestH2Split(unittest.TestCase):
    """h2 split keeps hr tags inside slides."""

    def test_slides_count(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            r = export_slides(v, "deck.md", os.path.join(td, "out"),
                              split="h2")
            self.assertEqual(r["slides"], 3)

    def test_hr_kept(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            out = os.path.join(td, "out")
            export_slides(v, "deck.md", out, split="h2")
            html = Path(out, "deck.slides.html").read_text("utf-8")
            self.assertIn("<hr>", html)


class TestH1Split(unittest.TestCase):
    """h1 split produces one slide."""

    def test_slides_count(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            r = export_slides(v, "deck.md", os.path.join(td, "out"),
                              split="h1")
            self.assertEqual(r["slides"], 1)
            self.assertIn("1 / 1",
                          Path(os.path.join(td, "out"),
                               "deck.slides.html").read_text("utf-8"))


class TestCodeFence(unittest.TestCase):
    """hr inside a code fence does not split."""

    def test_no_split_in_fence(self):
        deck = (
            "# T\n\nText.\n\n```\n---\n```\n\nAfter.\n"
        )
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td, deck)
            r = export_slides(v, "deck.md", os.path.join(td, "out"))
            self.assertEqual(r["slides"], 1)


class TestEmpty(unittest.TestCase):
    """empty note returns empty_note."""

    def test_empty_note(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td, "---\ntitle: x\n---\n")
            r = export_slides(v, "deck.md", os.path.join(td, "out"))
            self.assertEqual(r["error"], "empty_note")
            self.assertEqual(r["exit_code"], 2)
            self.assertFalse(Path(os.path.join(td, "out")).exists()
                             and Path(os.path.join(td, "out")).iterdir())


class TestOnExists(unittest.TestCase):
    """output rules: error, alias, overwrite, inside_vault."""

    def test_output_exists(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            out = os.path.join(td, "out")
            os.makedirs(out)
            Path(out, "deck.slides.html").write_bytes(b"OLD")
            r = export_slides(v, "deck.md", out)
            self.assertEqual(r["error"], "output_exists")
            self.assertEqual(Path(out, "deck.slides.html").read_bytes(),
                             b"OLD")

    def test_alias(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            out = os.path.join(td, "out")
            os.makedirs(out)
            Path(out, "deck.slides.html").write_bytes(b"OLD")
            r = export_slides(v, "deck.md", out, on_exists="alias")
            self.assertEqual(r["path"], "deck.slides-2.html")
            self.assertEqual(r["exit_code"], 0)

    def test_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            out = os.path.join(td, "out")
            os.makedirs(out)
            Path(out, "deck.slides.html").write_bytes(b"OLD")
            r = export_slides(v, "deck.md", out, on_exists="overwrite")
            self.assertEqual(r["path"], "deck.slides.html")
            self.assertNotEqual(
                Path(out, "deck.slides.html").read_bytes(), b"OLD")

    def test_output_inside_vault(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            r = export_slides(v, "deck.md", v)
            self.assertEqual(r["error"], "output_inside_vault")


class TestDeterminism(unittest.TestCase):
    """two runs produce the same sha256."""

    def test_two_runs_same_sha(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            r1 = export_slides(v, "deck.md", os.path.join(td, "o1"))
            r2 = export_slides(v, "deck.md", os.path.join(td, "o2"))
            self.assertEqual(r1["sha256"], r2["sha256"])


class TestCLI(unittest.TestCase):
    """CLI --json matches API."""

    def test_cli_json(self):
        with tempfile.TemporaryDirectory() as td:
            v = _prep(td)
            out = os.path.join(td, "out")
            api = export_slides(v, "deck.md", out)
            proc = subprocess.run(
                [sys.executable, "-m", "sieve_notes", "export-slides",
                 v, "deck.md", "--out", out + "2", "--json"],
                capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(proc.returncode, 0)
            cli = json.loads(proc.stdout)
            for key in ("slides", "split", "attachments", "sha256"):
                self.assertEqual(api[key], cli[key])


class TestVersion(unittest.TestCase):
    def test_version(self):
        import sieve_notes
        self.assertEqual(sieve_notes.__version__, "0.16.0")


if __name__ == "__main__":
    unittest.main()
