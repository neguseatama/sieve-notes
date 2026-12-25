"""Tests for Sieve Notes 0.26.2: the hidden inline comments, the
footnote rendering, the `export_html` embeds counts and the new math
notation - plus the release artifacts that ship them."""

import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import sieve_notes  # noqa: E402
from sieve_notes import (export_epub, export_html, export_slides,  # noqa: E402
                         export_vault, latex_to_mathml)

CLI = [sys.executable, str(REPO / "sieve_notes.py")]

PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
       b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
       b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01"
       b"\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82")

INLINE_MD = "# 題\n\n前 %%隠す%% 後\n\n%%\nブロック\n%%\n\n末尾\n"
FOOT_MD = ("# 題\n\n脚注あり[^1] と ==強調== の文。\n\n別の段落。\n\n"
           "[^1]: 脚注の本文\n")
CLEAN_MD = ("# 見出し\n\n本文です。\n\n- 項目1\n- 項目2\n\n> 引用\n\n"
            "| a | b |\n| - | - |\n| 1 | 2 |\n\n$x^2$ と $$y = 1$$\n")
CODEONLY_MD = ("コード内は触らない\n\n```text\n%%inside-block%%\n```\n\n"
               "`%%inside-span%%` と $%%math%%$\n")
VE_INDEX = ("![[ideas/plan]]\n\n![[ideas/plan#進め方]]\n\n"
            "![[ideas/plan#^blk1]]\n\n![[u.png]]\n\n![[photo.jpeg]]\n\n"
            "![[diagram.svg]]\n\n![[missing]]\n")
VE_PLAN = ("# 計画\n\n導入の本文。\n\n## 進め方\n\nこの工程を踏む。 ^blk1\n\n"
           "完了の本文。\n")

# the pins of this release for the input (the inline `$$…$$` math
# keeps both delimiters now, so the bytes moved from the 0.24.1 ones)
GOLDEN_CLEAN_HTML_SHA = ("f90127b3f22a1975610134b82d5d3687fb3b4dd3cf052a0b18c96b200d8bba10")
GOLDEN_CLEAN_SLIDES_SHA = ("5a091b39d23d25a76b03eb0137eb57571bad198c0b044c1716af54f5c20b055d")
GOLDEN_FOOT_RAW_HTML_SHA = ("01b75f11f4e9a9b6146003a6060591676ad797235"
                            "702c17769fbc0eb25fa3e46")
GOLDEN_FOOT_RAW_EPUB_SHA = ("9b86dcd52f7e6a002eb5ede30dae4307bebfcf07fa"
                            "5b48523bb134f8d651fae5")
GOLDEN_VE_KEEP_MANIFEST_SHA = ("09b230336077d5916679b5f80649a52d6457731aacb5ea9ec6c3161789434c6d")
GOLDEN_VE_EXPAND_MANIFEST_SHA = ("1df563c7362d50d074ec92594bb305e5a2bcf644161a58dae6be7cc5ab125451")
GOLDEN_CLEAN_SITE_MANIFEST_SHA = ("3ebdf648c2637e3cffdc270f911673473c3"
                                  "0a3e701794ed835a903622a98a923")

LOGIC_FORMULAS = [
    "p \\land q",
    "p \\land q \\lor r",
    "\\neg p",
    "p \\implies q",
    "p \\iff q",
    "p \\wedge \\lnot q",
    "p \\vee \\varnothing",
    "p \\lor \\neg q",
    "A \\setminus B \\ne \\emptyset",
    "A \\supseteq B \\land B \\supseteq A \\iff A = B",
    "x \\in A \\mid p(x)",
    "p \\land \\neg(\\lor)",
    "p \\implies q \\land r \\iff s",
]
STATS_FORMULAS = [
    "\\operatorname{Var}(X)",
    "\\operatorname{Var}(X) \\mid Y",
    "A \\setminus B",
    "\\mu \\ne \\emptyset",
    "x\\ y",
    "p \\supseteq q",
]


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
    return root


def html_body(html):
    start = html.index("<body>") + len("<body>\n")
    return html[start:html.index("</body>")].rstrip("\n")


def style_of(html):
    return re.search(r"<style>(.*?)</style>", html, re.S).group(1)


