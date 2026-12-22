"""Tests for Sieve Notes 0.26.2: the export themes, the slide speaker
notes and the date pages."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402
from sieve_notes import (export_epub, export_html, export_slides,  # noqa: E402
                         export_vault)

CLI = [sys.executable, str(REPO / "sieve_notes.py")]

# A valid 1x1 PNG (the counts are unaffected by the image bytes).
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
       b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
       b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")

DECK_MD = """---
title: 発表
---
# 発表

導入。

> [!speaker] 話すこと
> 最初に挨拶する。

---

## 背景

- 一

> [!speaker]
> 二つ目の枚の注。

---

## まとめ

結論。
"""

VD_FILES = {
    "daily/2026-11-28.md": "# 二十八日\n",
    "daily/2026-12-01.md": "---\ndate: 2026-12-02\n---\n# 十二月\n",
    "notes/x.md": "---\ndate: \"2026-11-28T09:30\"\n---\n# 朝の記録\n",
    "notes/bad.md": "---\ndate: 2026-02-30\n---\n# 不正\n",
    "c.md": "# 丙\n",
}

GOLDEN_DECK_KEEP_SHA = \
    "520e40085bfbd0f0ae2f33cc2fe7acdea53d5b3f3fbb4dbaa25fe8c063120980"
GOLDEN_VD_MANIFEST = \
    "fd0e929c48f178aeecc7866d38addd9e5949ed5bf9339c6346446469d537d91e"
GOLDEN_TEST_HTML_SHA = \
    "cf508981403f607f06b30e47a78243eea92938702f56321ab85bea55ae533f54"


def write_vault(root, files, binaries=None):
    root = Path(root)
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8"))
    for rel, data in (binaries or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)


def run_cli(args):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env)


def make_deck(td):
    v = Path(td) / "deck"
    write_vault(v, {"deck.md": DECK_MD})
    return v


def make_vd(td):
    v = Path(td) / "vd"
    write_vault(v, VD_FILES)
    return v


def make_vd_crlf(td):
    v = Path(td) / "vd-crlf"
    for rel, text in VD_FILES.items():
        p = v / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8").replace(b"\n", b"\r\n"))
    return v


def html_body(html):
    start = html.index("<body>") + len("<body>\n")
    return html[start:html.index("</body>")].rstrip("\n")


def style_of(html):
    return re.search(r"<style>(.*?)</style>", html, re.S).group(1)


class TestThemes(unittest.TestCase):
    """`theme='default'|'dark'|'print'` on the HTML exports."""

    def test_default_output_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n\n数式 $x$ です。\n\n---\n\n## 見出し\n"},
                        {"f.png": PNG})
            out = Path(td) / "o"
            data = export_html(str(v), "a.md", str(out))
            self.assertEqual(hashlib.sha256(
                (out / "a.html").read_bytes()).hexdigest(),
                GOLDEN_TEST_HTML_SHA)
            self.assertEqual(style_of((out / "a.html").read_text(
                encoding="utf-8")), sieve_notes._HTML_STYLE)
            self.assertEqual(len(sieve_notes._HTML_STYLE), 667)

    def test_dark_and_print_override_right_after_the_base_css(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n"})
            for theme, override in (("dark", sieve_notes._THEME_DARK),
                                    ("print", sieve_notes._THEME_PRINT)):
                out = Path(td) / ("o-" + theme)
                export_html(str(v), "a.md", str(out), theme=theme)
                html = (out / "a.html").read_text(encoding="utf-8")
                self.assertEqual(style_of(html),
                                 sieve_notes._HTML_STYLE + override)
                self.assertNotIn("<script", html)

    def test_slides_compose_theme_before_the_slide_rules(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n\n---\n\n## b\n"})
            out = Path(td) / "o-dark"
            export_slides(str(v), "a.md", str(out), theme="dark")
            self.assertEqual(style_of((out / "a.slides.html").read_text(
                encoding="utf-8")),
                sieve_notes._HTML_STYLE + sieve_notes._THEME_DARK +
                sieve_notes._SLIDES_EXTRA)
            out2 = Path(td) / "o-print"
            export_slides(str(v), "a.md", str(out2), theme="print")
            style = style_of((out2 / "a.slides.html").read_text(
                encoding="utf-8"))
            self.assertEqual(
                style, sieve_notes._HTML_STYLE +
                sieve_notes._THEME_PRINT_SLIDES + sieve_notes._SLIDES_EXTRA)
            self.assertNotIn("@page{margin:18mm}", style)
            self.assertIn("@page{size:A4 landscape;margin:0}", style)

    def test_theme_on_the_vault_documents(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "---\ntags: [t]\ndate: 2026-01-05\n"
                                    "---\n# a\n"})
            out = Path(td) / "o"
            data = export_vault(str(v), str(out), tag_pages=True,
                                date_pages=True, theme="dark")
            self.assertEqual(data["exit_code"], 0)
            for rel in ("sitemap.html", "tags/index.html",
                        "dates/index.html", "dates/2026-01.html"):
                html = (out / rel).read_text(encoding="utf-8")
                self.assertEqual(style_of(html),
                                 sieve_notes._HTML_STYLE +
                                 sieve_notes._THEME_DARK, rel)
            html = (out / "a.html").read_text(encoding="utf-8")
            self.assertEqual(style_of(html),
                             sieve_notes._HTML_STYLE +
                             sieve_notes._THEME_DARK)

    def test_epub_takes_no_theme(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n"})
            self.assertEqual(export_epub(str(v), str(Path(td) / "o.epub"),
                                         theme="dark")["error"],
                             "invalid_arguments")
            self.assertEqual(export_epub(str(v), str(Path(td) / "o.epub"),
                                         theme="default")["exit_code"], 0)

    def test_unknown_theme_is_refused(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n"})
            for err in (export_html(str(v), "a.md", str(Path(td) / "o1"),
                                    theme="solar")["error"],
                        export_vault(str(v), str(Path(td) / "o2"),
                                     theme="solar")["error"],
                        export_slides(str(v), "a.md", str(Path(td) / "o3"),
                                      theme="solar")["error"]):
                self.assertEqual(err, "invalid_arguments")
            proc = run_cli(["export-html", str(v), "a.md", "--out",
                            str(Path(td) / "o4"), "--theme", "solar",
                            "--json"])
            self.assertEqual(json.loads(proc.stdout)["error"],
                             "invalid_arguments")

    def test_cli_theme(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "# a\n"})
            proc = run_cli(["export-html", str(v), "a.md", "--out",
                            str(Path(td) / "o"), "--theme", "dark"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("#1e1e1e", (Path(td) / "o" / "a.html")
                          .read_text(encoding="utf-8"))
            proc2 = run_cli(["export-site", str(v), str(Path(td) / "o2"),
                             "--theme", "print"])
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            proc3 = run_cli(["export-slides", str(v), "a.md", "--out",
                             str(Path(td) / "o3"), "--theme", "dark"])
            self.assertEqual(proc3.returncode, 0, proc3.stderr)


class TestSpeakerNotes(unittest.TestCase):
    """`speaker_notes='keep'|'hide'|'split'` on `export_slides`."""

    def test_keep_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_deck(td)
            out = Path(td) / "o"
            data = export_slides(str(v), "deck.md", str(out))
            self.assertEqual(data["sha256"], GOLDEN_DECK_KEEP_SHA)
            self.assertNotIn("speaker_notes", data)
            html = (out / "deck.slides.html").read_text(encoding="utf-8")
            self.assertEqual(
                html.count('<div class="callout" data-type="speaker">'), 2)

    def test_split_on_the_request_deck(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_deck(td)
            out = Path(td) / "o"
            data = export_slides(str(v), "deck.md", str(out),
                                 speaker_notes="split")
            self.assertEqual(data["slides"], 3)
            self.assertEqual(data["speaker_notes"],
                             {"slides_with_notes": 2, "notes": 2})
            self.assertEqual(data["notes_path"], "deck.notes.html")
            self.assertEqual(
                data["notes_sha256"],
                hashlib.sha256(
                    (out / "deck.notes.html").read_bytes()).hexdigest())
            slides = (out / "deck.slides.html").read_text(
                encoding="utf-8")
            self.assertNotIn('data-type="speaker"', slides)
            self.assertNotIn("話すこと", slides)
            self.assertIn("導入。", slides)
            self.assertIn("<li>一</li>", slides)
            notes = (out / "deck.notes.html").read_text(encoding="utf-8")
            self.assertEqual(html_body(notes),
                             '<h1>発表者ノート</h1>\n'
                             '<section class="slide-notes" id="notes-1">\n'
                             '<h2>1 / 3 発表</h2>\n'
                             '<p class="callout-title">話すこと</p>\n'
                             '<p>最初に挨拶する。</p>\n</section>\n'
                             '<section class="slide-notes" id="notes-2">\n'
                             '<h2>2 / 3 背景</h2>\n'
                             '<p class="callout-title">Speaker</p>\n'
                             '<p>二つ目の枚の注。</p>\n'
                             '</section>')
            self.assertEqual(style_of(notes), sieve_notes._HTML_STYLE)

    def test_hide_matches_split_slides(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_deck(td)
            out_hide = Path(td) / "hide"
            out_split = Path(td) / "split"
            data_hide = export_slides(str(v), "deck.md", str(out_hide),
                                      speaker_notes="hide")
            data_split = export_slides(str(v), "deck.md", str(out_split),
                                       speaker_notes="split")
            self.assertEqual(data_hide["speaker_notes"],
                             {"slides_with_notes": 2, "notes": 2})
            self.assertNotIn("notes_path", data_hide)
            self.assertEqual(
                (out_hide / "deck.slides.html").read_bytes(),
                (out_split / "deck.slides.html").read_bytes())
            self.assertFalse((out_hide / "deck.notes.html").exists())

    def test_on_exists_covers_both_files(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_deck(td)
            out = Path(td) / "o"
            # only the notes file exists: the split run still stops
            (out / "deck.notes.html").parent.mkdir(parents=True,
                                                   exist_ok=True)
            (out / "deck.notes.html").write_bytes(b"x")
            self.assertEqual(export_slides(
                str(v), "deck.md", str(out),
                speaker_notes="split")["error"], "output_exists")
            self.assertEqual(export_slides(
                str(v), "deck.md", str(out), speaker_notes="hide")
                ["exit_code"], 0)
            aliased = export_slides(str(v), "deck.md", str(out),
                                    speaker_notes="split", on_exists="alias")
            self.assertEqual(aliased["path"], "deck.slides-2.html")
            self.assertEqual(aliased["notes_path"], "deck.notes-2.html")
            self.assertTrue((out / "deck.slides-2.html").exists())
            self.assertTrue((out / "deck.notes-2.html").exists())
            again = export_slides(str(v), "deck.md", str(out),
                                  speaker_notes="split",
                                  on_exists="overwrite")
            self.assertEqual(again["exit_code"], 0)
            out2 = Path(td) / "o2"
            export_slides(str(v), "deck.md", str(out2),
                          speaker_notes="split")
            self.assertEqual(export_slides(
                str(v), "deck.md", str(out2),
                speaker_notes="split")["error"], "output_exists")

    def test_two_runs_produce_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_deck(td)
            first = export_slides(str(v), "deck.md", str(Path(td) / "a"),
                                  speaker_notes="split")
            second = export_slides(str(v), "deck.md", str(Path(td) / "b"),
                                   speaker_notes="split")
            self.assertEqual(first["sha256"], second["sha256"])
            self.assertEqual(first["notes_sha256"], second["notes_sha256"])

    def test_theme_carries_to_the_notes_file(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_deck(td)
            out = Path(td) / "o"
            export_slides(str(v), "deck.md", str(out), speaker_notes="split",
                          theme="dark")
            self.assertEqual(style_of((out / "deck.notes.html").read_text(
                encoding="utf-8")),
                sieve_notes._HTML_STYLE + sieve_notes._THEME_DARK)

    def test_cli_speaker_notes(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_deck(td)
            proc = run_cli(["export-slides", str(v), "deck.md", "--out",
                            str(Path(td) / "o"), "--speaker-notes", "split",
                            "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            data = json.loads(proc.stdout)
            self.assertEqual(data["notes_path"], "deck.notes.html")
            proc2 = run_cli(["export-slides", str(v), "deck.md", "--out",
                             str(Path(td) / "o2"), "--speaker-notes",
                             "wrong"])
            self.assertEqual(json.loads(proc2.stdout)["error"],
                             "invalid_arguments")


class TestDatePages(unittest.TestCase):
    """`date_pages=True` on `export_vault`."""

    def test_date_pages_of_the_request_vault(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vd(td)
            out = Path(td) / "o"
            data = export_vault(str(v), str(out), date_pages=True)
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["date_pages"], 2)
            self.assertEqual(data["files"], [
                "c.html", "daily/2026-11-28.html", "daily/2026-12-01.html",
                "dates/2026-11.html", "dates/2026-12.html",
                "dates/index.html", "notes/bad.html", "notes/x.html",
                "sitemap.html"])
            self.assertEqual([m["path"] for m in data["manifest"]],
                             data["files"])
            self.assertEqual(html_body(
                (out / "dates" / "index.html").read_text(
                    encoding="utf-8")),
                '<h1>日付</h1>\n<ul>\n'
                '<li><a href="2026-11.html">2026-11</a> (2)</li>\n'
                '<li><a href="2026-12.html">2026-12</a> (1)</li>\n</ul>')
            self.assertEqual(html_body(
                (out / "dates" / "2026-11.html").read_text(
                    encoding="utf-8")),
                '<h1>2026-11</h1>\n<h2 id="2026-11-28">2026-11-28</h2>\n'
                '<ul>\n<li><a href="../daily/2026-11-28.html">二十八日'
                '</a></li>\n<li><a href="../notes/x.html">朝の記録</a></li>\n'
                '</ul>')
            self.assertEqual(html_body(
                (out / "dates" / "2026-12.html").read_text(
                    encoding="utf-8")),
                '<h1>2026-12</h1>\n<h2 id="2026-12-02">2026-12-02</h2>\n'
                '<ul>\n<li><a href="../daily/2026-12-01.html">十二月</a>'
                '</li>\n</ul>')
            nav = ('<nav class="note-date"><p>日付</p><p><a '
                   'href="../dates/2026-11.html#2026-11-28">2026-11-28</a>'
                   '</p></nav>')
            self.assertTrue(html_body((out / "daily" / "2026-11-28.html")
                                      .read_text(encoding="utf-8"))
                            .endswith(nav))
            self.assertTrue(html_body((out / "notes" / "x.html")
                                      .read_text(encoding="utf-8"))
                            .endswith(nav))
            self.assertNotIn("note-date", html_body(
                (out / "notes" / "bad.html").read_text(encoding="utf-8")))
            self.assertNotIn("note-date", html_body(
                (out / "c.html").read_text(encoding="utf-8")))
            self.assertTrue(html_body((out / "sitemap.html").read_text(
                encoding="utf-8")).endswith(
                    '<li><a href="dates/index.html">日付</a></li>\n</ul>'))

    def test_default_output_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vd(td)
            data = export_vault(str(v), str(Path(td) / "o"))
            self.assertNotIn("date_pages", data)
            self.assertEqual(data["manifest_sha256"], GOLDEN_VD_MANIFEST)
            self.assertFalse((Path(td) / "o" / "dates").exists())

    def test_nav_order_date_tags_backlinks(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "---\ndate: 2026-01-05\ntags: [t]\n"
                                    "---\n# 甲\n\n[[b]]\n",
                            "b.md": "# 乙\n\n[[a]]\n"})
            out = Path(td) / "o"
            export_vault(str(v), str(out), tag_pages=True, date_pages=True)
            a_body = html_body((out / "a.html").read_text(
                encoding="utf-8"))
            self.assertLess(a_body.index("note-date"),
                            a_body.index("note-tags"))
            self.assertLess(a_body.index("note-tags"),
                            a_body.index("backlinks"))
            sm = html_body((out / "sitemap.html").read_text(
                encoding="utf-8"))
            self.assertLess(sm.index("tags/index.html"),
                            sm.index("dates/index.html"))

    def test_english_words(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vd(td)
            out = Path(td) / "o"
            export_vault(str(v), str(out), date_pages=True, lang="en")
            self.assertTrue(html_body((out / "dates" / "index.html")
                                      .read_text(encoding="utf-8"))
                            .startswith("<h1>Dates</h1>"))
            self.assertIn('<nav class="note-date"><p>Date</p><p><a href='
                          '"../dates/2026-11.html#2026-11-28">2026-11-28'
                          '</a></p></nav>', html_body(
                              (out / "daily" / "2026-11-28.html")
                              .read_text(encoding="utf-8")))
            self.assertIn('<li><a href="dates/index.html">Dates</a></li>',
                          html_body((out / "sitemap.html").read_text(
                              encoding="utf-8")))

    def test_name_collisions_are_refused(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "v"
            write_vault(v, {"a.md": "---\ndate: 2026-01-05\n---\n# 甲\n",
                            "dates/index.md": "# 衝突\n"})
            self.assertEqual(export_vault(str(v), str(Path(td) / "o"),
                                          date_pages=True)["error"],
                             "output_collision")

    def test_two_runs_and_crlf_produce_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vd(td)
            first = export_vault(str(v), str(Path(td) / "a"),
                                 date_pages=True)
            second = export_vault(str(v), str(Path(td) / "b"),
                                  date_pages=True)
            self.assertEqual(first["manifest_sha256"],
                             second["manifest_sha256"])
            crlf = make_vd_crlf(td)
            third = export_vault(str(crlf), str(Path(td) / "c"),
                                 date_pages=True)
            self.assertEqual(first["manifest_sha256"],
                             third["manifest_sha256"])

    def test_cli_date_pages(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vd(td)
            proc = run_cli(["export-site", str(v), str(Path(td) / "o"),
                            "--date-pages", "--json"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["date_pages"], 2)
            proc2 = run_cli(["export-site", str(v), str(Path(td) / "o2")])
            self.assertNotIn("date_pages", proc2.stdout)

    def test_no_script_and_no_http(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_vd(td)
            out = Path(td) / "o"
            export_vault(str(v), str(out), date_pages=True, tag_pages=True,
                          theme="dark")
            for p in out.rglob("*.html"):
                html = p.read_text(encoding="utf-8")
                self.assertNotIn("<script", html)
                self.assertNotIn('href="http', html)
                self.assertNotIn('src="http', html)


class TestVocabularyAndDistribution(unittest.TestCase):
    """The new words, defaults and documents survive into the wheel."""

    def test_constants(self):
        self.assertEqual(sieve_notes.EXPORT_THEMES,
                         ("default", "dark", "print"))
        self.assertEqual(sieve_notes.EXPORT_SLIDES_SPEAKER_NOTES,
                         ("keep", "hide", "split"))

    def test_new_options_have_the_default_values(self):
        for name, param, value in (
                ("export_html", "theme", "default"),
                ("export_vault", "theme", "default"),
                ("export_slides", "theme", "default"),
                ("export_slides", "speaker_notes", "keep"),
                ("export_vault", "date_pages", False),
                ("export_epub", "theme", "default")):
            params = getattr(sieve_notes, name).__kwdefaults__ or {}
            self.assertEqual(params.get(param), value, name)

    def test_sdist_carries_the_new_documents(self):
        work = REPO / "dist"
        work.mkdir(exist_ok=True)
        try:
            proc = subprocess.run(
                [sys.executable, "-c",
                 "import setuptools.build_meta as b;"
                 " print(b.build_sdist('dist'))"],
                capture_output=True, encoding="utf-8", cwd=str(REPO))
            sdists = sorted(work.glob("sieve_notes-*.tar.gz"))
            if proc.returncode != 0 or not sdists:
                self.skipTest(
                    f"sdist build unavailable: {proc.stderr[-200:]}")
            with tarfile.open(sdists[-1]) as tf:
                names = tf.getnames()
            for doc in ("docs/themes.md", "docs/export-slides.md",
                        "docs/export-site.md", "CHANGELOG.md"):
                self.assertTrue(
                    any(n.endswith("/" + doc) for n in names), doc)
        finally:
            if work.exists():
                for f in work.glob("sieve_notes-*.tar.gz"):
                    f.unlink()

    def test_wheel_runs_the_new_options(self):
        work = REPO / "dist"
        work.mkdir(exist_ok=True)
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pip", "wheel", "--no-deps",
                 "--no-build-isolation", "-w", str(work), str(REPO)],
                capture_output=True, encoding="utf-8")
            wheels = sorted(work.glob("sieve_notes-*.whl"))
            if proc.returncode != 0 or not wheels:
                self.skipTest("wheel build unavailable")
            wheel = wheels[-1]
            with tempfile.TemporaryDirectory() as vd:
                venv = subprocess.run(
                    [sys.executable, "-m", "venv", vd],
                    capture_output=True, encoding="utf-8")
                if venv.returncode != 0:
                    self.skipTest("venv unavailable")
                py = Path(vd) / "bin" / "python"
                if not py.exists():
                    py = Path(vd) / "Scripts" / "python.exe"
                inst = subprocess.run(
                    [str(py), "-m", "pip", "install", "--no-deps",
                     "--no-index", str(wheel)],
                    capture_output=True, encoding="utf-8")
                if inst.returncode != 0:
                    self.skipTest("pip install failed")

                def in_wheel_cli(args):
                    return subprocess.run(
                        [str(py), "-m", "sieve_notes"] + list(args),
                        capture_output=True, encoding="utf-8")

                self.assertEqual(in_wheel_cli(
                    ["--version"]).stdout, "sieve-notes 0.28.0\n")
                with tempfile.TemporaryDirectory() as td:
                    v = make_deck(td)
                    proc = in_wheel_cli(
                        ["export-slides", str(v), "deck.md", "--out",
                         str(Path(td) / "o"), "--speaker-notes", "split",
                         "--theme", "dark", "--json"])
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    data = json.loads(proc.stdout)
                    self.assertEqual(data["notes_path"], "deck.notes.html")
                    self.assertIn("#1e1e1e",
                                  (Path(td) / "o" / "deck.notes.html")
                                  .read_text(encoding="utf-8"))
                    v2 = make_vd(td)
                    proc2 = in_wheel_cli(
                        ["export-site", str(v2), str(Path(td) / "o2"),
                         "--date-pages", "--json"])
                    self.assertEqual(json.loads(proc2.stdout)["date_pages"],
                                     2)
        finally:
            if work.exists():
                for f in work.glob("sieve_notes-*.whl"):
                    f.unlink()


class TestVersion(unittest.TestCase):
    def test_version(self):
        self.assertEqual(sieve_notes.__version__, "0.28.0")
        pyproject = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "0.28.0"', pyproject)
        changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertTrue(changelog.startswith("## [0.28.0]"))
        proc = run_cli(["--version"])
        self.assertEqual(proc.stdout, "sieve-notes 0.28.0\n")


if __name__ == "__main__":
    unittest.main()