def run_cli(args):
    env = dict(os.environ)
    env.pop("PYTHONHASHSEED", None)
    return subprocess.run(CLI + list(args), capture_output=True,
                          encoding="utf-8", env=env)


def make_ve_vault(td):
    return write_vault(Path(td) / "ve", {
        "index.md": VE_INDEX,
        "ideas/plan.md": VE_PLAN,
    }, {"u.png": b"\x89PNG-ish-u.png",
        "photo.jpeg": b"\x89JPEG-ish-photo.jpeg",
        "diagram.svg": b"<svg xmlns='http://www.w3.org/2000/svg'></svg>\n"})


class TestInlineComments(unittest.TestCase):
    """The inline `%%…%%` pairs render away in every export; the code
    and the lone `%%` stay; the notes without `%%` keep the 0.18.0
    bytes."""

    def test_the_request_note_renders_the_pair_away(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"f2/n.md": INLINE_MD})
            out = Path(td) / "o"
            data = export_html(str(v), "f2/n.md", str(out))
            self.assertEqual(data["exit_code"], 0)
            body = html_body((out / "f2" / "n.html").read_text(
                encoding="utf-8"))
            self.assertEqual(body.splitlines(), [
                '<h1 id="題">題</h1>',
                "<p>前  後</p>",
                "<p>末尾</p>",
            ])

    def test_the_vault_page_and_the_chapter_hide_the_pair(self):
        with tempfile.TemporaryDirectory() as td:
            import zipfile
            v = write_vault(Path(td) / "v", {"f2/n.md": INLINE_MD})
            site = Path(td) / "site"
            data = export_vault(str(v), str(site))
            self.assertEqual(data["exit_code"], 0)
            page = html_body((site / "f2" / "n.html").read_text(
                encoding="utf-8"))
            self.assertIn("<p>前  後</p>", page.splitlines())
            self.assertNotIn("%%隠す%%", page)
            epub = Path(td) / "book.epub"
            export_epub(str(v), str(epub))
            with zipfile.ZipFile(epub) as zf:
                chap = zf.read("OEBPS/f2/n.xhtml").decode("utf-8")
            self.assertIn("<p>前  後</p>", chap)
            self.assertNotIn("%%隠す%%", chap)

    def test_the_deck_hides_the_pair(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md": INLINE_MD})
            out = Path(td) / "o"
            data = export_slides(str(v), "n.md", str(out))
            self.assertEqual(data["exit_code"], 0)
            deck = (out / "n.slides.html").read_text(encoding="utf-8")
            self.assertIn("前", deck)
            self.assertIn("末尾", deck)
            self.assertNotIn("%%隠す%%", deck)
            self.assertNotIn("ブロック", deck)

    def test_the_code_and_the_lone_mark_stay(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md": CODEONLY_MD})
            out = Path(td) / "o"
            export_html(str(v), "n.md", str(out))
            body = html_body((out / "n.html").read_text(encoding="utf-8"))
            self.assertIn("<pre><code class=\"language-text\">"
                          "%%inside-block%%\n</code></pre>", body)
            self.assertIn("<code>%%inside-span%%</code>", body)
            self.assertIn("$%%math%%$", body)
            site = Path(td) / "site"
            export_vault(str(v), str(site))
            page = html_body((site / "n.html").read_text(encoding="utf-8"))
            self.assertIn("%%inside-span%%", page)
            deck = Path(td) / "deck"
            data = export_slides(str(v), "n.md", str(deck))
            self.assertEqual(data["exit_code"], 0)
            deck_html = (deck / "n.slides.html").read_text(
                encoding="utf-8")
            self.assertIn("%%inside-block%%", deck_html)
            self.assertIn("%%inside-span%%", deck_html)
            # a lone `%%` is no pair and stays
            v2 = write_vault(Path(td) / "v2",
                             {"n.md": "前 %%だけ 後\n"})
            out2 = Path(td) / "o2"
            export_html(str(v2), "n.md", str(out2))
            body2 = html_body((out2 / "n.html").read_text(
                encoding="utf-8"))
            self.assertEqual(body2, "<p>前 %%だけ 後</p>")

    def test_the_notes_without_marks_keep_their_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"clean.md": CLEAN_MD})
            out = Path(td) / "o"
            export_html(str(v), "clean.md", str(out))
            self.assertEqual(hashlib.sha256(
                (out / "clean.html").read_bytes()).hexdigest(),
                GOLDEN_CLEAN_HTML_SHA)
            deck = Path(td) / "deck"
            export_slides(str(v), "clean.md", str(deck))
            self.assertEqual(hashlib.sha256(
                (deck / "clean.slides.html").read_bytes()).hexdigest(),
                GOLDEN_CLEAN_SLIDES_SHA)

    def test_the_whole_vault_export_keeps_the_0180_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {
                "a.md": "# A\n\n[[b]] へのリンク\n",
                "b.md": "# B\n\n本文\n",
            })
            out = Path(td) / "site"
            data = export_vault(str(v), str(out))
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_CLEAN_SITE_MANIFEST_SHA)
            self.assertEqual(data["files"], [
                "a.html", "b.html", "sitemap.html"])


class TestFootnotes(unittest.TestCase):
    """`footnotes='render'` draws the markers and gathers the
    definitions; the default `raw` keeps the 0.18.0 bytes."""

    def test_the_request_note_renders_the_footnote(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"f1/n.md": FOOT_MD})
            out = Path(td) / "o"
            data = export_html(str(v), "f1/n.md", str(out),
                               footnotes="render")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["footnotes"],
                             {"rendered": 1, "undefined": 0, "unused": 0})
            body = html_body((out / "f1" / "n.html").read_text(
                encoding="utf-8"))
            self.assertEqual(body.splitlines(), [
                '<h1 id="題">題</h1>',
                '<p>脚注あり<sup class="fnref">'
                '<a id="fnref-1" href="#fn-1">1</a></sup> と '
                "<mark>強調</mark> の文。</p>",
                "<p>別の段落。</p>",
                '<section class="footnotes"><ol>'
                '<li id="fn-1">脚注の本文 '
                '<a href="#fnref-1">↩</a></li></ol></section>',
            ])
            html = (out / "f1" / "n.html").read_text(encoding="utf-8")
            self.assertEqual(style_of(html), sieve_notes._HTML_STYLE
                             + sieve_notes._FOOTNOTES_CSS)

    def test_the_numbers_ride_the_first_reference_order(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md":
                             "乙[^b] が先、甲[^a] が後、乙[^b] もう一度。\n\n"
                             "[^a]: 甲の本文\n\n[^b]: 乙の本文\n"})
            out = Path(td) / "o"
            data = export_html(str(v), "n.md", str(out),
                               footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 2, "undefined": 0, "unused": 0})
            body = html_body((out / "n.html").read_text(encoding="utf-8"))
            self.assertIn('<sup class="fnref">'
                          '<a id="fnref-b" href="#fn-b">1</a></sup>', body)
            self.assertIn('<sup class="fnref">'
                          '<a id="fnref-a" href="#fn-a">2</a></sup>', body)
            # the re-reference shares the number and carries no `id`
            self.assertIn('<sup class="fnref">'
                          '<a href="#fn-b">1</a></sup>', body)
            self.assertEqual(body.count('id="fnref-'), 2)
            section = body[body.index('<section class="footnotes">'):]
            self.assertLess(section.index('<li id="fn-b">'),
                            section.index('<li id="fn-a">'))
            self.assertIn("乙の本文", section)
            self.assertIn("甲の本文", section)

    def test_the_undefined_and_the_unused_are_counted(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md":
                             "未定義[^x] のままと、未参照の定義は出ない。\n\n"
                             "[^y]: 使われない本文\n\n"
                             "も一つ未定義 [^x] と [^z]。\n"})
            out = Path(td) / "o"
            data = export_html(str(v), "n.md", str(out),
                               footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 0, "undefined": 3, "unused": 1})
            body = html_body((out / "n.html").read_text(encoding="utf-8"))
            self.assertIn("[^x]", body)
            self.assertIn("[^z]", body)
            self.assertNotIn('<section class="footnotes">', body)
            self.assertNotIn("使われない本文", body)
            self.assertNotIn("[^y]:", body)

    def test_the_continuation_and_the_formatting_ride_the_body(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md":
                             "参照[^1]。\n\n[^1]: 一行目\n"
                             "    続きの行と **強調** と `コード`。\n"})
            out = Path(td) / "o"
            data = export_html(str(v), "n.md", str(out),
                               footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 1, "undefined": 0, "unused": 0})
            body = html_body((out / "n.html").read_text(encoding="utf-8"))
            self.assertIn('<li id="fn-1">一行目 続きの行と <strong>強調'
                          "</strong> と <code>コード</code>。 "
                          '<a href="#fnref-1">↩</a></li>', body)
            # the definition paragraph left the body (the only <p> is
            # the reference one)
            self.assertNotIn("<p>一行目", body)

    def test_the_marker_inside_the_code_stays(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md":
                             "本文 [^1] と `[^1]`。\n\n[^1]: 本文\n"})
            out = Path(td) / "o"
            data = export_html(str(v), "n.md", str(out),
                               footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 1, "undefined": 0, "unused": 0})
            body = html_body((out / "n.html").read_text(encoding="utf-8"))
            self.assertEqual(body.count("<code>[^1]</code>"), 1)
            self.assertEqual(body.count('class="fnref"'), 1)

    def test_the_slides_gather_at_the_referencing_slide(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"n.md":
                             "# 枚一\n\n一の注[^1]。\n\n"
                             "[^1]: 一の本文\n\n---\n\n"
                             "## 枚二\n\n二の注[^2]。\n\n"
                             "[^2]: 二の本文\n"})
            out = Path(td) / "o"
            data = export_slides(str(v), "n.md", str(out),
                                 footnotes="render")
            self.assertEqual(data["exit_code"], 0)
            self.assertEqual(data["footnotes"],
                             {"rendered": 2, "undefined": 0, "unused": 0})
            deck = (out / "n.slides.html").read_text(encoding="utf-8")
            first = deck[deck.index('<section class="slide" id="slide-1">'):
                         deck.index('<section class="slide" id="slide-2">')]
            second = deck[deck.index('<section class="slide" id="slide-2">'):]
            self.assertIn('<sup class="fnref">'
                          '<a id="fnref-1" href="#fn-1">1</a></sup>', first)
            self.assertIn('<section class="footnotes"><ol>'
                          '<li id="fn-1">一の本文 ', first)
            self.assertNotIn("二の本文", first)
            self.assertIn('<sup class="fnref">'
                          '<a id="fnref-2" href="#fn-2">1</a></sup>', second)
            self.assertIn('<li id="fn-2">二の本文', second)
            self.assertEqual(style_of(deck),
                             sieve_notes._HTML_STYLE
                             + sieve_notes._THEME_OVERRIDES_SLIDES["default"]
                             + sieve_notes._FOOTNOTES_CSS
                             + sieve_notes._SLIDES_EXTRA)

    def test_the_raw_mode_keeps_the_0180_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"f1/n.md": FOOT_MD})
            out = Path(td) / "o"
            data = export_html(str(v), "f1/n.md", str(out),
                               footnotes="raw")
            self.assertEqual(data["exit_code"], 0)
            self.assertNotIn("footnotes", data)
            self.assertEqual(hashlib.sha256(
                (out / "f1" / "n.html").read_bytes()).hexdigest(),
                GOLDEN_FOOT_RAW_HTML_SHA)
            self.assertEqual(style_of((out / "f1" / "n.html").read_text(
                encoding="utf-8")), sieve_notes._HTML_STYLE)
            out2 = Path(td) / "o2"
            export_html(str(v), "f1/n.md", str(out2), footnotes="raw")
            self.assertEqual((out2 / "f1" / "n.html").read_bytes(),
                             (out / "f1" / "n.html").read_bytes())
            epub = Path(td) / "book.epub"
            export_epub(str(v), str(epub), footnotes="raw")
            self.assertEqual(hashlib.sha256(epub.read_bytes()).hexdigest(),
                             GOLDEN_FOOT_RAW_EPUB_SHA)
            self.assertNotIn("footnotes", export_epub(str(v),
                            Path(td) / "b2.epub", footnotes="raw"))

    def test_the_render_mode_is_deterministic(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"f1/n.md": FOOT_MD})
            one = Path(td) / "one"
            two = Path(td) / "two"
            export_html(str(v), "f1/n.md", str(one), footnotes="render")
            export_html(str(v), "f1/n.md", str(two), footnotes="render")
            self.assertEqual((one / "f1" / "n.html").read_bytes(),
                             (two / "f1" / "n.html").read_bytes())

    def test_the_wrong_words_refuse_and_the_cli_rides(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"f1/n.md": FOOT_MD})
            for word in ("inline", " Render", "draw"):
                data = export_html(str(v), "f1/n.md", Path(td) / ("o-" + word),
                                   footnotes=word)
                self.assertEqual(data["error"], "invalid_arguments")
                data = export_slides(str(v), "f1/n.md",
                                     Path(td) / ("s-" + word),
                                     footnotes=word)
                self.assertEqual(data["error"], "invalid_arguments")
                data = export_vault(str(v), Path(td) / ("v-" + word),
                                    footnotes=word)
                self.assertEqual(data["error"], "invalid_arguments")
                data = export_epub(str(v), Path(td) / ("e-%s.epub" % word),
                                   footnotes=word)
                self.assertEqual(data["error"], "invalid_arguments")
            proc = run_cli(["export-html", str(v), "f1/n.md", "--out",
                            str(Path(td) / "cli"), "--footnotes", "render",
                            "--json"])
            self.assertEqual(proc.returncode, 0)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["footnotes"]["rendered"], 1)
            proc = run_cli(["export-html", str(v), "f1/n.md", "--out",
                            str(Path(td) / "cli2"), "--footnotes", "nope",
                            "--json"])
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["error"],
                             "invalid_arguments")

    def test_the_vault_and_the_epub_sum_the_counts(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {
                "a.md": "甲[^1]。\n\n[^1]: 甲の本文\n",
                "b.md": "乙[^2] と未定義 [^9]。\n\n[^2]: 乙の本文\n",
            })
            site = Path(td) / "site"
            data = export_vault(str(v), str(site), footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 2, "undefined": 1, "unused": 0})
            page = html_body((site / "a.html").read_text(encoding="utf-8"))
            self.assertIn('<li id="fn-1">甲の本文 ', page)
            book = Path(td) / "book.epub"
            data = export_epub(str(v), str(book), footnotes="render")
            self.assertEqual(data["footnotes"],
                             {"rendered": 2, "undefined": 1, "unused": 0})
            import zipfile
            with zipfile.ZipFile(book) as zf:
                chap = zf.read("OEBPS/b.xhtml").decode("utf-8")
            self.assertIn('<section class="footnotes"><ol>'
                          '<li id="fn-2">乙の本文', chap)

    def test_the_epub_passes_epubcheck_in_the_render_mode(self):
        try:
            import epubcheck  # noqa: F401
        except ImportError:
            self.skipTest("epubcheck not installed")
        import shutil
        if shutil.which("java") is None:
            self.skipTest("java not available")
        from epubcheck import EpubCheck
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {"f1/n.md": FOOT_MD})
            book = Path(td) / "book.epub"
            export_epub(str(v), str(book), footnotes="render")
            check = EpubCheck(str(book))
            self.assertTrue(check.valid, check.messages)


class TestEmbeds(unittest.TestCase):
    """`export_html` returns the same `embeds` counts as
    `export_vault`."""

    def test_the_request_vault_answers_the_same_counts(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve_vault(td)
            site = Path(td) / "site"
            data = export_vault(str(v), str(site), embeds="expand")
            self.assertEqual(data["embeds"],
                             {"attached": 3, "unresolved": 0,
                              "expanded": 3, "cycle": 0, "depth_limit": 0,
                              "fragment_missing": 0})
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_VE_EXPAND_MANIFEST_SHA)
            out = Path(td) / "one"
            page = export_html(str(v), "index.md", str(out),
                               embeds="expand")
            self.assertEqual(page["embeds"], data["embeds"])

    def test_the_keep_mode_returns_the_two_attachment_states(self):
        with tempfile.TemporaryDirectory() as td:
            v = make_ve_vault(td)
            site = Path(td) / "site"
            data = export_vault(str(v), str(site), embeds="keep")
            self.assertEqual(data["embeds"], {"attached": 3,
                                              "unresolved": 0})
            self.assertEqual(data["manifest_sha256"],
                             GOLDEN_VE_KEEP_MANIFEST_SHA)
            out = Path(td) / "one"
            page = export_html(str(v), "index.md", str(out),
                               embeds="keep", footnotes="raw")
            self.assertEqual(page["embeds"], data["embeds"])
            self.assertNotIn("footnotes", page)


class TestMathNotations(unittest.TestCase):
    """The logic and the set notations render; the older expressions
    keep their MathML bytes."""

    def test_the_new_symbols_render_as_mo(self):
        expected = {
            "\\land": "∧", "\\wedge": "∧",
            "\\lor": "∨", "\\vee": "∨",
            "\\neg": "¬", "\\lnot": "¬",
            "\\implies": "⟹", "\\iff": "⟺",
            "\\setminus": "∖", "\\mid": "∣",
            "\\supseteq": "⊇",
            "\\emptyset": "∅", "\\varnothing": "∅",
        }
        for cmd, char in expected.items():
            r = latex_to_mathml(cmd)
            self.assertEqual(r["state"], "rendered", cmd)
            self.assertIn("<mo>%s</mo>" % char, r["mathml"], cmd)
        r = latex_to_mathml("p \\land q")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("<mo>∧</mo>", r["mathml"])

    def test_the_operator_name_and_the_control_space_render(self):
        r = latex_to_mathml("\\operatorname{Var}(X)")
        self.assertEqual(r["state"], "rendered")
        self.assertIn('<mi mathvariant="normal">Var</mi>', r["mathml"])
        r = latex_to_mathml("a\\ b")
        self.assertEqual(r["state"], "rendered")
        self.assertIn('<mspace width="0.25em"></mspace>', r["mathml"])

    def test_the_export_summary_answers_the_six_documents(self):
        with tempfile.TemporaryDirectory() as td:
            v = write_vault(Path(td) / "v", {
                "logic.md":
                    "".join("$%s$\n\n" % f for f in LOGIC_FORMULAS),
                "stats.md":
                    "".join("$%s$\n\n" % f for f in STATS_FORMULAS),
            })
            out = Path(td) / "o"
            data = export_html(str(v), "logic.md", str(out),
                               math="mathml")
            self.assertEqual(data["math"]["rendered"], 13)
            self.assertEqual(data["math"]["not_rendered"], 0)
            data = export_html(str(v), "stats.md", Path(td) / "o2",
                               math="mathml")
            self.assertEqual(data["math"]["rendered"], 6)
            self.assertEqual(data["math"]["not_rendered"], 0)

    def test_the_older_expressions_keep_their_bytes(self):
        r = latex_to_mathml("p \\Rightarrow q")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("<mo>⇒</mo>", r["mathml"])
        r = latex_to_mathml("\\frac{a}{b} + \\sqrt{x}")
        self.assertEqual(r["state"], "rendered")
        self.assertIn("<mfrac>", r["mathml"])
        r = latex_to_mathml("\\unknowncmd")
        self.assertEqual(r["reason"], "unsupported_command")


class TestReleaseArtifacts(unittest.TestCase):
    """The wheel and the sdist ship what the CHANGELOG names."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        dist = Path(cls.tmp.name) / "dist"
        dist.mkdir()
        wheel_run = subprocess.run(
            [sys.executable, "-m", "pip", "wheel", "--no-deps",
             "-w", str(dist), str(REPO), "-q"],
            capture_output=True, text=True)
        if wheel_run.returncode != 0:
            raise AssertionError("the wheel build failed: %s"
                                 % wheel_run.stderr[-400:])
        wheels = list(dist.glob("*.whl"))
        cls.wheel = wheels[0]
        # the sdist leg needs the declared build backend importable;
        # the 3.12 environments no longer preinstall it, so the test
        # installs it the way CI installs its tooling
        probe = subprocess.run(
            [sys.executable, "-c", "import setuptools"],
            capture_output=True, text=True)
        if probe.returncode != 0:
            pip_run = subprocess.run(
                [sys.executable, "-m", "pip", "install", "-q",
                 "setuptools>=77"],
                capture_output=True, text=True)
            if pip_run.returncode != 0:
                raise unittest.SkipTest("the sdist build backend is not "
                                        "available")
        sdist_run = subprocess.run(
            [sys.executable, "-c",
             "from setuptools import build_meta;"
             "build_meta.build_sdist(r'%s')" % dist],
            cwd=str(REPO), capture_output=True, text=True)
        if sdist_run.returncode != 0:
            raise AssertionError("the sdist build failed: %s"
                                 % sdist_run.stderr[-400:])
        cls.sdist = list(dist.glob("*.tar.gz"))[0]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _unpacked(self):
        out = Path(self.tmp.name) / "unpack"
        out.mkdir(exist_ok=True)
        wheel_dir = out / "wheel"
        sdist_dir = out / "sdist"
        wheel_dir.mkdir(exist_ok=True)
        sdist_dir.mkdir(exist_ok=True)
        with zipfile.ZipFile(self.wheel) as zf:
            zf.extractall(wheel_dir)
        with tarfile.open(self.sdist) as tf:
            tf.extractall(sdist_dir)
        root = next(p for p in sdist_dir.iterdir() if p.is_dir())
        return wheel_dir, root

    def test_the_two_artifacts_answer_the_new_surface(self):
        wheel_dir, sdist_root = self._unpacked()
        wheel_pkg = wheel_dir / "sieve_notes.py"
        sdist_pkg = sdist_root / "sieve_notes.py"
        self.assertTrue(wheel_pkg.is_file())
        self.assertTrue(sdist_pkg.is_file())
        # the shipped module carries the new constants and the new
        # notation table
        text = wheel_pkg.read_text(encoding="utf-8")
        for word in ('EXPORT_FOOTNOTES = ("raw", "render")',
                     "_FOOTNOTES_CSS",
                     '"land": "\\u2227"', '"implies": "\\u27f9"',
                     '"operatorname"', "footnotes=\"render\""):
            self.assertIn(word, text, word)
        for mod in (wheel_dir, sdist_root):
            sys.path.insert(0, str(mod))
            try:
                import importlib
                sys.modules.pop("sieve_notes", None)
                sys.modules.pop("sieve_notes_data", None)
                importlib.invalidate_caches()
                shipped = importlib.import_module("sieve_notes")
                self.assertEqual(shipped.EXPORT_FOOTNOTES, ("raw", "render"))
                self.assertEqual(
                    shipped.latex_to_mathml("\\land")["state"], "rendered")
                self.assertEqual(
                    shipped.latex_to_mathml("\\operatorname{Var}")["state"],
                    "rendered")
                self.assertEqual(
                    shipped.latex_to_mathml("a\\ b")["state"], "rendered")
            finally:
                sys.path.remove(str(mod))
                sys.modules.pop("sieve_notes", None)
                sys.modules.pop("sieve_notes_data", None)

    def test_the_sdist_ships_the_documents_the_changelog_names(self):
        _wheel_dir, sdist_root = self._unpacked()
        self.assertTrue((sdist_root / "docs" / "footnotes.md").is_file())
        self.assertTrue((sdist_root / "CHANGELOG.md").is_file())
        newest = (sdist_root / "CHANGELOG.md").read_text(
            encoding="utf-8").split("\n## ", 1)[0]
        tokens = set(re.findall(r"`([^`]+)`", newest))
        docs = (sdist_root / "docs").rglob("*.md")
        docs_text = "\n".join(
            p.read_text(encoding="utf-8") for p in docs)
        engine_words = {
            "footnotes", "embeds", "rendered", "undefined", "unused",
            "attached", "unresolved", "expanded", "cycle", "depth_limit",
            "fragment_missing", "raw", "render", "invalid_arguments",
            "EXPORT_FOOTNOTES", "--footnotes", "docs/footnotes.md",
        }
        for token in sorted(tokens):
            found = (token in docs_text
                     or token in (sdist_root / "sieve_notes.py").read_text(
                         encoding="utf-8")
                     or token in engine_words)
            if not found:
                # a token may spell a list (`\land \lor ...`) whose
                # members ride the docs on their own lines
                found = all(
                    part in docs_text
                    or part in (sdist_root / "sieve_notes.py").read_text(
                        encoding="utf-8")
                    or part in engine_words
                    for part in token.split())
            self.assertTrue(found, token)

    def test_the_wheel_metadata_keeps_the_two_version_words(self):
        wheel_dir, _sdist_root = self._unpacked()
        dist_info = list(wheel_dir.glob("sieve_notes-0.34.0.dist-info"))
        self.assertEqual(len(dist_info), 1)
        meta = (dist_info[0] / "METADATA").read_text(encoding="utf-8")
        self.assertIn("Version: 0.34.0", meta)


if __name__ == "__main__":
    unittest.main()
